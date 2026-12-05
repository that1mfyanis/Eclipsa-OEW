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
  coverage_fraction: number;
  covered_area_m2: number;
  target_area_m2: number;
  uncovered_area_m2: number;
  covered_geometry: { type: string; coordinates: unknown } | null;
  route: {
    route_id: string;
    depot_id: string;
    segments: DroneRouteSegment[];
  };
  feasibility: {
    status: "SIMULATION_FEASIBLE" | "SIMULATION_INFEASIBLE" | "UNKNOWN";
    decision: "SIMULATED_GO" | "SIMULATED_NO_GO" | "SIMULATED_UNDETERMINED";
    reason_codes: string[];
    battery_remaining_s?: number | null;
    battery_margin_pct?: number | null;
    wind_speed_ms?: number | null;
    wind_from_rad?: number | null;
    weather_age_s?: number | null;
    durations?: {
      outbound_s?: number | null;
      survey_s?: number | null;
      turn_s?: number | null;
      return_s?: number | null;
      total_s?: number | null;
    };
  };
  quality_flags: string[];
  disclaimer: string;
}

export interface DroneTelemetrySnapshot {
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
  };
  state: DroneTelemetrySnapshot["state"];
  run: number;
  latest?: DroneTelemetrySnapshot;
}

export interface LaunchWindowRow {
  launch_at: string;
  status: string;
  decision: string;
  coverage_fraction: number | null;
  battery_margin_pct: number | null;
  wind_speed_ms: number | null;
  weather_age_s: number | null;
  reason_codes: string[];
}

export interface LaunchWindowsResponse {
  outcome: string;
  first_go_launch_at: string | null;
  best_go_launch_at: string | null;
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
  outputs: Array<Record<string, unknown>>;
  summary: Record<string, number>;
  current_revision_id: string;
  disclaimer: string;
}

// Scenario events sent by the cockpit. The event types and payload fields are the drone
// API's (backend/app/modules/scenarios/events.py, PAYLOADS); every event is SYNTHETIC.
const COCKPIT_EVENT_SOURCE = {
  provenance: "cockpit_operator_input",
  data_classification: "SYNTHETIC",
} as const;

