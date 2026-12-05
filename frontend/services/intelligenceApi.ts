const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "/backend";

export interface GeoJsonGeometry {
  type: string;
  coordinates: unknown;
}

export interface GeoJsonFeature<TProperties = Record<string, unknown>> {
  type: "Feature";
  id?: string;
  geometry: GeoJsonGeometry;
  properties: TProperties;
}

export interface GeoJsonFeatureCollection<TProperties = Record<string, unknown>> {
  type: "FeatureCollection";
  features: Array<GeoJsonFeature<TProperties>>;
  metadata?: Record<string, unknown>;
}

export interface IntelligenceEnvelope {
  module: string;
  incident_id: string | null;
  snapshot_id: string | null;
  authoritative_run_id: string | null;
  scenario_id: string | null;
  scenario_scope: string | null;
  generated_at: string;
  observation_time: string | null;
  model_version: string;
  data_sources: string[];
  quality_flags: string[];
  assumptions: string[];
  uncertainty: Record<string, unknown>;
  provenance: Record<string, unknown>;
}

export interface BackendIncident {
  id: string;
  observed_geometry: GeoJsonGeometry;
  observed_area_m2: number;
  observed_at: string;
  source: string;
  provenance: string;
  current_state: string;
  created_at: string;
  updated_at: string;
}

export interface BackendZone {
  id: string;
  name: string;
  category: string;
  geometry: GeoJsonGeometry | null;
  criticality: string;
  population_estimate: number | null;
  source: string;
}

async function request<T>(
  path: string,
  options?: RequestInit,
  timeoutMs = 90_000
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(options?.headers ?? {}),
      },
    });
    if (!response.ok) {
      let detail = `HTTP ${response.status} on ${path}`;
      try {
        const body = (await response.json()) as { detail?: unknown };
        if (typeof body.detail === "string") {
          detail = body.detail;
        } else if (Array.isArray(body.detail)) {
          detail = body.detail
            .map((item) => {
              if (item && typeof item === "object" && "msg" in item) {
                return String((item as { msg: unknown }).msg);
              }
              return String(item);
            })
            .join("; ");
        }
      } catch {
        // keep HTTP status text
      }
      throw new Error(detail);
    }
    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

// ---------------------------------------------------------------------------
// Core registries
// ---------------------------------------------------------------------------
export function fetchIncidents(): Promise<BackendIncident[]> {
  return request<BackendIncident[]>("/api/v1/incidents");
}

export function fetchZones(): Promise<BackendZone[]> {
  return request<BackendZone[]>("/api/v1/zones");
}

const DEMO_INCIDENT_ID = "INTEL-DEMO-1";
const DEMO_ZONE_ID = "INTEL-DEMO-ZONE-1";

export async function ensureDemoIncident(): Promise<BackendIncident> {
  const incidents = await fetchIncidents();
  const existing = incidents.find((incident) => incident.id === DEMO_INCIDENT_ID);
  if (existing) return existing;

  const polygon = {
    type: "Polygon" as const,
    coordinates: [
      [
        [4.138, 36.704],
        [4.164, 36.704],
        [4.164, 36.724],
        [4.138, 36.724],
        [4.138, 36.704],
      ],
    ],
  };

  const incident = await request<BackendIncident>("/api/v1/incidents", {
    method: "POST",
    body: JSON.stringify({
      id: DEMO_INCIDENT_ID,
      observed_at: new Date().toISOString(),
      source: "intelligence-console-demo",
      provenance: "OBSERVED",
      observed_geometry: polygon,
    }),
  });

  const zones = await fetchZones();
  if (!zones.some((zone) => zone.id === DEMO_ZONE_ID)) {
    try {
      await request("/api/v1/zones", {
        method: "POST",
        body: JSON.stringify({
          zone: {
            id: DEMO_ZONE_ID,
            name: "Demo Village (advisory dataset)",
            category: "village",
            criticality: "HIGH",
            population_estimate: 2400,
            source: "intelligence-console-demo",
            geometry: {
              type: "Polygon",
              coordinates: [
                [
                  [4.166, 36.705],
                  [4.178, 36.705],
                  [4.178, 36.717],
                  [4.166, 36.717],
                  [4.166, 36.705],
                ],
              ],
            },
          },
          point_buffer_m: null,
        }),
      });
    } catch {
      // A concurrent request may have created the zone already.
    }
  }

  return incident;
}

