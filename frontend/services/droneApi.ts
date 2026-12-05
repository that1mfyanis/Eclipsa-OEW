import { formatDateTimeUtc } from "@/lib/utils";

export interface DroneDepot {
  depot_id: string;
  name: string;
  lon: number;
  lat: number;
  available: boolean | null;
  battery_pct: number | null;
  profile: {
    model: string;
    max_battery_s: number;
    cruise_airspeed_ms: number;
    sensor_swath_m: number;
    max_sustained_wind_ms: number;
    max_gust_ms: number | null;
    return_reserve_fraction: number;
  };
}

export interface DroneRouteSegment {
  index: number;
  kind: "OUTBOUND" | "SURVEY" | "TURN" | "TRANSIT" | "RETURN";
  start: { lon: number; lat: number; alt_m?: number | null };
  end: { lon: number; lat: number; alt_m?: number | null };
}

export interface DroneCoveragePlanResult {
  orientation_deg: number | null;
  line_count: number | null;
  line_spacing_m: number | null;
  swath_m: number | null;
  coverage_fraction: number | null;
  covered_area_m2: number | null;
  target_area_m2: number | null;
  uncovered_area_m2: number | null;
  gap_count: number | null;
  uncovered_geometry: { type: string; coordinates: unknown } | null;
  covered_geometry: { type: string; coordinates: unknown } | null;
  route: {
    route_id: string;
    depot_id: string;
    segments: DroneRouteSegment[];
  };
  feasibility: DroneFeasibilityView;
  quality_flags: string[];
  disclaimer: string;
}

export type DroneFeasibilityStatus = "SIMULATION_FEASIBLE" | "SIMULATION_INFEASIBLE" | "UNKNOWN";
export type DroneDecision = "SIMULATED_GO" | "SIMULATED_NO_GO" | "SIMULATED_UNDETERMINED";

/** Audit 4C: the P4 (M8) result as the drone API returns it, without renaming its quantities. */
export interface DroneFeasibilityView {
  status: DroneFeasibilityStatus;
  decision: DroneDecision;
  reason_codes: string[];
  /** "final": the selected route was evaluated; "preliminary": only the straight-line screen ran. */
  stage: "final" | "preliminary" | "none";
  /** The time the decision is computed for (the M0 baseline time unless a time is sent). */
  generated_at: string | null;
  quality_flags: string[];
  durations: {
    outbound_s: number | null;
    survey_s: number | null;
    turn_s: number | null;
    transit_s: number | null;
    return_s: number | null;
    total_s: number | null;
  } | null;
  battery: {
    initial_battery_pct: number | null;
    reserve_fraction: number;
    available_s: number | null;
    required_s: number | null;
    margin_s: number | null;
    end_battery_pct: number | null;
    reserve_satisfied: boolean | null;
  } | null;
  wind: {
    max_sustained_wind_ms: number | null;
    max_observed_wind_ms: number | null;
    max_crosswind_ms: number | null;
    cruise_airspeed_ms: number | null;
    min_ground_speed_ms: number | null;
  } | null;
  gust: {
    max_gust_ms: number | null;
    evaluated: boolean;
    required: boolean;
    observed_gust_available: boolean;
  } | null;
  weather: {
    grid_ids: string[];
    max_distance_m: number | null;
    max_age_s: number | null;
    max_wind_speed_ms: number | null;
    stale: boolean;
    too_far: boolean;
    missing: boolean;
    flags: string[];
  } | null;
  /** Each launch input and where it came from ("missing" when unknown). */
  inputs_used: Record<string, { value: unknown; source: string; classification: string | null }>;
  preliminary: { status: DroneFeasibilityStatus; decision: DroneDecision; reason_codes: string[] } | null;
}

/** POST /api/v1/weather/sample: the wind sample M8 uses at one point. */
export interface DroneWeatherSample {
  grid_id: string;
  valid_at: string;
  as_of: string;
  age_s: number;
  distance_m: number;
  wind_speed_ms: number;
  wind_from_rad: number;
  gust_ms: number | null;
  source_wind_speed_kmh: number | null;
  source_wind_from_deg: number | null;
  data_classification: string;
  quality_flags: string[];
}

/** Launch values the operator set as simulation inputs; null or absent = keep the depot record. */
export interface DroneLaunchOverrides {
  available?: boolean | null;
  batteryPct?: number | null;
  maxGustMs?: number | null;
}

/** The overrides body, or null when the operator set nothing (the backend then uses the depot record). */
function overridesBody(o: DroneLaunchOverrides): Record<string, unknown> | null {
  const body: Record<string, unknown> = {};
  if (o.available !== undefined && o.available !== null) body.available = o.available;
  if (o.batteryPct !== undefined && o.batteryPct !== null) body.battery_pct = o.batteryPct;
  if (o.maxGustMs !== undefined && o.maxGustMs !== null) body.max_gust_ms = o.maxGustMs;
  if (Object.keys(body).length === 0) return null;
  return { ...body, source: "cockpit_operator_input", data_classification: "SYNTHETIC" };
}

