"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  Clock,
  Droplets,
  FileDown,
  Flame,
  MapPin,
  PanelLeftClose,
  PanelLeftOpen,
  Pause,
  Play,
  Satellite,
  Thermometer,
  TriangleAlert,
  Wind,
} from "lucide-react";
import {
  Area,
  AreaChart,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  PLACE_FIRE_ECOLOGY,
  buildPhysicalSpreadContour,
  computeDirectionalRosMMin,
  computePolygonAreaHa,
  estimateZoneThreat,
  type FireEnvConditions,
  type FuelClass,
  type ZoneThreatEstimate,
} from "@/lib/fireSpreadModel";
import { UI_COPY, type UILang } from "@/lib/i18n";
import { cn, formatDateTimeUtc, formatFlightDuration, haversineKm, pointInRing } from "@/lib/utils";
import {
  DroneApi,
  P4_DECISION_LABELS,
  p4ReasonLabel,
  type BaselineDetection,
  type BaselineStatus,
  type DroneCoveragePlanResult,
  type DroneDecision,
  type DroneGeofenceCollection,
  type DroneWeatherSample,
  type DroneDepot,
  type DroneRouteSegment,
  type DroneTelemetrySnapshot,
  type LaunchWindowsResponse,
} from "@/services/droneApi";
import {
  EMPTY_P3_SNAPSHOT,
  P3Api,
  P3_ALERT_TYPE_LABELS,
  P3_SEVERITY_LABELS,
  geometryRingsLatLon,
  p3CategoryLabel,
  p3ZoneImpacts,
  p3ZoneStatusText,
  type P3Snapshot,
  type P3Threat,
  type P3Zone,
} from "@/services/p3Api";
import type { LatLon } from "@/types/wildfire";
import Silk from "@/components/cosmic/Silk";
import { CockpitMap } from "./CockpitMap";
import { CockpitIntelDesktop } from "./CockpitIntelDesktop";
import { DroneMissionSidebar } from "./DroneMissionSidebar";
import type {
  CockpitHotspot,
  CockpitIncidentFootprint,
  CockpitLayerState,
  CockpitZone,
} from "./CockpitMapCanvas";
import { type ActiveCockpitModal, CockpitModals } from "./CockpitModals";

// Default Kabylie (KAB-0412 / INC-SYN-001) tactical dataset aligned with DEPOT-TIZI flight radius
const DEFAULT_CENTER: LatLon = [36.715, 4.21];

const DEFAULT_OBSERVED_PERIMETER: LatLon[] = [
  [36.712, 4.14],
  [36.721, 4.156],
  [36.716, 4.166],
  [36.706, 4.162],
  [36.705, 4.144],
  [36.712, 4.14],
];

const DEFAULT_OBSERVED_GEOJSON = {
  type: "Polygon" as const,
  coordinates: [DEFAULT_OBSERVED_PERIMETER.map(([lat, lon]) => [lon, lat])],
};

const FIRE_CENTROID: LatLon = [36.713, 4.153];

function buildFallbackLawnmower(center: LatLon): DroneRouteSegment[] {
  const segs: DroneRouteSegment[] = [];
  const depot: [number, number] = [4.0459, 36.7118];
  const minLon = center[1] - 0.018;
  const maxLon = center[1] + 0.018;
  const minLat = center[0] - 0.011;
  const rows = 5;
  segs.push({
    index: 0,
    kind: "OUTBOUND",
    start: { lon: depot[0], lat: depot[1] },
    end: { lon: minLon, lat: minLat },
  });
  let idx = 1;
  for (let r = 0; r < rows; r++) {
    const lat = minLat + r * 0.0052;
    const left: [number, number] = [minLon, lat];
    const right: [number, number] = [maxLon, lat];
    const start = r % 2 === 0 ? left : right;
    const end = r % 2 === 0 ? right : left;
    segs.push({
      index: idx++,
      kind: "SURVEY",
      start: { lon: start[0], lat: start[1] },
      end: { lon: end[0], lat: end[1] },
    });
    if (r < rows - 1) {
      const nextLat = minLat + (r + 1) * 0.0052;
      segs.push({
        index: idx++,
        kind: "TURN",
        start: { lon: end[0], lat: end[1] },
        end: { lon: end[0], lat: nextLat },
      });
    }
  }
  const last = segs[segs.length - 1].end;
  segs.push({
    index: idx,
    kind: "RETURN",
    start: { lon: last.lon, lat: last.lat },
    end: { lon: depot[0], lat: depot[1] },
  });
  return segs;
}

function sampleDroneAlongRoute(
  segments: DroneRouteSegment[],
  fraction: number
): {
  pos: LatLon;
  phase: "PLANNED" | "OUTBOUND" | "SURVEY" | "RETURN" | "COMPLETED";
} {
  if (segments.length === 0) {
    return { pos: [36.726, 4.432], phase: "SURVEY" };
  }
  const f = Math.min(1, Math.max(0, fraction));
  const lengths = segments.map((s) =>
    Math.max(0.001, haversineKm(s.start.lat, s.start.lon, s.end.lat, s.end.lon))
  );
  const totalKm = lengths.reduce((acc, len) => acc + len, 0);
  if (f <= 0) {
    return {
      pos: [segments[0].start.lat, segments[0].start.lon],
      phase: "PLANNED",
    };
  }
  if (f >= 1 || totalKm <= 0) {
    const last = segments[segments.length - 1];
    return { pos: [last.end.lat, last.end.lon], phase: "COMPLETED" };
  }
  const targetKm = f * totalKm;
  let accKm = 0;
  for (let i = 0; i < segments.length; i++) {
    const seg = segments[i];
    const segKm = lengths[i];
    if (accKm + segKm >= targetKm || i === segments.length - 1) {
      const t = Math.min(1, Math.max(0, (targetKm - accKm) / segKm));
      const lat = seg.start.lat + (seg.end.lat - seg.start.lat) * t;
      const lon = seg.start.lon + (seg.end.lon - seg.start.lon) * t;
      const phase =
        seg.kind === "OUTBOUND"
          ? "OUTBOUND"
          : seg.kind === "RETURN"
            ? "RETURN"
            : "SURVEY";
      return { pos: [lat, lon], phase };
    }
    accKm += segKm;
  }
  const last = segments[segments.length - 1];
  return { pos: [last.end.lat, last.end.lon], phase: "COMPLETED" };
}

const DEFAULT_DEPOTS: DroneDepot[] = [
  {
    depot_id: "DEPOT-TIZI",
    name: "Tizi Ouzou Civil Protection Airfield",
    lon: 4.0459,
    lat: 36.7118,
    available: null,
    battery_pct: null,
    profile: {
      model: "Atlas-Recon-X1",
      max_battery_s: 3300,
      cruise_airspeed_ms: 18.06,
      sensor_swath_m: 450,
      max_sustained_wind_ms: 11.67,
      max_gust_ms: null,
      return_reserve_fraction: 0.2,
    },
  },
  {
    depot_id: "DEPOT-TARF",
    name: "El Tarf Forestry Recon Base",
    lon: 8.3138,
    lat: 36.7672,
    available: null,
    battery_pct: null,
    profile: {
      model: "Atlas-Recon-X1",
      max_battery_s: 3300,
      cruise_airspeed_ms: 18.06,
      sensor_swath_m: 450,
      max_sustained_wind_ms: 11.67,
      max_gust_ms: null,
      return_reserve_fraction: 0.2,
    },
  },
];

// Audit 4B: the protected zones are the organizer geofences as P2/P3 holds them (the zones its threat
// assessment and alerts use), or the drone API's copy of the M0 baseline when P2/P3 is down. The
// organizer zones are single polygons; of a multi-part zone only the first part would be drawn.
function zoneToCockpit(z: P3Zone, sourceLabel: string): CockpitZone | null {
  const ring = geometryRingsLatLon(z.geometry)[0];
  if (!ring || ring.length < 4) return null;
  const pts = ring.slice(0, -1);
  const labelPos: LatLon = [
    pts.reduce((acc, p) => acc + p[0], 0) / pts.length,
    pts.reduce((acc, p) => acc + p[1], 0) / pts.length,
  ];
  return {
    id: z.id,
    name: z.name,
    critical: z.criticality === "CRITICAL",
    criticalityLabel: P3_SEVERITY_LABELS[z.criticality] ?? z.criticality,
    category: p3CategoryLabel(z.category),
    exposureNote: `Source : ${z.source} (${sourceLabel})`,
    polygon: ring,
    labelPos,
  };
}

function geofenceToP3Zone(f: DroneGeofenceCollection["features"][number]): P3Zone {
  return {
    id: f.properties.zone_id,
    name: f.properties.name,
    category: f.properties.category ?? "",
    geometry: f.geometry,
    criticality: (f.properties.priority ?? "INFO") as P3Zone["criticality"],
    population_estimate: null,
    source: "geofences_and_uav_depots.json",
  };
}

const P3_REFRESH_MS = 30_000;
// Who acknowledges from this console: the cockpit has no operator login.
const P3_OPERATOR = "Opérateur cockpit";
// Evidence for the selected perimeter: M0 detections inside it, EONET events touching its box.
const PERIMETER_BBOX: [number, number, number, number] = [
  Math.min(...DEFAULT_OBSERVED_PERIMETER.map((p) => p[1])),
  Math.min(...DEFAULT_OBSERVED_PERIMETER.map((p) => p[0])),
  Math.max(...DEFAULT_OBSERVED_PERIMETER.map((p) => p[1])),
  Math.max(...DEFAULT_OBSERVED_PERIMETER.map((p) => p[0])),
];

