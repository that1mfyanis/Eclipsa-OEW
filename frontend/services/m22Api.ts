// Audit 4F: M22 predictive medical response access (drone API, port 8001, proxied as /drone-api).
// Advisory offline simulation only: nothing is dispatched, and no real ambulance or hospital is contacted.

const M22_BASE = process.env.NEXT_PUBLIC_DRONE_API_URL ?? "/drone-api";

/** A field M22 reports with its verification status (never filled in when missing). */
export interface M22Field<T> {
  value: T | null;
  status: string;
  source: string | null;
  as_of: string | null;
}

export interface M22Hospital {
  hospital: {
    hospital_id: string;
    name: string;
    record_classification: string;
    source: string;
    lon: number;
    lat: number;
    facility_type: M22Field<string>;
    emergency_department: M22Field<boolean>;
    operational_status: M22Field<string>;
  };
  distance_to_perimeter_m: number | null;
  exposure_status: string;
  freshness: string;
  reasons: string[];
}

export interface M22Forecast {
  status: string;
  reasons?: string[];
  forecast_id?: string;
  revision_id?: string;
  provider?: string;
  basis_time?: string;
  horizon_end?: string;
  input_quality?: string;
  data_classification?: string;
}

export interface M22IncidentHospitals {
  incident_id: string;
  as_of: string;
  incident_flags: string[];
  forecast: M22Forecast;
  notes: string[];
  search_radius_m: number;
  hospital_dataset: { classification: string; records: number; used: number; note: string };
  hospitals: M22Hospital[];
  disclaimer: string;
}

export interface M22RankedOption {
  rank: number;
  option_id: string;
  direction: string;
  hospital_id: string | null;
  staging_id: string | null;
  classification: string;
  route_status: string;
  destination_status: string;
  duration_s: number | null;
  distance_m: number | null;
  verified: string[];
  explanation?: string | string[];
}

export interface M22Assessment {
  assessment_id: string;
  revision: number;
  incident_id: string;
  as_of: string;
  status: string;
  direction_status: Record<string, string>;
  human_assessment_required: boolean;
  missing_information: string[];
  stale_information: string[];
  data_classification: string;
  forecast: M22Forecast;
  hospitals: M22Hospital[];
  staging_status: string;
  staging_candidates: { staging_id: string; status: string }[];
  dispatch_ranking: M22RankedOption[];
  transport_ranking: M22RankedOption[];
  disclaimer: string;
}

async function m22Fetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${M22_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: unknown; error?: { message?: string } };
      msg = body.error?.message ?? (typeof body.detail === "string" ? body.detail : msg);
    } catch {
      // keep the status
    }
    throw new Error(msg);
  }
  return (await res.json()) as T;
}

export const M22Api = {
  incidentHospitals: (incidentId: string) =>
    m22Fetch<M22IncidentHospitals>(`/api/v1/incidents/${encodeURIComponent(incidentId)}/medical-response/hospitals`),
  createAssessment: (incidentId: string) =>
    m22Fetch<M22Assessment>("/api/v1/medical-response/assessments", {
      method: "POST",
      body: JSON.stringify({ incident_id: incidentId }),
    }),
};

/** The M22 demonstration incident: its roads and hospitals are SYNTHETIC (m22-synthetic-demo-world). */
export const M22_DEMO_INCIDENT = "M22-SYN-FIRE-01";

const EXPOSURE_LABELS: Record<string, string> = {
  OBSERVED_EXPOSED: "dans le feu observé",
  FORECAST_EXPOSED: "atteint par la prévision",
  ENVELOPE_EXPOSED: "dans l'enveloppe d'incertitude",
  NOT_EXPOSED_IN_MODELED_FORECAST: "non atteint dans la prévision",
  NOT_EXPOSED: "non exposé",
  UNKNOWN: "inconnu",
};

export function m22ExposureLabel(status: string): string {
  return EXPOSURE_LABELS[status] ?? status.replaceAll("_", " ").toLowerCase();
}

export function m22Words(code: string): string {
  return code.replaceAll("_", " ").toLowerCase();
}