const DRONE_API_BASE = process.env.NEXT_PUBLIC_DRONE_API_URL ?? "/drone-api";
const DRONE_WS_BASE =
  process.env.NEXT_PUBLIC_DRONE_WS_URL ?? "ws://127.0.0.1:8001";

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

  async listSyntheticIncidents() {
    return droneFetch<
      Array<{
        incident_id: string;
        geometry: { type: string; coordinates: unknown };
        properties: Record<string, unknown>;
      }>
    >("/api/v1/incidents");
  },

  async planCoverage(params: {
    incidentId?: string;
    incidentGeometry?: { type: string; coordinates: unknown };
    depotId: string;
    available: boolean;
    batteryPct: number;
    maxGustMs?: number | null;
    maxSustainedWindMs?: number | null;
    asOf?: string;
  }): Promise<DroneCoveragePlanResult> {
    const overridesPayload = {
      available: params.available,
      battery_pct: params.batteryPct,
      ...(params.maxGustMs !== undefined && params.maxGustMs !== null
        ? { max_gust_ms: params.maxGustMs }
        : {}),
      ...(params.maxSustainedWindMs !== undefined &&
      params.maxSustainedWindMs !== null
        ? { max_sustained_wind_ms: params.maxSustainedWindMs }
        : {}),
      source: "cockpit_operator_input",
      data_classification: "SYNTHETIC",
    };

    const body: Record<string, unknown> = {
      depot_id: params.depotId,
      overrides: { [params.depotId]: overridesPayload },
      config: { partial_planning: false },
      ...(params.asOf ? { as_of: params.asOf } : {}),
    };
    if (params.incidentId) body.incident_id = params.incidentId;
    else if (params.incidentGeometry)
      body.incident_geometry = params.incidentGeometry;

    const raw = await droneFetch<{
      covered_geometry: { type: string; coordinates: unknown } | null;
      quality_flags: string[];
      disclaimer: string;
      preliminary?: {
        status?: "SIMULATION_FEASIBLE" | "SIMULATION_INFEASIBLE" | "UNKNOWN";
        decision?: "SIMULATED_GO" | "SIMULATED_NO_GO" | "SIMULATED_UNDETERMINED";
        reason_codes?: string[];
      } | null;
      selected?: {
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
          battery?: {
            end_battery_pct?: number | null;
            margin_s?: number | null;
          };
          weather_quality?: {
            max_age_s?: number | null;
            max_wind_speed_ms?: number | null;
          };
          durations?: {
            outbound_s?: number | null;
            survey_s?: number | null;
            turn_s?: number | null;
            return_s?: number | null;
            total_s?: number | null;
          };
        } | null;
      } | null;
    }>("/api/v1/coverage/plan", {
      method: "POST",
      body: JSON.stringify(body),
    });

    const sel = raw.selected;
    return {
      coverage_fraction: sel?.coverage_fraction ?? 0,
      covered_area_m2: sel?.covered_area_m2 ?? 0,
      target_area_m2: sel?.target_area_m2 ?? 0,
      uncovered_area_m2: sel?.uncovered_area_m2 ?? 0,
      covered_geometry: raw.covered_geometry ?? null,
      route: sel?.route ?? {
        route_id: "none",
        depot_id: params.depotId,
        segments: [],
      },
      feasibility: {
        status:
          sel?.feasibility_status ?? raw.preliminary?.status ?? "UNKNOWN",
        decision:
          sel?.decision ?? raw.preliminary?.decision ?? "SIMULATED_UNDETERMINED",
        reason_codes:
          sel?.reason_codes ?? raw.preliminary?.reason_codes ?? [],
        battery_remaining_s: sel?.feasibility?.battery?.margin_s ?? null,
        battery_margin_pct: sel?.feasibility?.battery?.end_battery_pct ?? null,
        wind_speed_ms:
          sel?.feasibility?.weather_quality?.max_wind_speed_ms ?? null,
        weather_age_s: sel?.feasibility?.weather_quality?.max_age_s ?? null,
        durations: sel?.feasibility?.durations,
      },
      quality_flags: raw.quality_flags ?? [],
      disclaimer: raw.disclaimer ?? "",
    };
  },

  async createMission(params: {
    incidentId?: string;
    incidentGeometry?: { type: string; coordinates: unknown };
    depotId: string;
    available: boolean;
    batteryPct: number;
    speed?: number;
  }) {
    const body: Record<string, unknown> = {
      depot_id: params.depotId,
      overrides: {
        available: params.available,
        battery_pct: params.batteryPct,
        source: "cockpit_operator_input",
        data_classification: "SYNTHETIC",
      },
      coverage_config: { partial_planning: false },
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

  async launchWindows(params: {
    incidentId?: string;
    incidentGeometry?: { type: string; coordinates: unknown };
    depotId: string;
    available: boolean;
    batteryPct: number;
    horizonH?: number;
    stepMin?: number;
  }) {
    const body: Record<string, unknown> = {
      depot_id: params.depotId,
      overrides: {
        available: params.available,
        battery_pct: params.batteryPct,
        source: "cockpit_operator_input",
        data_classification: "SYNTHETIC",
      },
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

  async createScenarioAndInjectWind(params: {
    scenarioId: string;
    incidentId: string;
    depotId: string;
    windSpeedKmh: number;
    windFromDeg: number;
    batteryPct: number;
  }) {
    try {
      await droneFetch("/api/v1/scenarios", {
        method: "POST",
        body: JSON.stringify({
          scenario_id: params.scenarioId,
          targets: [{ incident_id: params.incidentId, depot_id: params.depotId }],
          events: [
            {
              event_type: "DEPOT_AVAILABILITY_CHANGE",
              payload: { depot_id: params.depotId, available: true },
              ...COCKPIT_EVENT_SOURCE,
            },
            {
              event_type: "BATTERY_STATE_CHANGE",
              payload: { depot_id: params.depotId, battery_pct: params.batteryPct },
              ...COCKPIT_EVENT_SOURCE,
            },
          ],
        }),
      });
    } catch {
      // Scenario may already exist
    }

    await droneFetch(
      `/api/v1/scenarios/${encodeURIComponent(params.scenarioId)}/events`,
      {
        method: "POST",
        body: JSON.stringify({
          event_type: "WIND_VECTOR_CHANGE",
          payload: {
            // The drone API takes the speed in m/s and the "from" bearing in [0, 360).
            wind_speed_ms: params.windSpeedKmh / 3.6,
            wind_from_deg: ((params.windFromDeg % 360) + 360) % 360,
          },
          ...COCKPIT_EVENT_SOURCE,
        }),
      }
    );

    return droneFetch<Record<string, unknown>>(
      `/api/v1/scenarios/${encodeURIComponent(params.scenarioId)}/diff`
    );
  },
};