export interface DroneTelemetrySnapshot {
  mission_id: string;
  run: number;
  revision_id: string;
  remaining_survey_area_m2: number;
  sequence: number;
  sim_time: string;
  elapsed_s: number;
  state:
    | "PLANNED"
    | "OUTBOUND"
    | "SURVEY"
    | "RETURN"
    | "COMPLETED"
    | "PAUSED"
    | "ABORTED"
    | "REPLAN_REQUIRED"
    | "SIMULATED_MISSION_FAILURE";
  lon: number;
  lat: number;
  speed_ms: number;
  distance_flown_m: number;
  ground_elevation_m: number | null;
  altitude_amsl_m: number | null;
  battery_pct: number | null;
  battery_time_remaining_s: number | null;
  covered_area_m2: number;
  coverage_fraction: number | null;
  segment_index: number | null;
  segment_kind: string | null;
}

export interface DroneMissionView {
  mission: {
    mission_id: string;
    depot_id: string;
    incident_id: string | null;
    scenario_id: string;
    revision_id: string;
    route: DroneCoveragePlanResult["route"];
    feasibility: { durations: DroneFeasibilityView["durations"] };
  };
  state: DroneTelemetrySnapshot["state"];
  run: number;
  latest?: DroneTelemetrySnapshot;
}

/** One launch time of POST /api/v1/feasibility/launch-windows (field names as the backend sends them). */
export interface LaunchWindowRow {
  launch_at: string;
  status: string;
  decision: string;
  coverage_fraction?: number | null;
  partial?: boolean;
  full_coverage?: boolean;
  total_duration_s?: number | null;
  battery_margin_s?: number | null;
  max_wind_ms?: number | null;
  weather_max_age_s?: number | null;
  weather_sources?: string[];
  reason_codes: string[];
  message?: string;
}

export interface LaunchWindowsResponse {
  incident_id: string;
  depot_id: string;
  start: string;
  horizon_h: number;
  step_min: number;
  outcome: "GO_WINDOW_FOUND" | "NO_GO_WINDOW_INPUTS_UNKNOWN" | "NO_GO_WINDOW_IN_HORIZON" | string;
  first_go_launch_at: string | null;
  best_go_launch_at: string | null;
  best_method?: string;
  windows: LaunchWindowRow[];
  quality_flags: string[];
}

/** GET /api/v1/scenarios/{id}/diff of the drone API (M11). */
export interface DroneScenarioDiff {
  scenario_id: string;
  before_revision_id: string;
  after_revision_id: string;
  direction: "forward" | "backward";
  events_between: Array<{
    event_id: string;
    sequence: number;
    event_type: string;
    effective_at: string;
    revision_id: string;
  }>;
  inputs: Array<Record<string, unknown>>;
  outputs: Array<{
    key: string;
    changed: boolean;
    recomputed: boolean;
    changed_fields: string[];
    before: Record<string, unknown> | null;
    after: Record<string, unknown> | null;
  }>;
  summary: Record<string, number>;
  current_revision_id: string;
  disclaimer: string;
}

// Scenario events sent by the cockpit. The event types and payload fields are the drone
// API's (backend/app/modules/scenarios/events.py, PAYLOADS); every event is SYNTHETIC.
/** M0 baseline B (drone API, read-only): source, update time and processing status. */
export interface BaselineStatus {
  status: "LOADED" | "INTEGRITY_FAILED";
  manifest_verified: boolean;
  artifacts: { checked: number; missing: string[]; mismatched: string[] };
  schema_version: string | null;
  scenario_id: string | null;
  revision: number | null;
  revision_id: string;
  manifest_sha256: string;
  /** M0's logical build clock (the last accepted dataset timestamp), not wall-clock time. */
  as_of: string | null;
  generated_at: string | null;
  time_range: { start: string | null; end: string | null } | null;
  sources: Record<
    string,
    { file: string; sha256: string; bytes: number; title?: string }
  > | null;
  counts: Record<
    string,
    { raw: number; accepted: number; duplicates_removed: number; rejected: number }
  > | null;
  quarantine: Record<string, Record<string, number>>;
  accepted_quality_flags: Record<string, Record<string, number>> | null;
}

/** A FIRMS detection as M0 stored it. Unknown values stay null; nothing is filled in. */
export interface BaselineDetection {
  id: string;
  lat: number;
  lon: number;
  acquired_at: string;
  frp_mw: number | null;
  confidence_raw: string | null;
  confidence_level: string | null;
  satellite: string | null;
  sensor: string | null;
  daynight: string | null;
  synthetic: boolean;
  scenario_id: string | null;
  revision: number | null;
  source: string | null;
  provenance: { file?: string; collection?: string; row?: number } | null;
  quality_flags: string[];
}

export interface BaselineDetectionPage {
  /** Every match of the filters, not only this page. */
  total: number;
  offset: number;
  limit: number;
  items: BaselineDetection[];
  time_range: { start: string; end: string } | null;
  as_of: string | null;
  revision_id: string;
}

/** Readable labels for the M0 detection quality flags; an unknown code is shown as it is. */
const BASELINE_DETECTION_FLAG_LABELS: Record<string, string> = {
  confidence_sensor_mismatch: "confiance incompatible avec le capteur",
  confidence_sensor_unknown: "capteur inconnu pour la confiance",
  missing_confidence: "confiance absente",
  missing_daynight: "jour/nuit absent",
  missing_frp: "FRP absente",
  negative_frp: "FRP négative, traitée comme inconnue",
  outside_aoi_bbox: "hors zone d'étude",
  unknown_satellite: "satellite inconnu",
};

