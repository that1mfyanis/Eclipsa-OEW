"""Drone operations endpoints (simulation only): return to base, launch windows, multi-sortie coverage.

They reuse M8-M11 unchanged. Nothing here is flight authorization or a command to an aircraft.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.core.contracts import SIMULATION_DISCLAIMER, SimulationOverrides
from app.modules.coverage.config import CoverageConfig
from app.modules.drone_ops.rtb import plan_return_to_base, request_id_for
from app.modules.drone_ops.sorties import plan_sorties
from app.modules.drone_ops.windows import launch_windows
from app.modules.feasibility.config import FeasibilityConfig
from app.modules.incidents.validation import validate_geometry

from . import missions, scenarios
from .errors import ApiError
from .feasibility import _depot
from .state import get_state
from .weather import resolve_weather

router = APIRouter(prefix="/api/v1", tags=["drone operations (simulation only)"])


class RtbRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    weather_snapshot_id: Optional[str] = Field(default=None, description="default: baseline grid")
    feasibility_config: Optional[FeasibilityConfig] = Field(
        default=None, description="default: rebuilt from the mission record (terrain / geofence keep-out)")


class RtbResponse(BaseModel):
    mission_id: str
    accepted: bool
    outcome: str
    decision: str
    reason_codes: list[str]
    successor_mission_id: Optional[str] = None
    position: Optional[dict] = None
    battery_pct: Optional[float] = None
    preserved_covered_area_m2: float
    feasibility: Optional[dict] = None
    quality_flags: list[str]
    disclaimer: str = SIMULATION_DISCLAIMER


@router.post("/missions/{mission_id}/return-to-base", response_model=RtbResponse)
async def return_to_base(mission_id: str, req: Optional[RtbRequest] = None):
    """Simulated return to base from the current simulated position. If the FINAL M8 check of
    the return passes, a successor mission flies home (coverage kept) and this mission ends
    ABORTED with ``RETURN_TO_BASE:<id>``; otherwise nothing changes and the result says why."""
    req = req or RtbRequest()
    sess = missions._session(mission_id)
    sim = sess.sim
    depot = _depot(sim.mission.depot_id)
    rid = request_id_for(sim)
    plan = plan_return_to_base(sim, depot, resolve_weather(req.weather_snapshot_id),
                               fcfg=req.feasibility_config, request_id=rid)
    if plan.outcome == "NOT_AIRBORNE":
        raise ApiError(409, "MISSION_NOT_AIRBORNE", "return to base needs an active or paused mission",
                       {"state": sim.state.value})
    flags = list(plan.flags)
    succ_id = None
    if plan.accepted:
        was_paused = sim.state.value == "PAUSED"
        scenarios.HOST.add(plan.successor, mission_id)       # registry, speed, "successor" notice, runner hand-over
        plan.successor.command("start")
        if was_paused:
            plan.successor.command("pause")
        sim.command("abort", f"RETURN_TO_BASE:{rid}")
        succ_id = plan.successor.mission.mission_id
        if sim.mission.scenario_id != "baseline":
            flags.append("SUCCESSOR_NOT_RECORDED_IN_SCENARIO")
    return RtbResponse(mission_id=mission_id, accepted=plan.accepted, outcome=plan.outcome,
                       decision=plan.decision.value, reason_codes=plan.reason_codes, successor_mission_id=succ_id,
                       position=plan.position, battery_pct=plan.battery_pct,
                       preserved_covered_area_m2=plan.preserved_covered_area_m2,
                       feasibility=plan.feasibility.model_dump(mode="json") if plan.feasibility else None,
                       quality_flags=flags)


class _PlanBase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    incident_id: Optional[str] = None
    incident_geometry: Optional[dict[str, Any]] = None
    depot_id: str
    overrides: Optional[SimulationOverrides] = Field(default=None, description="launch state of this depot (SYNTHETIC)")
    coverage_config: Optional[CoverageConfig] = None
    feasibility_config: Optional[FeasibilityConfig] = None
    weather_snapshot_id: Optional[str] = None


def _incident(req: _PlanBase) -> tuple[dict, str]:
    if (req.incident_id is None) == (req.incident_geometry is None):
        raise ApiError(422, "INCIDENT_REQUIRED", "give exactly one of incident_id or incident_geometry")
    if req.incident_id is not None:
        feat = get_state().incidents.get(req.incident_id)
        if feat is None:
            raise ApiError(404, "INCIDENT_NOT_FOUND", f"unknown incident {req.incident_id}")
        return feat["geometry"], req.incident_id
    check = validate_geometry(req.incident_geometry)
    if check["status"] != "VALID":
        raise ApiError(422, "INVALID_GEOMETRY", "incident geometry failed validation (not repaired)", check)
    return req.incident_geometry, "REQUEST-GEOMETRY"


class LaunchWindowRequest(_PlanBase):
    start: Optional[datetime] = Field(default=None, description="first launch time; default: baseline as_of")
    horizon_h: float = Field(default=6.0, ge=0, le=48)
    step_min: float = Field(default=60.0, ge=10, le=720)


@router.post("/feasibility/launch-windows")
def launch_window_search(req: LaunchWindowRequest):
    st = get_state()
    geometry, iid = _incident(req)
    try:
        out = launch_windows(geometry, iid, _depot(req.depot_id), resolve_weather(req.weather_snapshot_id),
                             req.start or st.baseline.as_of, horizon_h=req.horizon_h, step_min=req.step_min,
                             coverage_config=req.coverage_config, feasibility_config=req.feasibility_config,
                             overrides=req.overrides, revision_id=st.baseline.revision_id)
    except ValueError as exc:
        raise ApiError(422, "TOO_MANY_WINDOWS", str(exc))
    out["weather_source"] = req.weather_snapshot_id or "baseline-grid"
    if req.weather_snapshot_id is None:
        out["quality_flags"].append("BASELINE_GRID_HAS_NO_VALUES_AFTER_ITS_AS_OF")
    out["disclaimer"] = SIMULATION_DISCLAIMER
    return out


class SortieRequest(_PlanBase):
    as_of: Optional[datetime] = None
    max_sorties: int = Field(default=6, ge=1, le=20)
    turnaround_min: float = Field(default=20.0, ge=0, le=600, description="SYNTHETIC landing-to-relaunch time")
    turnaround_battery_pct: float = Field(default=100.0, gt=0, le=100, description="SYNTHETIC battery at relaunch")
    weather_policy: Literal["CONSTANT_AT_AS_OF", "AT_LAUNCH_TIME"] = "CONSTANT_AT_AS_OF"
    min_part_area_m2: float = Field(default=1000.0, ge=0)
    include_routes: bool = True


@router.post("/coverage/sorties")
def multi_sortie(req: SortieRequest):
    st = get_state()
    geometry, iid = _incident(req)
    out = plan_sorties(geometry, iid, _depot(req.depot_id), resolve_weather(req.weather_snapshot_id),
                       req.as_of or st.baseline.as_of, max_sorties=req.max_sorties, turnaround_min=req.turnaround_min,
                       turnaround_battery_pct=req.turnaround_battery_pct, weather_policy=req.weather_policy,
                       min_part_area_m2=req.min_part_area_m2, coverage_config=req.coverage_config,
                       feasibility_config=req.feasibility_config, overrides=req.overrides,
                       include_routes=req.include_routes, revision_id=st.baseline.revision_id)
    out["disclaimer"] = SIMULATION_DISCLAIMER
    return out
