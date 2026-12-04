"""Typed M22 contracts (Pydantic v2), on top of the shared M8–M11 conventions in ``app.core.contracts``.

* Coordinates are explicit ``lon`` / ``lat`` (EPSG:4326); geometries are GeoJSON in [lon, lat].
* Times are timezone-aware UTC datetimes. Lengths in metres, durations in seconds.
* Missing information stays ``None`` or carries an explicit ``UNKNOWN`` / ``NOT_PROVIDED`` /
  ``NOT_VERIFIED`` state; nothing is filled in.
* Observed perimeters, predicted perimeters and uncertainty envelopes are separate fields.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import AwareDatetime, Field

from app.core.contracts import DataClassification, Model, Provenance

from . import DISCLAIMER, MODEL_VERSION


# --------------------------------------------------------------------------- shared states
class RecordClass(str, Enum):
    """Origin of a dataset record (facility, road). Never mixed inside one assessment."""
    REAL = "REAL"
    SYNTHETIC = "SYNTHETIC"


class AttrStatus(str, Enum):
    VERIFIED = "VERIFIED"
    NOT_VERIFIED = "NOT_VERIFIED"
    NOT_PROVIDED = "NOT_PROVIDED"
    UNKNOWN = "UNKNOWN"


class Attr(Model):
    """One facility attribute and how far it can be trusted. ``value`` is None unless supplied."""
    value: Any = None
    status: AttrStatus = AttrStatus.NOT_PROVIDED
    source: Optional[str] = None
    as_of: Optional[datetime] = None

    @property
    def verified(self) -> bool:
        return self.status == AttrStatus.VERIFIED


# --------------------------------------------------------------------------- fire forecasts
class ForecastStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    STALE_DATA = "STALE_DATA"
    UNAVAILABLE = "UNAVAILABLE"


class InputQuality(str, Enum):
    COMPLETE = "COMPLETE"     # every input the model uses was supplied
    REDUCED = "REDUCED"       # essential inputs present, others missing (model neutral factors, flagged)
    UNKNOWN = "UNKNOWN"       # essential inputs missing: no forecast


class ForecastStep(Model):
    """One forecast target time. ``predicted_perimeter`` is a model output, never an observation."""
    horizon_minutes: int = Field(ge=0)
    target_at: datetime
    predicted_perimeter: dict[str, Any]
    uncertainty_envelope: Optional[dict[str, Any]] = None    # upper scenario (not a probability contour)
    lower_bound: Optional[dict[str, Any]] = None             # lower scenario


class FireForecast(Model):
    forecast_id: str
    incident_id: str
    scenario_id: str
    forecast_revision: int = Field(ge=1)
    revision_id: str
    provider: str                       # P2_ENGINE | SCENARIO_SYNTHETIC
    model_name: str
    model_version: str
    p2_run_id: Optional[str] = None     # P2 simulation_runs.id (informational; random uuid)
    generated_at: datetime              # assessment time the forecast was requested for (deterministic)
    basis_time: datetime                # observation time of the perimeter the forecast starts from
    horizon_minutes: int
    time_step_minutes: Optional[int]
    spatial_resolution_m: Optional[float]
    input_timestamps: dict[str, Optional[datetime]]
    weather_scenario: dict[str, Any]
    input_quality: InputQuality
    missing_inputs: list[str] = Field(default_factory=list)
    quality_flags: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    uncertainty: dict[str, Any]
    observed_perimeter: dict[str, Any]
    observed_perimeter_classification: str
    steps: list[ForecastStep]
    input_fingerprint: str
    data_classification: DataClassification
    provenance: Provenance


class ForecastResult(Model):
    status: ForecastStatus
    forecast: Optional[FireForecast] = None
    reasons: list[str] = Field(default_factory=list)
    previous_forecast_id: Optional[str] = None     # last valid forecast for this incident, never used as current


# --------------------------------------------------------------------------- roads
class RoadSegment(Model):
    segment_id: str
    from_node: str
    to_node: str
    geometry: dict[str, Any]                 # GeoJSON LineString, [lon, lat]
    length_m: float = Field(ge=0)
    road_class: Optional[str] = None
    name: Optional[str] = None
    surface: Optional[str] = None
    bridge: Optional[bool] = None
    tunnel: Optional[bool] = None
    oneway: bool = False                     # True: only from_node -> to_node
    restrictions: list[str] = Field(default_factory=list)
    speed_kmh: Optional[float] = Field(default=None, gt=0)   # None = travel time unknown
    speed_source: Optional[str] = None
    source: str
    source_record_id: Optional[str] = None
    last_updated: Optional[datetime] = None
    record_classification: RecordClass
    closure_status: Optional[str] = None     # CLOSED | DAMAGED, only when the source states it
    closure_source: Optional[str] = None
    closure_verified: bool = False


class RoadExposureStatus(str, Enum):
    NO_MODELED_FORECAST_EXPOSURE = "NO_MODELED_FORECAST_EXPOSURE"
    FORECAST_FIRE_EXPOSED = "FORECAST_FIRE_EXPOSED"
    FORECAST_POTENTIAL_DISRUPTION = "FORECAST_POTENTIAL_DISRUPTION"
    CONFIRMED_CLOSED = "CONFIRMED_CLOSED"
    CONFIRMED_DAMAGED = "CONFIRMED_DAMAGED"
    INSPECTION_REQUIRED = "INSPECTION_REQUIRED"
    UNKNOWN = "UNKNOWN"


class ExposureTiming(Model):
    """First forecast intersection of a geometry. ``earliest_possible_*`` is the previous forecast step
    (the fire may arrive at any time between two steps); 0-minute values mean the observed perimeter."""
    in_observed_perimeter: Optional[bool] = None
    in_exclusion_area: Optional[bool] = None
    first_forecast_exposure_at: Optional[datetime] = None
    earliest_possible_arrival_at: Optional[datetime] = None
    first_envelope_exposure_at: Optional[datetime] = None
    earliest_possible_envelope_arrival_at: Optional[datetime] = None


class SegmentExposure(ExposureTiming):
    segment_id: str
    status: RoadExposureStatus
    closure: Optional[dict[str, Any]] = None
    damage_assessment: str = "NOT_ASSESSED_NO_VALIDATED_IMPACT_MODEL"
    forecast_id: Optional[str] = None
    reasons: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- hospitals
class HospitalRecord(Model):
    hospital_id: str
    source: str
    source_record_id: str
    record_classification: RecordClass
    name: Optional[str] = None
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    geometry: dict[str, Any]                       # Point / Polygon / MultiPolygon, [lon, lat]
    address: Attr = Field(default_factory=Attr)
    facility_type: Attr = Field(default_factory=Attr)
    emergency_department: Attr = Field(default_factory=Attr)            # value: bool
    emergency_capabilities: Attr = Field(default_factory=Attr)          # value: list[str]
    specialities: Attr = Field(default_factory=Attr)                    # value: list[str]
    operational_status: Attr = Field(default_factory=Attr)              # value: OPERATIONAL | LIMITED | CLOSED
    capacity_status: Attr = Field(default_factory=Attr)                 # value: AVAILABLE | LIMITED | FULL (only if supplied)
    emergency_entrance: Attr = Field(default_factory=Attr)              # value: {"lon": .., "lat": ..}
    ambulance_station: Attr = Field(default_factory=Attr)               # value: bool (hosts ambulances)
    attribution: Optional[str] = None
    last_verified_at: Optional[datetime] = None
    quality_flags: list[str] = Field(default_factory=list)


class HospitalExposureStatus(str, Enum):
    NOT_EXPOSED_IN_MODELED_FORECAST = "NOT_EXPOSED_IN_MODELED_FORECAST"
    CURRENTLY_IN_MODELED_HAZARD = "CURRENTLY_IN_MODELED_HAZARD"
    FORECAST_EXPOSED = "FORECAST_EXPOSED"
    FORECAST_UNCERTAIN = "FORECAST_UNCERTAIN"
    UNKNOWN = "UNKNOWN"


class AccessPoint(Model):
    lon: float
    lat: float
    kind: str                    # EMERGENCY_ENTRANCE | FACILITY_LOCATION
    node_id: Optional[str] = None
    snap_distance_m: Optional[float] = None
    reasons: list[str] = Field(default_factory=list)


class HospitalCandidate(Model):
    hospital: HospitalRecord                       # effective record (scenario status changes applied)
    distance_to_perimeter_m: float
    facility_exposure: ExposureTiming
    entrance_exposure: Optional[ExposureTiming] = None
    exposure_status: HospitalExposureStatus
    freshness: str                                 # FRESH | STALE | UNKNOWN
    access_point: Optional[AccessPoint] = None
    reasons: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- staging points
class StagingStatus(str, Enum):
    CANDIDATE = "CANDIDATE"
    CANDIDATE_ENVELOPE_EXPOSED = "CANDIDATE_ENVELOPE_EXPOSED"
    REJECTED_IN_EXCLUSION_AREA = "REJECTED_IN_EXCLUSION_AREA"
    REJECTED_FORECAST_EXPOSED = "REJECTED_FORECAST_EXPOSED"
    UNKNOWN = "UNKNOWN"


class StagingCandidate(Model):
    staging_id: str
    lon: float
    lat: float
    node_id: str
    segment_ids: list[str]
    distance_to_exclusion_m: float
    sector: int
    status: StagingStatus
    exposure: ExposureTiming
    reasons: list[str] = Field(default_factory=list)
    label: str = "CANDIDATE_ONLY_NOT_A_CERTIFIED_SAFE_LOCATION"


# --------------------------------------------------------------------------- routes
class RouteStatus(str, Enum):
    NO_MODELED_FORECAST_CONFLICT = "NO_MODELED_FORECAST_CONFLICT"
    FORECAST_CONFLICT = "FORECAST_CONFLICT"
    CURRENTLY_BLOCKED = "CURRENTLY_BLOCKED"
    BLOCKED_BY_CONFIRMED_ROAD_CLOSURE = "BLOCKED_BY_CONFIRMED_ROAD_CLOSURE"
    BLOCKED_BY_MODELED_FIRE_EXCLUSION = "BLOCKED_BY_MODELED_FIRE_EXCLUSION"
    FORECAST_UNCERTAIN = "FORECAST_UNCERTAIN"
    NO_ROUTE = "NO_ROUTE"
    UNKNOWN = "UNKNOWN"
    STALE_DATA = "STALE_DATA"


class TimingLevel(str, Enum):
    SEGMENT_LEVEL = "SEGMENT_LEVEL"
    TOTAL_ONLY_LIMITED = "TOTAL_ONLY_LIMITED"
    UNKNOWN = "UNKNOWN"


class RouteSegmentTiming(Model):
    order: int
    segment_id: str
    length_m: float
    duration_s: Optional[float]
    entry_at: Optional[datetime]
    exit_at: Optional[datetime]
    exposure_status: RoadExposureStatus
    fire_first_forecast_at: Optional[datetime] = None
    fire_earliest_possible_arrival_at: Optional[datetime] = None
    envelope_earliest_possible_arrival_at: Optional[datetime] = None
    finding: str          # NONE | FORECAST_CONFLICT | ENVELOPE_CONFLICT | BEYOND_FORECAST_HORIZON | TIMING_UNKNOWN | BLOCKED_*
    reasons: list[str] = Field(default_factory=list)


class Endpoint(Model):
    kind: str             # HOSPITAL | STAGING_POINT | PICKUP_POINT
    ref_id: str
    lon: float
    lat: float
    node_id: Optional[str] = None


class RouteAssessment(Model):
    route_id: str
    direction: str        # HOSPITAL_TO_STAGING | PICKUP_TO_HOSPITAL
    origin: Endpoint
    destination: Endpoint
    provider: str
    alternative_source: str
    distance_m: float
    duration_s: Optional[float]
    timing_level: TimingLevel
    departure_at: datetime
    arrival_at: Optional[datetime]
    geometry: dict[str, Any]
    segments: list[RouteSegmentTiming]
    status: RouteStatus
    first_potential_conflict: Optional[dict[str, Any]] = None
    destination_check: dict[str, Any]
    reasons: list[str] = Field(default_factory=list)
    explanation: str


class RoutingOutcome(Model):
    """What a routing request returned (also when it returned nothing)."""
    direction: str
    origin: Endpoint
    destination: Endpoint
    provider: str
    provider_status: str  # OK | NO_ROUTE | FAILED | UNAVAILABLE
    route_ids: list[str] = Field(default_factory=list)
    status: RouteStatus   # NO_ROUTE / UNKNOWN when nothing was returned, else the best route's status
    reasons: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- ranking / assessment
class Classification(str, Enum):
    RECOMMENDED_CANDIDATE = "RECOMMENDED_CANDIDATE"
    CONDITIONAL_CANDIDATE = "CONDITIONAL_CANDIDATE"
    NOT_ELIGIBLE = "NOT_ELIGIBLE"
    BLOCKED = "BLOCKED"
    FORECAST_EXPOSED = "FORECAST_EXPOSED"
    UNKNOWN = "UNKNOWN"


class RankedOption(Model):
    rank: Optional[int]                   # None: not presented as a candidate
    option_id: str
    direction: str
    hospital_id: str
    staging_id: Optional[str] = None
    pickup_id: Optional[str] = None
    route_id: Optional[str] = None
    classification: Classification
    route_status: RouteStatus
    destination_status: str
    duration_s: Optional[float] = None
    distance_m: Optional[float] = None
    ranking_keys: dict[str, Any]
    verified: list[str] = Field(default_factory=list)
    unknown: list[str] = Field(default_factory=list)
    explanation: list[str] = Field(default_factory=list)


class AssessmentStatus(str, Enum):
    RECOMMENDED_CANDIDATES_AVAILABLE = "RECOMMENDED_CANDIDATES_AVAILABLE"
    CONDITIONAL_CANDIDATES_ONLY = "CONDITIONAL_CANDIDATES_ONLY"
    NO_MODELED_RELIABLE_ROUTE = "NO_MODELED_RELIABLE_ROUTE"
    UNKNOWN = "UNKNOWN"


class PickupPoint(Model):
    pickup_id: str = Field(pattern=r"^[A-Za-z0-9_.:\-]{1,64}$")
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    ready_at: Optional[AwareDatetime] = None   # default: the assessment departure time
    data_classification: str = "SYNTHETIC"


class MedicalAssessment(Model):
    assessment_id: str
    revision: int = Field(ge=1)
    revision_id: str
    previous_revision_id: Optional[str] = None
    incident_id: str
    incident: dict[str, Any]                   # geometry revision, classification, source, basis time
    scenario_id: Optional[str] = None
    scenario_revision_id: Optional[str] = None
    triggering_event: Optional[dict[str, Any]] = None
    as_of: datetime
    departure_at: datetime
    config: dict[str, Any]
    config_version: str
    forecast: dict[str, Any]                   # status, ids, model, quality, flags, step times (no geometry)
    road_network: dict[str, Any]
    hospital_dataset: dict[str, Any]
    routing: dict[str, Any]
    hospitals: list[HospitalCandidate]
    staging_status: str
    staging_candidates: list[StagingCandidate]
    staging_search: dict[str, Any] = Field(default_factory=dict)    # nodes examined, rejections, examples
    road_exposure: list[SegmentExposure]
    dispatch_routes: list[RouteAssessment]
    transport_routes: list[RouteAssessment]
    routing_outcomes: list[RoutingOutcome]
    dispatch_ranking: list[RankedOption]
    transport_ranking: list[RankedOption]
    status: AssessmentStatus
    direction_status: dict[str, str] = Field(default_factory=dict)   # per direction (dispatch / transport)
    human_assessment_required: bool
    missing_information: list[str] = Field(default_factory=list)
    stale_information: list[str] = Field(default_factory=list)
    changes: Optional[dict[str, Any]] = None
    policy: dict[str, Any]
    provenance: Provenance
    data_classification: DataClassification
    quality_flags: list[str] = Field(default_factory=list)
    model_version: str = MODEL_VERSION
    disclaimer: str = DISCLAIMER