// ---------------------------------------------------------------------------
// Temporal intelligence
// ---------------------------------------------------------------------------
export interface TemporalAcquisition {
  timestamp: string;
  detection_count: number;
  mean_frp: number | null;
  total_frp: number | null;
}

export interface TemporalWindow {
  start: string;
  end: string;
  detection_count: number;
  extent_area_km2: number | null;
  frp_mean: number | null;
  frp_total: number | null;
  frp_max: number | null;
  detection_growth_rate: number | null;
}

export interface TemporalFootprint {
  snapshot_id: string;
  track_id?: string | null;
  observed_at: string;
  window_start: string;
  detection_count: number;
  extent_area_km2: number | null;
  geometry: GeoJsonGeometry;
  relationship?: string | null;
  frp?: {
    mean: number | null;
    total: number | null;
    max: number | null;
    median: number | null;
    sample_count?: number;
  };
  quality_flags?: string[];
}

export interface TemporalTrack {
  persistent_track_id: string;
  first_detected_at: string | null;
  last_detected_at: string | null;
  snapshot_count: number;
  detection_count: number;
  latest_extent_area_km2: number | null;
  centroid_displacement_m: number | null;
  latest_relationship: string;
  relationships: string[];
}

export interface TemporalPayload extends IntelligenceEnvelope {
  assessment_id: string;
  evolution_state: string;
  evolution_reasons: string[];
  explanation: string | null;
  first_detected_at: string | null;
  last_detected_at: string | null;
  observed_age_hours: number | null;
  detection_growth_rate: number | null;
  detection_growth_rate_normalized: number | null;
  frp_trend: string | null;
  frp_velocity_mw_per_hour: number | null;
  thermal_acceleration_mw_per_hour2: number | null;
  spatial_expansion_km2_per_hour: number | null;
  persistence_24h: number | null;
  expansion_direction: string | null;
  expansion_direction_deg: number | null;
  evidence_quality: string | null;
  possible_reactivation: boolean;
  latest_extent_area_km2: number | null;
  latest_detection_count: number;
  latest_centroid: { lon: number; lat: number } | null;
  nearest_zone: Record<string, unknown> | null;
  windows: Record<string, TemporalWindow>;
  acquisition_series: TemporalAcquisition[];
  temporal_history: TemporalFootprint[];
  tracks: TemporalTrack[];
  classification_confidence: number | null;
}

export function fetchTemporal(incidentId: string): Promise<TemporalPayload> {
  return request<TemporalPayload>(
    `/api/v1/operations/incidents/${encodeURIComponent(incidentId)}/temporal-intelligence`
  );
}

export interface TemporalRefreshBody {
  incident_id: string;
  as_of?: string;
  history_hours?: number;
  window_minutes?: number;
  detections?: Array<{
    detection_id?: string;
    lat?: number;
    lon?: number;
    latitude?: number;
    longitude?: number;
    acquired_at: string;
    frp_mw?: number;
  }>;
}

