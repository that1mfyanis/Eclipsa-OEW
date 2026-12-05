from __future__ import annotations

from fastapi import APIRouter

from .contracts import SmokeAssessmentRequest


def create_router(service) -> APIRouter:
    router = APIRouter(tags=["smoke-sense-intelligence"])

    @router.post("/api/v1/operations/incidents/{incident_id}/smoke-assessments")
    def create_smoke_assessment(incident_id: str, request: SmokeAssessmentRequest):
        return service.smoke.assess(incident_id, request)

    @router.get("/api/v1/operations/incidents/{incident_id}/smoke-assessments/latest")
    def latest_smoke_assessment(incident_id: str):
        value = service.smoke.latest(incident_id)
        if value is None:
            raise KeyError(f"No smoke assessment available for incident: {incident_id}")
        return value

    @router.get("/api/v1/operations/smoke-assessments/{assessment_id}")
    def get_smoke_assessment(assessment_id: str):
        return service.smoke.get(assessment_id)

    @router.get("/api/v1/operations/smoke-assessments/{assessment_id}/plumes")
    def smoke_plumes(assessment_id: str):
        return service.smoke.plumes(assessment_id)

    @router.get("/api/v1/operations/smoke-assessments/{assessment_id}/health-exposure")
    def smoke_health(assessment_id: str):
        return service.smoke.health_exposure(assessment_id)

    @router.get("/api/v1/air-quality/map")
    def air_quality_map():
        return service.smoke.air_quality_map()

    return router
