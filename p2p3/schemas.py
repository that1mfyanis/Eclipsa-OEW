from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class WeatherClassification(StrEnum):
    CURRENT_OBSERVATION = "CURRENT_OBSERVATION"
    HISTORICAL_REANALYSIS = "HISTORICAL_REANALYSIS"
    FORECAST = "FORECAST"
    SYNTHETIC = "SYNTHETIC"


class GeometryProvenance(StrEnum):
    OBSERVED = "OBSERVED"
    SIMULATED = "SIMULATED"
    SYNTHETIC = "SYNTHETIC"


class Scenario(StrEnum):
    OPTIMISTIC = "OPTIMISTIC"
    BASELINE = "BASELINE"
    PESSIMISTIC = "PESSIMISTIC"


class IncidentState(StrEnum):
    NEW = "NEW"
    ESCALATED = "ESCALATED"
    ZONE_THREATENED = "ZONE_THREATENED"
    STABLE = "STABLE"


class Severity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class AlertType(StrEnum):
    NEW = "NEW"
    ESCALATED = "ESCALATED"
    ZONE_THREATENED = "ZONE_THREATENED"


class AlertLifecycle(StrEnum):
    ACTIVE = "ACTIVE"
    RESOLVED = "RESOLVED"


def utc_now() -> datetime:
    return datetime.now(UTC)


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("Timestamp must include a timezone")
    return value.astimezone(UTC)


class GeoJSONGeometry(BaseModel):
    type: Literal["Point", "Polygon", "MultiPolygon"]
    coordinates: Any


class WeatherRecord(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    timestamp: datetime
    wind_speed_kmh: float | None = Field(default=None, ge=0)
    wind_direction_from_deg: float | None = Field(default=None, ge=0, lt=360)
    wind_gusts_kmh: float | None = Field(default=None, ge=0)
    temperature_c: float | None = None
    relative_humidity_pct: float | None = Field(default=None, ge=0, le=100)
    precipitation_mm: float | None = Field(default=None, ge=0)
    source: str
    classification: WeatherClassification
    missing_fields: list[str] = Field(default_factory=list)

    _timestamp_utc = field_validator("timestamp")(ensure_utc)

    @property
    def wind_direction_to_deg(self) -> float | None:
        if self.wind_direction_from_deg is None:
            return None
        return (self.wind_direction_from_deg + 180.0) % 360.0


class TerrainRecord(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    elevation_m: float
    slope_deg: float = Field(ge=0, le=90)
    aspect_deg: float | None = Field(default=None, ge=0, lt=360)
    source: str
    sampled_at: datetime

    _sampled_at_utc = field_validator("sampled_at")(ensure_utc)


class IncidentCreate(BaseModel):
    id: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9_.:-]+$")
    observed_geometry: GeoJSONGeometry
    observed_at: datetime
    source: str = "operator"
    provenance: GeometryProvenance = GeometryProvenance.OBSERVED

    _observed_at_utc = field_validator("observed_at")(ensure_utc)


class IncidentSnapshot(BaseModel):
    scenario_id: str = Field(default="baseline", min_length=1, max_length=120,
                             pattern=r"^[A-Za-z0-9_.:-]+$")
    timestamp: datetime
    frp_mw: float | None = Field(default=None, ge=0)
    footprint_area_m2: float | None = Field(default=None, ge=0)
    spread_rate_m_min: float | None = Field(default=None, ge=0)
    dangerous_wind_kmh: float | None = Field(default=None, ge=0)
    minimum_eti_minutes: int | None = Field(default=None, ge=0)
    threatened_zone_ids: list[str] = Field(default_factory=list)
    source: str = "operator"
    measurements: dict[str, Any] = Field(default_factory=dict)

    _timestamp_utc = field_validator("timestamp")(ensure_utc)


class ProtectedZoneInput(BaseModel):
    id: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9_.:-]+$")
    name: str = Field(min_length=1, max_length=240)
    category: str = Field(min_length=1, max_length=80)
    geometry: GeoJSONGeometry
    criticality: Severity
    population_estimate: int | None = Field(default=None, ge=0)
    source: str = "operator"


class SimulationRequest(BaseModel):
    incident_id: str
    weather: list[WeatherRecord]
    terrain: list[TerrainRecord] = Field(default_factory=list)
    default_fuel: str = "UNKNOWN"
    dryness_index: float = Field(default=0.6, ge=0, le=1)
    scenarios: list[Scenario] = Field(default_factory=lambda: list(Scenario))
    hypothetical_base_ros_m_min: float | None = Field(default=None, gt=0)


class Projection(BaseModel):
    incident_id: str
    run_id: str
    scenario: Scenario
    timestamp: datetime
    horizon_minutes: int = Field(ge=0, le=360)
    geometry: GeoJSONGeometry
    weather_inputs: dict[str, Any]
    fuel_assumptions: dict[str, Any]
    simulation_parameters: dict[str, Any]
    uncertainty: dict[str, Any]
    provenance: GeometryProvenance = GeometryProvenance.SIMULATED

    _timestamp_utc = field_validator("timestamp")(ensure_utc)


class ThreatAssessment(BaseModel):
    incident_id: str
    protected_zone_id: str
    intersects_observed: bool
    eti_minutes: int | None
    eti_status: Literal["IMPACT", "OUTSIDE_HORIZON"]
    threat_level: Severity
    exposed_population: int | None
    criticality: Severity
    scenario: Scenario
    explanation: str
    assessed_at: datetime

    _assessed_at_utc = field_validator("assessed_at")(ensure_utc)


class AlertEvaluation(BaseModel):
    incident_id: str
    snapshot: IncidentSnapshot
    threats: list[ThreatAssessment] = Field(default_factory=list)


class AcknowledgeRequest(BaseModel):
    operator: str = Field(min_length=1, max_length=120)


class AlertRecord(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    scenario_id: str = "baseline"
    dedup_key: str
    incident_id: str
    alert_type: AlertType
    protected_zone_id: str | None
    severity: Severity
    state: IncidentState
    lifecycle: AlertLifecycle
    score: float
    factors: dict[str, float]
    explanation: str
    triggering_measurements: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    last_notification_at: datetime | None
    acknowledged: bool
    acknowledged_by: str | None
    acknowledged_at: datetime | None

    @model_validator(mode="after")
    def acknowledgement_consistent(self) -> "AlertRecord":
        if self.acknowledged and not self.acknowledged_at:
            raise ValueError("Acknowledged alerts require acknowledged_at")
        return self

