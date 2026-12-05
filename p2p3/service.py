from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from shapely.geometry import mapping

from .alerts import AlertEngine
from .config import Settings
from .database import Database
from .intelligence.artifacts import ArtifactStore
from .intelligence.data import DatasetRepository
from .intelligence.fire_risk import FireRiskService, PreparedScenarioService
from .intelligence.recovery.service import RecoveryService
from .intelligence.rescue_priority.service import RescuePriorityService
from .intelligence.smoke.service import SmokeService
from .intelligence.temporal_intelligence import TemporalTracker
from .landcover import ConstantFuelProvider, WorldCoverProvider
from .propagation import PropagationEngine
from .schemas import (
    IncidentCreate,
    IncidentSnapshot,
    SimulationRequest,
    WeatherClassification,
    utc_now,
)
from .spatial import area_m2, geometry_from_geojson
from .terrain import OpenMeteoTerrainClient
from .threats import ThreatAssessmentService
from .weather import OpenMeteoWeatherClient, sampling_points
from .zones import ProtectedZoneService


class P2P3Service:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.database = Database(settings.database_path)
        self.database.initialize()
        self.weather = OpenMeteoWeatherClient(
            self.database, settings.open_meteo_forecast_url, settings.open_meteo_archive_url,
            timeout_seconds=settings.http_timeout_seconds, cache_ttl_seconds=settings.weather_cache_ttl_seconds,
        )
        self.terrain = OpenMeteoTerrainClient(
            self.database, settings.open_meteo_elevation_url, timeout_seconds=settings.http_timeout_seconds,
        )
        self.propagation = PropagationEngine(self.database, settings.spread)
        self.zones = ProtectedZoneService(self.database)
        self.threats = ThreatAssessmentService(self.database)
        self.alerts = AlertEngine(self.database, settings.alerts, settings.weights)
        self.datasets = DatasetRepository(
            detections_path=settings.detections_path,
            weather_path=settings.weather_dataset_path,
            depots_path=settings.depots_path,
        )
        self.artifacts = ArtifactStore(self.database)
        self.temporal = TemporalTracker(self)
        self.fire_risk = FireRiskService(self)
        self.risk_scenarios = PreparedScenarioService(self)
        self.smoke = SmokeService(self)
        self.recovery = RecoveryService(self)
        self.rescue_priority = RescuePriorityService(self)

    def create_incident(self, value: IncidentCreate) -> dict[str, Any]:
        geometry = geometry_from_geojson(value.observed_geometry, allowed={"Polygon", "MultiPolygon"})
        now = utc_now().isoformat()
        with self.database.transaction() as conn:
            conn.execute(
                """INSERT INTO incidents
                   (id,observed_geometry_json,observed_at,source,provenance,current_state,created_at,updated_at)
                   VALUES (?,?,?,?,?,'NEW',?,?)""",
                (value.id, json.dumps(mapping(geometry)), value.observed_at.isoformat(), value.source, value.provenance, now, now),
            )
        return self.get_incident(value.id)

    def get_incident(self, incident_id: str) -> dict[str, Any]:
        row = self.database.one("SELECT * FROM incidents WHERE id=?", (incident_id,))
        if not row:
            raise KeyError(f"Incident not found: {incident_id}")
        result = {key: row[key] for key in row.keys()}
        result["observed_geometry"] = json.loads(result.pop("observed_geometry_json"))
        result["observed_area_m2"] = area_m2(geometry_from_geojson(result["observed_geometry"]))
        return result

    def list_incidents(self) -> list[dict[str, Any]]:
        return [self.get_incident(row["id"]) for row in self.database.all("SELECT id FROM incidents ORDER BY created_at DESC")]

    def update_observed_geometry(self, incident_id: str, geometry_value: dict[str, Any], observed_at: datetime) -> dict[str, Any]:
        geometry = geometry_from_geojson(geometry_value, allowed={"Polygon", "MultiPolygon"})
        if observed_at.tzinfo is None:
            raise ValueError("observed_at must include timezone")
        count = self.database.execute(
            "UPDATE incidents SET observed_geometry_json=?,observed_at=?,updated_at=? WHERE id=?",
            (json.dumps(mapping(geometry)), observed_at.isoformat(), utc_now().isoformat(), incident_id),
        )
        if not count:
            raise KeyError(f"Incident not found: {incident_id}")
        return self.get_incident(incident_id)

    def weather_field(
        self, incident_id: str, at: datetime, classification: WeatherClassification, radius_km: float = 5
    ) -> list[dict[str, Any]]:
        incident = self.get_incident(incident_id)
        center = geometry_from_geojson(incident["observed_geometry"]).centroid
        records = [self.weather.get(lat, lon, at, classification) for lat, lon in sampling_points(center.y, center.x, radius_km)]
        return [record.model_dump(mode="json") | {"wind_direction_to_deg": record.wind_direction_to_deg} for record in records]

    def terrain_at_incident(self, incident_id: str) -> dict[str, Any]:
        incident = self.get_incident(incident_id)
        center = geometry_from_geojson(incident["observed_geometry"]).centroid
        return self.terrain.get(center.y, center.x).model_dump(mode="json")

    def run_simulation(self, request: SimulationRequest) -> dict[str, Any]:
        provider = WorldCoverProvider(self.settings.worldcover_cache_dir) if self.settings.worldcover_enabled else ConstantFuelProvider(request.default_fuel)
        projections = self.propagation.run(request, provider)
        run_id = projections[0].run_id
        milestones = [projection for projection in projections if projection.horizon_minutes in {60, 180, 360}]
        assessments = self.threats.assess(request.incident_id, run_id) if self.zones.list() else []
        eti_by_zone: dict[str, dict[str, Any]] = {}
        for assessment in assessments:
            eti_by_zone.setdefault(assessment.protected_zone_id, {})[assessment.scenario.value] = {
                "eti_minutes": assessment.eti_minutes,
                "status": assessment.eti_status,
                "threat_level": assessment.threat_level.value,
                "intersects_observed": assessment.intersects_observed,
            }
        return {
            "run_id": run_id,
            "projection_count": len(projections),
            "milestones": [projection.model_dump(mode="json") for projection in milestones],
            "threats": [assessment.model_dump(mode="json") for assessment in assessments],
            "eti_by_zone": eti_by_zone,
            "warning": "SIMULATED planning output; not a verified burned area.",
        }

    def projections(self, incident_id: str, run_id: str | None = None, *, milestones_only: bool = True) -> list[dict[str, Any]]:
        if run_id is None:
            row = self.database.one(
                "SELECT id FROM simulation_runs WHERE incident_id=? AND status='COMPLETED' ORDER BY completed_at DESC LIMIT 1",
                (incident_id,),
            )
            if not row:
                return []
            run_id = row["id"]
        sql = "SELECT * FROM projections WHERE incident_id=? AND run_id=?"
        params: tuple[Any, ...] = (incident_id, run_id)
        if milestones_only:
            sql += " AND horizon_minutes IN (60,180,360)"
        sql += " ORDER BY scenario,horizon_minutes"
        return [_projection_row(row) for row in self.database.all(sql, params)]

    def compare_scenarios(self, incident_id: str, run_id: str | None = None) -> dict[str, Any]:
        projections = self.projections(incident_id, run_id, milestones_only=True)
        comparison: dict[str, dict[str, Any]] = {}
        for projection in projections:
            comparison.setdefault(projection["scenario"], {})[str(projection["horizon_minutes"])] = {
                "area_m2": area_m2(geometry_from_geojson(projection["geometry"])),
                "timestamp": projection["timestamp"],
            }
        return {"incident_id": incident_id, "scenarios": comparison, "not_probability": True}

    def evaluate_alerts(self, incident_id: str, snapshot: IncidentSnapshot) -> dict[str, Any]:
        latest_threats = self.threats.latest(incident_id)
        from .schemas import ThreatAssessment
        threats = [ThreatAssessment.model_validate(row) for row in latest_threats]
        return self.alerts.evaluate(incident_id, snapshot, threats)

    def update_config(self, patch: dict[str, Any]) -> dict[str, Any]:
        self.settings.update_runtime(patch)
        now = utc_now().isoformat()
        self.database.execute(
            "INSERT INTO configuration(config_json,created_at) VALUES (?,?)", (self.settings.configuration_json(), now)
        )
        return self.settings.public_dict()


def _projection_row(row: Any) -> dict[str, Any]:
    result = {key: row[key] for key in row.keys()}
    for source, target in (
        ("geometry_json", "geometry"), ("weather_inputs_json", "weather_inputs"),
        ("fuel_assumptions_json", "fuel_assumptions"), ("simulation_parameters_json", "simulation_parameters"),
        ("uncertainty_json", "uncertainty"),
    ):
        result[target] = json.loads(result.pop(source))
    return result

