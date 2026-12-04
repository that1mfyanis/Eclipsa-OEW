"""Shared typed contracts for M8-M11 (Pydantic v2).

Conventions
-----------
* Internal units: metres, metres/second, seconds, square metres, radians.
  Field names carry the unit suffix (``_m``, ``_ms``, ``_s``, ``_m2``, ``_rad``).
* Coordinates are explicit ``lon`` / ``lat`` in EPSG:4326 (never a bare pair).
* Course and wind direction are radians clockwise from true north. ``wind_from_rad``
  follows the meteorological FROM convention; ``u_ms``/``v_ms`` are the east/north
  components of the vector the air moves TOWARDS.
* Missing values stay ``None``. Nothing here is real-world flight authorization.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

SIMULATION_DISCLAIMER = (
    "Offline software simulation only. Not flight authorization, not a safety "
    "assessment, not a command to any aircraft."
)


# --------------------------------------------------------------------------- enums
class DataClassification(str, Enum):
    OBSERVED = "OBSERVED"
    ESTIMATED = "ESTIMATED"
    FORECAST = "FORECAST"
    SYNTHETIC = "SYNTHETIC"
    SIMULATED = "SIMULATED"


class FeasibilityStatus(str, Enum):
    SIMULATION_FEASIBLE = "SIMULATION_FEASIBLE"
    SIMULATION_INFEASIBLE = "SIMULATION_INFEASIBLE"
    UNKNOWN = "UNKNOWN"


class SimulatedDecision(str, Enum):
    SIMULATED_GO = "SIMULATED_GO"
    SIMULATED_NO_GO = "SIMULATED_NO_GO"
    SIMULATED_UNDETERMINED = "SIMULATED_UNDETERMINED"


class FeasibilityStage(str, Enum):
    PRELIMINARY = "PRELIMINARY"
    FINAL = "FINAL"


class SegmentKind(str, Enum):
    OUTBOUND = "OUTBOUND"
    SURVEY = "SURVEY"
    TURN = "TURN"
    TRANSIT = "TRANSIT"   # between survey components
    RETURN = "RETURN"


class MissionState(str, Enum):
    PLANNED = "PLANNED"
    OUTBOUND = "OUTBOUND"
    SURVEY = "SURVEY"
    RETURN = "RETURN"
    COMPLETED = "COMPLETED"
    PAUSED = "PAUSED"
    ABORTED = "ABORTED"
    REPLAN_REQUIRED = "REPLAN_REQUIRED"
    SIMULATED_MISSION_FAILURE = "SIMULATED_MISSION_FAILURE"


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --------------------------------------------------------------------------- traceability
class Provenance(Model):
    source: str
    detail: dict[str, Any] = Field(default_factory=dict)
    inputs: list[str] = Field(default_factory=list)


class Traceable(Model):
    """Fields every relevant result carries."""

    scenario_id: str = "baseline"
    revision_id: str = "baseline:0"
    generated_at: datetime
    provenance: Provenance
    data_classification: DataClassification
    quality_flags: list[str] = Field(default_factory=list)
    model_version: str
    config_version: str


# --------------------------------------------------------------------------- assets
class UAVProfile(Model):
    """Configurable SYNTHETIC UAV profile. Simulation parameters, not aircraft specifications."""

    model: str
    max_battery_s: float = Field(gt=0)
    cruise_airspeed_ms: float = Field(gt=0)
    sensor_swath_m: float = Field(gt=0)
    max_sustained_wind_ms: float = Field(ge=0)
    max_gust_ms: Optional[float] = Field(default=None, ge=0)   # unknown unless configured
    return_reserve_fraction: float = Field(ge=0, le=1)
    max_airspeed_ms: Optional[float] = Field(default=None, gt=0)
    max_ground_speed_ms: Optional[float] = Field(default=None, gt=0)
    data_classification: DataClassification = DataClassification.SYNTHETIC
    provenance: Provenance
    disclaimer: str = SIMULATION_DISCLAIMER


class Depot(Model):
    depot_id: str
    name: str
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    profile: UAVProfile
    available: Optional[bool] = None          # None = UNKNOWN
    battery_pct: Optional[float] = Field(default=None, ge=0, le=100)  # None = UNKNOWN
    data_classification: DataClassification = DataClassification.SYNTHETIC
    provenance: Provenance


class SimulationOverrides(Model):
    """Explicit simulation inputs for a depot. Labelled SYNTHETIC; never inferred."""

    available: Optional[bool] = None
    battery_pct: Optional[float] = Field(default=None, ge=0, le=100)
    max_gust_ms: Optional[float] = Field(default=None, ge=0)
    max_sustained_wind_ms: Optional[float] = Field(default=None, ge=0)
    source: str = "explicit_simulation_input"
    data_classification: DataClassification = DataClassification.SYNTHETIC


class WeatherSnapshot(Model):
    grid_id: str
    grid_lon: float
    grid_lat: float
    query_lon: float
    query_lat: float
    valid_at: datetime
    as_of: datetime
    age_s: float
    distance_m: float
    wind_speed_ms: float = Field(ge=0)
    wind_from_rad: float
    u_ms: float
    v_ms: float
    gust_ms: Optional[float] = None
    source_wind_speed_kmh: Optional[float] = None
    source_wind_from_deg: Optional[float] = None
    data_classification: DataClassification = DataClassification.ESTIMATED
    provenance: Provenance
    quality_flags: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- routes
class Waypoint(Model):
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    alt_m: Optional[float] = None


class RouteSegment(Model):
    index: int = Field(ge=0)
    kind: SegmentKind
    start: Waypoint
    end: Waypoint
    path_length_m: Optional[float] = Field(default=None, ge=0)  # overrides geodesic length (arcs, virtual legs)
    course_rad: Optional[float] = None         # overrides start->end course
    course_end_rad: Optional[float] = None     # TURN: heading at end of the turn
    turn_direction: Optional[int] = Field(default=None, description="+1 clockwise, -1 counter-clockwise")


class MissionRoute(Traceable):
    route_id: str
    incident_id: Optional[str] = None
    depot_id: str
    segments: list[RouteSegment]
    virtual: bool = False   # True for preliminary lower-bound legs, never flown


# --------------------------------------------------------------------------- feasibility
class SegmentEvaluation(Model):
    index: int
    kind: SegmentKind
    length_m: float
    course_rad: float
    airspeed_ms: float
    ground_speed_ms: Optional[float]
    along_wind_ms: Optional[float]
    cross_wind_ms: Optional[float]
    wind_speed_ms: Optional[float]
    gust_ms: Optional[float]
    duration_s: Optional[float]
    weather_grid_id: Optional[str]
    reason_codes: list[str] = Field(default_factory=list)
    # terrain (only when FeasibilityConfig.terrain is set)
    terrain_max_m: Optional[float] = None
    climb_m: Optional[float] = None
    descent_m: Optional[float] = None
    vertical_time_s: Optional[float] = None


class DurationBreakdown(Model):
    outbound_s: Optional[float] = None
    survey_s: Optional[float] = None
    turn_s: Optional[float] = None
    transit_s: Optional[float] = None
    return_s: Optional[float] = None
    total_s: Optional[float] = None


class EnergyBreakdown(Model):
    available: bool
    reason: Optional[str] = None
    capacity_wh: Optional[float] = None
    initial_wh: Optional[float] = None
    reserve_wh: Optional[float] = None
    by_kind_wh: dict[str, float] = Field(default_factory=dict)
    total_wh: Optional[float] = None
    remaining_wh: Optional[float] = None
    margin_wh: Optional[float] = None
    data_classification: DataClassification = DataClassification.SYNTHETIC
    model_version: Optional[str] = None


class BatteryBudget(Model):
    """Battery-time proxy: available_s = max_battery_s * max(0, b - reserve). Not an energy model."""

    initial_battery_pct: Optional[float]
    reserve_fraction: float
    available_s: Optional[float]
    required_s: Optional[float]
    margin_s: Optional[float]
    end_battery_pct: Optional[float]
    reserve_satisfied: Optional[bool]


class WeatherQuality(Model):
    grid_ids: list[str] = Field(default_factory=list)
    max_distance_m: Optional[float] = None
    max_age_s: Optional[float] = None
    max_wind_speed_ms: Optional[float] = None
    stale: bool = False
    too_far: bool = False
    missing: bool = False
    flags: list[str] = Field(default_factory=list)


class FeasibilityResult(Traceable):
    incident_id: Optional[str]
    depot_id: str
    stage: FeasibilityStage
    status: FeasibilityStatus
    decision: SimulatedDecision
    reason_codes: list[str]
    route: Optional[MissionRoute] = None
    segments: list[SegmentEvaluation] = Field(default_factory=list)
    durations: DurationBreakdown
    energy: EnergyBreakdown
    battery: BatteryBudget
    wind_constraints: dict[str, Any]
    gust_constraints: dict[str, Any]
    weather_quality: WeatherQuality
    inputs_used: dict[str, Any]
    informational: dict[str, Any] = Field(default_factory=dict)
    obstacles: Optional[dict[str, Any]] = None      # terrain profile / keep-out checks, when configured
    disclaimer: str = SIMULATION_DISCLAIMER


class DepotRanking(Traceable):
    incident_id: Optional[str]
    ranking_method: list[str]
    ranked: list[dict[str, Any]]
    disclaimer: str = SIMULATION_DISCLAIMER


class ReachabilityResult(Traceable):
    depot_id: str
    geometry: Optional[dict[str, Any]]   # GeoJSON Polygon, EPSG:4326 [lon, lat]
    status: FeasibilityStatus
    reason_codes: list[str]
    limitations: list[str]
    parameters: dict[str, Any]
    label: str = "MODELED_REACHABILITY_NOT_A_SAFE_FLIGHT_BOUNDARY"
    disclaimer: str = SIMULATION_DISCLAIMER


class AdverseComparison(Traceable):
    depot_id: str
    incident_id: Optional[str]
    adverse_parameters: dict[str, Any]
    baseline: FeasibilityResult
    adverse: FeasibilityResult
    status_changed: bool
    margin_delta_s: Optional[float]
    added_reason_codes: list[str]
    removed_reason_codes: list[str]


# --------------------------------------------------------------------------- later stages (contracts only)
class CoverageCandidate(Traceable):
    candidate_id: str
    depot_id: str
    orientation_deg: float
    start_direction: int
    partial: bool = False
    line_count: int
    survey_piece_count: int
    planned_survey_piece_count: int
    turn_count: int
    line_spacing_m: float
    survey_distance_m: float
    outbound_distance_m: float
    return_distance_m: float
    turn_distance_m: float
    transit_distance_m: float
    total_distance_m: float
    survey_duration_s: Optional[float]
    transit_duration_s: Optional[float]   # outbound + inter-piece transit + return
    turn_duration_s: Optional[float]
    total_duration_s: Optional[float]
    energy_wh: Optional[float] = None
    target_area_m2: float
    covered_area_m2: float
    uncovered_area_m2: float
    coverage_fraction: float = Field(ge=0, le=1)
    full_coverage: bool
    gap_count: int
    priority_area_m2: Optional[float] = None
    priority_covered_area_m2: Optional[float] = None
    priority_uncovered_area_m2: Optional[float] = None
    priority_coverage_fraction: Optional[float] = None
    feasibility_status: FeasibilityStatus
    decision: SimulatedDecision
    reason_codes: list[str] = Field(default_factory=list)
    feasibility: Optional[FeasibilityResult] = None
    route: Optional[MissionRoute] = None
    keep_out_target_area_m2: Optional[float] = None   # part of the target inside a keep-out area


class CoverageResult(Traceable):
    incident_id: str
    depot_id: str
    preliminary: Optional[FeasibilityResult] = None
    selected: Optional[CoverageCandidate]
    candidates: list[CoverageCandidate]
    ranking_method: list[str]
    full_coverage: bool
    covered_geometry: Optional[dict[str, Any]] = None     # selected candidate, EPSG:4326
    uncovered_geometry: Optional[dict[str, Any]] = None   # selected candidate, EPSG:4326
    survey_lines_geometry: Optional[dict[str, Any]] = None
    keep_out_geometry: Optional[dict[str, Any]] = None       # obstacles near the route, EPSG:4326
    parameters: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str = SIMULATION_DISCLAIMER


class Mission(Traceable):
    mission_id: str
    incident_id: str
    depot_id: str
    route: MissionRoute
    feasibility: FeasibilityResult
    state: MissionState = MissionState.PLANNED
    candidate_id: Optional[str] = None
    partial: bool = False
    target_area_m2: Optional[float] = None
    planned_covered_area_m2: Optional[float] = None
    simulation_config: dict[str, Any] = Field(default_factory=dict)
    parent_mission_id: Optional[str] = None        # M11 successor of an in-flight replanning
    # critical sector given to M9 (lon/lat GeoJSON, validated there); kept so M11 replanning still
    # flies it first. None = no priority sector (the mission id is then unchanged).
    priority_geometry: Optional[dict[str, Any]] = None
    disclaimer: str = SIMULATION_DISCLAIMER


class StateTransition(Model):
    run: int
    step: int
    elapsed_s: float
    from_state: MissionState
    to_state: MissionState
    trigger: str
    reason_codes: list[str] = Field(default_factory=list)


class TelemetrySnapshot(Traceable):
    mission_id: str
    sim_time: datetime
    elapsed_s: float
    state: MissionState
    lon: float
    lat: float
    segment_index: Optional[int]
    speed_ms: float
    battery_pct: Optional[float]
    battery_time_remaining_s: Optional[float]
    energy_remaining_wh: Optional[float] = None
    covered_area_m2: float
    remaining_survey_area_m2: Optional[float]
    feasibility_status: FeasibilityStatus
    # additive Stage 5 fields
    sequence: int = Field(default=0, ge=0)          # per run, starts at 0
    run: int = Field(default=0, ge=0)               # incremented by restart
    step: int = Field(default=0, ge=0)              # fixed simulation steps taken in this run
    segment_kind: Optional[SegmentKind] = None
    course_rad: Optional[float] = None
    distance_flown_m: float = 0.0
    coverage_fraction: Optional[float] = None
    reason_codes: list[str] = Field(default_factory=list)
    # terrain-following altitude, only when the mission was planned with a terrain snapshot:
    # ground from the DEM (ESTIMATED, bilinear), altitude = ground + height AGL (SIMULATED)
    ground_elevation_m: Optional[float] = None
    altitude_amsl_m: Optional[float] = None


class ScenarioEvent(Traceable):
    event_id: str
    sequence: int = Field(ge=0)
    event_type: str
    effective_at: datetime
    affected_entities: list[str]
    payload: dict[str, Any]
    validation: dict[str, Any] = Field(default_factory=dict)
    required_recalculations: list[str] = Field(default_factory=list)
    unsupported_recalculations: list[str] = Field(default_factory=list)


class Scenario(Model):
    scenario_id: str
    baseline_manifest_sha256: str
    created_at: datetime
    seed: int = 0
    events: list[ScenarioEvent] = Field(default_factory=list)


class ScenarioRevision(Traceable):
    previous_revision_id: Optional[str]
    triggering_event_id: Optional[str]
    affected_dependencies: list[str]
    recalculated_outputs: list[str]
    unsupported_outputs: list[str]
    sequence: int = Field(default=0, ge=0)
    as_of: Optional[datetime] = None
    carried_over_outputs: list[str] = Field(default_factory=list)
    mission_effects: list[dict[str, Any]] = Field(default_factory=list)


class ReplanningResult(Traceable):
    mission_id: str
    options: list[dict[str, Any]]
    selected_option: Optional[str]
    preserved_covered_area_m2: float
    outcome: str
    event_id: Optional[str] = None
    decision: SimulatedDecision = SimulatedDecision.SIMULATED_UNDETERMINED
    comparison_method: list[str] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    position: Optional[dict[str, float]] = None
    battery_pct: Optional[float] = None
    energy_remaining_wh: Optional[float] = None
    remaining_survey_area_m2: Optional[float] = None
    ignored_sliver_area_m2: float = 0.0
    successor_mission_id: Optional[str] = None
    parent_state_after: Optional[MissionState] = None
    disclaimer: str = SIMULATION_DISCLAIMER
