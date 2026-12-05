from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .camera_signaling import CameraSessionManager, create_camera_router
from .config import Settings
from .datasets import DatasetImporter
from .intelligence.fire_risk import create_router as create_fire_risk_router
from .intelligence.recovery import create_router as create_recovery_router
from .intelligence.rescue_priority import create_router as create_rescue_priority_router
from .intelligence.smoke import create_router as create_smoke_router
from .intelligence.temporal_intelligence import create_router as create_temporal_router
from .schemas import (
    AcknowledgeRequest,
    IncidentCreate,
    IncidentSnapshot,
    ProtectedZoneInput,
    SimulationRequest,
    WeatherClassification,
)
from .service import P2P3Service
from .zones import OverpassZoneImporter


class GeometryUpdate(BaseModel):
    geometry: dict[str, Any]
    observed_at: datetime


class ZoneCreateRequest(BaseModel):
    zone: ProtectedZoneInput
    point_buffer_m: float | None = Field(default=None, gt=0)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    service = P2P3Service(settings)
    app = FastAPI(
        title="Eclipsa Primitive P2/P3 API",
        version="0.1.0",
        description="Wildfire planning MVP. Simulated projections are not verified burned areas or probabilities.",
        openapi_tags=[
            {"name": "incidents"}, {"name": "weather-terrain"}, {"name": "propagation"},
            {"name": "protected-zones"}, {"name": "threats"}, {"name": "alerts"},
            {"name": "configuration"}, {"name": "testing"},
            {"name": "camera-streaming"},
            {"name": "temporal-intelligence"},
            {"name": "fire-risk-intelligence"},
            {"name": "smoke-sense-intelligence"},
            {"name": "recovery-intelligence"},
            {"name": "rescue-priority-intelligence"},
        ],
    )
    app.state.service = service
    camera_sessions = CameraSessionManager()
    app.state.camera_sessions = camera_sessions
    app.include_router(create_camera_router(camera_sessions))
    app.include_router(create_temporal_router(service))
    app.include_router(create_fire_risk_router(service))
    app.include_router(create_smoke_router(service))
    app.include_router(create_recovery_router(service))
    app.include_router(create_rescue_priority_router(service))

    @app.exception_handler(KeyError)
    async def key_error_handler(_, exc: KeyError):
        return JSONResponse(status_code=404, content={"detail": str(exc).strip("'")})

    @app.exception_handler(ValueError)
    async def value_error_handler(_, exc: ValueError):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.get("/health")
    def health():
        return {"status": "ok", **service.database.health()}

    @app.post("/api/v1/incidents", status_code=201, tags=["incidents"])
    def create_incident(value: IncidentCreate):
        return service.create_incident(value)

    @app.get("/api/v1/incidents", tags=["incidents"])
    def list_incidents():
        return service.list_incidents()

    @app.get("/api/v1/incidents/{incident_id}", tags=["incidents"])
    def get_incident(incident_id: str):
        return service.get_incident(incident_id)

    @app.put("/api/v1/incidents/{incident_id}/observed-footprint", tags=["incidents"])
    def update_footprint(incident_id: str, value: GeometryUpdate):
        return service.update_observed_geometry(incident_id, value.geometry, value.observed_at)

    @app.post("/api/v1/incidents/{incident_id}/assess-state", tags=["incidents", "alerts"])
    def assess_state(incident_id: str, snapshot: IncidentSnapshot):
        return service.evaluate_alerts(incident_id, snapshot)

    @app.get("/api/v1/weather/incidents/{incident_id}", tags=["weather-terrain"])
    def weather_field(
        incident_id: str,
        at: datetime,
        classification: WeatherClassification,
        radius_km: float = Query(default=5, gt=0, le=50),
    ):
        return service.weather_field(incident_id, at, classification, radius_km)

    @app.get("/api/v1/weather/point", tags=["weather-terrain"])
    def point_weather(latitude: float, longitude: float, at: datetime, classification: WeatherClassification):
        record = service.weather.get(latitude, longitude, at, classification)
        return record.model_dump(mode="json") | {"wind_direction_to_deg": record.wind_direction_to_deg}

    @app.get("/api/v1/terrain/incidents/{incident_id}", tags=["weather-terrain"])
    def terrain(incident_id: str):
        return service.terrain_at_incident(incident_id)

    @app.get("/api/v1/terrain/point", tags=["weather-terrain"])
    def point_terrain(latitude: float, longitude: float):
        return service.terrain.get(latitude, longitude).model_dump(mode="json")

    @app.post("/api/v1/simulations", tags=["propagation"])
    def simulate(request: SimulationRequest):
        return service.run_simulation(request)

    @app.get("/api/v1/simulations/{incident_id}/projections", tags=["propagation"])
    def projections(incident_id: str, run_id: str | None = None, milestones_only: bool = True):
        return service.projections(incident_id, run_id, milestones_only=milestones_only)

    @app.get("/api/v1/simulations/{incident_id}/compare", tags=["propagation"])
    def compare(incident_id: str, run_id: str | None = None):
        return service.compare_scenarios(incident_id, run_id)

    @app.post("/api/v1/zones", status_code=201, tags=["protected-zones"])
    def create_zone(value: ZoneCreateRequest):
        return service.zones.create(value.zone, point_buffer_m=value.point_buffer_m)

    @app.get("/api/v1/zones", tags=["protected-zones"])
    def list_zones():
        return service.zones.list()

    @app.get("/api/v1/zones/export", tags=["protected-zones"])
    def export_zones():
        return service.zones.export_geojson()

    @app.post("/api/v1/zones/import", tags=["protected-zones"])
    def import_zones(collection: dict[str, Any] = Body(...)):
        return service.zones.import_geojson(collection)

    @app.post("/api/v1/zones/import-overpass", tags=["protected-zones"])
    def import_overpass(request: dict[str, Any] = Body(...)):
        bbox = request.get("bbox") or []
        if len(bbox) != 4:
            raise ValueError("bbox must be [south, west, north, east]")
        payload = OverpassZoneImporter(settings.overpass_url).query(*bbox, request.get("categories", []))
        return service.zones.import_overpass(payload, point_buffer_m=float(request.get("point_buffer_m", 500)))

    @app.get("/api/v1/zones/{zone_id}", tags=["protected-zones"])
    def get_zone(zone_id: str):
        return service.zones.get(zone_id)

    @app.patch("/api/v1/zones/{zone_id}", tags=["protected-zones"])
    def update_zone(zone_id: str, patch: dict[str, Any] = Body(...)):
        return service.zones.update(zone_id, patch)

    @app.delete("/api/v1/zones/{zone_id}", status_code=204, tags=["protected-zones"])
    def delete_zone(zone_id: str):
        service.zones.delete(zone_id)
        return None

    @app.post("/api/v1/threats/{incident_id}/assess", tags=["threats"])
    def assess_threats(incident_id: str, run_id: str | None = None):
        return [item.model_dump(mode="json") for item in service.threats.assess(incident_id, run_id)]

    @app.get("/api/v1/threats/{incident_id}", tags=["threats"])
    def latest_threats(incident_id: str):
        return service.threats.latest(incident_id)

    @app.get("/api/v1/alerts", tags=["alerts"])
    def list_alerts(incident_id: str | None = None):
        return service.alerts.list(incident_id)

    @app.get("/api/v1/alerts/metrics", tags=["alerts"])
    def alert_metrics():
        return service.alerts.metrics()

    @app.get("/api/v1/alerts/{alert_id}", tags=["alerts"])
    def get_alert(alert_id: str):
        return service.alerts.get(alert_id)

    @app.get("/api/v1/alerts/{alert_id}/history", tags=["alerts"])
    def alert_history(alert_id: str):
        return service.alerts.history(alert_id)

    @app.post("/api/v1/alerts/{alert_id}/acknowledge", tags=["alerts"])
    def acknowledge(alert_id: str, value: AcknowledgeRequest):
        return service.alerts.acknowledge(alert_id, value.operator)

    @app.post("/api/v1/alerts/{alert_id}/resolve", tags=["alerts"])
    def resolve(alert_id: str):
        return service.alerts.resolve(alert_id)

    @app.post("/api/v1/alerts/{alert_id}/reopen", tags=["alerts"])
    def reopen(alert_id: str):
        return service.alerts.reopen(alert_id)

    @app.get("/api/v1/config", tags=["configuration"])
    def get_config():
        return settings.public_dict()

    @app.patch("/api/v1/config", tags=["configuration"])
    def update_config(patch: dict[str, Any] = Body(...)):
        return service.update_config(patch)

    @app.post("/api/v1/testing/incidents/{incident_id}/inject", tags=["testing"])
    def inject(incident_id: str, snapshot: IncidentSnapshot):
        return service.evaluate_alerts(incident_id, snapshot)

    @app.post("/api/v1/testing/validate-datasets", tags=["testing"])
    def validate_datasets(source_dir: str = "data/raw"):
        return DatasetImporter(service.database, source_dir).validate_all(persist_rejections=False)

    return app

