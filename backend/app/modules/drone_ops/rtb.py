"""Return to base (RTB) from the simulated in-flight position (P6: "when to ground the aircraft").

The M10 ``abort`` command stops the simulated mission where it is; it does not model a
flight home. RTB builds the remaining route from the current simulated position to the
depot, checks it with the FINAL M8 evaluation (battery = current simulated battery,
weather at the simulated time, the same terrain / geofence keep-out when configured)
and, only if that check passes, hands over to a successor mission that flies the
return legs while keeping the coverage already flown. If the check does not pass, no
route is invented: the result says NO_MODELED_RETURN_FEASIBLE (or UNKNOWN) and the
running mission is left untouched for the operator to decide.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Optional

import shapely
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points

from app.core.contracts import (
    DataClassification, Depot, FeasibilityResult, FeasibilityStatus, MissionRoute, Provenance, RouteSegment,
    SegmentKind, SimulatedDecision, SimulationOverrides, Waypoint,
)
from app.core.geo import LocalMetric
from app.modules.feasibility.config import FeasibilityConfig, TerrainFlightConfig
from app.modules.feasibility.evaluator import evaluate_route
from app.modules.scenarios.replan import in_flight_state
from app.modules.simulation.engine import ACTIVE, MissionSimulator
from app.modules.simulation.factory import build_successor
from app.modules.terrain.obstacles import Avoider, keep_out_metric_near, model_for

MODEL_VERSION = "drone-ops-0.1.0"
RTB_REGION_MIN_M = 10_000.0


@dataclass
class RtbPlan:
    accepted: bool
    outcome: str                       # RETURN_TO_BASE | NO_MODELED_RETURN_FEASIBLE | UNKNOWN | NOT_AIRBORNE
    decision: SimulatedDecision
    reason_codes: list[str]
    feasibility: Optional[FeasibilityResult]
    route: Optional[MissionRoute]
    successor: Optional[MissionSimulator]
    position: Optional[dict]
    battery_pct: Optional[float]
    preserved_covered_area_m2: float
    flags: list[str]


def mission_feasibility_config(sim: MissionSimulator) -> tuple[FeasibilityConfig, list[str]]:
    """Rebuild the obstacle part of the feasibility config the mission was planned with.
    Other settings use their defaults (flagged): the mission record keeps only their hash."""
    obst = sim.mission.feasibility.obstacles or {}
    upd, flags = {}, ["FEASIBILITY_CONFIG_REBUILT_FROM_MISSION_RECORD"]
    t = obst.get("terrain")
    if t:
        upd["terrain"] = TerrainFlightConfig(**t["config"]) if t.get("config") else TerrainFlightConfig(
            snapshot_id=t["snapshot_id"], ceiling_amsl_m=t["ceiling_amsl_m"], height_agl_m=t["height_agl_m"])
    if obst.get("geofences") is not None:
        upd["geofences_as_keep_out"] = True
    if sim.mission.feasibility.energy.available:
        flags.append("ENERGY_MODEL_NOT_REBUILT_PASS_FEASIBILITY_CONFIG_TO_USE_IT")
    return FeasibilityConfig(**upd), flags


def return_legs(start: tuple[float, float], depot: Depot, fcfg: FeasibilityConfig) -> tuple[list[tuple], list[str]]:
    """Polyline (lon, lat) from the position to the depot, around keep-out areas when configured."""
    end = (depot.lon, depot.lat)
    om = model_for(fcfg)
    if om is None:
        return [start, end], []
    lm = LocalMetric((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    focus = LineString([start, end])
    ko = keep_out_metric_near(om, lm, focus, max(RTB_REGION_MIN_M, lm.to_metric(focus).length / 2))
    if ko.is_empty:
        return [start, end], list(om.flags)
    margin = om.tcfg.lateral_margin_m if om.tcfg is not None else 100.0
    av = Avoider(ko, margin)
    a, b = lm.to_metric_xy(*start), lm.to_metric_xy(*end)
    path = av.path(a, b)
    if path is None:
        # the position may lie inside the planning clearance (not the keep-out itself): leave it
        # by the shortest straight hop to the clearance boundary, then route around
        if av.core.contains(Point(a)):
            exit_pt = nearest_points(av.blocked.boundary, Point(a))[0]
            p2 = av.path((exit_pt.x, exit_pt.y), b)
            if p2 is not None:
                return [start] + [lm.point_to_lonlat(*p) for p in p2], list(om.flags) + ["RTB_LEAVES_CLEARANCE_FIRST"]
        return [start, end], list(om.flags) + ["NO_DETOUR_FOUND_STRAIGHT_RETURN_CHECKED"]
    return [start] + [lm.point_to_lonlat(*p) for p in path[1:-1]] + [end], list(om.flags)


def plan_return_to_base(sim: MissionSimulator, depot: Depot, weather, *, fcfg: Optional[FeasibilityConfig] = None,
                        request_id: str = "RTB") -> RtbPlan:
    m = sim.mission
    if sim.state not in ACTIVE and sim.state.value != "PAUSED":
        return RtbPlan(False, "NOT_AIRBORNE", SimulatedDecision.SIMULATED_UNDETERMINED,
                       [f"MISSION_STATE_{sim.state.value}"], None, None, None, None, None, 0.0, [])
    st = in_flight_state(sim)
    flags = ["SIMULATION_ONLY", "NOT_A_FLIGHT_COMMAND"]
    if fcfg is None:
        fcfg, f2 = mission_feasibility_config(sim)
        flags += f2
    preserved = shapely.intersection(st.covered, sim.coverage.target).area
    if st.lon is None or st.battery_pct is None:
        codes = (["SIMULATED_POSITION_UNKNOWN"] if st.lon is None else []) + \
                (["SIMULATED_BATTERY_STATE_UNKNOWN"] if st.battery_pct is None else [])
        return RtbPlan(False, "UNKNOWN", SimulatedDecision.SIMULATED_UNDETERMINED, codes, None, None, None,
                       None, st.battery_pct, preserved, flags)
    start = (st.lon, st.lat)
    pts, f3 = return_legs(start, depot, fcfg)
    flags += [f for f in f3 if f not in flags]
    segs = [RouteSegment(index=i, kind=SegmentKind.RETURN, start=Waypoint(lon=a[0], lat=a[1]),
                         end=Waypoint(lon=b[0], lat=b[1])) for i, (a, b) in enumerate(zip(pts, pts[1:]))]
    route = MissionRoute(
        scenario_id=m.scenario_id, revision_id=m.revision_id, generated_at=st.sim_time,
        provenance=Provenance(source="app.modules.drone_ops.rtb",
                              detail={"parent_mission_id": m.mission_id, "request_id": request_id}),
        data_classification=DataClassification.SIMULATED, quality_flags=["SIMULATION_ONLY", "IN_FLIGHT_REMAINING_ROUTE"],
        model_version=MODEL_VERSION, config_version=fcfg.version(),
        route_id=f"{m.mission_id}:{request_id}:RETURN_TO_BASE", incident_id=m.incident_id, depot_id=m.depot_id,
        segments=segs)
    ov = SimulationOverrides(available=True, battery_pct=max(0.0, min(100.0, st.battery_pct)),
                             source="in_flight_simulated_state")
    feas = evaluate_route(route, depot, weather, st.sim_time, fcfg, ov, start_point=start)
    pos = {"lon": st.lon, "lat": st.lat}
    if feas.status != FeasibilityStatus.SIMULATION_FEASIBLE:
        outcome = "UNKNOWN" if feas.status == FeasibilityStatus.UNKNOWN else "NO_MODELED_RETURN_FEASIBLE"
        return RtbPlan(False, outcome, feas.decision, list(feas.reason_codes), feas, route, None, pos,
                       st.battery_pct, preserved, flags)
    succ = build_successor(sim, route, feas, battery_pct=st.battery_pct, energy_remaining_wh=st.energy_remaining_wh,
                           depot=depot, target_metric=sim.coverage.target, covered_metric=st.covered,
                           start_time=st.sim_time, scenario_id=m.scenario_id, revision_id=m.revision_id,
                           event_id=request_id, option="RETURN_TO_BASE", partial=True,
                           planned_covered_area_m2=preserved)
    return RtbPlan(True, "RETURN_TO_BASE", SimulatedDecision.SIMULATED_GO, ["RETURN_TO_BASE_FEASIBLE"], feas,
                   route, succ, pos, st.battery_pct, preserved, flags)


def request_id_for(sim: MissionSimulator) -> str:
    key = json.dumps({"m": sim.mission.mission_id, "run": sim.run, "step": sim.step_count}, sort_keys=True)
    return "RTB-" + hashlib.sha256(key.encode()).hexdigest()[:10]
