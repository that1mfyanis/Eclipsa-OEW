"""M8 backend endpoints (simulation only). Typed JSON in, typed JSON out; no frontend."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.core.contracts import (
    SIMULATION_DISCLAIMER, AdverseComparison, Depot, DepotRanking, FeasibilityResult, MissionRoute,
    ReachabilityResult, SimulationOverrides,
)
from app.modules.feasibility.adverse import compare_adverse
from app.modules.feasibility.config import AdverseWeatherConfig, FeasibilityConfig
from app.modules.feasibility.evaluator import evaluate_route
from app.modules.feasibility.preliminary import evaluate_preliminary
from app.modules.feasibility.ranking import rank_depots
from app.modules.feasibility.reachability import reachability
from app.modules.incidents.validation import validate_geometry

from .errors import ApiError
from .state import get_state
from .weather import resolve_weather

router = APIRouter(prefix="/api/v1", tags=["feasibility (simulation only)"])


class PreliminaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    incident_id: Optional[str] = Field(default=None, description="ID from data/synthetic/incident_polygons.geojson")
    incident_geometry: Optional[dict[str, Any]] = Field(default=None, description="GeoJSON Polygon/MultiPolygon [lon,lat]")
    depot_ids: Optional[list[str]] = None
    overrides: dict[str, SimulationOverrides] = Field(default_factory=dict, description="per depot_id")
    as_of: Optional[datetime] = None
    config: Optional[FeasibilityConfig] = None
    adverse: Optional[AdverseWeatherConfig] = None
    weather_snapshot_id: Optional[str] = Field(default=None, description="Open-Meteo snapshot id; default: baseline grid")


class PreliminaryResponse(BaseModel):
    results: list[FeasibilityResult]
    ranking: DepotRanking
    adverse: dict[str, AdverseComparison] = Field(default_factory=dict)
    disclaimer: str = SIMULATION_DISCLAIMER


class RouteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    route: MissionRoute
    overrides: Optional[SimulationOverrides] = None
    as_of: Optional[datetime] = None
    config: Optional[FeasibilityConfig] = None
    weather_snapshot_id: Optional[str] = Field(default=None, description="Open-Meteo snapshot id; default: baseline grid")


class ReachabilityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    overrides: Optional[SimulationOverrides] = None
    survey_allowance_s: float = Field(default=0.0, ge=0)
    bearing_step_deg: int = Field(default=10, ge=1, le=90)
    as_of: Optional[datetime] = None
    config: Optional[FeasibilityConfig] = None
    weather_snapshot_id: Optional[str] = Field(default=None, description="Open-Meteo snapshot id; default: baseline grid")


def _depot(depot_id: str) -> Depot:
    st = get_state()
    for d in st.depots:
        if d.depot_id == depot_id:
            return d
    raise ApiError(404, "DEPOT_NOT_FOUND", f"unknown depot {depot_id}", {"depot_id": depot_id})


@router.get("/health")
def health():
    st = get_state()
    return {"status": "ok", "baseline_manifest_sha256": st.baseline.manifest_sha256,
            "baseline_as_of": st.baseline.as_of, "revision_id": st.baseline.revision_id,
            "disclaimer": SIMULATION_DISCLAIMER}


@router.get("/depots", response_model=list[Depot])
def list_depots():
    return get_state().depots


@router.get("/incidents", response_model=list[dict])
def list_incidents():
    """The SYNTHETIC incident polygons (data/synthetic/incident_polygons.geojson), read-only."""
    keep = ("anchor", "description", "test_case", "design_intent", "quality_flags")
    return [{"incident_id": iid, "geometry": f["geometry"],
             "properties": {k: f.get("properties", {}).get(k) for k in keep},
             "data_classification": "SYNTHETIC"} for iid, f in sorted(get_state().incidents.items())]


@router.post("/feasibility/preliminary", response_model=PreliminaryResponse)
def preliminary(req: PreliminaryRequest):
    st = get_state()
    if (req.incident_id is None) == (req.incident_geometry is None):
        raise ApiError(422, "INCIDENT_REQUIRED", "give exactly one of incident_id or incident_geometry")
    if req.incident_id is not None:
        feat = st.incidents.get(req.incident_id)
        if feat is None:
            raise ApiError(404, "INCIDENT_NOT_FOUND", f"unknown incident {req.incident_id}")
        geometry, incident_id = feat["geometry"], req.incident_id
    else:
        geometry, incident_id = req.incident_geometry, "REQUEST-GEOMETRY"
    check = validate_geometry(geometry)
    if check["status"] != "VALID":
        raise ApiError(422, "INVALID_INCIDENT_GEOMETRY", "incident geometry failed validation (not repaired)", check)
    as_of = req.as_of or st.baseline.as_of
    depots = [_depot(i) for i in req.depot_ids] if req.depot_ids else st.depots
    wx = resolve_weather(req.weather_snapshot_id)
    results, adverse = [], {}
    for d in depots:
        ov = req.overrides.get(d.depot_id)

        def run(provider, d=d, ov=ov):
            return evaluate_preliminary(geometry, incident_id, d, provider, as_of, req.config, ov,
                                        revision_id=st.baseline.revision_id)
        results.append(run(wx))
        if req.adverse is not None:
            adverse[d.depot_id] = compare_adverse(run, wx, req.adverse)
    return PreliminaryResponse(results=results, ranking=rank_depots(results, as_of, adverse), adverse=adverse)


@router.post("/feasibility/route", response_model=FeasibilityResult)
def route_feasibility(req: RouteRequest):
    st = get_state()
    return evaluate_route(req.route, _depot(req.route.depot_id), resolve_weather(req.weather_snapshot_id),
                          req.as_of or st.baseline.as_of,
                          req.config, req.overrides)


@router.post("/depots/{depot_id}/reachability", response_model=ReachabilityResult)
def depot_reachability(depot_id: str, req: ReachabilityRequest):
    st = get_state()
    return reachability(_depot(depot_id), resolve_weather(req.weather_snapshot_id), req.as_of or st.baseline.as_of, req.config, req.overrides,
                        req.survey_allowance_s, req.bearing_step_deg, revision_id=st.baseline.revision_id)