export function refreshTemporal(
  body: TemporalRefreshBody
): Promise<{ refreshed: number; incidents: TemporalPayload[] }> {
  return request("/api/v1/operations/temporal-tracks/refresh", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

// ---------------------------------------------------------------------------
// Fire-risk intelligence
// ---------------------------------------------------------------------------
export interface RiskFactor {
  component: string;
  label: string;
  value: number | null;
  contribution: number | null;
}

export interface RiskCellProperties {
  cell_id: string;
  row: number;
  column: number;
  area_km2: number;
  centre: { lon: number; lat: number };
  risk_score: number | null;
  risk_category: string;
  components: Record<string, number | null>;
  weights_used: Record<string, number>;
  missing_components: string[];
  component_coverage: number;
  main_risk_factors: RiskFactor[];
  evidence: string[];
  data_notes: string[];
  nearest_weather: {
    grid_id?: string;
    distance_km?: number;
    wind_speed_kmh?: number;
    wind_from_deg?: number;
    dryness?: number;
    slope_deg?: number;
    valid_at?: string;
  } | null;
  historical_detection_count_365d: number;
  recent_detection_count_30d: number;
  assessment_id?: string;
  valid_until?: string;
}

export interface RiskSummary {
  cell_count: number;
  scored_cell_count: number;
  unknown_cell_count: number;
  max_score: number | null;
  mean_score: number | null;
  category_counts: Record<string, number>;
  high_risk_cells: Array<RiskCellProperties & { geometry: GeoJsonGeometry }>;
}

export interface FireRiskAssessment extends IntelligenceEnvelope {
  assessment_id: string;
  valid_from: string;
  valid_until: string;
  bbox: number[];
  cell_size_m: number;
  grid_type: string;
  weights: Record<string, number>;
  weights_note: string;
  summary: RiskSummary;
  high_risk_cells: Array<RiskCellProperties & { geometry: GeoJsonGeometry }>;
  map_url: string;
}

export interface RiskMapResult extends GeoJsonFeatureCollection<RiskCellProperties> {
  metadata: {
    assessment_id: string;
    generated_at: string;
    valid_from: string;
    valid_until: string;
    cell_size_m: number;
    weights: Record<string, number>;
    summary: RiskSummary;
    quality_flags: string[];
    note: string;
  };
}

export interface RiskAssessmentBody {
  bbox?: number[];
  cell_size_m?: number;
  as_of?: string;
  horizon_hours?: number;
  max_cells?: number;
}

export function assessFireRisk(
  body: RiskAssessmentBody
): Promise<FireRiskAssessment> {
  return request("/api/v1/risk/assessments", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function fetchRiskMap(assessmentId?: string): Promise<RiskMapResult> {
  const suffix = assessmentId
    ? `?assessment_id=${encodeURIComponent(assessmentId)}`
    : "";
  return request<RiskMapResult>(`/api/v1/risk/map${suffix}`);
}

export function fetchRiskAssessments(): Promise<
  Array<{
    assessment_id: string;
    generated_at: string;
    valid_from: string;
    valid_until: string;
    summary: RiskSummary;
  }>
> {
  return request("/api/v1/risk/assessments");
}

export interface PreparedScenarioPrediction {
  horizon_minutes: number;
  timestamp: string;
  geometry: GeoJsonGeometry;
  area_km2?: number;
  scenario?: string;
}

export interface PreparedScenario extends IntelligenceEnvelope {
  scenario_id: string;
  assessment_id: string;
  cell_id: string;
  status: string;
  hypothetical_incident_id: string;
  ignition_point: { lon: number; lat: number };
  ignition_geometry: GeoJsonGeometry;
  risk_score: number | null;
  risk_category: string;
  main_risk_factors: RiskFactor[];
  horizon_predictions: PreparedScenarioPrediction[];
  threatened_zones: Array<Record<string, unknown>>;
  all_threats: Array<Record<string, unknown>>;
  recommended_actions: string[];
  weather_context: Record<string, unknown>;
}

export function prepareRiskScenario(
  cellId: string,
  body: { assessment_id?: string; horizons_minutes?: number[]; default_fuel?: string }
): Promise<PreparedScenario> {
  return request(
    `/api/v1/risk/cells/${encodeURIComponent(cellId)}/prepare-scenario`,
    {
      method: "POST",
      body: JSON.stringify(body),
    }
  );
}

export function fetchPreparedScenarios(
  assessmentId?: string
): Promise<PreparedScenario[]> {
  const suffix = assessmentId
    ? `?assessment_id=${encodeURIComponent(assessmentId)}`
    : "";
  return request(`/api/v1/risk/prepared-scenarios${suffix}`);
}

// ---------------------------------------------------------------------------
// SmokeSense intelligence
// ---------------------------------------------------------------------------
export interface SmokePlume {
  horizon_minutes: number;
  horizon_iso: string;
  geometry: GeoJsonGeometry;
  plume_area_km2: number;
  puff_count: number;
  oldest_smoke_age_minutes: number;
  downwind_extent_km: number;
  travel_direction_deg: number;
  wind_from_deg: number;
  wind_speed_kmh: number;
  relative_peak_index: number;
}

export interface SmokeExposure {
  zone_id: string;
  name: string;
  category: string;
  sensitive_facility: boolean;
  distance_from_source_km: number;
  smoke_arrival_time: string | null;
  smoke_arrival_horizon_minutes: number | null;
  relative_smoke_exposure_index: number;
  relative_smoke_exposure_at_arrival: number;
  exposure_severity: string;
  population_known: boolean;
  population_estimate: number | null;
  estimated_population_potentially_exposed: number | null;
  population_note: string;
  recommended_monitoring: string[];
}

export interface SmokeAssessment extends IntelligenceEnvelope {
  assessment_id: string;
  fire_age: {
    first_detected_at: string | null;
    last_detected_at: string | null;
    observed_age_hours_at_last_detection: number | null;
    time_since_last_detection_hours: number | null;
    evolution_state: string | null;
    possible_reactivation: boolean;
    estimated_ignition_interval: string | null;
    estimated_ignition_interval_reason: string;
    statement: string;
  };
  emissions: {
    quality: string;
    frp_mw_used: number | null;
    note: string;
    assumptions: string[];
    emission_factors_g_per_kg: Record<string, number>;
    pollutant_emission_rates_g_per_s: Record<string, number>;
  };
  wind: {
    speed_kmh: number;
    from_deg: number;
    travel_direction: string;
    travel_direction_deg: number;
    source: string;
    valid_at: string | null;
    convention: string;
  };
  plumes: SmokePlume[];
  health_exposure: SmokeExposure[];
  health_exposure_summary: {
    available: boolean;
    zones_assessed: number;
    zones_intersected_by_smoke: number;
    estimated_population_potentially_exposed: number | null;
    population_known_for_all_zones: boolean;
    sensitive_facilities: SmokeExposure[];
    earliest_smoke_arrival_minutes: number | null;
    relative_exposure_not_aqi: boolean;
    statement: string;
  };
  protection_recommendations: string[];
  air_quality: {
    aqi: null;
    aqi_status: string;
    aqi_reason: string;
    external_background: unknown;
    wildfire_contribution: { kind: string; value: null; note: string };
    double_counting_guard: string;
    emission_quality: string;
    measured_vs_modelled: Record<string, boolean>;
  };
  model: Record<string, unknown>;
}

export interface SmokeAssessmentBody {
  at?: string;
  horizons_minutes?: number[];
  wind_speed_kmh?: number;
  wind_direction_from_deg?: number;
  fuel_class?: string;
}

export function assessSmoke(
  incidentId: string,
  body: SmokeAssessmentBody
): Promise<SmokeAssessment> {
  return request(
    `/api/v1/operations/incidents/${encodeURIComponent(incidentId)}/smoke-assessments`,
    { method: "POST", body: JSON.stringify(body) }
  );
}

export function fetchAirQualityMap(): Promise<
  GeoJsonFeatureCollection<Record<string, unknown>>
> {
  return request("/api/v1/air-quality/map");
}

// ---------------------------------------------------------------------------
// EcoRecovery intelligence
// ---------------------------------------------------------------------------
export interface SeverityDistributionEntry {
  sector_count: number;
  area_km2: number;
}

export interface BurnSeveritySummary {
  data_mode: string;
  synthetic: boolean;
  sector_count: number;
  total_assessed_area_km2: number;
  estimated_burned_area_km2: number;
  burned_forest_area_km2: number;
  burned_agricultural_area_km2: number;
  severity_distribution: Record<string, SeverityDistributionEntry>;
  mean_dnbr: number | null;
  max_dnbr: number | null;
  min_dnbr: number | null;
  affected_protected_habitats: Array<Record<string, unknown>>;
  remaining_vegetation_patches: unknown;
  areas_requiring_field_verification: number;
  quality_flags: string[];
  statement: string;
  pre_fire_date: string | null;
  post_fire_date: string | null;
}

export interface SeveritySector {
  sector_id: string;
  geometry: GeoJsonGeometry;
  dnbr: number;
  severity: string;
  source: string;
  synthetic: boolean;
  area_km2: number;
  quality_flags: string[];
}

export interface RehabilitationSector {
  sector_id: string;
  geometry: GeoJsonGeometry;
  dnbr: number;
  severity: string;
  source: string;
  synthetic: boolean;
  area_km2: number;
  rehabilitation: {
    priority: string;
    rpi: number;
    factors: Record<string, number | null>;
    missing_factors: string[];
    weights_used: Record<string, number>;
    component_coverage: number;
    recommendations: string[];
    requires_specialist_validation: boolean;
    slope_deg: number | null;
    overlapping_zones: Array<Record<string, unknown>>;
  };
}

export interface RecoveryAssessment extends IntelligenceEnvelope {
  assessment_id: string;
  data_mode: string;
  burn_severity: BurnSeveritySummary;
  rehabilitation: {
    summary: {
      sector_count: number;
      priority_distribution: Record<string, SeverityDistributionEntry>;
      recommendation_counts: Record<string, number>;
      top_priority_sectors: Array<{
        sector_id: string;
        priority: string;
        rpi: number;
        area_km2: number;
        dominant_recommendation: string;
      }>;
      weights: Record<string, number>;
      statement: string;
    };
  };
  vegetation_recovery:
    | { available: false; status: string; message: string }
    | { available: true; status: string; summary: Record<string, unknown> };
  sectors: {
    burn_severity: SeveritySector[];
    rehabilitation: RehabilitationSector[];
  };
}

export function assessRecovery(
  incidentId: string,
  body: Record<string, unknown> = {}
): Promise<RecoveryAssessment> {
  return request(
    `/api/v1/recovery/incidents/${encodeURIComponent(incidentId)}/assess`,
    { method: "POST", body: JSON.stringify(body) }
  );
}

export function fetchBurnSeverity(
  incidentId: string,
  assessmentId?: string
): Promise<GeoJsonFeatureCollection<Record<string, unknown>>> {
  const suffix = assessmentId
    ? `?assessment_id=${encodeURIComponent(assessmentId)}`
    : "";
  return request(
    `/api/v1/recovery/incidents/${encodeURIComponent(incidentId)}/burn-severity${suffix}`
  );
}

export function fetchVegetationRecovery(
  incidentId: string
): Promise<Record<string, unknown>> {
  return request(
    `/api/v1/recovery/incidents/${encodeURIComponent(incidentId)}/vegetation-recovery`
  );
}

export interface CauseHypothesis {
  hypothesis: string;
  label: string;
  evidence_level: string;
  supporting_evidence: string[];
  caveat: string;
}

export interface CauseInvestigationResult extends IntelligenceEnvelope {
  incident_id: string;
  origin_point: { lon: number; lat: number } | null;
  hypotheses: CauseHypothesis[];
  disclaimer: string;
}

export function fetchCauseInvestigation(
  incidentId: string
): Promise<CauseInvestigationResult> {
  return request(
    `/api/v1/recovery/incidents/${encodeURIComponent(incidentId)}/cause-investigation`
  );
}

export function fetchRecurrenceMap(params?: {
  bbox?: number[];
  cellSizeM?: number;
}): Promise<GeoJsonFeatureCollection<Record<string, unknown>>> {
  const search = new URLSearchParams();
  if (params?.bbox?.length === 4) {
    search.set("bbox", params.bbox.join(","));
  }
  if (params?.cellSizeM) {
    search.set("cell_size_m", String(params.cellSizeM));
  }
  const suffix = search.toString() ? `?${search.toString()}` : "";
  return request(`/api/v1/recovery/recurrence-map${suffix}`);
}

export interface PreventionRecommendation {
  zone_id?: string;
  region?: string;
  evidence_level: string;
  supporting_evidence: string[];
  suggested_intervention: string;
  responsible_authority: string;
  monitoring_indicator: string;
  review_date?: string;
}

export interface PreventionRecommendationsResult extends IntelligenceEnvelope {
  recommendations: PreventionRecommendation[];
}

export function fetchPreventionRecommendations(params?: {
  bbox?: number[];
  cellSizeM?: number;
  limit?: number;
}): Promise<PreventionRecommendationsResult> {
  const search = new URLSearchParams();
  if (params?.bbox?.length === 4) {
    search.set("bbox", params.bbox.join(","));
  }
  if (params?.cellSizeM) {
    search.set("cell_size_m", String(params.cellSizeM));
  }
  if (params?.limit) {
    search.set("limit", String(params.limit));
  }
  const suffix = search.toString() ? `?${search.toString()}` : "";
  return request(`/api/v1/recovery/prevention-recommendations${suffix}`);
}

export interface CoverageThreshold {
  minutes: number;
  union_area_km2: number;
  base_count: number;
}

export interface CoverageResult extends IntelligenceEnvelope {
  coverage_available: boolean;
  bases: Array<Record<string, unknown>>;
  coverage_rings: Array<{
    base_id?: string;
    minutes?: number;
    geometry?: GeoJsonGeometry;
    [key: string]: unknown;
  }>;
  coverage_summary: {
    thresholds: CoverageThreshold[];
  };
  target_analysis: Array<{
    target_id?: string;
    target_type?: string;
    nearest_base_minutes?: number | null;
    covered?: boolean;
    [key: string]: unknown;
  }>;
  underserved_zones: Array<Record<string, unknown>>;
  map: GeoJsonFeatureCollection<Record<string, unknown>>;
}

export interface RecoveryOptimization extends IntelligenceEnvelope {
  optimization_available: boolean;
  plan_id: string;
  target_source: string;
  risk_assessment_id: string | null;
  budget: number;
  target_minutes: number;
  effective_speed_kmh: number;
  baseline: {
    target_count: number;
    covered_target_count: number;
    coverage_fraction: number;
    uncovered_target_count: number;
    effective_speed_kmh: number;
    target_minutes: number;
  };
  recommended: {
    target_count: number;
    covered_target_count: number;
    coverage_fraction: number;
    uncovered_target_count: number;
    effective_speed_kmh: number;
    target_minutes: number;
  };
  coverage_improvement_fraction: number;
  selected_staging_points: Array<Record<string, unknown>>;
  uncovered_targets: Array<Record<string, unknown>>;
  recommendations: string[];
  map: GeoJsonFeatureCollection<Record<string, unknown>>;
}

export function fetchCoverage(params: {
  incidentId?: string;
  riskAssessmentId?: string;
  targetMinutes?: number;
  responseMinutes?: number[];
}): Promise<CoverageResult> {
  const search = new URLSearchParams();
  if (params.incidentId) search.set("incident_id", params.incidentId);
  if (params.riskAssessmentId) {
    search.set("risk_assessment_id", params.riskAssessmentId);
  }
  if (params.targetMinutes) {
    search.set("target_minutes", String(params.targetMinutes));
  }
  if (params.responseMinutes?.length) {
    search.set("response_minutes", params.responseMinutes.join(","));
  }
  return request(`/api/v1/recovery/resource-coverage?${search.toString()}`);
}

export function optimizeRecoveryAssets(body: {
  risk_assessment_id?: string;
  budget?: number;
  target_minutes?: number;
}): Promise<RecoveryOptimization> {
  return request("/api/v1/recovery/resource-distribution/optimize", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

// ---------------------------------------------------------------------------
// RescuePriority intelligence
// ---------------------------------------------------------------------------
export interface PriorityIncident {
  incident_id: string;
  centre: { lon: number; lat: number };
  sector_count: number;
  priority_tier: string;
  priority_score: number;
  explanation: {
    tier: string;
    tier_label: string;
    headline: string;
    relative_priority_score: number;
    score_text: string;
    reasons: string[];
    dominant_factors: Array<{
      component: string;
      value: number | null;
      weight: number;
      contribution: number | null;
    }>;
    recommended_action: string;
    human_decision_required: boolean;
  };
  population: {
    known_total_estimate: number | null;
    imminent_estimate: number;
    population_known_sector_count: number;
    population_unknown_sector_count: number;
    verified_trapped_people: number | null;
    vulnerable_facility_count: number;
    vulnerable_facilities_threatened: number;
  };
  smoke: {
    available: boolean;
    relative_peak_index: number | null;
    sensitive_facility_peak_index: number | null;
    earliest_smoke_arrival_minutes: number | null;
    aqi_available: boolean;
  };
  time: {
    eti_minutes: number | null;
    response_time_minutes: number | null;
    preparation_minutes: number;
    response_slack_minutes: number | null;
    nearest_resource: Record<string, unknown> | null;
  };
  evolution: {
    state: string | null;
    available: boolean;
    frp_trend: string | null;
    detection_growth_rate: number | null;
    spatial_expansion_km2_per_hour: number | null;
  };
  components: Record<string, number | null>;
  component_notes: Record<string, string>;
  quality_flags: string[];
}

export interface PrioritySector {
  sector_id: string;
  incident_id: string;
  zone_id: string | null;
  name: string;
  category: string;
  sector_type: string;
  geometry: GeoJsonGeometry;
  centre: { lon: number; lat: number };
  area_km2: number;
  population_estimate: number | null;
  population_counted: boolean;
  population_known: boolean;
  criticality: string;
  distance_to_incident_km: number | null;
  eti_minutes: number | null;
  eti_source: string;
  eti_status: string;
  threat_basis: string[];
  threat_level: string | null;
  vulnerable_facility: boolean;
  critical_infrastructure: boolean;
  forecast_run_id: string | null;
  forecast_scenario: string | null;
  population_note: string;
  sector_priority_tier: string;
  sector_priority_score: number;
  sector_priority_reasons: string[];
  human_decision_required: boolean;
  sector_rank: number;
  deduplicated_against_sector_id?: string | null;
}

export interface CommandEvaluation extends IntelligenceEnvelope {
  evaluate_id: string;
  at: string;
  weights: Record<string, number>;
  weights_note: string;
  incidents: PriorityIncident[];
  sectors: PrioritySector[];
  summary: {
    incident_count: number;
    sector_count: number;
    p0_incident_count: number;
    tier_counts: Record<string, number>;
    known_population_at_risk_estimate: number | null;
    imminent_population_estimate: number;
    minimum_eti_minutes: number | null;
    minimum_response_slack_minutes: number | null;
    deduplicated_zone_count: number;
    human_operator_decision_required: boolean;
    inventory: {
      total_resources: number;
      available_resources: number;
      all_synthetic: boolean;
      by_type: Record<string, { total: number; available: number; synthetic: boolean }>;
    };
    statement: string;
  };
  map: GeoJsonFeatureCollection<Record<string, unknown>>;
}

export interface RescueAssignment {
  assignment_id: string;
  evaluate_id: string;
  sector_id: string;
  incident_id: string;
  sector_name: string;
  resource_id: string;
  resource_type: string;
  resource_required_type: string;
  synthetic_resource: boolean;
  travel_time_minutes: number;
  estimated_arrival: string;
  target_minutes: number;
  arrives_within_target_minutes: boolean;
  eti_minutes: number | null;
  intervention_before_impact: boolean | null;
  response_slack_after_arrival_minutes: number | null;
  route_risk: string;
  uav_feasibility: string | null;
  reassignment_review_required: boolean;
  reason: string;
}

export interface RescuePlan {
  plan_id: string;
  evaluate_id: string;
  generated_at: string;
  inventory_source: string;
  assignments: RescueAssignment[];
  unmet_needs: Array<Record<string, unknown>>;
  sector_coverage: Array<Record<string, unknown>>;
  summary: {
    evaluation_id: string;
    generated_at: string;
    sector_count: number;
    requirement_count: number;
    assigned_count: number;
    unmet_count: number;
    fully_covered_sector_count: number;
    unserved_sector_count: number;
    p0_sector_count: number;
    p0_covered_sector_count: number;
    p0_coverage_fraction: number | null;
    assignments_within_target_minutes: number;
    assignments_after_target_minutes: number;
    reserve_fraction: number;
    target_minutes: number;
    inventory: {
      total_resources: number;
      available_resources: number;
      all_synthetic: boolean;
      by_type: Record<string, { total: number; available: number; synthetic: boolean }>;
    };
    reserve: Record<
      string,
      {
        initial_available: number;
        remaining: number;
        required_reserve: number;
        reserve_intact: boolean;
      }
    >;
    lives_saved_estimate: null;
    intervention_effect_model_available: boolean;
    statement: string;
  };
  quality_flags: string[];
  assumptions: string[];
  uncertainty: Record<string, unknown>;
}

export interface RescueSimulation extends IntelligenceEnvelope {
  simulation_id: string;
  baseline: RescuePlan;
  scenario: RescuePlan;
  comparison: {
    statement: string;
    [key: string]: unknown;
  };
}

export interface OperatorReview {
  review_id: string;
  evaluate_id: string;
  decision: string;
  operator: string;
  justification: string;
  created_at: string;
}

export function evaluatePriorities(body: {
  incident_ids?: string[];
  include_smoke?: boolean;
  include_temporal_refresh?: boolean;
}): Promise<CommandEvaluation> {
  return request("/api/v1/command/priorities/evaluate", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function optimizeRescueResources(body: {
  evaluate_id?: string;
  reserve_fraction?: number;
  target_minutes?: number;
}): Promise<RescuePlan> {
  return request("/api/v1/command/resources/optimize", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function simulateRescueResources(body: {
  evaluate_id?: string;
  unavailable_resource_ids?: string[];
  reserve_fraction?: number;
  target_minutes?: number;
}): Promise<RescueSimulation> {
  return request("/api/v1/command/resources/simulate", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function submitOperatorReview(body: {
  evaluate_id: string;
  decision: "ACCEPT" | "MODIFY" | "REJECT";
  operator: string;
  justification: string;
}): Promise<OperatorReview> {
  return request("/api/v1/command/resources/operator-review", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function fetchCommandHistory(limit = 20): Promise<{
  evaluations: CommandEvaluation[];
  operator_reviews: OperatorReview[];
}> {
  return request(`/api/v1/command/priorities/history?limit=${limit}`);
}
