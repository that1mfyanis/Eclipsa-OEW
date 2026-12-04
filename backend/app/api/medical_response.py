"""M22 medical-response endpoints: advisory, offline simulation only.

Assessments estimate whether hospitals, staging points and road routes may stay accessible while a simulated
ambulance travels, using the P2 fire-spread engine. There is no dispatch endpoint and nothing here commands
an ambulance, certifies a road or states that a hospital is open.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Literal, Optional

from fastapi import APIRouter, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from pydantic_core import PydanticCustomError

from app.modules.medical import DISCLAIMER
from app.modules.medical.config import MedicalResponseConfig
from app.modules.medical.contracts import FireForecast, MedicalAssessment, PickupPoint, RoadExposureStatus
from app.modules.medical.scenario_link import MedicalScenarioConsumer
from app.modules.medical.service import MedicalResponseService
from app.modules.medical.store import AssessmentError, AssessmentStore
from app.modules.scenarios import extensions

from .errors import ApiError
from .scenarios import get_store as get_scenario_store
from .state import get_state

router = APIRouter(prefix="/api/v1", tags=["medical response (advisory simulation)"])
_ID = r"^[A-Za-z0-9_.:\-]{1,96}$"


@lru_cache(maxsize=1)
def get_medical_service() -> MedicalResponseService:
    return MedicalResponseService(state_provider=get_state, scenario_store_provider=get_scenario_store)


def _attach(store) -> None:
    store.consumers["M22"] = MedicalScenarioConsumer(get_medical_service)


extensions.register_store_hook(_attach)
if get_scenario_store.cache_info().currsize:      # the scenario store already exists: attach now
    _attach(get_scenario_store())


def _err(exc: AssessmentError) -> ApiError:
    return ApiError(exc.status, exc.code, exc.message, exc.details)


class CreateAssessmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    incident_id: str = Field(pattern=_ID)
    scenario_id: Optional[str] = Field(default=None, pattern=r"^[A-Za-z0-9_.\-]{1,64}$",
                                       description="M11 scenario whose SYNTHETIC layer is used; omit = baseline")
    as_of: Optional[AwareDatetime] = Field(default=None,
                                           description="assessment time; default: scenario / baseline as_of")
    departure_at: Optional[AwareDatetime] = Field(default=None, description="dispatch departure; default: as_of")
    pickup_points: list[PickupPoint] = Field(default_factory=list, max_length=10)
    hospital_ids: Optional[list[str]] = Field(default=None, max_length=200)
    road_network_id: Optional[str] = Field(default=None, pattern=_ID)
    routing_provider: Literal["LOCAL_GRAPH", "OSRM"] = "LOCAL_GRAPH"
    config: Optional[MedicalResponseConfig] = None

    @model_validator(mode="after")
    def _checks(self):
        ids = [p.pickup_id for p in self.pickup_points]
        if len(ids) != len(set(ids)):          # JSON-safe error (no exception object in the error context)
            raise PydanticCustomError("pickup_id_not_unique", "pickup_id values must be unique")
        return self


class ReplanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: Optional[int] = Field(default=None, ge=1)


def _revision(assessment_id: str, revision: Optional[int]) -> MedicalAssessment:
    try:
        return get_medical_service().store.revision(assessment_id, revision)
    except AssessmentError as exc:
        raise _err(exc)


@router.post("/medical-response/assessments", response_model=MedicalAssessment)
def create_assessment(req: CreateAssessmentRequest):
    """Compute an advisory assessment (revision 1) for an incident in the baseline or an M11 scenario."""
    try:
        return get_medical_service().create_assessment(req.model_dump(mode="json"))
    except AssessmentError as exc:
        raise _err(exc)


@router.get("/medical-response/assessments", response_model=list[dict])
def list_assessments():
    return [AssessmentStore.summary(r.current) for r in get_medical_service().store.all()]


@router.get("/medical-response/assessments/{assessment_id}", response_model=MedicalAssessment)
def get_assessment(assessment_id: str, revision: Optional[int] = Query(default=None, ge=1)):
    return _revision(assessment_id, revision)


@router.get("/medical-response/assessments/{assessment_id}/revisions", response_model=list[dict])
def assessment_revisions(assessment_id: str):
    try:
        rec = get_medical_service().store.get(assessment_id)
    except AssessmentError as exc:
        raise _err(exc)
    return [AssessmentStore.summary(a) for a in rec.revisions] + (
        [{"failed_recalculations": rec.failures}] if rec.failures else [])


@router.get("/medical-response/assessments/{assessment_id}/routes")
def assessment_routes(assessment_id: str, revision: Optional[int] = Query(default=None, ge=1),
                      direction: Optional[Literal["HOSPITAL_TO_STAGING", "PICKUP_TO_HOSPITAL"]] = None):
    """Route alternatives with segment timelines, time-dependent findings and the first potential conflict."""
    a = _revision(assessment_id, revision)
    routes = [r for r in a.dispatch_routes + a.transport_routes if direction is None or r.direction == direction]
    return {"assessment_id": a.assessment_id, "revision_id": a.revision_id, "as_of": a.as_of,
            "forecast": a.forecast, "routing": a.routing, "policy": a.policy,
            "routing_outcomes": [o for o in a.routing_outcomes if direction is None or o.direction == direction],
            "routes": routes, "disclaimer": DISCLAIMER}


@router.get("/medical-response/assessments/{assessment_id}/road-exposure")
def assessment_road_exposure(assessment_id: str, revision: Optional[int] = Query(default=None, ge=1),
                             status: Optional[RoadExposureStatus] = None):
    """Per-segment modeled exposure and the forecast revision used. Not a damage assessment."""
    a = _revision(assessment_id, revision)
    segs = [e for e in a.road_exposure if status is None or e.status == status]
    counts: dict[str, int] = {}
    for e in a.road_exposure:
        counts[e.status.value] = counts.get(e.status.value, 0) + 1
    return {"assessment_id": a.assessment_id, "revision_id": a.revision_id, "as_of": a.as_of,
            "forecast": a.forecast, "road_network": a.road_network, "counts": dict(sorted(counts.items())),
            "segments": segs,
            "note": "Forecast exposure is not confirmed closure or damage; damage is not assessed.",
            "disclaimer": DISCLAIMER}


@router.post("/medical-response/assessments/{assessment_id}/replan", response_model=MedicalAssessment)
def replan_assessment(assessment_id: str, req: Optional[ReplanRequest] = None):
    """Recompute with the current scenario inputs and publish a new revision (compare-and-set)."""
    try:
        return get_medical_service().replan(assessment_id,
                                            expected_revision=(req or ReplanRequest()).expected_revision)
    except AssessmentError as exc:
        raise _err(exc)


@router.post("/medical-response/assessments/{assessment_id}/replay")
def replay_assessment(assessment_id: str):
    """Recompute every revision from its recorded inputs and compare hashes."""
    try:
        return get_medical_service().replay(assessment_id)
    except AssessmentError as exc:
        raise _err(exc)


@router.get("/medical-response/forecasts/{forecast_id}", response_model=FireForecast)
def get_forecast(forecast_id: str):
    """A fire-forecast revision: predicted perimeters, uncertainty envelope, assumptions, provenance."""
    fc = get_medical_service().forecasts.get(forecast_id)
    if fc is None:
        raise ApiError(404, "FORECAST_NOT_FOUND", f"unknown forecast {forecast_id}")
    return fc


@router.get("/medical-response/datasets")
def datasets() -> dict[str, Any]:
    """Road networks, facility registries (REAL and SYNTHETIC kept apart), M22 incidents, providers."""
    svc = get_medical_service()
    return {"road_networks": svc.networks.summaries(),
            "hospitals": {"REAL": svc.hospitals.real.quality_report(),
                          "SYNTHETIC": svc.hospitals.synthetic.quality_report()},
            "incidents": [{"incident_id": k, "classification": v["classification"], "source": v["source"],
                           "observed_at": v["observed_at"], "flags": v.get("flags", [])}
                          for k, v in sorted(svc.incidents_m22.items())],
            "routing_providers": {"LOCAL_GRAPH": "available when a road network covers the incident",
                                  "OSRM": "configured" if svc.osrm else "not configured ($OEW_M22_OSRM_URL)"},
            "load_reports": svc.dataset_reports, "disclaimer": DISCLAIMER}


@router.get("/incidents/{incident_id}/medical-response/hospitals")
def incident_hospitals(incident_id: str, scenario_id: Optional[str] = Query(default=None, pattern=r"^[A-Za-z0-9_.\-]{1,64}$")):
    """Facilities near the incident with current and forecast exposure (facility and entrance separately)."""
    try:
        out = get_medical_service().hospitals_for_incident(incident_id, scenario_id)
    except AssessmentError as exc:
        raise _err(exc)
    return {**out, "disclaimer": DISCLAIMER}
