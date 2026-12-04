import {
  ALGERIA_REGIONS,
  DEMO_REFERENCE_TIME,
  MOCK_ALERTS,
  MOCK_FORECASTS,
  MOCK_FOREST_ZONES,
  MOCK_HISTORICAL_MONTHLY,
  MOCK_INCIDENTS,
  MOCK_PROTECTED_AREAS,
  MOCK_REGIONAL_COMPARISON,
  MOCK_ROADS_INFRASTRUCTURE,
  MOCK_SATELLITE_DETECTIONS,
  MOCK_THREATENED_ASSETS,
  MOCK_WEATHER_BY_LOCATION,
} from "@/data/mockAlgeriaData";
import { haversineKm } from "@/lib/utils";
import type {
  AlertEvent,
  AssetCategory,
  ConnectionStatus,
  FireForecast,
  FireForecastHorizon,
  FireIncident,
  ForecastHorizon,
  ForecastScenario,
  ForestZone,
  GeographicAsset,
  HistoricalMonthlyStat,
  IncidentStatus,
  LatLon,
  ProtectedArea,
  RegionDefinition,
  RegionId,
  RegionalComparisonStat,
  RoadInfrastructure,
  SatelliteDetection,
  ThreatLevel,
  WeatherCondition,
} from "@/types/wildfire";

// Default to Next.js same-origin proxy (/backend -> http://127.0.0.1:8000) to prevent CORS issues
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "/backend";

export interface BackendConfig {
  alerts: {
    frp_increase_ratio: number;
    footprint_increase_ratio: number;
    spread_rate_increase_ratio: number;
    eti_drop_minutes: number;
    dangerous_wind_kmh: number;
    cooldown_seconds: number;
    warning_score: number;
    high_score: number;
    critical_score: number;
  };
  spread: {
    cell_size_m: number;
    step_minutes: number;
    max_horizon_minutes: number;
    wind_coefficient: number;
    slope_coefficient: number;
  };
}

export interface AlertMetricsSummary {
  total_alerts: number;
  active_alerts: number;
  acknowledged_alerts: number;
  critical_alerts: number;
  suppressed_count: number;
}

/** GET /api/v1/alerts/metrics as the P3 alert engine returns it (p2p3/alerts.py, metrics()). */
interface RawBackendAlertMetrics {
  total_generated_alerts: number;
  total_suppressed_repetitions: number;
  total_escalation_bypasses: number;
  total_acknowledged_alerts: number;
  total_unresolved_critical_alerts: number;
  average_time_to_acknowledgement_seconds: number | null;
}

export interface TelemetryBundle {
  connectionStatus: ConnectionStatus;
  dataSource: "BACKEND_API" | "SIMULATED_DEMO";
  backendReachable: boolean;
  backendIncidentCount: number;
  backendZoneCount: number;
  lastSyncAt: string;
  regions: RegionDefinition[];
  incidents: FireIncident[];
  detections: SatelliteDetection[];
  weatherByLocation: Record<string, WeatherCondition>;
  forecasts: Record<string, Record<ForecastScenario, FireForecast>>;
  assets: GeographicAsset[];
  protectedAreas: ProtectedArea[];
  forestZones: ForestZone[];
  roadsInfrastructure: RoadInfrastructure[];
  alerts: AlertEvent[];
  historicalMonthly: HistoricalMonthlyStat[];
  regionalComparison: RegionalComparisonStat[];
  backendConfig: BackendConfig | null;
  alertMetrics: AlertMetricsSummary | null;
  backendHealthNote: string;
}

interface RawBackendIncident {
  id: string;
  observed_geometry: { type: string; coordinates: unknown };
  observed_area_m2: number;
  observed_at: string;
  source: string;
  provenance: "OBSERVED" | "SIMULATED" | "SYNTHETIC";
  current_state: "NEW" | "ESCALATED" | "ZONE_THREATENED" | "STABLE";
  created_at: string;
  updated_at: string;
}

interface RawBackendZone {
  id: string;
  name: string;
  category: string;
  geometry: { type: string; coordinates: unknown };
  criticality: "INFO" | "WARNING" | "HIGH" | "CRITICAL";
  population_estimate: number | null;
  source: string;
}

interface RawBackendProjection {
  incident_id: string;
  run_id: string;
  scenario: ForecastScenario;
  timestamp: string;
  horizon_minutes: number;
  geometry: { type: string; coordinates: unknown };
  weather_inputs: Record<string, unknown>;
  fuel_assumptions: Record<string, unknown>;
  simulation_parameters: Record<string, unknown>;
  uncertainty: Record<string, unknown>;
  provenance: string;
}

interface RawBackendThreat {
  incident_id: string;
  protected_zone_id: string;
  intersects_observed: number | boolean;
  eti_minutes: number | null;
  eti_status: "IMPACT" | "OUTSIDE_HORIZON";
  threat_level: "INFO" | "WARNING" | "HIGH" | "CRITICAL";
  exposed_population: number | null;
  criticality: "INFO" | "WARNING" | "HIGH" | "CRITICAL";
  scenario: ForecastScenario;
  explanation: string;
  assessed_at: string;
}

