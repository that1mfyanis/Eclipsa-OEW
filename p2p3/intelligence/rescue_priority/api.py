from __future__ import annotations

from fastapi import APIRouter, Query

from .contracts import (
    OperatorReviewRequest,
    PriorityEvaluateRequest,
    ResourceOptimizeRequest,
    ResourceSimulateRequest,
)


def create_router(service) -> APIRouter:
    router = APIRouter(prefix="/api/v1/command", tags=["rescue-priority-intelligence"])

    @router.post("/priorities/evaluate")
    def evaluate_priorities(request: PriorityEvaluateRequest | None = None):
        return service.rescue_priority.evaluate(request or PriorityEvaluateRequest())

    @router.get("/priorities/incidents")
    def priority_incidents(evaluate_id: str | None = None):
        return service.rescue_priority.incidents(evaluate_id)

    @router.get("/priorities/sectors")
    def priority_sectors(evaluate_id: str | None = None):
        return service.rescue_priority.sectors(evaluate_id)

    @router.post("/resources/optimize")
    def optimize_resources(request: ResourceOptimizeRequest | None = None):
        return service.rescue_priority.optimize(request or ResourceOptimizeRequest())

    @router.get("/resources/assignments")
    def resource_assignments(evaluate_id: str | None = None):
        return service.rescue_priority.assignments(evaluate_id)

    @router.get("/resources/unmet-needs")
    def resource_unmet_needs(evaluate_id: str | None = None):
        return service.rescue_priority.unmet_needs(evaluate_id)

    @router.post("/resources/simulate")
    def simulate_resources(request: ResourceSimulateRequest | None = None):
        return service.rescue_priority.simulate(request or ResourceSimulateRequest())

    @router.post("/resources/operator-review")
    def operator_review(request: OperatorReviewRequest):
        return service.rescue_priority.operator_review(request)

    @router.get("/priorities/history")
    def priority_history(limit: int = Query(default=50, ge=1, le=500)):
        return service.rescue_priority.history(limit)

    return router
