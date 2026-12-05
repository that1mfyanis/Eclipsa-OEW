from __future__ import annotations

from fastapi import APIRouter, Query

from .contracts import (
    CoverageRequest,
    RecoveryAssessmentRequest,
    ResourceOptimizationRequest,
    VegetationRecoveryRequest,
)


def _parse_bbox(value: str | None) -> list[float] | None:
    if value is None or value.strip() == "":
        return None
    parts = [part.strip() for part in value.split(",")]
    if len(parts) != 4:
        raise ValueError("bbox must be four comma-separated values: west,south,east,north")
    return [float(part) for part in parts]


def _parse_minutes(value: str) -> list[int]:
    try:
        minutes = [int(part.strip()) for part in value.split(",") if part.strip()]
    except ValueError as exc:
        raise ValueError("response_minutes must be comma-separated integers") from exc
    if not minutes:
        raise ValueError("At least one response minute value is required")
    return minutes


def create_router(service) -> APIRouter:
    router = APIRouter(prefix="/api/v1/recovery", tags=["recovery-intelligence"])

    @router.post("/incidents/{incident_id}/assess")
    def assess_incident(incident_id: str, request: RecoveryAssessmentRequest | None = None):
        return service.recovery.assess(incident_id, request or RecoveryAssessmentRequest())

    @router.get("/incidents/{incident_id}/burn-severity")
    def burn_severity(incident_id: str, assessment_id: str | None = None):
        return service.recovery.burn_severity(incident_id, assessment_id)

    @router.get("/incidents/{incident_id}/rehabilitation-plan")
    def rehabilitation_plan(incident_id: str, assessment_id: str | None = None):
        return service.recovery.rehabilitation_plan(incident_id, assessment_id)

    @router.get("/incidents/{incident_id}/vegetation-recovery")
    def vegetation_recovery(incident_id: str):
        return service.recovery.vegetation_recovery(incident_id)

    @router.post("/incidents/{incident_id}/vegetation-recovery")
    def import_vegetation_recovery(incident_id: str, request: VegetationRecoveryRequest):
        return service.recovery.save_vegetation(incident_id, request)

    @router.post("/resource-distribution/optimize")
    def optimize_resources(request: ResourceOptimizationRequest):
        return service.recovery.optimize(request)

    @router.get("/resource-coverage")
    def resource_coverage(
        incident_id: str | None = None,
        risk_assessment_id: str | None = None,
        target_minutes: int = Query(default=30, ge=5, le=180),
        response_minutes: str = "15,30,60",
    ):
        return service.recovery.coverage(
            CoverageRequest(
                incident_id=incident_id,
                risk_assessment_id=risk_assessment_id,
                target_minutes=target_minutes,
                response_minutes=_parse_minutes(response_minutes),
            )
        )

    @router.get("/incidents/{incident_id}/cause-investigation")
    def cause_investigation(incident_id: str):
        return service.recovery.cause_investigation(incident_id)

    @router.get("/recurrence-map")
    def recurrence_map(
        bbox: str | None = None,
        cell_size_m: float = Query(default=20_000, ge=1_000, le=100_000),
        max_cells: int = Query(default=4_000, ge=1, le=10_000),
    ):
        return service.recovery.recurrence(
            bbox=_parse_bbox(bbox),
            cell_size_m=cell_size_m,
            max_cells=max_cells,
        )

    @router.get("/prevention-recommendations")
    def prevention_recommendations(
        bbox: str | None = None,
        cell_size_m: float = Query(default=20_000, ge=1_000, le=100_000),
        max_cells: int = Query(default=4_000, ge=1, le=10_000),
        limit: int = Query(default=10, ge=1, le=100),
    ):
        return service.recovery.prevention(
            bbox=_parse_bbox(bbox),
            cell_size_m=cell_size_m,
            max_cells=max_cells,
            limit=limit,
        )

    return router
