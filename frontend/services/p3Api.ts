// Audit 4B: P2/P3 (port 8000, proxied as /backend) — incidents, protected zones, threats and the
// P3 alerts. P3 only records alerts and logs notifications as SIMULATED: nothing is sent anywhere.

const P3_API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "/backend";

export type P3Severity = "INFO" | "WARNING" | "HIGH" | "CRITICAL";
export type P3AlertType = "NEW" | "ESCALATED" | "ZONE_THREATENED";

export interface P3Geometry {
  type: string;
  coordinates: unknown;
}

export interface P3Alert {
  id: string;
  incident_id: string;
  alert_type: P3AlertType;
  protected_zone_id: string | null;
  severity: P3Severity;
  state: string;
  lifecycle: "ACTIVE" | "RESOLVED";
  score: number;
  factors: Record<string, number>;
  explanation: string;
  triggering_measurements: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  last_notification_at: string | null;
  resolved_at: string | null;
  acknowledged: boolean;
  acknowledged_by: string | null;
  acknowledged_at: string | null;
  /** Unchanged repetitions P3 suppressed for this alert (absent on an older P2/P3). */
  suppressed_repetitions?: number;
  last_suppressed_at?: string | null;
}

export interface P3AlertEvent {
  id: number;
  alert_id: string;
  event_type: string;
  from_value: string | null;
  to_value: string | null;
  created_at: string;
}

export interface P3AlertMetrics {
  total_generated_alerts: number;
  total_suppressed_repetitions: number;
  total_escalation_bypasses: number;
  total_acknowledged_alerts: number;
  total_unresolved_critical_alerts: number;
  average_time_to_acknowledgement_seconds: number | null;
}

export interface P3Zone {
  id: string;
  name: string;
  category: string;
  geometry: P3Geometry;
  criticality: P3Severity;
  population_estimate: number | null;
  source: string;
}

export interface P3Incident {
  id: string;
  observed_geometry: P3Geometry;
  observed_at: string;
  source: string;
  provenance: string;
  current_state: string;
  created_at: string;
  updated_at: string;
  observed_area_m2: number;
}

export interface P3Threat {
  incident_id: string;
  protected_zone_id: string;
  scenario: "OPTIMISTIC" | "BASELINE" | "PESSIMISTIC";
  intersects_observed: number | boolean;
  eti_minutes: number | null;
  eti_status: "IMPACT" | "OUTSIDE_HORIZON";
  threat_level: P3Severity;
  criticality: P3Severity;
  explanation: string;
  assessed_at: string;
}