export function baselineFlagLabel(code: string): string {
  return BASELINE_DETECTION_FLAG_LABELS[code] ?? code;
}

type RawSelected = {
  feasibility_status: DroneFeasibilityStatus;
  decision: DroneDecision;
  reason_codes: string[];
  feasibility?: {
    generated_at: string;
    quality_flags: string[];
    battery: NonNullable<DroneFeasibilityView["battery"]>;
    weather_quality: NonNullable<DroneFeasibilityView["weather"]>;
    wind_constraints: Record<string, number | null>;
    gust_constraints: NonNullable<DroneFeasibilityView["gust"]>;
    durations: NonNullable<DroneFeasibilityView["durations"]>;
    inputs_used: DroneFeasibilityView["inputs_used"];
  } | null;
} | null | undefined;

/** The P4 result of a coverage plan: the selected route's evaluation, else the preliminary screen. */
function toFeasibilityView(
  sel: RawSelected,
  preliminary: DroneFeasibilityView["preliminary"]
): DroneFeasibilityView {
  const f = sel?.feasibility ?? null;
  const w = f?.wind_constraints ?? null;
  return {
    status: sel?.feasibility_status ?? preliminary?.status ?? "UNKNOWN",
    decision: sel?.decision ?? preliminary?.decision ?? "SIMULATED_UNDETERMINED",
    reason_codes: sel?.reason_codes ?? preliminary?.reason_codes ?? [],
    stage: sel ? "final" : preliminary ? "preliminary" : "none",
    generated_at: f?.generated_at ?? null,
    quality_flags: f?.quality_flags ?? [],
    durations: f?.durations ?? null,
    battery: f?.battery ?? null,
    wind: w
      ? {
          max_sustained_wind_ms: w.max_sustained_wind_ms ?? null,
          max_observed_wind_ms: w.max_observed_wind_ms ?? null,
          max_crosswind_ms: w.max_crosswind_ms ?? null,
          cruise_airspeed_ms: w.cruise_airspeed_ms ?? null,
          min_ground_speed_ms: w.min_ground_speed_ms ?? null,
        }
      : null,
    gust: f?.gust_constraints ?? null,
    weather: f?.weather_quality ?? null,
    inputs_used: f?.inputs_used ?? {},
    preliminary,
  };
}

export const P4_DECISION_LABELS: Record<DroneDecision, string> = {
  SIMULATED_GO: "GO (simulé)",
  SIMULATED_NO_GO: "NO GO (simulé)",
  SIMULATED_UNDETERMINED: "NON DÉTERMINÉ",
};

export const P4_STATUS_LABELS: Record<DroneFeasibilityStatus, string> = {
  SIMULATION_FEASIBLE: "Faisable en simulation",
  SIMULATION_INFEASIBLE: "Non faisable en simulation",
  UNKNOWN: "Inconnu : données manquantes",
};

/** Readable P4 reason and flag codes; a code without a label is shown as it is. */
const P4_REASON_LABELS: Record<string, string> = {
  ALL_MODELED_CHECKS_PASSED: "toutes les vérifications modélisées passent",
  DEPOT_AVAILABILITY_UNKNOWN: "disponibilité du dépôt inconnue",
  DEPOT_UNAVAILABLE: "dépôt indisponible",
  BATTERY_STATE_UNKNOWN: "état de la batterie inconnu",
  NO_USABLE_BATTERY_ABOVE_RESERVE: "pas de batterie utilisable au-dessus de la réserve",
  RETURN_RESERVE_VIOLATED: "réserve de retour non respectée",
  EXCEEDS_BUDGET_EVEN_AT_FULL_BATTERY: "trop long même batterie pleine",
  ENERGY_RESERVE_VIOLATED: "réserve d'énergie non respectée",
  WIND_LIMIT_EXCEEDED: "vent au-delà de la limite du drone",
  CROSSWIND_EXCEEDS_AIRSPEED: "vent de travers supérieur à la vitesse air",
  NO_FORWARD_PROGRESS: "aucune progression contre le vent",
  GROUND_SPEED_LIMIT_EXCEEDED: "vitesse sol au-delà de la limite",
  CRUISE_EXCEEDS_MAX_AIRSPEED: "vitesse de croisière au-delà du maximum",
  GUST_LIMIT_EXCEEDED: "rafales au-delà de la limite",
  GUST_LIMIT_UNKNOWN: "limite de rafales non configurée",
  GUST_NOT_EVALUATED: "rafales non vérifiées",
  GUST_OBSERVATION_UNKNOWN: "rafales non observées",
  GUST_OBSERVATION_UNAVAILABLE: "rafales non observées dans la grille",
  WEATHER_UNAVAILABLE: "météo indisponible",
  WEATHER_NOT_USABLE: "météo inutilisable",
  WEATHER_STALE: "météo trop ancienne",
  WEATHER_TOO_FAR: "point météo trop éloigné",
  WEATHER_NEAREST_GRID_SAMPLE: "point de grille le plus proche",
  WEATHER_SOURCE_OBS_OR_FORECAST_UNKNOWN: "observation ou prévision : non précisé par la source",
  WEATHER_WIND_FROM_CONVENTION_ASSUMED: "convention « vent venant de » supposée",
  WEATHER_ASSUMED_CONSTANT_DURING_MISSION: "météo supposée constante pendant la mission",
  BATTERY_TIME_PROXY_NOT_ENERGY_MODEL: "batterie estimée en temps de vol, pas en énergie",
  ENERGY_MODEL_NOT_CONFIGURED: "modèle d'énergie non configuré",
  SIMULATION_ONLY: "simulation uniquement",
  COVERAGE_INCOMPLETE: "couverture incomplète",
  PARTIAL_COVERAGE_ONLY: "couverture partielle seulement",
  PRELIMINARY_PASS_FINAL_ROUTE_REQUIRED: "pré-sélection réussie, route finale requise",
  PRELIMINARY_LOWER_BOUND_FAILS: "échoue dès la borne basse en ligne droite",
  ROUTE_DURATION_UNAVAILABLE: "durée de route indisponible",
  ROUTE_ENTERS_GEOFENCE_KEEP_OUT: "la route entre dans une zone interdite",
  TARGET_INSIDE_KEEP_OUT: "cible dans une zone interdite",
  TERRAIN_ABOVE_CEILING: "relief au-dessus du plafond",
  TERRAIN_DATA_UNAVAILABLE: "relief indisponible",
  COVERAGE_PLANNING_FAILED: "planification de couverture impossible",
  PLANNING_FAILED: "planification impossible",
  GO_WINDOW_FOUND: "fenêtre GO trouvée",
  NO_GO_WINDOW_INPUTS_UNKNOWN: "aucune fenêtre GO : données manquantes",
  NO_GO_WINDOW_IN_HORIZON: "aucune fenêtre GO dans l'horizon",
};