interface RawBackendAlert {
  id: string;
  incident_id: string;
  alert_type: "NEW" | "ESCALATED" | "ZONE_THREATENED";
  protected_zone_id: string | null;
  severity: "INFO" | "WARNING" | "HIGH" | "CRITICAL";
  state: string;
  lifecycle: "ACTIVE" | "RESOLVED";
  score: number;
  explanation: string;
  triggering_measurements: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  acknowledged: boolean;
  acknowledged_by: string | null;
}

async function fetchJsonWithTimeout<T>(
  path: string,
  options?: RequestInit,
  timeoutMs = 8000
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(options?.headers ?? {}),
      },
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status} on ${path}`;
      try {
        const body = (await res.json()) as { detail?: string };
        if (body.detail) detail = body.detail;
      } catch {
        // ignore JSON parse error
      }
      throw new Error(detail);
    }
    if (res.status === 204) return undefined as T;
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

// POST /api/v1/simulations runs the spread model for every scenario before it answers:
// 6–22 s per incident on a laptop (measured 2026-12-04), so the 8 s default would abort it.
const SIMULATION_TIMEOUT_MS = 60_000;

/** Convert GeoJSON Polygon/MultiPolygon [lon, lat] ring to Leaflet [lat, lon][] */
function geoJsonToLatLonRing(geometry: {
  type: string;
  coordinates: unknown;
}): LatLon[] {
  if (!geometry || !geometry.coordinates) return [];
  if (geometry.type === "Polygon") {
    const rings = geometry.coordinates as number[][][];
    return (rings[0] ?? []).map(([lon, lat]) => [lat, lon]);
  }
  if (geometry.type === "MultiPolygon") {
    const polys = geometry.coordinates as number[][][][];
    return (polys[0]?.[0] ?? []).map(([lon, lat]) => [lat, lon]);
  }
  if (geometry.type === "Point") {
    const [lon, lat] = geometry.coordinates as [number, number];
    return [[lat, lon]];
  }
  return [];
}

/** Convert Leaflet [lat, lon][] ring to GeoJSON Polygon [lon, lat] */
export function latLonRingToGeoJson(ring: LatLon[]) {
  const closed =
    ring.length > 0 &&
    (ring[0][0] !== ring[ring.length - 1][0] ||
      ring[0][1] !== ring[ring.length - 1][1])
      ? [...ring, ring[0]]
      : ring;
  return {
    type: "Polygon" as const,
    coordinates: [closed.map(([lat, lon]) => [lon, lat])],
  };
}

function centroidOfRing(ring: LatLon[]): LatLon {
  if (ring.length === 0) return [36.732, 4.412];
  const sum = ring.reduce(
    (acc, [lat, lon]) => [acc[0] + lat, acc[1] + lon],
    [0, 0]
  );
  return [sum[0] / ring.length, sum[1] / ring.length];
}

function inferRegionFromCentroid([lat, lon]: LatLon): {
  regionId: RegionId;
  wilaya: string;
} {
  let best = ALGERIA_REGIONS[1];
  let bestDist = Infinity;
  for (const reg of ALGERIA_REGIONS) {
    if (reg.id === "ALL_NORTH") continue;
    const d = haversineKm(lat, lon, reg.center[0], reg.center[1]);
    if (d < bestDist) {
      bestDist = d;
      best = reg;
    }
  }
  return { regionId: best.id, wilaya: best.wilaya };
}

function mapSeverityToThreat(
  sev: "INFO" | "WARNING" | "HIGH" | "CRITICAL" | string
): ThreatLevel {
  if (sev === "CRITICAL") return "CRITICAL";
  if (sev === "HIGH") return "HIGH";
  if (sev === "WARNING" || sev === "MODERATE") return "MODERATE";
  return "LOW";
}

function mapStateToStatus(state: string): IncidentStatus {
  switch (state) {
    case "ZONE_THREATENED":
    case "ESCALATED":
      return "CONFIRMED";
    case "NEW":
      return "UNDER_VERIFICATION";
    case "STABLE":
      return "MONITORING";
    default:
      return "DETECTED";
  }
}

function mapZoneCategoryToAsset(category: string): AssetCategory {
  const upper = category.toUpperCase();
  if (upper.includes("HOSPITAL")) return "HOSPITAL";
  if (upper.includes("SCHOOL")) return "SCHOOL";
  if (upper.includes("FOREST") || upper.includes("PROTECTED")) {
    return "PROTECTED_FOREST";
  }
  if (upper.includes("ROAD")) return "ROAD";
  if (upper.includes("INDUSTRIAL") || upper.includes("INFRA")) {
    return "INFRASTRUCTURE";
  }
  return "SETTLEMENT";
}

function approxPolygonAreaHa(ring: LatLon[]): number {
  if (ring.length < 3) return 0;
  const center = centroidOfRing(ring);
  const latFactor = 111320;
  const lonFactor = 111320 * Math.cos((center[0] * Math.PI) / 180);
  let area = 0;
  for (let i = 0; i < ring.length - 1; i++) {
    const x1 = ring[i][1] * lonFactor;
    const y1 = ring[i][0] * latFactor;
    const x2 = ring[i + 1][1] * lonFactor;
    const y2 = ring[i + 1][0] * latFactor;
    area += x1 * y2 - x2 * y1;
  }
  return Math.max(1, Math.round(Math.abs(area) / 2 / 10000));
}

function mapBackendIncident(
  raw: RawBackendIncident,
  weatherByLocation: Record<string, WeatherCondition>
): FireIncident {
  const mockMatch = MOCK_INCIDENTS.find((m) => m.id === raw.id);
  const ring = geoJsonToLatLonRing(raw.observed_geometry);
  const centroid = centroidOfRing(ring);
  const inferred = inferRegionFromCentroid(centroid);

  const areaHa = Math.max(1, Math.round((raw.observed_area_m2 || 10000) / 10000));
  const priority: ThreatLevel =
    raw.current_state === "ZONE_THREATENED"
      ? "CRITICAL"
      : raw.current_state === "ESCALATED"
        ? "HIGH"
        : mockMatch?.priority ?? "MODERATE";

  if (!weatherByLocation[raw.id]) {
    weatherByLocation[raw.id] = {
      ...(MOCK_WEATHER_BY_LOCATION[raw.id] ?? MOCK_WEATHER_BY_LOCATION.ALL_NORTH),
      locationId: raw.id,
      locationName: `${inferred.wilaya} Sector (${raw.id})`,
      latitude: centroid[0],
      longitude: centroid[1],
    };
  }

  return {
    id: raw.id,
    title: mockMatch?.title ?? `${inferred.wilaya} Wildfire Front`,
    regionId: mockMatch?.regionId ?? inferred.regionId,
    wilaya: mockMatch?.wilaya ?? inferred.wilaya,
    commune: mockMatch?.commune ?? inferred.wilaya,
    centroid,
    detectedAt: raw.observed_at,
    updatedAt: raw.updated_at,
    confidencePct: mockMatch?.confidencePct ?? 90,
    frpMw: mockMatch?.frpMw ?? null,
    status: mapStateToStatus(raw.current_state),
    priority,
    provenance: raw.provenance,
    observedPerimeter: ring.length >= 3 ? ring : mockMatch?.observedPerimeter ?? [],
    observedAreaHa: areaHa,
    spreadRateMMin: mockMatch?.spreadRateMMin ?? 2.8,
    elevationM: mockMatch?.elevationM ?? 520,
    slopeDeg: mockMatch?.slopeDeg ?? 18.0,
    aspectDeg: mockMatch?.aspectDeg ?? 120,
    fuelModel: mockMatch?.fuelModel ?? "Mediterranean Oak & Maquis",
    drynessIndex: mockMatch?.drynessIndex ?? 0.78,
    source: `${raw.source} (FastAPI SQLite)`,
    operatorVerifiedBy: mockMatch?.operatorVerifiedBy,
    notes:
      mockMatch?.notes ??
      `Live backend incident record (${raw.current_state}). Geometry stored in SQLite and evaluated via Shapely/PyProj.`,
    isSimulated: raw.provenance !== "OBSERVED",
  };
}

function buildScenarioForecastsFromProjections(
  incident: FireIncident,
  projections: RawBackendProjection[]
): Record<ForecastScenario, FireForecast> {
  const fallback = MOCK_FORECASTS[incident.id];
  const result = {} as Record<ForecastScenario, FireForecast>;

  for (const scenario of ["OPTIMISTIC", "BASELINE", "PESSIMISTIC"] as const) {
    const matching = projections.filter((p) => p.scenario === scenario);
    if (matching.length === 0 && fallback?.[scenario]) {
      result[scenario] = fallback[scenario];
      continue;
    }

    const horizons = {} as Record<ForecastHorizon, FireForecastHorizon>;
    for (const h of [1, 3, 6] as const) {
      const targetMinutes = h * 60;
      const proj =
        matching.find((p) => p.horizon_minutes === targetMinutes) ??
        matching[matching.length - 1];

      if (!proj) {
        if (fallback?.[scenario]?.horizons[h]) {
          horizons[h] = fallback[scenario].horizons[h];
        } else {
          horizons[h] = {
            horizonHours: h,
            predictedPerimeter: incident.observedPerimeter,
            uncertaintyOuterPerimeter: incident.observedPerimeter,
            predictedAreaHa: incident.observedAreaHa,
            uncertaintyPlusMinusHa: Math.round(incident.observedAreaHa * 0.2),
            estimatedRateOfSpreadMMin: incident.spreadRateMMin,
            headFireDistanceM: h * 200,
            confidencePct: h === 1 ? 82 : h === 3 ? 68 : 52,
            provenance: "SIMULATED",
          };
        }
        continue;
      }

      const ring = geoJsonToLatLonRing(proj.geometry);
      const areaHa = approxPolygonAreaHa(ring);
      const uncertaintyFactor = h === 1 ? 0.16 : h === 3 ? 0.24 : 0.34;
      horizons[h] = {
        horizonHours: h,
        predictedPerimeter: ring,
        uncertaintyOuterPerimeter: ring,
        predictedAreaHa: areaHa,
        uncertaintyPlusMinusHa: Math.round(areaHa * uncertaintyFactor),
        estimatedRateOfSpreadMMin: Number(
          (
            incident.spreadRateMMin *
            (scenario === "OPTIMISTIC" ? 0.7 : scenario === "PESSIMISTIC" ? 1.35 : 1.0)
          ).toFixed(2)
        ),
        headFireDistanceM: Math.round(
          Math.max(150, Math.sqrt(areaHa * 10000) * 0.65)
        ),
        confidencePct: h === 1 ? 82 : h === 3 ? 68 : 52,
        provenance: "SIMULATED",
      };
    }

    const sample = matching[0];
    result[scenario] = {
      incidentId: incident.id,
      runId: sample?.run_id ?? `SIM-${incident.id}-${scenario}`,
      scenario,
      generatedAt: sample?.timestamp ?? new Date().toISOString(),
      modelVersion: "Eclipsa-P2-GridAnisotropic v0.1 (Live Backend)",
      provenance: "SIMULATED",
      uncertaintySummary:
        String(
          (sample?.uncertainty as { statement?: string })?.statement ??
            "Directional planning MVP from FastAPI propagation engine; not a verified burned area."
        ),
      environmentalInputs: {
        windSpeedKmh:
          Number((sample?.weather_inputs as { wind_speed_kmh?: number })?.wind_speed_kmh) ||
          (MOCK_WEATHER_BY_LOCATION[incident.id]?.windSpeedKmh ?? 32),
        windDirectionFromDeg:
          Number(
            (sample?.weather_inputs as { wind_direction_from_deg?: number })
              ?.wind_direction_from_deg
          ) ||
          (MOCK_WEATHER_BY_LOCATION[incident.id]?.windDirectionFromDeg ?? 285),
        temperatureC:
          Number((sample?.weather_inputs as { temperature_c?: number })?.temperature_c) ||
          (MOCK_WEATHER_BY_LOCATION[incident.id]?.temperatureC ?? 29),
        relativeHumidityPct:
          Number(
            (sample?.weather_inputs as { relative_humidity_pct?: number })
              ?.relative_humidity_pct
          ) ||
          (MOCK_WEATHER_BY_LOCATION[incident.id]?.relativeHumidityPct ?? 24),
        precipitationMm: 0,
        slopeDeg: incident.slopeDeg,
        aspectDeg: incident.aspectDeg,
        fuelType: String(
          (sample?.fuel_assumptions as { default_fuel?: string })?.default_fuel ??
            incident.fuelModel
        ),
        drynessIndex: incident.drynessIndex,
      },
      horizons,
      isSimulated: true,
    };
  }

  return result;
}

/**
 * Settings-view counters from the P3 metrics. "Active" is counted from the alert list
 * (every alert, lifecycle ACTIVE); "Critical" is the P3 count of unresolved CRITICAL alerts.
 */
function toAlertMetricsSummary(
  raw: RawBackendAlertMetrics,
  alerts: RawBackendAlert[]
): AlertMetricsSummary {
  return {
    total_alerts: raw.total_generated_alerts,
    active_alerts: alerts.filter((a) => a.lifecycle === "ACTIVE").length,
    acknowledged_alerts: raw.total_acknowledged_alerts,
    critical_alerts: raw.total_unresolved_critical_alerts,
    suppressed_count: raw.total_suppressed_repetitions,
  };
}

/**
 * Primary telemetry loader connected to the Eclipsa P2/P3 FastAPI backend.
 */
export async function loadCommandTelemetry(): Promise<TelemetryBundle> {
  try {
    const health = await fetchJsonWithTimeout<{ status: string }>("/health");
    const [rawIncidents, rawZones, rawAlerts, rawConfig, rawMetrics] =
      await Promise.all([
        fetchJsonWithTimeout<RawBackendIncident[]>("/api/v1/incidents"),
        fetchJsonWithTimeout<RawBackendZone[]>("/api/v1/zones"),
        fetchJsonWithTimeout<RawBackendAlert[]>("/api/v1/alerts"),
        fetchJsonWithTimeout<BackendConfig>("/api/v1/config"),
        fetchJsonWithTimeout<RawBackendAlertMetrics>("/api/v1/alerts/metrics"),
      ]);
    const alertMetrics = toAlertMetricsSummary(rawMetrics, rawAlerts);

    const weatherByLocation: Record<string, WeatherCondition> = {
      ...MOCK_WEATHER_BY_LOCATION,
    };

    const mappedProtectedAreas: ProtectedArea[] =
      rawZones.length > 0
        ? rawZones.map((z) => {
            const ring = geoJsonToLatLonRing(z.geometry);
            const centroid = centroidOfRing(ring);
            const inferred = inferRegionFromCentroid(centroid);
            return {
              id: z.id,
              name: z.name,
              designation: z.category.replace("_", " "),
              regionId: inferred.regionId,
              wilaya: inferred.wilaya,
              areaHa: approxPolygonAreaHa(ring),
              priority: mapSeverityToThreat(z.criticality),
              polygon: ring,
              ecosystems: `Source: ${z.source}`,
              activeThreatIncidentId: null,
            };
          })
        : MOCK_PROTECTED_AREAS;

    if (rawIncidents.length > 0) {
      const incidents = rawIncidents.map((inc) =>
        mapBackendIncident(inc, weatherByLocation)
      );

      // Fetch real projections & threats per backend incident in parallel
      const [projectionLists, threatLists] = await Promise.all([
        Promise.all(
          incidents.map((inc) =>
            fetchJsonWithTimeout<RawBackendProjection[]>(
              `/api/v1/simulations/${encodeURIComponent(inc.id)}/projections?milestones_only=true`
            ).catch(() => [])
          )
        ),
        Promise.all(
          incidents.map((inc) =>
            fetchJsonWithTimeout<RawBackendThreat[]>(
              `/api/v1/threats/${encodeURIComponent(inc.id)}`
            ).catch(() => [])
          )
        ),
      ]);

      const forecasts: Record<string, Record<ForecastScenario, FireForecast>> =
        {};
      incidents.forEach((inc, idx) => {
        forecasts[inc.id] = buildScenarioForecastsFromProjections(
          inc,
          projectionLists[idx] ?? []
        );
      });

      const backendAssets: GeographicAsset[] = [];
      threatLists.forEach((threats, idx) => {
        const inc = incidents[idx];
        // Show BASELINE scenario rows as primary threat rows (deduplicated per zone)
        const baselineThreats = threats.filter(
          (t) => t.scenario === "BASELINE"
        );
        const rows = baselineThreats.length > 0 ? baselineThreats : threats;
        for (const t of rows) {
          const zone = rawZones.find((z) => z.id === t.protected_zone_id);
          if (!zone) continue;
          const ring = geoJsonToLatLonRing(zone.geometry);
          const center = centroidOfRing(ring);
          const inferred = inferRegionFromCentroid(center);
          const distM = Math.round(
            haversineKm(
              inc.centroid[0],
              inc.centroid[1],
              center[0],
              center[1]
            ) * 1000
          );
          const etiMin = t.eti_minutes;
          const horizon: ForecastHorizon =
            etiMin !== null && etiMin <= 60
              ? 1
              : etiMin !== null && etiMin <= 180
                ? 3
                : 6;

          backendAssets.push({
            id: `${t.incident_id}-${t.protected_zone_id}`,
            name: zone.name,
            category: mapZoneCategoryToAsset(zone.category),
            regionId: inferred.regionId,
            wilaya: inferred.wilaya,
            coordinates: center,
            polygon: ring,
            populationEstimate: zone.population_estimate ?? undefined,
            linkedIncidentId: t.incident_id,
            distanceFromPredictedPerimeterM: t.intersects_observed ? 0 : distM,
            estimatedTimeToImpactMin: etiMin,
            threatLevel: mapSeverityToThreat(t.threat_level),
            forecastHorizon: horizon,
            classificationReason: t.explanation,
            criticality: mapSeverityToThreat(t.criticality),
            isSimulated: true,
          });
        }
      });

      const mappedAlerts: AlertEvent[] =
        rawAlerts.length > 0
          ? rawAlerts.map((a) => {
              const inc = incidents.find((i) => i.id === a.incident_id);
              return {
                id: a.id,
                incidentId: a.incident_id,
                category:
                  a.alert_type === "ZONE_THREATENED"
                    ? "SETTLEMENT_EXPOSED"
                    : a.alert_type === "ESCALATED"
                      ? "THREAT_CHANGED"
                      : "INCIDENT_CREATED",
                title: `${a.alert_type.replace("_", " ")} • ${a.incident_id}${a.protected_zone_id ? ` (${a.protected_zone_id})` : ""}`,
                description: a.explanation,
                severity: mapSeverityToThreat(a.severity),
                timestamp: a.updated_at || a.created_at,
                acknowledged: Boolean(a.acknowledged),
                acknowledgedBy: a.acknowledged_by ?? undefined,
                regionId: inc?.regionId ?? "ALL_NORTH",
                score: a.score,
                isSimulated: true,
              };
            })
          : MOCK_ALERTS;

      return {
        connectionStatus: health.status === "ok" ? "LIVE" : "DELAYED",
        dataSource: "BACKEND_API",
        backendReachable: true,
        backendIncidentCount: rawIncidents.length,
        backendZoneCount: rawZones.length,
        lastSyncAt: new Date().toISOString(),
        regions: ALGERIA_REGIONS,
        incidents,
        detections: MOCK_SATELLITE_DETECTIONS,
        weatherByLocation,
        forecasts,
        assets:
          backendAssets.length > 0 ? backendAssets : MOCK_THREATENED_ASSETS,
        protectedAreas: mappedProtectedAreas,
        forestZones: MOCK_FOREST_ZONES,
        roadsInfrastructure: MOCK_ROADS_INFRASTRUCTURE,
        alerts: mappedAlerts,
        historicalMonthly: MOCK_HISTORICAL_MONTHLY,
        regionalComparison: MOCK_REGIONAL_COMPARISON,
        backendConfig: rawConfig,
        alertMetrics,
        backendHealthNote: `Linked to FastAPI (${rawIncidents.length} incidents, ${rawZones.length} zones, ${rawAlerts.length} alerts in SQLite)`,
      };
    }

    return {
      connectionStatus: health.status === "ok" ? "LIVE" : "DELAYED",
      dataSource: "SIMULATED_DEMO",
      backendReachable: true,
      backendIncidentCount: 0,
      backendZoneCount: rawZones.length,
      lastSyncAt: new Date().toISOString(),
      regions: ALGERIA_REGIONS,
      incidents: MOCK_INCIDENTS,
      detections: MOCK_SATELLITE_DETECTIONS,
      weatherByLocation,
      forecasts: MOCK_FORECASTS,
      assets: MOCK_THREATENED_ASSETS,
      protectedAreas: mappedProtectedAreas,
      forestZones: MOCK_FOREST_ZONES,
      roadsInfrastructure: MOCK_ROADS_INFRASTRUCTURE,
      alerts: MOCK_ALERTS,
      historicalMonthly: MOCK_HISTORICAL_MONTHLY,
      regionalComparison: MOCK_REGIONAL_COMPARISON,
      backendConfig: rawConfig,
      alertMetrics,
      backendHealthNote: `Backend online (${rawZones.length} zones, 0 incidents in SQLite) — click "Seed Backend DB" to populate real incidents & simulations.`,
    };
  } catch (err) {
    return {
      connectionStatus: "OFFLINE",
      dataSource: "SIMULATED_DEMO",
      backendReachable: false,
      backendIncidentCount: 0,
      backendZoneCount: 0,
      lastSyncAt: DEMO_REFERENCE_TIME,
      regions: ALGERIA_REGIONS,
      incidents: MOCK_INCIDENTS,
      detections: MOCK_SATELLITE_DETECTIONS,
      weatherByLocation: MOCK_WEATHER_BY_LOCATION,
      forecasts: MOCK_FORECASTS,
      assets: MOCK_THREATENED_ASSETS,
      protectedAreas: MOCK_PROTECTED_AREAS,
      forestZones: MOCK_FOREST_ZONES,
      roadsInfrastructure: MOCK_ROADS_INFRASTRUCTURE,
      alerts: MOCK_ALERTS,
      historicalMonthly: MOCK_HISTORICAL_MONTHLY,
      regionalComparison: MOCK_REGIONAL_COMPARISON,
      backendConfig: null,
      alertMetrics: null,
      backendHealthNote: `FastAPI backend offline (${err instanceof Error ? err.message : "unreachable"}). Start with .venv/bin/p2p3 serve.`,
    };
  }
}

export const ForestGuardIntegrations = {
  apiBaseUrl: API_BASE_URL,

  /**
   * Seed Northern Algeria zones, incidents, real grid simulations, threat ETI assessments,
   * and alert evaluations into the live FastAPI SQLite database.
   */
  async seedAlgeriaScenarioToBackend(): Promise<{
    incidentsCreated: number;
    zonesCreated: number;
    simulationsRun: number;
  }> {
    let zonesCreated = 0;
    let incidentsCreated = 0;
    let simulationsRun = 0;

    // 1. Seed protected areas & key settlements/hospitals/schools as protected_zones
    const zonePayloads = [
      ...MOCK_PROTECTED_AREAS.map((pa) => ({
        zone: {
          id: pa.id,
          name: pa.name,
          category: "FOREST",
          geometry: latLonRingToGeoJson(pa.polygon),
          criticality: pa.priority === "LOW" ? "INFO" : pa.priority === "MODERATE" ? "WARNING" : pa.priority,
          population_estimate: null,
          source: "seed-algeria-protected",
        },
        point_buffer_m: null,
      })),
      ...MOCK_THREATENED_ASSETS.filter(
        (a) => a.category !== "PROTECTED_FOREST"
      )
        .slice(0, 6)
        .map((a) => ({
          zone: {
            id: a.id,
            name: a.name,
            category: a.category,
            geometry: {
              type: "Point",
              coordinates: [a.coordinates[1], a.coordinates[0]],
            },
            criticality:
              a.criticality === "LOW"
                ? "INFO"
                : a.criticality === "MODERATE"
                  ? "WARNING"
                  : a.criticality,
            population_estimate: a.populationEstimate ?? null,
            source: "seed-algeria-assets",
          },
          point_buffer_m: 650,
        })),
    ];

    for (const payload of zonePayloads) {
      try {
        await fetchJsonWithTimeout("/api/v1/zones", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        zonesCreated++;
      } catch {
        // Already exists
      }
    }

    // 2. Seed Northern Algeria active incidents + run real propagation + threat assessment + alerts
    for (const inc of MOCK_INCIDENTS.slice(0, 4)) {
      try {
        await fetchJsonWithTimeout("/api/v1/incidents", {
          method: "POST",
          body: JSON.stringify({
            id: inc.id,
            observed_geometry: latLonRingToGeoJson(inc.observedPerimeter),
            observed_at: inc.detectedAt,
            source: inc.source,
            provenance: "OBSERVED",
          }),
        });
        incidentsCreated++;
      } catch {
        // Incident already exists
      }

      const w = MOCK_WEATHER_BY_LOCATION[inc.id] ?? MOCK_WEATHER_BY_LOCATION.ALL_NORTH;
      try {
        await fetchJsonWithTimeout("/api/v1/simulations", {
          method: "POST",
          body: JSON.stringify({
            incident_id: inc.id,
            weather: [
              {
                latitude: inc.centroid[0],
                longitude: inc.centroid[1],
                timestamp: inc.updatedAt,
                wind_speed_kmh: w.windSpeedKmh,
                wind_direction_from_deg: w.windDirectionFromDeg,
                wind_gusts_kmh: w.windGustsKmh,
                temperature_c: w.temperatureC,
                relative_humidity_pct: w.relativeHumidityPct,
                precipitation_mm: w.precipitationMm,
                source: "algeria-telemetry-seed",
                classification: "SYNTHETIC",
              },
            ],
            terrain: [
              {
                latitude: inc.centroid[0],
                longitude: inc.centroid[1],
                elevation_m: inc.elevationM,
                slope_deg: inc.slopeDeg,
                aspect_deg: inc.aspectDeg,
                source: "algeria-dem-seed",
                sampled_at: inc.updatedAt,
              },
            ],
            default_fuel: inc.fuelModel.toUpperCase().includes("CEDAR") || inc.fuelModel.toUpperCase().includes("OAK")
              ? "FOREST"
              : "SHRUBLAND",
            dryness_index: inc.drynessIndex,
            scenarios: ["OPTIMISTIC", "BASELINE", "PESSIMISTIC"],
            hypothetical_base_ros_m_min: inc.spreadRateMMin,
          }),
        }, SIMULATION_TIMEOUT_MS);
        simulationsRun++;
      } catch {
        // ignore
      }

      try {
        await fetchJsonWithTimeout(
          `/api/v1/threats/${encodeURIComponent(inc.id)}/assess`,
          { method: "POST" }
        );
      } catch {
        // ignore
      }

      try {
        await fetchJsonWithTimeout(
          `/api/v1/incidents/${encodeURIComponent(inc.id)}/assess-state`,
          {
            method: "POST",
            body: JSON.stringify({
              timestamp: inc.updatedAt,
              frp_mw: inc.frpMw ?? 95,
              footprint_area_m2: inc.observedAreaHa * 10000,
              spread_rate_m_min: inc.spreadRateMMin,
              dangerous_wind_kmh: w.windSpeedKmh,
              minimum_eti_minutes: inc.id === "INC-DZ-2601" ? 45 : 120,
              threatened_zone_ids: inc.id === "INC-DZ-2601" ? ["GF-01", "AST-01"] : [],
              source: "operator",
            }),
          }
        );
      } catch {
        // ignore
      }
    }

    return { incidentsCreated, zonesCreated, simulationsRun };
  },

  async createIncidentAndAnalyze(input: {
    id: string;
    latitude: number;
    longitude: number;
    fuel: string;
    windSpeedKmh: number;
    windDirectionFromDeg: number;
  }): Promise<void> {
    const dLat = 0.0045;
    const dLon = 0.0055;
    const nowIso = new Date().toISOString();
    const polygon = {
      type: "Polygon",
      coordinates: [
        [
          [input.longitude - dLon, input.latitude - dLat],
          [input.longitude + dLon, input.latitude - dLat],
          [input.longitude + dLon, input.latitude + dLat],
          [input.longitude - dLon, input.latitude + dLat],
          [input.longitude - dLon, input.latitude - dLat],
        ],
      ],
    };

    await fetchJsonWithTimeout("/api/v1/incidents", {
      method: "POST",
      body: JSON.stringify({
        id: input.id,
        observed_geometry: polygon,
        observed_at: nowIso,
        source: "operator-command-ui",
        provenance: "OBSERVED",
      }),
    });

    await fetchJsonWithTimeout("/api/v1/simulations", {
      method: "POST",
      body: JSON.stringify({
        incident_id: input.id,
        weather: [
          {
            latitude: input.latitude,
            longitude: input.longitude,
            timestamp: nowIso,
            wind_speed_kmh: input.windSpeedKmh,
            wind_direction_from_deg: input.windDirectionFromDeg,
            wind_gusts_kmh: Math.round(input.windSpeedKmh * 1.3),
            temperature_c: 30,
            relative_humidity_pct: 22,
            precipitation_mm: 0,
            source: "operator-simulation-input",
            classification: "SYNTHETIC",
          },
        ],
        default_fuel: input.fuel,
        dryness_index: 0.8,
        scenarios: ["OPTIMISTIC", "BASELINE", "PESSIMISTIC"],
      }),
    }, SIMULATION_TIMEOUT_MS);

    await fetchJsonWithTimeout(
      `/api/v1/threats/${encodeURIComponent(input.id)}/assess`,
      { method: "POST" }
    );

    await fetchJsonWithTimeout(
      `/api/v1/incidents/${encodeURIComponent(input.id)}/assess-state`,
      {
        method: "POST",
        body: JSON.stringify({
          timestamp: nowIso,
          frp_mw: 120,
          footprint_area_m2: 95000,
          spread_rate_m_min: 3.1,
          dangerous_wind_kmh: input.windSpeedKmh,
          source: "operator-command-ui",
        }),
      }
    );
  },

  async runSpreadSimulation(
    incident: FireIncident,
    weather: WeatherCondition,
    scenarios: ForecastScenario[] = ["OPTIMISTIC", "BASELINE", "PESSIMISTIC"]
  ) {
    const fuel = incident.fuelModel.toUpperCase().includes("CEDAR") ||
      incident.fuelModel.toUpperCase().includes("OAK")
      ? "FOREST"
      : "SHRUBLAND";

    const simRes = await fetchJsonWithTimeout("/api/v1/simulations", {
      method: "POST",
      body: JSON.stringify({
        incident_id: incident.id,
        weather: [
          {
            latitude: incident.centroid[0],
            longitude: incident.centroid[1],
            timestamp: new Date().toISOString(),
            wind_speed_kmh: weather.windSpeedKmh,
            wind_direction_from_deg: weather.windDirectionFromDeg,
            wind_gusts_kmh: weather.windGustsKmh,
            temperature_c: weather.temperatureC,
            relative_humidity_pct: weather.relativeHumidityPct,
            precipitation_mm: weather.precipitationMm,
            source: "frontend-spread-trigger",
            classification: "SYNTHETIC",
          },
        ],
        terrain: [
          {
            latitude: incident.centroid[0],
            longitude: incident.centroid[1],
            elevation_m: incident.elevationM,
            slope_deg: incident.slopeDeg,
            aspect_deg: incident.aspectDeg,
            source: "frontend-dem",
            sampled_at: new Date().toISOString(),
          },
        ],
        default_fuel: fuel,
        dryness_index: incident.drynessIndex,
        scenarios,
        hypothetical_base_ros_m_min: incident.spreadRateMMin,
      }),
    }, SIMULATION_TIMEOUT_MS);

    await fetchJsonWithTimeout(
      `/api/v1/threats/${encodeURIComponent(incident.id)}/assess`,
      { method: "POST" }
    ).catch(() => null);

    return simRes;
  },

  async assessIncidentSnapshot(
    incident: FireIncident,
    stateType: "CONFIRMED" | "CONTAINED"
  ) {
    return fetchJsonWithTimeout(
      `/api/v1/incidents/${encodeURIComponent(incident.id)}/assess-state`,
      {
        method: "POST",
        body: JSON.stringify({
          timestamp: new Date().toISOString(),
          frp_mw: stateType === "CONTAINED" ? 12 : (incident.frpMw ?? 160),
          footprint_area_m2: incident.observedAreaHa * 10000,
          spread_rate_m_min:
            stateType === "CONTAINED" ? 0.2 : incident.spreadRateMMin,
          dangerous_wind_kmh: stateType === "CONTAINED" ? 15 : 45,
          source: "operator-command-ui",
        }),
      }
    );
  },

  async acknowledgeAlert(alertId: string, operator: string): Promise<boolean> {
    try {
      await fetchJsonWithTimeout(
        `/api/v1/alerts/${encodeURIComponent(alertId)}/acknowledge`,
        {
          method: "POST",
          body: JSON.stringify({ operator }),
        }
      );
      return true;
    } catch {
      return false;
    }
  },

  async resolveAlert(alertId: string): Promise<boolean> {
    try {
      await fetchJsonWithTimeout(
        `/api/v1/alerts/${encodeURIComponent(alertId)}/resolve`,
        { method: "POST" }
      );
      return true;
    } catch {
      return false;
    }
  },

  async updateBackendConfig(patch: Record<string, unknown>) {
    return fetchJsonWithTimeout<BackendConfig>("/api/v1/config", {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
  },

  async fetchLiveWeatherForIncident(incidentId: string) {
    const at = new Date().toISOString();
    return fetchJsonWithTimeout<Array<Record<string, unknown>>>(
      `/api/v1/weather/incidents/${encodeURIComponent(incidentId)}?at=${encodeURIComponent(at)}&classification=FORECAST&radius_km=5`
    );
  },

  async fetchLiveTerrainForIncident(incidentId: string) {
    return fetchJsonWithTimeout<Record<string, unknown>>(
      `/api/v1/terrain/incidents/${encodeURIComponent(incidentId)}`
    );
  },
};