async function p3Fetch<T>(path: string, options?: RequestInit, timeoutMs = 10000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${P3_API_BASE}${path}`, {
      ...options,
      signal: controller.signal,
      headers: { "Content-Type": "application/json", ...(options?.headers ?? {}) },
    });
    if (!res.ok) {
      let msg = `HTTP ${res.status} on ${path}`;
      try {
        const body = (await res.json()) as { detail?: string };
        msg = body.detail || msg;
      } catch {
        // keep the status message
      }
      throw new Error(msg);
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export const P3Api = {
  listAlerts: () => p3Fetch<P3Alert[]>("/api/v1/alerts"),
  alertMetrics: () => p3Fetch<P3AlertMetrics>("/api/v1/alerts/metrics"),
  alertHistory: (alertId: string) =>
    p3Fetch<P3AlertEvent[]>(`/api/v1/alerts/${encodeURIComponent(alertId)}/history`),
  acknowledgeAlert: (alertId: string, operator: string) =>
    p3Fetch<P3Alert>(`/api/v1/alerts/${encodeURIComponent(alertId)}/acknowledge`, {
      method: "POST",
      body: JSON.stringify({ operator }),
    }),
  listZones: () => p3Fetch<P3Zone[]>("/api/v1/zones"),
  listIncidents: () => p3Fetch<P3Incident[]>("/api/v1/incidents"),
  latestThreats: (incidentId: string) =>
    p3Fetch<P3Threat[]>(`/api/v1/threats/${encodeURIComponent(incidentId)}`),
  /** Audit 4G/7: P2's latest spread projections for an incident (SIMULATED perimeters per scenario and horizon). */
  projections: (incidentId: string) =>
    p3Fetch<P2Projection[]>(`/api/v1/simulations/${encodeURIComponent(incidentId)}/projections`),
};

/** One record of GET /api/v1/simulations/{id}/projections (field names as P2 sends them). */
export interface P2Projection {
  id: number;
  run_id: string;
  incident_id: string;
  scenario: "BASELINE" | "OPTIMISTIC" | "PESSIMISTIC" | string;
  timestamp: string;
  horizon_minutes: number;
  provenance: string;
  geometry: P3Geometry;
}

/** The outer ring of each polygon part, as [lat, lon] pairs (GeoJSON is [lon, lat]). */
export function geometryRingsLatLon(geometry: P3Geometry): [number, number][][] {
  const ring = (r: unknown): [number, number][] =>
    Array.isArray(r) ? r.map((p) => [Number((p as number[])[1]), Number((p as number[])[0])]) : [];
  if (geometry.type === "Polygon" && Array.isArray(geometry.coordinates)) {
    return [ring((geometry.coordinates as unknown[])[0])];
  }
  if (geometry.type === "MultiPolygon" && Array.isArray(geometry.coordinates)) {
    return (geometry.coordinates as unknown[]).map((poly) => ring((poly as unknown[])[0]));
  }
  return [];
}

export const P3_ALERT_TYPE_LABELS: Record<P3AlertType, string> = {
  NEW: "Nouvel incident",
  ESCALATED: "Aggravation",
  ZONE_THREATENED: "Zone menacée",
};

export const P3_SEVERITY_LABELS: Record<P3Severity, string> = {
  INFO: "INFO",
  WARNING: "VIGILANCE",
  HIGH: "ÉLEVÉE",
  CRITICAL: "CRITIQUE",
};

const P3_EVENT_LABELS: Record<string, string> = {
  CREATED: "Créée",
  RENOTIFIED: "Renotifiée (après le délai de répétition)",
  ESCALATION_BYPASS: "Aggravation : notifiée sans attendre",
  INHIBITED_BY_HIGHER_PRIORITY: "Remplacée par une alerte plus grave",
  ACKNOWLEDGED: "Acquittée",
  RESOLVED: "Résolue",
  ACTIVE: "Rouverte",
};

export function p3EventLabel(eventType: string): string {
  return P3_EVENT_LABELS[eventType] ?? eventType;
}

const P3_SCENARIO_LABELS: Record<P3Threat["scenario"], string> = {
  OPTIMISTIC: "optimiste",
  BASELINE: "central",
  PESSIMISTIC: "pessimiste",
};

export function p3ScenarioLabel(scenario: P3Threat["scenario"]): string {
  return P3_SCENARIO_LABELS[scenario] ?? scenario;
}

const P3_CATEGORY_LABELS: Record<string, string> = {
  FOREST_RESERVE: "Réserve forestière",
  HOSPITAL: "Hôpital et commune",
};

export function p3CategoryLabel(category: string): string {
  return P3_CATEGORY_LABELS[category] ?? category;
}

/** Over all incidents: each zone's earliest P2 impact, and which zones P2 assessed at all. */
export function p3ZoneImpacts(threats: Record<string, P3Threat[]>): {
  impact: Record<string, P3Threat>;
  evaluated: Set<string>;
} {
  const impact: Record<string, P3Threat> = {};
  const evaluated = new Set<string>();
  for (const list of Object.values(threats)) {
    for (const t of list) evaluated.add(t.protected_zone_id);
    for (const [zoneId, t] of Object.entries(earliestImpactByZone(list))) {
      const prev = impact[zoneId];
      if (!prev || (prev.eti_minutes ?? Infinity) > (t.eti_minutes ?? Infinity)) impact[zoneId] = t;
    }
  }
  return { impact, evaluated };
}

/** One line for a zone: its earliest P2 impact, or that none is expected or that it was not assessed. */
export function p3ZoneStatusText(zoneId: string, impacts: ReturnType<typeof p3ZoneImpacts>): string {
  const t = impacts.impact[zoneId];
  if (t) {
    const how = t.intersects_observed
      ? "l'emprise la recoupe déjà"
      : `scénario ${p3ScenarioLabel(t.scenario)}`;
    return `Menacée • ETI ${formatEtiMinutes(t.eti_minutes ?? 0)} (${how}) • ${t.incident_id}`;
  }
  return impacts.evaluated.has(zoneId) ? "Pas d'impact prévu sur 6 h (P2)" : "Non évaluée par P2";
}

/** Per zone, the earliest P2 impact of any scenario (how P3 picks a zone's threat), or null. */
export function earliestImpactByZone(threats: P3Threat[]): Record<string, P3Threat> {
  const out: Record<string, P3Threat> = {};
  for (const t of threats) {
    if (t.eti_status !== "IMPACT" || t.eti_minutes === null) continue;
    const prev = out[t.protected_zone_id];
    if (!prev || (prev.eti_minutes ?? Infinity) > t.eti_minutes) out[t.protected_zone_id] = t;
  }
  return out;
}

/** Everything the cockpit reads from P2/P3, refreshed together. */
export interface P3Snapshot {
  status: "loading" | "ok" | "offline";
  zones: P3Zone[];
  incidents: P3Incident[];
  /** Latest P2 threat assessment per incident id. */
  threats: Record<string, P3Threat[]>;
  alerts: P3Alert[];
  metrics: P3AlertMetrics | null;
  /** When P2/P3 last answered (browser clock, ISO). */
  checkedAt: string | null;
  error: string | null;
}

export const EMPTY_P3_SNAPSHOT: P3Snapshot = {
  status: "loading",
  zones: [],
  incidents: [],
  threats: {},
  alerts: [],
  metrics: null,
  checkedAt: null,
  error: null,
};

export function formatEtiMinutes(minutes: number): string {
  if (minutes < 60) return `${minutes} min`;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return m === 0 ? `${h} h` : `${h} h ${String(m).padStart(2, "0")} min`;
}

const P3_FACTOR_LABELS: Record<string, string> = {
  frp_increase: "hausse FRP",
  footprint_expansion: "extension de l'emprise",
  spread_rate: "vitesse de propagation",
  eti: "ETI",
  population_exposure: "population",
  zone_criticality: "criticité de la zone",
  dangerous_weather: "vent dangereux",
};

/** The non-zero parts of the P3 score, e.g. "ETI 30 + criticité de la zone 10". */
export function p3ScoreParts(factors: Record<string, number>): string {
  return Object.entries(factors)
    .filter(([, v]) => v > 0)
    .map(([k, v]) => `${P3_FACTOR_LABELS[k] ?? k} ${Math.round(v * 100) / 100}`)
    .join(" + ");
}
