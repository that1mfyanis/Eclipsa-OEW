"""M9 backend endpoints (simulation only)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.core.contracts import SIMULATION_DISCLAIMER, CoverageResult, SimulationOverrides
from app.modules.coverage.config import CoverageConfig
from app.modules.coverage.planner import CoveragePlanningError, plan_coverage, rank_key
from app.modules.feasibility.config import FeasibilityConfig

from .errors import ApiError
from .feasibility import _depot
from .state import get_state
from .weather import resolve_weather

router = APIRouter(prefix="/api/v1/coverage", tags=["coverage (simulation only)"])


class CoverageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    incident_id: Optional[str] = None
    incident_geometry: Optional[dict[str, Any]] = None
    depot_id: Optional[str] = None                 # /plan
    depot_ids: Optional[list[str]] = None          # /compare (default: all)
    overrides: dict[str, SimulationOverrides] = Field(default_factory=dict, description="per depot_id")
    priority_geometry: Optional[dict[str, Any]] = None
    as_of: Optional[datetime] = None
    config: Optional[CoverageConfig] = None
    feasibility_config: Optional[FeasibilityConfig] = None
    weather_snapshot_id: Optional[str] = Field(default=None, description="Open-Meteo snapshot id; default: baseline grid")


class CompareResponse(BaseModel):
    ranking_method: list[str]
    results: list[CoverageResult]
    disclaimer: str = SIMULATION_DISCLAIMER


def _incident(req: CoverageRequest) -> tuple[dict, str]:
    if (req.incident_id is None) == (req.incident_geometry is None):
        raise ApiError(422, "INCIDENT_REQUIRED", "give exactly one of incident_id or incident_geometry")
    if req.incident_id is not None:
        feat = get_state().incidents.get(req.incident_id)
        if feat is None:
            raise ApiError(404, "INCIDENT_NOT_FOUND", f"unknown incident {req.incident_id}")
        return feat["geometry"], req.incident_id
    return req.incident_geometry, "REQUEST-GEOMETRY"


def _plan(req: CoverageRequest, depot_id: str) -> CoverageResult:
    st = get_state()
    geometry, incident_id = _incident(req)
    try:
        return plan_coverage(geometry, incident_id, _depot(depot_id), resolve_weather(req.weather_snapshot_id),
                             req.as_of or st.baseline.as_of,
                             req.config, req.feasibility_config, req.overrides.get(depot_id), req.priority_geometry,
                             revision_id=st.baseline.revision_id)
    except CoveragePlanningError as exc:
        raise ApiError(422, "COVERAGE_PLANNING_FAILED", str(exc), exc.details)


@router.post("/plan", response_model=CoverageResult)
def plan(req: CoverageRequest):
    if not req.depot_id:
        raise ApiError(422, "DEPOT_REQUIRED", "depot_id is required for /coverage/plan")
    return _plan(req, req.depot_id)


@router.post("/compare", response_model=CompareResponse)
def compare(req: CoverageRequest):
    ids = req.depot_ids or [d.depot_id for d in get_state().depots]
    results = [_plan(req, i) for i in ids]
    results.sort(key=lambda r: rank_key(r.selected))
    return CompareResponse(
        ranking_method=["Depots ordered by their selected candidate with the M9 candidate ranking."],
        results=results)