// Audit 4A: the map's thermal detections are the M0 baseline's FIRMS detections (drone API):
// the newest ones in a box around the cockpit's default view (W, S, E, N). The total in the box
// is shown with them. Offline, none are drawn: no stand-in detections are invented.
const MAP_DETECTION_BBOX: [number, number, number, number] = [3.86, 36.465, 4.56, 36.965];
const MAP_DETECTION_LIMIT = 300;

function detectionToHotspot(d: BaselineDetection): CockpitHotspot {
  const row = d.provenance?.row;
  return {
    id: d.id,
    lat: d.lat,
    lon: d.lon,
    frpMw: d.frp_mw,
    time: formatDateTimeUtc(d.acquired_at),
    confidence: d.confidence_level,
    satellite: d.satellite,
    qualityFlags: d.quality_flags,
    synthetic: d.synthetic,
    sourceLabel: `${d.source ?? "source inconnue"}${row !== undefined ? ` • ligne ${row}` : ""} • base M0`,
  };
}

type MissionPhase =
  | "PLANNED"
  | "OUTBOUND"
  | "SURVEY"
  | "RETURN"
  | "COMPLETED";

export function OewCockpit() {
  const [lang, setLang] = useState<UILang>("fr");
  const copy = UI_COPY[lang];

  const [baseMap, setBaseMap] = useState<"satellite" | "dark" | "osm">(
    "satellite"
  );
  const [layers, setLayers] = useState<CockpitLayerState>({
    detections: true,
    footprint: true,
    forecasts: true,
    zones: true,
    wind: true,
    depots: true,
    dronePath: true,
    coverage: true,
  });

  // Backend-connected state
  const [droneBackendOnline, setDroneBackendOnline] = useState(false);
  const [depots, setDepots] = useState<DroneDepot[]>(DEFAULT_DEPOTS);
  const [selectedIncidentCode, setSelectedIncidentCode] =
    useState("KAB-0412");
  const [selectedDepotId, setSelectedDepotId] = useState("DEPOT-TIZI");
  // Audit 4C: launch values the operator set as SYNTHETIC simulation inputs; null = unknown, the
  // depot record decides (both are empty in the organizer file, so P4 stays UNDETERMINED).
  const [depotAvailable, setDepotAvailable] = useState<boolean | null>(null);
  const [batteryPct, setBatteryPct] = useState<number | null>(null);
  const [maxGustKmh, setMaxGustKmh] = useState<number | null>(null);

  // Wind, Topography & Ecological Tree/Fuel Fire-Spread Conditions
  const [windSpeedKmh, setWindSpeedKmh] = useState(PLACE_FIRE_ECOLOGY.TIZI.windSpeedKmh);
  const [windFromDeg, setWindFromDeg] = useState(PLACE_FIRE_ECOLOGY.TIZI.windFromDeg); // NO -> SE
  const [slopeDeg, setSlopeDeg] = useState(PLACE_FIRE_ECOLOGY.TIZI.slopeDeg);
  const [uphillDeg, setUphillDeg] = useState(PLACE_FIRE_ECOLOGY.TIZI.uphillDeg);
  const [temperatureC, setTemperatureC] = useState(PLACE_FIRE_ECOLOGY.TIZI.temperatureC);
  const [humidityPct, setHumidityPct] = useState(PLACE_FIRE_ECOLOGY.TIZI.humidityPct);
  const [fuelType, setFuelType] = useState<FuelClass>(PLACE_FIRE_ECOLOGY.TIZI.fuelType);
  const [drynessIndex, setDrynessIndex] = useState(PLACE_FIRE_ECOLOGY.TIZI.drynessIndex);
  const [lfmcPct, setLfmcPct] = useState(PLACE_FIRE_ECOLOGY.TIZI.lfmcPct);
  const [canopyCoverPct, setCanopyCoverPct] = useState(PLACE_FIRE_ECOLOGY.TIZI.canopyCoverPct);
  const [fuelLoadTHa, setFuelLoadTHa] = useState(PLACE_FIRE_ECOLOGY.TIZI.fuelLoadTHa);
  const [windEditorOpen, setWindEditorOpen] = useState(false);
  const [hoveredZoneId, setHoveredZoneId] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [rightSidebarOpen, setRightSidebarOpen] = useState(true);
  const [activeDesktop, setActiveDesktop] = useState<0 | 1>(0);
  const activeDesktopRef = useRef<0 | 1>(0);
  const desktopViewportRef = useRef<HTMLDivElement | null>(null);
  const lastSwipeAtRef = useRef<number>(0);

  const switchDesktop = useCallback((idx: 0 | 1) => {
    activeDesktopRef.current = idx;
    setActiveDesktop(idx);
  }, []);

  useEffect(() => {
    const el = desktopViewportRef.current;
    if (!el) return;

    const onWheel = (e: WheelEvent) => {
      const absX = Math.abs(e.deltaX);
      const absY = Math.abs(e.deltaY);
      if (absX < 18 || absX <= absY * 1.25) return;

      e.preventDefault();
      const now = performance.now();
      if (now - lastSwipeAtRef.current < 550) return;

      const forward = lang === "ar" ? e.deltaX < 0 : e.deltaX > 0;
      if (forward && activeDesktopRef.current === 0) {
        lastSwipeAtRef.current = now;
        switchDesktop(1);
      } else if (!forward && activeDesktopRef.current === 1) {
        lastSwipeAtRef.current = now;
        switchDesktop(0);
      }
    };

    let touchStartX = 0;
    let touchStartY = 0;
    const onTouchStart = (e: TouchEvent) => {
      if (e.touches.length >= 2 || e.touches.length === 1) {
        touchStartX = e.touches[0].clientX;
        touchStartY = e.touches[0].clientY;
      }
    };
    const onTouchEnd = (e: TouchEvent) => {
      if (e.changedTouches.length === 0) return;
      const dx = e.changedTouches[0].clientX - touchStartX;
      const dy = e.changedTouches[0].clientY - touchStartY;
      if (Math.abs(dx) < 60 || Math.abs(dx) <= Math.abs(dy) * 1.3) return;
      const forward = lang === "ar" ? dx > 0 : dx < 0;
      if (forward && activeDesktopRef.current === 0) switchDesktop(1);
      else if (!forward && activeDesktopRef.current === 1) switchDesktop(0);
    };

    el.addEventListener("wheel", onWheel, { passive: false, capture: true });
    el.addEventListener("touchstart", onTouchStart, { passive: true });
    el.addEventListener("touchend", onTouchEnd, { passive: true });
    return () => {
      el.removeEventListener("wheel", onWheel, { capture: true });
      el.removeEventListener("touchstart", onTouchStart);
      el.removeEventListener("touchend", onTouchEnd);
    };
  }, [lang, switchDesktop]);
  const [baselineStatus, setBaselineStatus] = useState<BaselineStatus | null>(null);
  const [detectionLayer, setDetectionLayer] = useState<{
    status: "idle" | "ok" | "error";
    items: CockpitHotspot[];
    total: number | null;
  }>({ status: "idle", items: [], total: null });
  const [syntheticHotspots, setSyntheticHotspots] = useState<CockpitHotspot[]>([]);
  const hotspots = useMemo(
    () => [...detectionLayer.items, ...syntheticHotspots],
    [detectionLayer.items, syntheticHotspots]
  );
  // Audit 4B: P2/P3 state, and the drone API's M0 zones when P2/P3 is down.
  const [p3, setP3] = useState<P3Snapshot>(EMPTY_P3_SNAPSHOT);
  const [m0Zones, setM0Zones] = useState<P3Zone[] | null>(null);
  const seenAlertIdsRef = useRef<Set<string> | null>(null);
  // Audit 4B: evidence for the selected perimeter (replaces a constant FRP series and "FIRMS + EONET").
  const [perimeterEvidence, setPerimeterEvidence] = useState<{
    status: "ok" | "error";
    detections: BaselineDetection[];
    eventsTotal: number;
  } | null>(null);

  // Coverage & Live Mission State
  const [coveragePlan, setCoveragePlan] =
    useState<DroneCoveragePlanResult | null>(null);
  // Audit 4C: the wind M8 used, sampled from the same grid at the decision time (direction included).
  const [planWind, setPlanWind] = useState<DroneWeatherSample | null>(null);
  const [launchWindows, setLaunchWindows] =
    useState<LaunchWindowsResponse | null>(null);
  const [missionId, setMissionId] = useState<string | null>(null);
  const [telemetry, setTelemetry] = useState<DroneTelemetrySnapshot | null>(
    null
  );
  const [missionPhase, setMissionPhase] =
    useState<MissionPhase>("SURVEY");

  // Timeline & playback controls
  const [timelineMinutes, setTimelineMinutes] = useState(152); // 14:32 UTC (152 min after 12:00)
  const [localFlightSec, setLocalFlightSec] = useState(1058); // ~17:38 simulated flight elapsed at 14:32 UTC
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState<1 | 10 | 60>(60);

  // Modals & scenario diff
  const [activeModal, setActiveModal] = useState<ActiveCockpitModal>(null);
  const [scenarioDiffRaw, setScenarioDiffRaw] = useState<Record<
    string,
    unknown
  > | null>(null);
  const [statusToast, setStatusToast] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);

  const showToast = useCallback((msg: string) => {
    setStatusToast(msg);
    setTimeout(() => setStatusToast(null), 4200);
  }, []);

  // The P4 target: the drone API's synthetic incident by id, otherwise the cockpit's constant
  // perimeter (D.1). Plan, mission and launch windows all use the same one.
  const planTarget = useMemo(
    () =>
      selectedIncidentCode === "INC-SYN-001"
        ? { incidentId: "INC-SYN-001" }
        : { incidentGeometry: DEFAULT_OBSERVED_GEOJSON },
    [selectedIncidentCode]
  );

  // Load real depots & initial coverage plan from OEW Drone Ops backend (:8001)
  const runCoveragePlan = useCallback(
    async (opts?: {
      depotId?: string;
      avail?: boolean | null;
      batt?: number | null;
      gustKmh?: number | null;
    }) => {
      const targetDepot = opts?.depotId ?? selectedDepotId;
      const targetAvail = opts?.avail !== undefined ? opts.avail : depotAvailable;
      const targetBatt = opts?.batt !== undefined ? opts.batt : batteryPct;
      const targetGust = opts?.gustKmh !== undefined ? opts.gustKmh : maxGustKmh;

      try {
        const plan = await DroneApi.planCoverage({
          ...planTarget,
          depotId: targetDepot,
          available: targetAvail,
          batteryPct: targetBatt,
          maxGustMs: targetGust !== null ? targetGust / 3.6 : null,
        });
        setCoveragePlan(plan);
        setDroneBackendOnline(true);
        // The direction is not in the plan result: sample the grid M8 used, at the decision time,
        // and keep it only when it is that grid (one grid along the whole route).
        const grids = plan.feasibility.weather?.grid_ids ?? [];
        const seg = plan.route.segments[0];
        if (grids.length === 1 && seg) {
          const sample = await DroneApi.sampleWeather(
            (seg.start.lon + seg.end.lon) / 2,
            (seg.start.lat + seg.end.lat) / 2,
            plan.feasibility.generated_at
          ).catch(() => null);
          setPlanWind(sample && sample.grid_id === grids[0] ? sample : null);
        } else {
          setPlanWind(null);
        }
      } catch {
        // Offline: no P4 decision; the screen says so.
      }
    },
    [selectedDepotId, depotAvailable, batteryPct, maxGustKmh, planTarget]
  );

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [, fetchedDepots] = await Promise.all([
          DroneApi.health(),
          DroneApi.listDepots(),
        ]);
        if (cancelled) return;
        setDroneBackendOnline(true);
        if (fetchedDepots.length > 0) setDepots(fetchedDepots);
        // Audit 4C: no assumed availability or battery; the depot record decides.
        await runCoveragePlan({ depotId: "DEPOT-TIZI" });
      } catch {
        if (!cancelled) setDroneBackendOnline(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [runCoveragePlan]);

  // Audit 4A: M0 baseline status and detections from the drone API, once it answers.
  useEffect(() => {
    if (!droneBackendOnline) return;
    let cancelled = false;
    DroneApi.listBaselineDetections({
      bbox: MAP_DETECTION_BBOX,
      limit: MAP_DETECTION_LIMIT,
    })
      .then((page) => {
        if (cancelled) return;
        setDetectionLayer({
          status: "ok",
          items: page.items.map(detectionToHotspot),
          total: page.total,
        });
      })
      .catch(() => {
        if (!cancelled) setDetectionLayer({ status: "error", items: [], total: null });
      });
    DroneApi.baselineStatus()
      .then((s) => {
        if (!cancelled) setBaselineStatus(s);
      })
      .catch(() => {
        if (!cancelled) setBaselineStatus(null);
      });
    return () => {
      cancelled = true;
    };
  }, [droneBackendOnline]);

  // Audit 4B: what M0 holds for the displayed perimeter: the FIRMS detections inside it (the FRP
  // chart) and the EONET events whose extent touches its box. Replaces a constant FRP series and a
  // fixed "FIRMS + EONET".
  useEffect(() => {
    if (!droneBackendOnline) return;
    let cancelled = false;
    Promise.all([
      DroneApi.listBaselineDetections({ bbox: PERIMETER_BBOX, limit: 1000 }),
      DroneApi.listBaselineEvents(PERIMETER_BBOX, 1),
    ])
      .then(([detections, events]) => {
        if (cancelled) return;
        setPerimeterEvidence({
          status: "ok",
          detections: detections.items.filter((d) =>
            pointInRing(d.lat, d.lon, DEFAULT_OBSERVED_PERIMETER)
          ),
          eventsTotal: events.total,
        });
      })
      .catch(() => {
        if (!cancelled) setPerimeterEvidence({ status: "error", detections: [], eventsTotal: 0 });
      });
    return () => {
      cancelled = true;
    };
  }, [droneBackendOnline]);

  const frpPoints = useMemo(
    () =>
      (perimeterEvidence?.detections ?? [])
        .filter((d) => d.frp_mw !== null)
        .sort((x, y) => x.acquired_at.localeCompare(y.acquired_at))
        .map((d) => ({
          t: `${d.acquired_at.slice(8, 10)}/${d.acquired_at.slice(5, 7)} ${d.acquired_at.slice(11, 16)}`,
          frp: d.frp_mw as number,
          id: d.id,
        })),
    [perimeterEvidence]
  );
  const perimeterEvidenceText = !droneBackendOnline
    ? "indisponibles (API drone hors ligne)"
    : perimeterEvidence === null
      ? "lecture de la base M0…"
      : perimeterEvidence.status === "error"
        ? "indisponibles (base M0 non lue)"
        : `${perimeterEvidence.detections.length} détection(s) FIRMS • ${perimeterEvidence.eventsTotal} événement(s) EONET`;
  const frpEmptyText = !droneBackendOnline
    ? "Détections M0 indisponibles (API drone hors ligne)"
    : perimeterEvidence === null
      ? "Lecture de la base M0…"
      : perimeterEvidence.status === "error"
        ? "Base M0 non lue : pas de FRP à afficher"
        : perimeterEvidence.detections.length === 0
          ? "Aucune détection M0 dans ce périmètre"
          : `${perimeterEvidence.detections.length} détection(s), FRP non renseignée`;

  // Connect WebSocket when a live mission exists
  useEffect(() => {
    if (!missionId) return;
    const ws = new WebSocket(DroneApi.wsUrlForMission(missionId, 0));
    wsRef.current = ws;

    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data) as {
          type: string;
          data?: DroneTelemetrySnapshot;
          state?: string;
        };
        if (msg.type === "telemetry" && msg.data) {
          setTelemetry(msg.data);
          if (
            msg.data.state === "PLANNED" ||
            msg.data.state === "OUTBOUND" ||
            msg.data.state === "SURVEY" ||
            msg.data.state === "RETURN" ||
            msg.data.state === "COMPLETED"
          ) {
            setMissionPhase(msg.data.state);
          }
        } else if (msg.type === "end") {
          setIsPlaying(false);
        }
      } catch {
        // ignore malformed frames
      }
    };

    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, [missionId]);

  // Fallback HTTP telemetry sync while playing (ensures smooth live updates even if WS lags)
  useEffect(() => {
    if (!isPlaying || !missionId || !droneBackendOnline) return;
    const poll = setInterval(() => {
      DroneApi.getTelemetry(missionId)
        .then((hist) => {
          const latest = hist[hist.length - 1];
          if (!latest) return;
          setTelemetry(latest);
          if (
            latest.state === "PLANNED" ||
            latest.state === "OUTBOUND" ||
            latest.state === "SURVEY" ||
            latest.state === "RETURN" ||
            latest.state === "COMPLETED"
          ) {
            setMissionPhase(latest.state);
          }
          if (
            latest.state === "COMPLETED" ||
            latest.state === "ABORTED" ||
            latest.state === "SIMULATED_MISSION_FAILURE"
          ) {
            setIsPlaying(false);
          }
        })
        .catch(() => null);
    }, 650);
    return () => clearInterval(poll);
  }, [isPlaying, missionId, droneBackendOnline]);

  const routeSegments = useMemo(() => {
    if (coveragePlan?.route.segments && coveragePlan.route.segments.length > 0) {
      return coveragePlan.route.segments;
    }
    return buildFallbackLawnmower(DEFAULT_CENTER);
  }, [coveragePlan]);

  const totalFlightSec = useMemo(() => {
    const backendTotal = coveragePlan?.feasibility.durations?.total_s;
    if (backendTotal !== null && backendTotal !== undefined && Number.isFinite(backendTotal) && backendTotal > 0) {
      return Math.round(backendTotal);
    }
    const activeDepot = depots.find((d) => d.depot_id === selectedDepotId) ?? depots[0];
    const cruiseMs = activeDepot?.profile.cruise_airspeed_ms || 18.06;
    const totalMeters = routeSegments.reduce(
      (sum, seg) =>
        sum + haversineKm(seg.start.lat, seg.start.lon, seg.end.lat, seg.end.lon) * 1000,
      0
    );
    return Math.max(60, Math.round(totalMeters / cruiseMs));
  }, [coveragePlan, depots, selectedDepotId, routeSegments]);

  // Timeline playback tick (advances simulated clock & drone flying timer when no WS telemetry active)
  useEffect(() => {
    if (!isPlaying) return;
    const interval = setInterval(() => {
      setTimelineMinutes((m) => (m >= 360 ? 0 : Math.min(360, m + (speed === 60 ? 6 : speed === 10 ? 2 : 1))));
      if (!telemetry) {
        const deltaFlightSec = speed * 0.5;
        setLocalFlightSec((prev) =>
          prev + deltaFlightSec >= totalFlightSec ? 0 : prev + deltaFlightSec
        );
      }
    }, 500);
    return () => clearInterval(interval);
  }, [isPlaying, speed, telemetry, totalFlightSec]);

  const flightElapsedSec =
    telemetry?.elapsed_s !== undefined && telemetry?.elapsed_s !== null
      ? Math.max(0, Math.round(telemetry.elapsed_s))
      : Math.min(totalFlightSec, Math.round(localFlightSec));

  // Simulated drone position & phase from live WebSocket telemetry OR smooth route progression
  const localDroneSample = useMemo(
    () =>
      sampleDroneAlongRoute(
        routeSegments,
        flightElapsedSec / Math.max(1, totalFlightSec)
      ),
    [routeSegments, flightElapsedSec, totalFlightSec]
  );

  const dronePosition = useMemo<LatLon | null>(() => {
    if (telemetry) return [telemetry.lat, telemetry.lon];
    return localDroneSample.pos;
  }, [telemetry, localDroneSample]);

  const effectiveMissionPhase: MissionPhase = telemetry
    ? missionPhase
    : localDroneSample.phase;

  const applyPlacePreset = useCallback(
    (placeId: "TIZI" | "KALA") => {
      const p = PLACE_FIRE_ECOLOGY[placeId];
      setWindSpeedKmh(p.windSpeedKmh);
      setWindFromDeg(p.windFromDeg);
      setSlopeDeg(p.slopeDeg);
      setUphillDeg(p.uphillDeg);
      setTemperatureC(p.temperatureC);
      setHumidityPct(p.humidityPct);
      setFuelType(p.fuelType);
      setDrynessIndex(p.drynessIndex);
      setLfmcPct(p.lfmcPct);
      setCanopyCoverPct(p.canopyCoverPct);
      setFuelLoadTHa(p.fuelLoadTHa);
    },
    []
  );

  const envConditions = useMemo<FireEnvConditions>(
    () => ({
      windSpeedKmh,
      windFromDeg,
      slopeDeg,
      uphillDeg,
      temperatureC,
      humidityPct,
      drynessIndex,
      fuelType,
      lfmcPct,
      canopyCoverPct,
      fuelLoadTHa,
    }),
    [
      windSpeedKmh,
      windFromDeg,
      slopeDeg,
      uphillDeg,
      temperatureC,
      humidityPct,
      drynessIndex,
      fuelType,
      lfmcPct,
      canopyCoverPct,
      fuelLoadTHa,
    ]
  );

  const forecast1h = useMemo(
    () =>
      buildPhysicalSpreadContour(
        DEFAULT_OBSERVED_PERIMETER,
        FIRE_CENTROID,
        1,
        envConditions
      ),
    [envConditions]
  );
  const forecast3h = useMemo(
    () =>
      buildPhysicalSpreadContour(
        DEFAULT_OBSERVED_PERIMETER,
        FIRE_CENTROID,
        3,
        envConditions
      ),
    [envConditions]
  );
  const forecast6h = useMemo(
    () =>
      buildPhysicalSpreadContour(
        DEFAULT_OBSERVED_PERIMETER,
        FIRE_CENTROID,
        6,
        envConditions
      ),
    [envConditions]
  );

  const spreadAreasHa = useMemo(
    () => ({
      obs: computePolygonAreaHa(DEFAULT_OBSERVED_PERIMETER),
      h1: computePolygonAreaHa(forecast1h),
      h3: computePolygonAreaHa(forecast3h),
      h6: computePolygonAreaHa(forecast6h),
    }),
    [forecast1h, forecast3h, forecast6h]
  );

  const downwindRosMMin = useMemo(
    () => computeDirectionalRosMMin((windFromDeg + 180) % 360, envConditions),
    [windFromDeg, envConditions]
  );

  const cockpitZones = useMemo<CockpitZone[]>(() => {
    const list = p3.status === "ok" ? p3.zones : (m0Zones ?? []);
    const label = p3.status === "ok" ? "P2/P3" : "base M0 via l'API drone ; P2/P3 hors ligne";
    return list
      .map((z) => zoneToCockpit(z, label))
      .filter((z): z is CockpitZone => z !== null);
  }, [p3.status, p3.zones, m0Zones]);

  // The browser's own estimate (lib/fireSpreadModel) on the constant perimeter: context only, labelled.
  const browserZoneThreats = useMemo(
    () =>
      Object.fromEntries(
        cockpitZones.map((z) => [
          z.id,
          estimateZoneThreat(DEFAULT_OBSERVED_PERIMETER, FIRE_CENTROID, z.polygon, envConditions),
        ])
      ) as Record<string, ZoneThreatEstimate>,
    [cockpitZones, envConditions]
  );
  const noZoneThreat = useMemo(
    () => estimateZoneThreat(DEFAULT_OBSERVED_PERIMETER, FIRE_CENTROID, [], envConditions),
    [envConditions]
  );
  const gf02Threat = browserZoneThreats["GF-02"] ?? noZoneThreat;
  const menaceRows = useMemo(
    () =>
      ["GF-02", "GF-01"].flatMap((id) => {
        const zone = cockpitZones.find((z) => z.id === id);
        return zone ? [{ zone, threat: browserZoneThreats[id] ?? noZoneThreat }] : [];
      }),
    [cockpitZones, browserZoneThreats, noZoneThreat]
  );

  const zoneP3Status = useMemo(() => {
    if (p3.status !== "ok") return undefined;
    const impacts = p3ZoneImpacts(p3.threats);
    return Object.fromEntries(
      p3.zones.map((z) => [z.id, `P2/P3 : ${p3ZoneStatusText(z.id, impacts)}`])
    ) as Record<string, string>;
  }, [p3.status, p3.threats, p3.zones]);

  const incidentFootprints = useMemo<CockpitIncidentFootprint[]>(
    () =>
      p3.incidents.map((inc) => {
        const active = p3.alerts.filter(
          (a) => a.incident_id === inc.id && a.lifecycle === "ACTIVE"
        ).length;
        return {
          id: inc.id,
          rings: geometryRingsLatLon(inc.observed_geometry),
          tooltip: [
            `${inc.id} • état P3 : ${inc.current_state}`,
            "Emprise estimée (P1), pas un périmètre vérifié",
            `Dernière observation : ${formatDateTimeUtc(inc.observed_at)}`,
            `${Math.round(inc.observed_area_m2 / 10_000).toLocaleString("fr-FR")} ha • ${active} alerte(s) P3 active(s)`,
          ],
        };
      }),
    [p3.incidents, p3.alerts]
  );

  // Audit 4B: P2/P3 zones, incidents, threats and alerts, read together every 30 s. A toast
  // announces each alert that appears after the first read; nothing is sent from the browser.
  const refreshP3 = useCallback(async () => {
    try {
      const [zones, incidents, alerts, metrics] = await Promise.all([
        P3Api.listZones(),
        P3Api.listIncidents(),
        P3Api.listAlerts(),
        P3Api.alertMetrics(),
      ]);
      const threatLists = await Promise.all(
        incidents.map((i) => P3Api.latestThreats(i.id).catch(() => [] as P3Threat[]))
      );
      const threats: Record<string, P3Threat[]> = {};
      incidents.forEach((i, idx) => {
        threats[i.id] = threatLists[idx];
      });
      setP3({
        status: "ok",
        zones,
        incidents,
        threats,
        alerts,
        metrics,
        checkedAt: new Date().toISOString(),
        error: null,
      });
      const seen = seenAlertIdsRef.current;
      const fresh = seen ? alerts.filter((a) => !seen.has(a.id)) : [];
      seenAlertIdsRef.current = new Set(alerts.map((a) => a.id));
      if (fresh.length > 0) {
        const a = fresh[0];
        const zone = a.protected_zone_id
          ? (zones.find((z) => z.id === a.protected_zone_id)?.name ?? a.protected_zone_id)
          : null;
        showToast(
          `Nouvelle alerte P3 : ${P3_ALERT_TYPE_LABELS[a.alert_type] ?? a.alert_type}${
            zone ? ` — ${zone}` : ""
          } (${a.incident_id})${fresh.length > 1 ? ` et ${fresh.length - 1} autre(s)` : ""}`
        );
      }
    } catch (err) {
      setP3((prev) => ({
        ...prev,
        status: "offline",
        error: err instanceof Error ? err.message : String(err),
      }));
    }
  }, [showToast]);

  useEffect(() => {
    let cancelled = false;
    const tick = async () => {
      if (!cancelled) await refreshP3();
    };
    void tick();
    const timer = window.setInterval(() => void tick(), P3_REFRESH_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [refreshP3]);

  // P2/P3 down: draw the zones from the drone API's copy of the M0 baseline instead.
  useEffect(() => {
    if (p3.status !== "offline" || !droneBackendOnline || m0Zones !== null) return;
    let cancelled = false;
    DroneApi.listGeofences()
      .then((fc) => {
        if (!cancelled) setM0Zones(fc.features.map(geofenceToP3Zone));
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [p3.status, droneBackendOnline, m0Zones]);

  const handleAcknowledgeAlert = useCallback(
    async (alertId: string) => {
      try {
        await P3Api.acknowledgeAlert(alertId, P3_OPERATOR);
        showToast("Alerte acquittée dans P3");
      } catch (err) {
        showToast(`P3 a refusé l'acquittement : ${err instanceof Error ? err.message : String(err)}`);
      }
      await refreshP3();
    },
    [refreshP3, showToast]
  );

  // Simulated clock text HH:MM UTC starting at 12:00
  const simClockText = useMemo(() => {
    const totalMins = 12 * 60 + timelineMinutes;
    const hh = String(Math.floor(totalMins / 60) % 24).padStart(2, "0");
    const mm = String(totalMins % 60).padStart(2, "0");
    return `${hh}:${mm} UTC`;
  }, [timelineMinutes]);

  // Derived mission telemetry stats
  const displayCoveragePct =
    telemetry?.coverage_fraction !== null &&
    telemetry?.coverage_fraction !== undefined
      ? Math.round(telemetry.coverage_fraction * 100)
      : coveragePlan
        ? Math.round(coveragePlan.coverage_fraction * 100)
        : 96;

  // Audit 4C: in flight, the telemetry battery; before, the battery the plan expects at landing
  // (BatteryBudget.end_battery_pct); null when unknown.
  const displayReturnBatteryPct: number | null =
    telemetry?.battery_pct !== undefined && telemetry?.battery_pct !== null
      ? Math.round(telemetry.battery_pct)
      : coveragePlan?.feasibility.battery?.end_battery_pct !== undefined &&
          coveragePlan?.feasibility.battery?.end_battery_pct !== null
        ? Math.max(0, Math.round(coveragePlan.feasibility.battery.end_battery_pct))
        : null;
  const batteryInFlight =
    telemetry?.battery_pct !== undefined && telemetry?.battery_pct !== null;
  // In flight, the telemetry's remaining time; before, the plan's margin above the reserve.
  const batteryRemainingMin: number | null =
    telemetry?.battery_time_remaining_s !== null &&
    telemetry?.battery_time_remaining_s !== undefined
      ? Math.round(telemetry.battery_time_remaining_s / 60)
      : coveragePlan?.feasibility.battery?.margin_s !== undefined &&
          coveragePlan?.feasibility.battery?.margin_s !== null
        ? Math.round(coveragePlan.feasibility.battery.margin_s / 60)
        : null;

  const scannedAreaHa = coveragePlan
    ? (coveragePlan.target_area_m2 / 10000) * (displayCoveragePct / 100)
    : null;

  // Audit 4C: the decision is the drone API's (P4/M8), or none. The browser no longer turns its own
  // wind above 42 km/h into NO GO, and no plan no longer reads as GO.
  const missionDecision: DroneDecision | null = coveragePlan?.feasibility.decision ?? null;

  const etiGf02 = gf02Threat.label;

  const handleCommitWind = useCallback(
    async (spd: number, dir: number) => {
      setWindSpeedKmh(spd);
      setWindFromDeg(dir);
      if (droneBackendOnline) {
        try {
          const diff = await DroneApi.createScenarioAndInjectWind({
            scenarioId: "cockpit-live",
            incidentId: "INC-SYN-001",
            depotId: selectedDepotId,
            windSpeedKmh: spd,
            windFromDeg: dir,
            available: depotAvailable,
            batteryPct,
          });
          setScenarioDiffRaw(diff);
        } catch {
          // ignore if scenario store resets
        }
      }
      // Audit 4C: the P4 plan uses the M0 weather, not this wind, so it is not recomputed here.
      // Routing an operator wind into the decision goes through M11 scenarios (review E).
      showToast(
        `Vent du modèle navigateur : ${Math.round(spd)} km/h (${dir}°). La décision P4 garde la météo M0.`
      );
    },
    [droneBackendOnline, selectedDepotId, depotAvailable, batteryPct, showToast]
  );

  const handleTogglePlay = async () => {
    const nextPlay = !isPlaying;
    // Audit 4C: the drone API refuses to fly a mission that is not SIMULATED_GO; say why here
    // instead of animating a flight the backend did not accept.
    if (droneBackendOnline && !missionId && nextPlay && missionDecision !== "SIMULATED_GO") {
      const reasons = (coveragePlan?.feasibility.reason_codes ?? []).map(p4ReasonLabel).join(", ");
      showToast(
        missionDecision === null
          ? "Pas de décision P4 : mission non lancée"
          : `Mission non lancée : ${P4_DECISION_LABELS[missionDecision]}${reasons ? ` (${reasons})` : ""}`
      );
      return;
    }
    setIsPlaying(nextPlay);

    if (!droneBackendOnline) return;
    try {
      if (!missionId && nextPlay) {
        const created = await DroneApi.createMission({
          ...planTarget,
          depotId: selectedDepotId,
          available: depotAvailable,
          batteryPct,
          speed,
        });
        const mid = created.mission.mission_id;
        if (created.state !== "PLANNED") {
          await DroneApi.commandMission(mid, "restart");
        }
        await DroneApi.setMissionSpeed(mid, speed);
        setMissionId(mid);
        await DroneApi.commandMission(mid, "start", true);
        showToast(
          `Mission ${mid} démarrée (WebSocket live x${speed})`
        );
      } else if (missionId) {
        await DroneApi.commandMission(
          missionId,
          nextPlay ? "resume" : "pause"
        );
      }
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Simulation locale active"
      );
    }
  };

  const handleSpeedChange = async (nextSpeed: 1 | 10 | 60) => {
    setSpeed(nextSpeed);
    if (missionId && droneBackendOnline) {
      await DroneApi.setMissionSpeed(missionId, nextSpeed).catch(() => null);
    }
  };

  const handleReturnToBase = async () => {
    if (!missionId || !droneBackendOnline) {
      setMissionPhase("RETURN");
      showToast("Retour base simulé enclenché (RTB)");
      return;
    }
    try {
      const res = await DroneApi.returnToBase(missionId);
      if (res.accepted && res.successor_mission_id) {
        setMissionId(res.successor_mission_id);
        setMissionPhase("RETURN");
        showToast(`RTB accepté → Mission retour ${res.successor_mission_id}`);
      } else {
        showToast(`RTB refusé (${res.outcome}): ${res.reason_codes.join(", ")}`);
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : "RTB indisponible");
    }
  };

  return (
    <div
      lang={lang}
      dir={lang === "ar" ? "rtl" : "ltr"}
      className="font-medium relative flex min-h-screen flex-col overflow-x-clip text-white"
    >
      {/* Full-Viewport React Bits <Silk /> Astronomical Observatory Layer */}
      <div
        aria-hidden="true"
        className="no-print pointer-events-none fixed inset-0 z-0 bg-[#04060E]"
      >
        <Silk
          color="#081426"
          sheenColor="#D8EEFF"
          speed={1.8}
          scale={1.2}
          rotation={-0.35}
          sheen={0.3}
          depth={0.38}
          glow={0.18}
          noiseIntensity={0.55}
          mouseInteraction
          clickRipple
          intro
          className="opacity-35"
        />
        {/* Restrained cool-white celestial haze and deep-space vignette */}
        <div
          className="absolute inset-0"
          style={{
            background:
              "radial-gradient(ellipse 78% 50% at 50% 0%, rgba(216, 238, 255, 0.035), transparent 66%), radial-gradient(circle at 18% 84%, rgba(56, 189, 248, 0.04), transparent 55%), linear-gradient(180deg, rgba(4, 6, 14, 0.42) 0%, rgba(4, 6, 14, 0.68) 100%)",
          }}
        />
      </div>

      {/* FOREGROUND GLASS COCKPIT WORKSPACE */}
      <div className="relative z-10 flex min-h-screen flex-col">
        {/* TOP COMMAND HEADER */}
        <header className="no-print astro-nav sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b px-4 py-2.5 lg:grid lg:grid-cols-[1fr_auto_1fr]">
          {/* Left: M7ARI9 Brand */}
          <div className="flex items-center gap-3 justify-self-start">
            <Link
              href="/"
              className="flex items-center gap-2.5 group focus:outline-none"
            >
              <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#E5B84B]/40 bg-[#0D1426]/65 p-1 shadow-[inset_0_1px_0_rgba(246,213,131,0.22),0_0_14px_rgba(229,184,75,0.2)] transition-colors group-hover:border-[#F6D583]/70">
                <Image
                  src="/images/logo.svg"
                  alt="M7ARI9"
                  width={22}
                  height={22}
                  className="h-5.5 w-5.5 object-contain"
                />
              </div>
              <span className="font-display text-[19px] font-semibold tracking-[0.06em] text-white">
                M7ARI9
              </span>
            </Link>
            <span className="hidden sm:inline h-4 w-[1px] bg-[#E5B84B]/25" />
            <span className="hidden sm:inline text-[13px] font-medium text-white">
              {copy.brandTitle}
            </span>
          </div>

          {/* Center: Virtual Desktop Switcher */}
          <div className="astro-well flex items-center justify-self-center rounded-lg p-0.5 font-mono text-[11px]">
            <button
              type="button"
              onClick={() => switchDesktop(0)}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-md px-3 py-1 transition-colors",
                activeDesktop === 0
                  ? "border border-[#E5B84B]/35 bg-[#E5B84B]/20 font-medium text-[#F6D583]"
                  : "font-light text-white hover:font-medium"
              )}
            >
              <MapPin className="h-3 w-3" />
              <span>01 Carte</span>
            </button>
            <button
              type="button"
              onClick={() => switchDesktop(1)}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-md px-3 py-1 transition-colors",
                activeDesktop === 1
                  ? "border border-[#E5B84B]/35 bg-[#E5B84B]/20 font-medium text-[#F6D583]"
                  : "font-light text-white hover:font-medium"
              )}
            >
              <Activity className="h-3 w-3" />
              <span>02 Intel &amp; Lieux</span>
            </button>
          </div>

          {/* Right: Language Switch & Export PDF */}
          <div className="flex items-center gap-2 justify-self-end">
            <div className="astro-well flex items-center rounded-lg p-0.5 font-mono text-[11px]">
              {(["fr", "ar", "en"] as const).map((code) => (
                <button
                  key={code}
                  type="button"
                  onClick={() => setLang(code)}
                  className={cn(
                    "rounded-md px-2 py-1 uppercase transition-colors",
                    lang === code
                      ? "border border-[#E5B84B]/35 bg-[#E5B84B]/20 font-medium text-[#F6D583]"
                      : "font-light text-white hover:font-medium"
                  )}
                >
                  {code}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => window.print()}
              className="astro-well astro-hover inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[11px] font-medium text-white"
            >
              <FileDown className="h-3.5 w-3.5 text-[#F6D583]" />
              <span>{copy.exportPdf}</span>
            </button>
          </div>
        </header>

        {statusToast && (
          <div className="astro-glass-elevated fixed right-4 top-16 z-[1100] rounded-lg px-3.5 py-2 font-mono text-[11px] text-[#F6D583]">
            {statusToast}
          </div>
        )}

        {/* HORIZONTAL VIRTUAL-DESKTOP WORKSPACE (01 Carte ↔ 02 Intel & Lieux via 2-finger swipe) */}
        <div
          ref={desktopViewportRef}
          className="flex-1 overflow-hidden"
        >
          <div
            className="flex h-full w-full transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]"
            style={{
              transform: `translate3d(${
                activeDesktop === 0 ? "0%" : lang === "ar" ? "100%" : "-100%"
              }, 0, 0)`,
            }}
          >
          {/* DESKTOP 1: LEFT INTELLIGENCE PANEL + FULL-WIDTH MAP + RIGHT DRONE SIDEBAR */}
          <div className="flex w-full shrink-0 flex-col gap-3 p-3 lg:flex-row">
          {/* CENTER: MAP + ACTION BUTTONS + TIMELINE PLAYER */}
        <section className="flex min-w-0 flex-1 flex-col gap-2.5">
          <div className="flex-1">
            <CockpitMap
              copy={copy}
              layers={layers}
              onToggleLayer={(key) =>
                setLayers((prev) => ({ ...prev, [key]: !prev[key] }))
              }
              onEnableAllLayers={() =>
                setLayers({
                  detections: true,
                  footprint: true,
                  forecasts: true,
                  zones: true,
                  wind: true,
                  depots: true,
                  dronePath: true,
                  coverage: true,
                })
              }
              droneBackendOnline={droneBackendOnline}
              center={DEFAULT_CENTER}
              observedPerimeter={DEFAULT_OBSERVED_PERIMETER}
              forecast1h={forecast1h}
              forecast3h={forecast3h}
              forecast6h={forecast6h}
              timelineHoursOffset={timelineMinutes / 60}
              hotspots={hotspots}
              hotspotTotal={
                detectionLayer.status === "ok"
                  ? detectionLayer.total
                  : detectionLayer.status === "error" || !droneBackendOnline
                    ? null
                    : undefined
              }
              zones={cockpitZones}
              zoneThreats={browserZoneThreats}
              zoneP3Status={zoneP3Status}
              incidentFootprints={incidentFootprints}
              hoveredZoneId={hoveredZoneId}
              onHoverZone={setHoveredZoneId}
              depots={depots}
              selectedDepotId={selectedDepotId}
              routeSegments={routeSegments}
              coveredGeometry={coveragePlan?.covered_geometry ?? null}
              dronePosition={dronePosition}
              windSpeedKmh={windSpeedKmh}
              windFromDeg={windFromDeg}
              slopeDeg={slopeDeg}
              uphillDeg={uphillDeg}
              temperatureC={temperatureC}
              humidityPct={humidityPct}
              fuelType={fuelType}
              drynessIndex={drynessIndex}
              lfmcPct={lfmcPct}
              canopyCoverPct={canopyCoverPct}
              fuelLoadTHa={fuelLoadTHa}
              onEnvChange={(patch) => {
                if (patch.slopeDeg !== undefined) setSlopeDeg(patch.slopeDeg);
                if (patch.uphillDeg !== undefined) setUphillDeg(patch.uphillDeg);
                if (patch.temperatureC !== undefined)
                  setTemperatureC(patch.temperatureC);
                if (patch.humidityPct !== undefined)
                  setHumidityPct(patch.humidityPct);
                if (patch.fuelType !== undefined) setFuelType(patch.fuelType);
                if (patch.drynessIndex !== undefined)
                  setDrynessIndex(patch.drynessIndex);
                if (patch.lfmcPct !== undefined) setLfmcPct(patch.lfmcPct);
                if (patch.canopyCoverPct !== undefined)
                  setCanopyCoverPct(patch.canopyCoverPct);
                if (patch.fuelLoadTHa !== undefined)
                  setFuelLoadTHa(patch.fuelLoadTHa);
              }}
              onApplyPlacePreset={(placeId) => {
                applyPlacePreset(placeId);
                showToast(
                  `Critères ${PLACE_FIRE_ECOLOGY[placeId].label} appliqués à la carte`
                );
              }}
              spreadAreasHa={spreadAreasHa}
              downwindRosMMin={downwindRosMMin}
              windEditorOpen={windEditorOpen}
              onToggleWindEditor={() => {
                setLayers((prev) => ({ ...prev, wind: true }));
                setWindEditorOpen((v) => !v);
              }}
              onWindPreview={(spd, dir) => {
                setWindSpeedKmh(spd);
                setWindFromDeg(dir);
              }}
              onWindCommit={(spd, dir) => {
                void handleCommitWind(spd, dir);
              }}
              baseMap={baseMap}
              onChangeBaseMap={setBaseMap}
              onSelectDepot={(id) => {
                setSelectedDepotId(id);
                setActiveModal("depot");
              }}
              flightElapsedSec={flightElapsedSec}
              totalFlightSec={totalFlightSec}
            />
          </div>

          {/* Bottom Timeline Playback Bar */}
          <div className="no-print astro-glass flex flex-wrap items-center gap-3 rounded-xl px-4 py-2.5">
            <button
              type="button"
              onClick={() => void handleTogglePlay()}
              aria-label={isPlaying ? "Pause simulation" : "Play simulation"}
              className="astro-btn-gold flex h-9 w-9 shrink-0 items-center justify-center rounded-full"
            >
              {isPlaying ? (
                <Pause className="h-4 w-4" />
              ) : (
                <Play className="ml-0.5 h-4 w-4" />
              )}
            </button>

            <div className="astro-well flex items-center rounded-lg p-0.5 font-mono text-[11px]">
              {([1, 10, 60] as const).map((sp) => (
                <button
                  key={sp}
                  type="button"
                  onClick={() => void handleSpeedChange(sp)}
                  className={cn(
                    "rounded-md px-2 py-1 transition-colors",
                    speed === sp
                      ? "border border-[#E5B84B]/35 bg-[#E5B84B]/20 font-medium text-[#F6D583]"
                      : "font-light text-white hover:font-medium"
                  )}
                >
                  x{sp}
                </button>
              ))}
            </div>

            {/* Observé / Prévision Scrubber */}
            <div className="min-w-[200px] flex-1">
              <div className="mb-1 flex flex-wrap items-center gap-4 text-[11px]">
                <span className="font-medium flex items-center gap-1.5 text-white">
                  <span className="h-2 w-2 rounded-full bg-[#E5B84B]" />
                  {copy.timeline.observed}
                </span>
                <span className="font-light flex items-center gap-1.5 text-white">
                  <span className="h-2 w-2 rounded-full border border-[#38BDF8]" />
                  {copy.timeline.forecast}
                </span>
                <span
                  title={copy.rightPanel.flightTimeLabel}
                  className="ml-auto inline-flex items-center gap-1.5 rounded-md border border-[#E5B84B]/25 bg-[#050814]/75 px-2 py-0.5 font-mono text-[10px] tabular-nums text-white"
                >
                  <span
                    className={cn(
                      "h-1.5 w-1.5 rounded-full",
                      isPlaying ? "animate-pulse bg-[#22C55E]" : "bg-[#E5B84B]"
                    )}
                  />
                  <Clock className="h-3 w-3 text-[#F6D583]" />
                  <span className="font-light">{copy.rightPanel.flightTimeLabel}:</span>
                  <span className="font-semibold text-[#F6D583]">
                    {formatFlightDuration(flightElapsedSec)}
                  </span>
                  <span className="font-light text-white">
                    / {formatFlightDuration(totalFlightSec)}
                  </span>
                </span>
              </div>

              <div className="relative flex h-3 items-center overflow-hidden rounded-full border border-[#E5B84B]/25 forecast-hatch">
                <div
                  className="h-full bg-gradient-to-r from-[#F6D583] via-[#E5B84B] to-[#38BDF8] transition-[width] duration-150"
                  style={{ width: `${(timelineMinutes / 360) * 100}%` }}
                />
                <input
                  type="range"
                  aria-label="Simulation timeline"
                  min={0}
                  max={360}
                  value={timelineMinutes}
                  onChange={(e) => {
                    const nextMin = Number(e.target.value);
                    setTimelineMinutes(nextMin);
                    if (!telemetry) {
                      setLocalFlightSec(Math.round((nextMin / 360) * totalFlightSec));
                    }
                  }}
                  className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
                />
              </div>

              <div className="font-light mt-1 flex justify-between font-mono text-[10px] text-white tabular-nums">
                <span>12:00</span>
                <span className="font-medium text-[#F6D583]">{simClockText}</span>
                <span>18:00</span>
              </div>
            </div>
          </div>
        </section>

        {/* LEFT INTELLIGENCE PANEL (Collapsible to Left Dock) */}
        {sidebarOpen ? (
          <aside className="astro-glass flex w-full shrink-0 flex-col gap-3 rounded-xl p-3.5 lg:order-first lg:w-[332px]">
            {/* Incident Title, Selector & Collapse Button */}
            <div className="border-b border-[#E5B84B]/18 pb-2.5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md border border-[#EF4444]/35 bg-[#EF4444]/15 text-[#F87171]">
                    <TriangleAlert className="h-4 w-4" />
                  </span>
                  <select
                    aria-label="Active incident"
                    value={selectedIncidentCode}
                    onChange={(e) => setSelectedIncidentCode(e.target.value)}
                    className="min-w-0 truncate bg-transparent font-display text-[17px] font-semibold text-white focus:outline-none cursor-pointer"
                  >
                    <option value="KAB-0412" className="bg-[#080D1B]">
                      Incident KAB-0412
                    </option>
                    <option value="INC-SYN-001" className="bg-[#080D1B]">
                      Incident INC-SYN-001
                    </option>
                    <option value="INC-DZ-2601" className="bg-[#080D1B]">
                      Incident INC-DZ-2601
                    </option>
                  </select>
                </div>

                <button
                  type="button"
                  onClick={() => setSidebarOpen(false)}
                  title="Masquer le panneau latéral"
                  aria-label="Masquer le panneau latéral"
                  className="astro-well astro-hover flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-[#F6D583]"
                >
                  <PanelLeftClose className="h-3.5 w-3.5" />
                </button>
              </div>

            <div className="mt-2.5 space-y-1 text-[12px]">
              <div className="font-normal flex items-center gap-2 text-white">
                <Satellite className="h-3.5 w-3.5 text-[#E5B84B]" />
                <span className="font-medium">{copy.rightPanel.evidence}:</span>
                <span className="font-mono text-[#F6D583]">{perimeterEvidenceText}</span>
              </div>
              <div className="font-light text-white">
                {copy.rightPanel.classification} :{" "}
                <strong className="font-medium text-white">
                  {copy.rightPanel.vegetationFire}
                </strong>
              </div>
            </div>

            {/* Live Weather Conditions Grid */}
            <div className="mt-2.5 grid grid-cols-2 gap-1.5 tabular-nums">
              <div className="astro-well flex items-center gap-2 rounded-lg px-2.5 py-2">
                <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-[#FB923C]/12 text-[#FB923C]">
                  <Thermometer className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <div className="truncate text-[10px] font-light text-white">
                    Température
                  </div>
                  <div className="font-mono text-[14px] font-semibold leading-tight text-[#FB923C]">
                    {temperatureC}°C
                  </div>
                </div>
              </div>

              <div className="astro-well flex items-center gap-2 rounded-lg px-2.5 py-2">
                <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-[#38BDF8]/12 text-[#38BDF8]">
                  <Droplets className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <div className="truncate text-[10px] font-light text-white">
                    Humidité
                  </div>
                  <div
                    className={cn(
                      "font-mono text-[14px] font-semibold leading-tight",
                      humidityPct <= 25 ? "text-[#FCA5A5]" : "text-[#38BDF8]"
                    )}
                  >
                    {humidityPct}%
                  </div>
                </div>
              </div>

              <div className="astro-well flex items-center gap-2 rounded-lg px-2.5 py-2">
                <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-[#E5B84B]/12 text-[#F6D583]">
                  <Flame className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <div className="truncate text-[10px] font-light text-white">
                    Indice feu
                  </div>
                  <div className="font-mono text-[14px] font-semibold leading-tight text-[#F6D583]">
                    {Math.round(
                      (temperatureC * 0.8 +
                        windSpeedKmh * 0.75 +
                        (100 - humidityPct) * 0.45) *
                        0.65
                    )}
                  </div>
                </div>
              </div>

              <div className="astro-well flex items-center gap-2 rounded-lg px-2.5 py-2">
                <div className="font-normal flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-[#94A3B8]/12 text-white">
                  <Wind className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <div className="truncate text-[10px] font-light text-white">
                    Rafales
                  </div>
                  <div className="font-mono text-[14px] font-semibold leading-tight text-white">
                    {Math.round(windSpeedKmh * 1.35)}{" "}
                    <span className="text-[10px] font-light text-white">
                      km/h
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* FRP (MW): M0 FIRMS detections inside the displayed perimeter (audit 4B) */}
          <div className="border-b border-[#E5B84B]/18 pb-3">
            <div className="mb-1 flex items-center justify-between">
              <span className="font-light font-mono text-[11px] uppercase tracking-wider text-white">
                FRP (MW)
              </span>
              <span className="font-mono text-[12px] font-medium text-[#F6D583] tabular-nums">
                {frpPoints.length > 0 ? `${frpPoints[frpPoints.length - 1].frp} MW` : "—"}
              </span>
            </div>
            <p className="mb-1.5 text-[10px] font-light leading-snug text-white/80">
              Base M0 (FIRMS) : une valeur par détection dans le périmètre affiché, capteurs et
              passages mélangés.
            </p>
            {frpPoints.length > 0 ? (
              <div className="h-[104px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart
                    data={frpPoints}
                    margin={{ top: 6, right: 6, left: -24, bottom: 0 }}
                  >
                    <defs>
                      <linearGradient id="frpGold" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#E5B84B" stopOpacity={0.38} />
                        <stop offset="95%" stopColor="#E5B84B" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <XAxis
                      dataKey="t"
                      tick={{ fill: "#FFFFFF", fontSize: 10, fontWeight: 300 }}
                      axisLine={{ stroke: "rgba(229,184,75,0.2)" }}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fill: "#FFFFFF", fontSize: 10, fontWeight: 300 }}
                      axisLine={false}
                      tickLine={false}
                      domain={[0, "auto"]}
                    />
                    <RechartsTooltip
                      contentStyle={{
                        backgroundColor: "rgba(7, 11, 24, 0.92)",
                        borderColor: "rgba(229, 184, 75, 0.32)",
                        borderRadius: "8px",
                        fontSize: "11px",
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="frp"
                      stroke="#F6D583"
                      strokeWidth={2}
                      dot={{ r: 2.5, fill: "#E5B84B" }}
                      fill="url(#frpGold)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="astro-well rounded-lg px-2.5 py-2 text-[11px] font-light text-white">
                {frpEmptyText}
              </div>
            )}
          </div>

          {/* Menaces */}
          <div className="border-b border-[#E5B84B]/18 pb-3">
            <h3 className="font-light mb-2 flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-white">
              <AlertTriangle className="h-3.5 w-3.5 text-[#E5B84B]" />
              {copy.rightPanel.threats}
            </h3>
            <div className="relative">
              <table className="w-full text-left text-[11px]">
                <thead>
                  <tr className="font-light border-b border-[#94A3B8]/13 text-white">
                    <th className="py-1 font-medium">{copy.rightPanel.zoneCol}</th>
                    <th className="py-1 font-medium">{copy.rightPanel.statusCol}</th>
                    <th className="py-1 text-right font-medium">
                      {copy.rightPanel.etiCol}
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#94A3B8]/10 font-mono">
                  {menaceRows.length === 0 && (
                    <tr>
                      <td colSpan={3} className="py-2 font-sans font-light text-white">
                        {p3.status === "loading"
                          ? "Lecture des zones…"
                          : "Zones indisponibles (P2/P3 et API drone hors ligne)"}
                      </td>
                    </tr>
                  )}
                  {menaceRows.map(({ zone, threat }) => {
                    const isHovered = hoveredZoneId === zone.id;
                    return (
                      <tr
                        key={zone.id}
                        tabIndex={0}
                        onMouseEnter={() => setHoveredZoneId(zone.id)}
                        onMouseLeave={() => setHoveredZoneId(null)}
                        onFocus={() => setHoveredZoneId(zone.id)}
                        onBlur={() => setHoveredZoneId(null)}
                        className={cn(
                          "cursor-pointer transition-colors",
                          isHovered && "bg-[#E5B84B]/12"
                        )}
                      >
                        <td className="py-2 pr-1.5 font-sans font-medium text-white">
                          <div className="flex items-center gap-1.5">
                            <span
                              className={cn(
                                "h-1.5 w-1.5 shrink-0 rounded-full",
                                zone.critical ? "bg-[#EF4444]" : "bg-[#38BDF8]"
                              )}
                            />
                            <span>{zone.name}</span>
                          </div>
                        </td>
                        <td className="py-2">
                          <span
                            className={cn(
                              "rounded-md px-1.5 py-0.5 text-[10px] font-medium",
                              threat.criticality === "CRITIQUE"
                                ? "border border-[#EF4444]/35 bg-[#EF4444]/15 text-[#FCA5A5]"
                                : threat.criticality === "MENACÉE"
                                  ? "border border-[#F59E0B]/35 bg-[#F59E0B]/15 text-[#FCD34D]"
                                  : "border border-[#38BDF8]/30 bg-[#38BDF8]/12 text-[#7DD3FC]"
                            )}
                          >
                            {threat.criticality === "CRITIQUE"
                              ? copy.rightPanel.critical
                              : threat.criticality === "MENACÉE"
                                ? "MENACÉE"
                                : copy.rightPanel.monitored}
                          </span>
                        </td>
                        <td
                          className={cn(
                            "py-2 text-right tabular-nums",
                            threat.criticality === "CRITIQUE"
                              ? "font-medium text-[#F59E0B]"
                              : "font-light text-white"
                          )}
                        >
                          {threat.label}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <p className="mt-1.5 text-[10px] font-light leading-snug text-white/80">
                Estimation navigateur sur le périmètre constant (non observé). Menaces P2/P3 : panneau
                Intel.
              </p>

              {/* Floating Place Information Card on Hover (row or map polygon) */}
              {hoveredZoneId &&
                (() => {
                  const zone = cockpitZones.find((z) => z.id === hoveredZoneId);
                  if (!zone) return null;
                  const threat = browserZoneThreats[zone.id] ?? noZoneThreat;
                  return (
                    <div className="font-medium astro-glass-elevated mt-2 rounded-xl p-2.5 font-mono text-[10px] text-white">
                      <div className="flex items-center justify-between border-b border-[#E5B84B]/20 pb-1">
                        <span className="font-semibold text-[#F6D583]">
                          {zone.name}
                        </span>
                        <span className="font-light text-[9px] text-white">
                          {zone.labelPos[0].toFixed(3)}°N,{" "}
                          {zone.labelPos[1].toFixed(3)}°E
                        </span>
                      </div>
                      <div className="mt-1.5 grid grid-cols-3 gap-1 pt-1 text-[9px] tabular-nums">
                        <div>
                          <span className="font-light text-white">Dist: </span>
                          <span className="font-semibold text-[#38BDF8]">
                            {threat.distanceKm} km
                          </span>
                        </div>
                        <div className="text-center">
                          <span className="font-light text-white">ROS: </span>
                          <span className="font-semibold text-white">
                            {threat.rosMMin.toFixed(1)} m/m
                          </span>
                        </div>
                        <div className="text-right">
                          <span className="font-light text-white">ETI: </span>
                          <span className="font-semibold text-[#F6D583]">
                            {threat.label}
                          </span>
                        </div>
                      </div>
                    </div>
                  );
                })()}
            </div>
          </div>
        </aside>
        ) : (
          <div className="astro-glass flex shrink-0 items-center justify-between rounded-xl p-2 lg:order-first lg:w-11 lg:flex-col lg:py-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              title="Afficher le panneau d'incident"
              aria-label="Afficher le panneau d'incident"
              className="astro-well astro-hover flex h-8 w-8 items-center justify-center rounded-lg text-[#F6D583]"
            >
              <PanelLeftOpen className="h-4 w-4" />
            </button>
            <div className="flex items-center gap-2 lg:flex-col lg:gap-3">
              <span className="h-2.5 w-2.5 rounded-full bg-[#EF4444] shadow-[0_0_8px_rgba(239,68,68,0.75)]" />
              <span className="font-mono text-[10px] font-semibold tracking-wider text-[#F6D583] lg:rotate-180 lg:[writing-mode:vertical-rl]">
                {selectedIncidentCode}
              </span>
            </div>
            <span
              title={missionDecision ? P4_DECISION_LABELS[missionDecision] : "Décision P4 indisponible"}
              className={cn(
                "rounded px-1.5 py-0.5 font-mono text-[9px] font-semibold",
                missionDecision === "SIMULATED_GO"
                  ? "bg-[#22C55E]/20 text-[#4ADE80]"
                  : missionDecision === "SIMULATED_NO_GO"
                    ? "bg-[#EF4444]/20 text-[#FCA5A5]"
                    : missionDecision === "SIMULATED_UNDETERMINED"
                      ? "bg-[#F59E0B]/20 text-[#FCD34D]"
                      : "bg-white/10 text-white"
              )}
            >
              {missionDecision === "SIMULATED_GO"
                ? "GO"
                : missionDecision === "SIMULATED_NO_GO"
                  ? "NO"
                  : missionDecision === "SIMULATED_UNDETERMINED"
                    ? "ND"
                    : "—"}
            </span>
          </div>
        )}

        {/* RIGHT DEDICATED DRONE MISSION + LIVE VIDEO SIDEBAR */}
        <DroneMissionSidebar
          copy={copy}
          open={rightSidebarOpen}
          onToggleOpen={() => setRightSidebarOpen((v) => !v)}
          missionId={missionId}
          missionDecision={missionDecision}
          missionPhase={effectiveMissionPhase}
          isPlaying={isPlaying}
          onTogglePlay={() => void handleTogglePlay()}
          onReturnToBase={() => void handleReturnToBase()}
          onResetMission={async () => {
            setIsPlaying(false);
            setLocalFlightSec(0);
            if (!missionId) {
              setMissionPhase("PLANNED");
              showToast("Vol simulé réinitialisé (00:00)");
              return;
            }
            await DroneApi.commandMission(missionId, "restart").catch(() => null);
            setTelemetry(null);
            setMissionPhase("PLANNED");
            showToast("Mission réinitialisée (PLANNED)");
          }}
          displayCoveragePct={displayCoveragePct}
          displayReturnBatteryPct={displayReturnBatteryPct}
          scannedAreaHa={scannedAreaHa}
          telemetry={telemetry}
          dronePosition={dronePosition}
          batteryRemainingMin={batteryRemainingMin}
          batteryInFlight={batteryInFlight}
          flightElapsedSec={flightElapsedSec}
          totalFlightSec={totalFlightSec}
          feasibility={coveragePlan?.feasibility ?? null}
          planWind={planWind}
          droneBackendOnline={droneBackendOnline}
          droneModel={depots.find((d) => d.depot_id === selectedDepotId)?.profile.model ?? null}
          onOpenFeasibility={() => setActiveModal("depot")}
        />
          </div>

          {/* DESKTOP 2: PER-PLACE WEATHER, INCIDENTS & INTEL DASHBOARD */}
          <div className="flex w-full shrink-0 flex-col">
            <CockpitIntelDesktop
              onBackToMap={() => switchDesktop(0)}
              selectedIncidentCode={selectedIncidentCode}
              onSelectIncidentAndShowMap={(code) => {
                setSelectedIncidentCode(code);
                switchDesktop(0);
              }}
              windSpeedKmh={windSpeedKmh}
              windFromDeg={windFromDeg}
              temperatureC={temperatureC}
              humidityPct={humidityPct}
              slopeDeg={slopeDeg}
              fwiScore={Math.round(
                (temperatureC * 0.8 +
                  windSpeedKmh * 0.75 +
                  (100 - humidityPct) * 0.45) *
                  0.65
              )}
              spreadAreasHa={spreadAreasHa}
              downwindRosMMin={downwindRosMMin}
              droneBackendOnline={droneBackendOnline}
              missionDecision={missionDecision}
              selectedDepotId={selectedDepotId}
              batteryPct={displayReturnBatteryPct}
              droneModel={depots.find((d) => d.depot_id === selectedDepotId)?.profile.model ?? null}
              droneCoveragePct={displayCoveragePct}
              droneSpeedKmh={telemetry ? Math.round(telemetry.speed_ms * 3.6) : 65}
              droneAltM={
                telemetry?.altitude_amsl_m
                  ? Math.round(telemetry.altitude_amsl_m)
                  : 410
              }
              droneScannedHa={
                scannedAreaHa !== null ? Math.round(scannedAreaHa) : null
              }
              flightElapsedSec={flightElapsedSec}
              totalFlightSec={totalFlightSec}
              hotspotsCount={
                detectionLayer.status === "ok" ? detectionLayer.total : null
              }
              mapDetectionsShown={detectionLayer.items.length}
              baselineStatus={baselineStatus}
              p3={p3}
              onAcknowledgeAlert={handleAcknowledgeAlert}
              onApplyPlacePresetToMap={(placeId) => {
                applyPlacePreset(placeId);
                switchDesktop(0);
                showToast(
                  `Critères ${PLACE_FIRE_ECOLOGY[placeId].label} appliqués à la propagation`
                );
              }}
            />
          </div>
          </div>
        </div>
      </div>

      {/* Interactive Modals */}
      <CockpitModals
        modal={activeModal}
        onClose={() => setActiveModal(null)}
        onInjectHotspot={(frpMw, dLat, dLon) => {
          const nextId = `FIRMS-SYN-${syntheticHotspots.length + 1}`;
          setSyntheticHotspots((prev) => [
            ...prev,
            {
              id: nextId,
              lat: DEFAULT_CENTER[0] + dLat,
              lon: DEFAULT_CENTER[1] + dLon,
              frpMw,
              time: simClockText,
              synthetic: true,
              sourceLabel: "Injecté dans le cockpit (local, non envoyé au backend)",
            },
          ]);
          showToast(`Point chaud ${nextId} (${frpMw} MW) injecté`);
        }}
        windSpeedKmh={windSpeedKmh}
        windFromDeg={windFromDeg}
        onApplyWind={handleCommitWind}
        depots={depots}
        selectedDepotId={selectedDepotId}
        depotAvailable={depotAvailable}
        batteryPct={batteryPct}
        maxGustKmh={maxGustKmh}
        coveragePlan={coveragePlan}
        planWind={planWind}
        launchWindows={launchWindows}
        onUpdateDepotPlan={async ({
          depotId,
          available,
          batteryPct: nextBatt,
          maxGustKmh: nextGust,
        }) => {
          setSelectedDepotId(depotId);
          setDepotAvailable(available);
          setBatteryPct(nextBatt);
          setMaxGustKmh(nextGust);
          await runCoveragePlan({
            depotId,
            avail: available,
            batt: nextBatt,
            gustKmh: nextGust,
          });
          showToast(`Plan UAV recalculé (${depotId} • ${nextBatt}%)`);
        }}
        onCheckLaunchWindows={async () => {
          if (!droneBackendOnline) {
            showToast("Backend Drone Ops hors ligne");
            return;
          }
          // Audit 4C: the same target and launch values as the plan on screen (was always INC-SYN-001).
          const res = await DroneApi.launchWindows({
            ...planTarget,
            depotId: selectedDepotId,
            available: depotAvailable,
            batteryPct,
            maxGustMs: maxGustKmh !== null ? maxGustKmh / 3.6 : null,
            horizonH: 6,
            stepMin: 60,
          });
          setLaunchWindows(res);
        }}
        baselineSnapshot={{
          windSpeedKmh: 28,
          windFromDeg: 315,
          batteryPct: 100,
          decision: "SIMULATED_GO",
          coveragePct: 96,
          returnBatteryPct: 24,
          etiLabel: "1 h 50 min",
        }}
        currentSnapshot={{
          windSpeedKmh,
          windFromDeg,
          batteryPct,
          decision: missionDecision ?? "INDISPONIBLE",
          coveragePct: displayCoveragePct,
          returnBatteryPct: displayReturnBatteryPct,
          etiLabel: etiGf02,
          reasonCodes: coveragePlan?.feasibility.reason_codes ?? [],
        }}
        scenarioDiffRaw={scenarioDiffRaw}
      />
    </div>
  );
}