export function p4ReasonLabel(code: string): string {
  return P4_REASON_LABELS[code] ?? code;
}

const COMPASS_FR = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"];

/** The bearing the wind blows from, in degrees, as the grid gives it. */
export function sampleWindFromDeg(sample: DroneWeatherSample): number {
  const deg = sample.source_wind_from_deg ?? (sample.wind_from_rad * 180) / Math.PI;
  return ((deg % 360) + 360) % 360;
}

/** One line: the wind the P4 decision used, with its direction when the grid sample is known. */
export function p4WindLine(f: DroneFeasibilityView | null, sample: DroneWeatherSample | null): string | null {
  if (!f || !f.weather) return null;
  if (f.weather.missing || f.weather.max_wind_speed_ms === null) return "météo indisponible";
  if (sample) {
    const d = sampleWindFromDeg(sample);
    return `${Math.round(sample.wind_speed_ms * 3.6)} km/h du ${COMPASS_FR[Math.round(d / 22.5) % 16]} (${Math.round(d)}°) • ${sample.grid_id} à ${(sample.distance_m / 1000).toFixed(1)} km • ${formatDateTimeUtc(sample.valid_at)}`;
  }
  return `max ${Math.round(f.weather.max_wind_speed_ms * 3.6)} km/h • grille ${f.weather.grid_ids.join(", ")}`;
}

/** Where a launch input came from, in words. */
export function p4InputSourceLabel(source: string): string {
  if (source === "missing") return "fichier dépôt vide";
  if (source === "depot_record") return "fichier dépôt";
  if (source === "cockpit_operator_input") return "saisie opérateur, valeur simulée";
  return source;
}

const COCKPIT_EVENT_SOURCE = {
  provenance: "cockpit_operator_input",
  data_classification: "SYNTHETIC",
} as const;

/** EONET events of the M0 baseline (GET /api/v1/baseline/events). */
export interface BaselineEventPage {
  total: number;
  items: {
    id: string;
    title: string;
    source: string | null;
    categories: { id: string; title?: string }[] | null;
    geometries: {
      geometry_index: number;
      valid_at: string | null;
      geometry: { type: string; coordinates: unknown };
    }[];
  }[];
}

/** The organizer geofences as the drone API reads them from the M0 baseline. */
export interface DroneGeofenceCollection {
  type: "FeatureCollection";
  features: {
    type: "Feature";
    geometry: { type: string; coordinates: unknown };
    properties: { zone_id: string; name: string; priority: string | null; category: string | null };
  }[];
}

const DRONE_API_BASE = process.env.NEXT_PUBLIC_DRONE_API_URL ?? "/drone-api";
const DRONE_WS_BASE =
  process.env.NEXT_PUBLIC_DRONE_WS_URL ??
  // Audit §6: no fixed machine address; the drone API is assumed on port 8001 of the page's host.
  (typeof window === "undefined"
    ? "ws://127.0.0.1:8001"
    : `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.hostname}:8001`);

