from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .contracts import TemporalRefreshRequest


def create_router(service) -> APIRouter:
    router = APIRouter(prefix="/api/v1/operations", tags=["temporal-intelligence"])

    @router.get("/incidents/{incident_id}/temporal-intelligence")
    def temporal_intelligence(incident_id: str):
        value = service.temporal.latest(incident_id)
        if value is None:
            value = service.temporal.refresh_incident(incident_id, TemporalRefreshRequest(incident_id=incident_id))
        return value

    @router.get("/incidents/{incident_id}/history")
    def incident_history(incident_id: str):
        return service.temporal.history(incident_id)

    @router.post("/temporal-tracks/refresh")
    def refresh_tracks(request: TemporalRefreshRequest):
        return service.temporal.refresh(request)

    @router.get("/incidents/{incident_id}/temporal-tracks")
    def incident_tracks(incident_id: str):
        rows = service.database.all(
            "SELECT * FROM temporal_tracks WHERE incident_id=? ORDER BY last_detected_at DESC",
            (incident_id,),
        )
        return {"incident_id": incident_id, "tracks": [dict(row) for row in rows]}

    return router
