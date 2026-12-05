from __future__ import annotations

from fastapi import APIRouter, Query

from .contracts import RiskAssessmentRequest, ScenarioRequest


def create_router(service) -> APIRouter:
    router = APIRouter(prefix="/api/v1/risk", tags=["fire-risk-intelligence"])

    @router.post("/assessments")
    def create_assessment(request: RiskAssessmentRequest):
        return service.fire_risk.assess(request)

    @router.get("/assessments")
    def list_assessments(limit: int = Query(default=20, ge=1, le=100)):
        return service.fire_risk.list_assessments(limit)

    @router.get("/map")
    def risk_map(assessment_id: str | None = None):
        return service.fire_risk.as_map(assessment_id)

    @router.get("/cells/{cell_id}")
    def risk_cell(cell_id: str, assessment_id: str | None = None):
        return service.fire_risk.cell(cell_id, assessment_id)

    @router.post("/cells/{cell_id}/prepare-scenario")
    def prepare_scenario(cell_id: str, request: ScenarioRequest):
        return service.risk_scenarios.prepare(cell_id, request)

    @router.get("/prepared-scenarios")
    def prepared_scenarios(
        assessment_id: str | None = None,
        limit: int = Query(default=50, ge=1, le=200),
    ):
        return service.risk_scenarios.list(assessment_id, limit)

    @router.get("/prepared-scenarios/{scenario_id}")
    def prepared_scenario(scenario_id: str):
        return service.risk_scenarios.get(scenario_id)

    return router