async function droneFetch<T>(
  path: string,
  options?: RequestInit,
  timeoutMs = 12000
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${DRONE_API_BASE}${path}`, {
      ...options,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(options?.headers ?? {}),
      },
    });
    if (!res.ok) {
      let msg = `HTTP ${res.status} on ${path}`;
      try {
        const body = (await res.json()) as {
          message?: string;
          detail?: string;
        };
        msg = body.message || body.detail || msg;
      } catch {
        // ignore
      }
      throw new Error(msg);
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

type RawCoveragePlan = {
  uncovered_geometry: { type: string; coordinates: unknown } | null;
  parameters?: { swath_m?: number };
  covered_geometry: { type: string; coordinates: unknown } | null;
  quality_flags: string[];
  disclaimer: string;
  preliminary?: {
    status: DroneFeasibilityStatus;
    decision: DroneDecision;
    reason_codes: string[];
  } | null;
  selected?: {
    gap_count: number;
    orientation_deg: number;
    line_count: number;
    line_spacing_m: number;
    coverage_fraction: number;
    covered_area_m2: number;
    target_area_m2: number;
    uncovered_area_m2: number;
    feasibility_status:
      | "SIMULATION_FEASIBLE"
      | "SIMULATION_INFEASIBLE"
      | "UNKNOWN";
    decision: "SIMULATED_GO" | "SIMULATED_NO_GO" | "SIMULATED_UNDETERMINED";
    reason_codes: string[];
    route?: {
      route_id: string;
      depot_id: string;
      segments: DroneRouteSegment[];
    } | null;
    feasibility?: {
      generated_at: string;
      quality_flags: string[];
      battery: NonNullable<DroneFeasibilityView["battery"]>;
      weather_quality: NonNullable<DroneFeasibilityView["weather"]>;
      wind_constraints: Record<string, number | null>;
      gust_constraints: {
        max_gust_ms: number | null;
        evaluated: boolean;
        required: boolean;
        observed_gust_available: boolean;
      };
      durations: NonNullable<DroneFeasibilityView["durations"]>;
      inputs_used: DroneFeasibilityView["inputs_used"];
    } | null;
  } | null;
};

/** The plan as the cockpit uses it, from POST /coverage/plan or an M11 scenario's /coverage-plan. */
function toPlanResult(raw: RawCoveragePlan, depotId: string): DroneCoveragePlanResult {
  const sel = raw.selected;
  return {
    orientation_deg: sel?.orientation_deg ?? null,
    line_count: sel?.line_count ?? null,
    line_spacing_m: sel?.line_spacing_m ?? null,
    swath_m: raw.parameters?.swath_m ?? null,
    coverage_fraction: sel?.coverage_fraction ?? null,
    covered_area_m2: sel?.covered_area_m2 ?? null,
    target_area_m2: sel?.target_area_m2 ?? null,
    uncovered_area_m2: sel?.uncovered_area_m2 ?? null,
    gap_count: sel?.gap_count ?? null,
    uncovered_geometry: raw.uncovered_geometry ?? null,
    covered_geometry: raw.covered_geometry ?? null,
    route: sel?.route ?? {
      route_id: "none",
      depot_id: depotId,
      segments: [],
    },
    feasibility: toFeasibilityView(sel, raw.preliminary ?? null),
    quality_flags: raw.quality_flags ?? [],
    disclaimer: raw.disclaimer ?? "",
  };
}

/** Audit 4E: M11 event types in words (all cockpit events are SYNTHETIC). */
const M11_EVENT_LABELS: Record<string, string> = {
  NEW_HOTSPOT: "Point chaud synthétique",
  WIND_VECTOR_CHANGE: "Vent modifié",
  SUSTAINED_WIND_CHANGE: "Vent soutenu modifié",
  GUST_CHANGE: "Rafales modifiées",
  DEPOT_AVAILABILITY_CHANGE: "Disponibilité du dépôt",
  DEPOT_OPERATIONAL_LIMIT_CHANGE: "Limite opérationnelle du dépôt",
  DEPOT_WIND_LIMIT_CHANGE: "Limite de vent du dépôt",
  BATTERY_STATE_CHANGE: "État de la batterie",
  INCIDENT_FOOTPRINT_CHANGE: "Emprise de l'incident modifiée",
};

/** POST /api/v1/feasibility/preliminary with `adverse` (M8): straight-line screening of every depot. */
/** POST /api/v1/coverage/sorties (field names as the backend sends them). */
export interface DroneSortiePlan {
  outcome: string;
  stop_reason: string | null;
  sorties_flown: number;
  sorties: {
    sortie: number;
    launch_at: string;
    status: string;
    decision: string;
    partial: boolean;
    battery_pct_at_launch: number | null;
    duration_s: number | null;
    added_covered_area_m2: number | null;
    reason_codes: string[];
    flown: boolean;
  }[];
  target_area_m2: number;
  covered_area_m2: number;
  coverage_fraction: number;
  total_elapsed_s: number;
  assumptions: { turnaround_min: number; turnaround_battery_pct: number; weather_policy: string; classification: string };
  disclaimer: string;
}

export interface DronePreliminaryComparison {
  ranking: {
    ranking_method: string[];
    ranked: {
      rank: number;
      depot_id: string;
      status: DroneFeasibilityStatus;
      decision: DroneDecision;
      reason_codes: string[];
      battery_margin_s: number | null;
      end_battery_pct: number | null;
    }[];
  };
  adverse: Record<string, {
    adverse_parameters: { wind_speed_multiplier: number; label: string };
    adverse: { status: DroneFeasibilityStatus; decision: DroneDecision };
    status_changed: boolean;
    margin_delta_s: number | null;
    added_reason_codes: string[];
  }> | null;
  disclaimer: string;
}

/** GET /api/v1/scenarios/{id}/revisions (M11), the fields the cockpit lists. */
export interface DroneScenarioRevision {
  revision_id: string;
  sequence: number;
  previous_revision_id: string | null;
  triggering_event_id: string | null;
  generated_at: string;
  recalculated_outputs: string[];
  carried_over_outputs: string[];
  unsupported_outputs: string[];
}

export function m11EventLabel(eventType: string): string {
  return M11_EVENT_LABELS[eventType] ?? eventType;
}

export const DroneApi = {
  wsUrlForMission(missionId: string, since = 0): string {
    return `${DRONE_WS_BASE}/api/v1/missions/${encodeURIComponent(missionId)}/telemetry/ws?since=${since}`;
  },

  async health() {
    return droneFetch<{
      status: string;
      baseline_manifest_sha256: string;
      baseline_as_of: string;
      revision_id: string;
    }>("/api/v1/health");
  },

  async listDepots() {
    return droneFetch<DroneDepot[]>("/api/v1/depots");
  },

  async listIncidents() {
    return droneFetch<{
      incident_id: string;
      geometry: { type: string; coordinates: unknown };
      data_classification: "SYNTHETIC";
    }[]>("/api/v1/incidents");
  },

  async listGeofences() {
    return droneFetch<DroneGeofenceCollection>("/api/v1/geofences");
  },

  /** EONET events whose geometry touches the box (W, S, E, N). */
  async listBaselineEvents(bbox: [number, number, number, number], limit = 50, offset = 0) {
    return droneFetch<BaselineEventPage>(
      `/api/v1/baseline/events?bbox=${bbox.join(",")}&limit=${limit}&offset=${offset}`
    );
  },

  /** Audit 4C: the wind M8 uses at one point and time (the M0 grid unless a snapshot is given). */
  async sampleWeather(lon: number, lat: number, asOf?: string | null) {
    return droneFetch<DroneWeatherSample | null>("/api/v1/weather/sample", {
      method: "POST",
      body: JSON.stringify({ lon, lat, ...(asOf ? { as_of: asOf } : {}) }),
    });
  },

  /** M0 baseline B: source, update time, counts, quarantine and integrity check. */
  async baselineStatus() {
    return droneFetch<BaselineStatus>("/api/v1/baseline");
  },

  async baselineQuality() {
    return droneFetch<{ report: Record<string, unknown> }>("/api/v1/baseline/quality");
  },

  async quarantinePage(collection: string, kind: string, offset: number) {
    const query = new URLSearchParams({ kind, offset: String(offset), limit: "10" });
    return droneFetch<{
      total: number;
      items: {
        provenance: { file: string; row: number };
        reason?: string;
        reasons?: string[];
        first_row?: number;
      }[];
    }>(`/api/v1/baseline/quarantine/${encodeURIComponent(collection)}?${query}`);
  },

  /** FIRMS detections of baseline B, newest first; `total` counts every match. */
  async listBaselineDetections(
    params: {
      bbox?: [number, number, number, number]; // W, S, E, N in degrees
      start?: string;
      end?: string;
      limit?: number;
      offset?: number;
    } = {}
  ) {
    const q = new URLSearchParams();
    if (params.bbox) q.set("bbox", params.bbox.join(","));
    if (params.start) q.set("start", params.start);
    if (params.end) q.set("end", params.end);
    if (params.limit !== undefined) q.set("limit", String(params.limit));
    if (params.offset !== undefined) q.set("offset", String(params.offset));
    const qs = q.toString();
    return droneFetch<BaselineDetectionPage>(
      `/api/v1/baseline/detections${qs ? `?${qs}` : ""}`
    );
  },

  async listSyntheticIncidents() {
    return droneFetch<
      Array<{
        incident_id: string;
        geometry: { type: string; coordinates: unknown };
        properties: Record<string, unknown>;
      }>
    >("/api/v1/incidents");
  },

  /**
   * Audit 4C: availability, battery and gust limit are sent only when the operator set them, as
   * SYNTHETIC inputs. Unset, the backend uses the depot record, where both are unknown, and the
   * decision stays UNDETERMINED instead of resting on an assumed full, available drone.
   */
  async planCoverage(
    params: {
      incidentId?: string;
      incidentGeometry?: { type: string; coordinates: unknown };
      depotId: string;
      asOf?: string;
    } & DroneLaunchOverrides
  ): Promise<DroneCoveragePlanResult> {
    const overridesPayload = overridesBody(params);
    const body: Record<string, unknown> = {
      depot_id: params.depotId,
      ...(overridesPayload ? { overrides: { [params.depotId]: overridesPayload } } : {}),
      ...(params.asOf ? { as_of: params.asOf } : {}),
    };
    if (params.incidentId) body.incident_id = params.incidentId;
    else if (params.incidentGeometry)
      body.incident_geometry = params.incidentGeometry;

    const raw = await droneFetch<RawCoveragePlan>("/api/v1/coverage/plan", {
      method: "POST",
      body: JSON.stringify(body),
    });

    return toPlanResult(raw, params.depotId);
  },

  async createMission(
    params: {
      incidentId?: string;
      incidentGeometry?: { type: string; coordinates: unknown };
      depotId: string;
      speed?: number;
    } & DroneLaunchOverrides
  ) {
    const overridesPayload = overridesBody(params);
    const body: Record<string, unknown> = {
      depot_id: params.depotId,
      ...(overridesPayload ? { overrides: overridesPayload } : {}),
      simulation: {
        speed: params.speed ?? 10,
      },
    };
    if (params.incidentId) body.incident_id = params.incidentId;
    else if (params.incidentGeometry)
      body.incident_geometry = params.incidentGeometry;

    return droneFetch<DroneMissionView>("/api/v1/missions", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  async commandMission(
    missionId: string,
    cmd: "start" | "pause" | "resume" | "abort" | "restart" | "run",
    realtime = true
  ) {
    const body = cmd === "start" ? JSON.stringify({ realtime }) : undefined;
    return droneFetch<DroneMissionView>(
      `/api/v1/missions/${encodeURIComponent(missionId)}/${cmd}`,
      {
        method: "POST",
        ...(body ? { body } : {}),
      }
    );
  },

  async setMissionSpeed(missionId: string, speed: number) {
    return droneFetch<{ speed: number }>(
      `/api/v1/missions/${encodeURIComponent(missionId)}/speed`,
      {
        method: "POST",
        body: JSON.stringify({ speed }),
      }
    );
  },

  async getMission(missionId: string) {
    return droneFetch<DroneMissionView>(`/api/v1/missions/${encodeURIComponent(missionId)}`);
  },

  async verifyMissionReplay(missionId: string) {
    return droneFetch<{ equivalent: boolean; snapshots: number; first_mismatch_sequence: number | null }>(
      `/api/v1/missions/${encodeURIComponent(missionId)}/replay`, { method: "POST" });
  },

  async getMissionCoverage(missionId: string) {
    return droneFetch<{
      mission_id: string;
      run: number;
      revision_id: string;
      geometry: DroneCoveragePlanResult["covered_geometry"];
    }>(`/api/v1/missions/${encodeURIComponent(missionId)}/coverage`);
  },

  async getTelemetry(missionId: string, since = 0) {
    return droneFetch<DroneTelemetrySnapshot[]>(
      `/api/v1/missions/${encodeURIComponent(missionId)}/telemetry?since=${since}`
    );
  },

  async returnToBase(missionId: string) {
    return droneFetch<{
      mission_id: string;
      accepted: boolean;
      outcome: string;
      decision: string;
      reason_codes: string[];
      successor_mission_id: string | null;
      battery_pct: number | null;
      preserved_covered_area_m2: number;
    }>(`/api/v1/missions/${encodeURIComponent(missionId)}/return-to-base`, {
      method: "POST",
      body: JSON.stringify({}),
    });
  },

  async launchWindows(
    params: {
      incidentId?: string;
      incidentGeometry?: { type: string; coordinates: unknown };
      depotId: string;
      horizonH?: number;
      stepMin?: number;
    } & DroneLaunchOverrides
  ) {
    const overridesPayload = overridesBody(params);
    const body: Record<string, unknown> = {
      depot_id: params.depotId,
      ...(overridesPayload ? { overrides: overridesPayload } : {}),
      horizon_h: params.horizonH ?? 6,
      step_min: params.stepMin ?? 60,
    };
    if (params.incidentId) body.incident_id = params.incidentId;
    else if (params.incidentGeometry)
      body.incident_geometry = params.incidentGeometry;

    return droneFetch<LaunchWindowsResponse>("/api/v1/feasibility/launch-windows", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  /** Audit 4E: every revision of an M11 scenario, oldest first. */
  async listScenarioRevisions(scenarioId: string) {
    return droneFetch<DroneScenarioRevision[]>(`/api/v1/scenarios/${encodeURIComponent(scenarioId)}/revisions`);
  },

  /** Audit 4C: the modelled out-and-back envelope of one depot (not a safe flight boundary). */
  async reachability(depotId: string, o: DroneLaunchOverrides) {
    const ov = overridesBody(o);
    return droneFetch<{
      depot_id: string;
      geometry: { type: string; coordinates: unknown } | null;
      status: DroneFeasibilityStatus;
      reason_codes: string[];
      limitations: string[];
      label: string;
      generated_at: string;
    }>(`/api/v1/depots/${encodeURIComponent(depotId)}/reachability`, {
      method: "POST",
      body: JSON.stringify(ov ? { overrides: ov } : {}),
    });
  },

  /** Audit 4C: preliminary screening of every depot, ranked, with the default adverse wind (× 1.5). */
  async comparePreliminary(
    params: { incidentId?: string; incidentGeometry?: { type: string; coordinates: unknown }; depotId: string } & DroneLaunchOverrides
  ) {
    const o = overridesBody(params);
    return droneFetch<DronePreliminaryComparison>("/api/v1/feasibility/preliminary", {
      method: "POST",
      body: JSON.stringify({
        ...(params.incidentId ? { incident_id: params.incidentId } : { incident_geometry: params.incidentGeometry }),
        // The operator's simulated values describe the selected depot only.
        ...(o ? { overrides: { [params.depotId]: o } } : {}),
        adverse: {},
      }),
    });
  },

  /** Audit 4G: multi-sortie coverage plan (POST /api/v1/coverage/sorties); simulated turnaround values. */
  async planSorties(
    params: { incidentId?: string; incidentGeometry?: { type: string; coordinates: unknown }; depotId: string } & DroneLaunchOverrides
  ) {
    const o = overridesBody(params);
    return droneFetch<DroneSortiePlan>("/api/v1/coverage/sorties", {
      method: "POST",
      body: JSON.stringify({
        ...(params.incidentId ? { incident_id: params.incidentId } : { incident_geometry: params.incidentGeometry }),
        depot_id: params.depotId,
        include_routes: false,
        ...(o ? { overrides: o } : {}),
      }),
    });
  },

  /** Audit 4E: write the scenario's export document to the drone API's save directory (no overwrite). */
  async saveScenario(scenarioId: string) {
    return droneFetch<{ scenario_id: string; revisions: number; events: number; file?: string }>(
      `/api/v1/scenarios/${encodeURIComponent(scenarioId)}/save`,
      { method: "POST", body: JSON.stringify({ overwrite: false }) }
    );
  },

  /** Audit 4E: scenario files in the drone API's save directory. */
  async listSavedScenarios() {
    return droneFetch<{ scenario_id: string; file: string; bytes: number }[]>("/api/v1/scenarios/saved");
  },

  /** Audit 4E: load a saved file; the drone API replays its events and verifies every revision hash. */
  async loadSavedScenario(scenarioId: string) {
    return droneFetch<{
      scenario: { scenario_id: string };
      targets: { incident_id: string; depot_id: string }[];
      current_revision: { revision_id: string };
    }>(`/api/v1/scenarios/saved/${encodeURIComponent(scenarioId)}/load`, { method: "POST" });
  },

  /** Audit 4E: recompute every revision from the baseline and the recorded events, and compare. */
  async replayScenario(scenarioId: string) {
    return droneFetch<{ scenario_id: string; revisions: number; equivalent: boolean; first_mismatch_revision: string | null }>(
      `/api/v1/scenarios/${encodeURIComponent(scenarioId)}/replay`,
      { method: "POST" }
    );
  },

  /** Audit 4E: the full M9/M8 plan under one M11 revision (409 STALE_REVISION if it is no longer current). */
  async scenarioCoveragePlan(scenarioId: string, incidentId: string, depotId: string, expectedRevisionId: string) {
    const raw = await droneFetch<RawCoveragePlan>(
      `/api/v1/scenarios/${encodeURIComponent(scenarioId)}/coverage-plan`,
      {
        method: "POST",
        body: JSON.stringify({ incident_id: incidentId, depot_id: depotId, expected_revision_id: expectedRevisionId }),
      }
    );
    return toPlanResult(raw, depotId);
  },

  /** Audit 4E: a mission flown under one M11 revision; scenario missions always keep the launch gate. */
  async createScenarioMission(
    scenarioId: string,
    incidentId: string,
    depotId: string,
    expectedRevisionId: string,
    speed: number
  ) {
    return droneFetch<DroneMissionView>(`/api/v1/scenarios/${encodeURIComponent(scenarioId)}/missions`, {
      method: "POST",
      body: JSON.stringify({
        incident_id: incidentId,
        depot_id: depotId,
        expected_revision_id: expectedRevisionId,
        simulation: { speed },
      }),
    });
  },

  async createScenarioAndInjectWind(params: {
    scenarioId: string;
    incidentId: string;
    /** Inline target for an incident the drone API does not hold (P1 footprint, demo perimeter). */
    target?: {
      geometry: { type: string; coordinates: unknown };
      classification: "OBSERVED" | "ESTIMATED" | "SYNTHETIC";
      provenance: string;
    } | null;
    depotId: string;
    windSpeedKmh?: number;
    windFromDeg?: number;
    /** Audit 4E: another M11 event to inject instead of the wind (e.g. NEW_HOTSPOT). */
    event?: { event_type: string; payload: Record<string, unknown> };
    available: boolean | null;
    batteryPct: number | null;
  }) {
    // Audit 4C: only the launch values the operator set become scenario events; unknown stays unknown.
    const events: Record<string, unknown>[] = [];
    if (params.available !== null)
      events.push({
        event_type: "DEPOT_AVAILABILITY_CHANGE",
        payload: { depot_id: params.depotId, available: params.available },
        ...COCKPIT_EVENT_SOURCE,
      });
    if (params.batteryPct !== null)
      events.push({
        event_type: "BATTERY_STATE_CHANGE",
        payload: { depot_id: params.depotId, battery_pct: params.batteryPct },
        ...COCKPIT_EVENT_SOURCE,
      });
    try {
      await droneFetch("/api/v1/scenarios", {
        method: "POST",
        body: JSON.stringify({
          scenario_id: params.scenarioId,
          targets: [
            {
              incident_id: params.incidentId,
              depot_id: params.depotId,
              ...(params.target
                ? {
                    incident_geometry: params.target.geometry,
                    data_classification: params.target.classification,
                    provenance: params.target.provenance,
                  }
                : {}),
            },
          ],
          events,
        }),
      });
    } catch {
      await droneFetch(`/api/v1/scenarios/${encodeURIComponent(params.scenarioId)}`);
    }

    const applied = await droneFetch<{ revision: { revision_id: string } }>(
      `/api/v1/scenarios/${encodeURIComponent(params.scenarioId)}/events`,
      {
        method: "POST",
        body: JSON.stringify({
          ...(params.event ?? {
            event_type: "WIND_VECTOR_CHANGE",
            payload: {
              // The drone API takes the speed in m/s and the "from" bearing in [0, 360).
              wind_speed_ms: (params.windSpeedKmh ?? 0) / 3.6,
              wind_from_deg: (((params.windFromDeg ?? 0) % 360) + 360) % 360,
            },
          }),
          ...COCKPIT_EVENT_SOURCE,
        }),
      }
    );

    return droneFetch<DroneScenarioDiff>(
      `/api/v1/scenarios/${encodeURIComponent(params.scenarioId)}/diff?after=${encodeURIComponent(applied.revision.revision_id)}`
    );
  },
};
