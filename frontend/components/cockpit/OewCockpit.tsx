"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  BellRing,
  CheckCircle2,
  Clock,
  Droplets,
  Flame,
  Languages,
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
} from "@/lib/fireSpreadModel";
import { UI_COPY, type UILang } from "@/lib/i18n";
import { cn, formatFlightDuration, haversineKm } from "@/lib/utils";
import {
  DroneApi,
  type DroneCoveragePlanResult,
  type DroneDepot,
  type DroneRouteSegment,
  type DroneTelemetrySnapshot,
  type LaunchWindowsResponse,
} from "@/services/droneApi";
import type { LatLon } from "@/types/wildfire";
import Silk from "@/components/cosmic/Silk";
import { CockpitMap } from "./CockpitMap";
import {
  CockpitIntelDesktop,
  type PlaceNotificationState,
  type SignalHistoryEntry,
} from "./CockpitIntelDesktop";
import { DroneMissionSidebar } from "./DroneMissionSidebar";
import type {
  CockpitHotspot,
  CockpitLayerState,
  CockpitZone,
} from "./CockpitMapCanvas";
import { type ActiveCockpitModal, CockpitModals } from "./CockpitModals";

const tx = (lang: UILang, fr: string, en: string, ar: string) =>
  lang === "en" ? en : lang === "ar" ? ar : fr;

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

interface CockpitIncidentOption {
  id: string;
  label: string;
  sourceKind: "firms" | "synthetic" | "preset";
  geometry?: { type: string; coordinates: unknown } | null;
}

const PRESET_INCIDENT_OPTIONS: CockpitIncidentOption[] = [
  {
    id: "KAB-0412",
    label: "Incident KAB-0412",
    sourceKind: "preset",
    geometry: DEFAULT_OBSERVED_GEOJSON,
  },
  {
    id: "INC-SYN-001",
    label: "Incident INC-SYN-001",
    sourceKind: "synthetic",
  },
  {
    id: "INC-DZ-2601",
    label: "Incident INC-DZ-2601",
    sourceKind: "preset",
    geometry: DEFAULT_OBSERVED_GEOJSON,
  },
];

function extractOuterRingLatLon(
  geometry: { type: string; coordinates: unknown } | null | undefined
): LatLon[] | null {
  if (!geometry || !Array.isArray(geometry.coordinates)) return null;
  let ring: unknown[] | null = null;
  if (geometry.type === "Polygon") {
    const poly = geometry.coordinates as unknown[][];
    ring = Array.isArray(poly[0]) ? poly[0] : null;
  } else if (geometry.type === "MultiPolygon") {
    const multi = geometry.coordinates as unknown[][][];
    let bestLen = 0;
    for (const poly of multi) {
      if (Array.isArray(poly) && Array.isArray(poly[0]) && poly[0].length > bestLen) {
        bestLen = poly[0].length;
        ring = poly[0];
      }
    }
  }
  if (!ring || ring.length < 3) return null;
  const pts: LatLon[] = [];
  for (const coord of ring) {
    if (
      Array.isArray(coord) &&
      coord.length >= 2 &&
      typeof coord[0] === "number" &&
      typeof coord[1] === "number" &&
      Number.isFinite(coord[0]) &&
      Number.isFinite(coord[1])
    ) {
      pts.push([coord[1], coord[0]]);
    }
  }
  return pts.length >= 3 ? pts : null;
}

function computeCentroidLatLon(ring: LatLon[]): LatLon {
  if (ring.length === 0) return [36.713, 4.153];
  const open =
    ring.length > 1 &&
    ring[0][0] === ring[ring.length - 1][0] &&
    ring[0][1] === ring[ring.length - 1][1]
      ? ring.slice(0, -1)
      : ring;
  const sum = open.reduce(
    (acc, [lat, lon]) => [acc[0] + lat, acc[1] + lon] as LatLon,
    [0, 0] as LatLon
  );
  return [sum[0] / open.length, sum[1] / open.length];
}

function pointInPolygon(point: LatLon, ring: LatLon[]): boolean {
  if (ring.length < 3) return false;
  const [py, px] = point;
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [yi, xi] = ring[i];
    const [yj, xj] = ring[j];
    const intersect =
      yi > py !== yj > py &&
      px < ((xj - xi) * (py - yi)) / (yj - yi + 1e-12) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

function buildFallbackLawnmower(
  center: LatLon,
  depotLonLat: [number, number] = [4.0459, 36.7118]
): DroneRouteSegment[] {
  const segs: DroneRouteSegment[] = [];
  const depot = depotLonLat;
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
    available: true,
    battery_pct: 100,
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
    available: true,
    battery_pct: 100,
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

const DEFAULT_ZONES: CockpitZone[] = [
  {
    id: "GF-01",
    name: "Réserve Yakouren",
    critical: false,
    category: "Réserve forestière protégée",
    exposureNote: "Chênaie-zène dense • Couloir écologique sensible",
    labelPos: [36.75, 4.49],
    polygon: [
      [36.732, 4.455],
      [36.768, 4.455],
      [36.768, 4.525],
      [36.732, 4.525],
      [36.732, 4.455],
    ],
  },
  {
    id: "GF-02",
    name: "Hôpital Azazga",
    critical: true,
    category: "Infrastructure hospitalière critique",
    exposureNote: "Urgences & patients • Priorité évacuation / pare-feu",
    labelPos: [36.718, 4.355],
    polygon: [
      [36.705, 4.332],
      [36.732, 4.332],
      [36.732, 4.378],
      [36.705, 4.378],
      [36.705, 4.332],
    ],
  },
];

const DEFAULT_HOTSPOTS: CockpitHotspot[] = [
  { id: "FIRMS-01", lat: 36.713, lon: 4.146, frpMw: 88.4, time: "14:12 UTC" },
  { id: "FIRMS-02", lat: 36.717, lon: 4.154, frpMw: 96.2, time: "14:21 UTC" },
  { id: "FIRMS-03", lat: 36.714, lon: 4.161, frpMw: 94.1, time: "14:28 UTC" },
  { id: "FIRMS-04", lat: 36.708, lon: 4.151, frpMw: 72.5, time: "14:30 UTC" },
  { id: "FIRMS-05", lat: 36.719, lon: 4.158, frpMw: 81.0, time: "14:32 UTC" },
];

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
  const [incidentOptions, setIncidentOptions] = useState<
    CockpitIncidentOption[]
  >(PRESET_INCIDENT_OPTIONS);
  const [selectedIncidentCode, setSelectedIncidentCode] =
    useState("KAB-0412");
  const [selectedDepotId, setSelectedDepotId] = useState("DEPOT-TIZI");
  const [depotAvailable, setDepotAvailable] = useState(true);
  const [batteryPct, setBatteryPct] = useState(100);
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
  const [focusedZoneId, setFocusedZoneId] = useState<string | null>(null);
  const [mapFocusRequest, setMapFocusRequest] = useState<{
    zoneId: string;
    position: LatLon;
    requestId: number;
  } | null>(null);
  const highlightedZoneId = hoveredZoneId ?? focusedZoneId;
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [rightSidebarOpen, setRightSidebarOpen] = useState(true);
  const [activeDesktop, setActiveDesktop] = useState<0 | 1>(0);
  const audioContextRef = useRef<AudioContext | null>(null);
  const audioUnlockedRef = useRef(false);
  const activeDesktopRef = useRef<0 | 1>(0);
  const desktopViewportRef = useRef<HTMLDivElement | null>(null);
  const lastSwipeAtRef = useRef<number>(0);

  const switchDesktop = useCallback((idx: 0 | 1) => {
    activeDesktopRef.current = idx;
    setActiveDesktop(idx);
  }, []);

  const playAlertSound = useCallback(
    (level: "ready" | "warning" | "critical") => {
      if (!audioUnlockedRef.current || typeof window === "undefined") return;

      const context = audioContextRef.current ?? new AudioContext();
      audioContextRef.current = context;

      const scheduleAlert = () => {
        const frequencies =
          level === "critical"
            ? [880, 660, 880]
            : level === "warning"
              ? [660, 520]
              : [520, 740];
        const startAt = context.currentTime + 0.015;

        frequencies.forEach((frequency, index) => {
          const oscillator = context.createOscillator();
          const gain = context.createGain();
          const noteStart = startAt + index * 0.14;
          oscillator.type = level === "critical" ? "square" : "sine";
          oscillator.frequency.setValueAtTime(frequency, noteStart);
          gain.gain.setValueAtTime(0.0001, noteStart);
          gain.gain.linearRampToValueAtTime(
            level === "critical" ? 0.075 : 0.055,
            noteStart + 0.012
          );
          gain.gain.exponentialRampToValueAtTime(0.0001, noteStart + 0.12);
          oscillator.connect(gain);
          gain.connect(context.destination);
          oscillator.start(noteStart);
          oscillator.stop(noteStart + 0.13);
        });
      };

      if (context.state === "suspended") {
        void context.resume().then(scheduleAlert).catch(() => undefined);
      } else if (context.state === "running") {
        scheduleAlert();
      }
    },
    []
  );

  useEffect(() => {
    const unlockAudio = () => {
      audioUnlockedRef.current = true;
      const context = audioContextRef.current ?? new AudioContext();
      audioContextRef.current = context;
      if (context.state === "suspended") {
        void context.resume().catch(() => undefined);
      }
    };

    window.addEventListener("pointerdown", unlockAudio, {
      capture: true,
      once: true,
    });
    window.addEventListener("keydown", unlockAudio, { capture: true, once: true });

    return () => {
      window.removeEventListener("pointerdown", unlockAudio, true);
      window.removeEventListener("keydown", unlockAudio, true);
    };
  }, []);

  useEffect(
    () => () => {
      const context = audioContextRef.current;
      audioContextRef.current = null;
      if (context && context.state !== "closed") void context.close();
    },
    []
  );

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
  const [hotspots, setHotspots] = useState<CockpitHotspot[]>(DEFAULT_HOTSPOTS);
  const [frpSeries, setFrpSeries] = useState([
    { t: "12h", frp: 36 },
    { t: "12h30", frp: 48 },
    { t: "13h", frp: 54 },
    { t: "13h30", frp: 72 },
    { t: "14h", frp: 96 },
    { t: "14h30", frp: 92 },
    { t: "15h", frp: 84 },
  ]);

  // Coverage & Live Mission State
  const [coveragePlan, setCoveragePlan] =
    useState<DroneCoveragePlanResult | null>(null);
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

  const activeIncidentOption = useMemo(
    () =>
      incidentOptions.find((item) => item.id === selectedIncidentCode) ??
      PRESET_INCIDENT_OPTIONS[0],
    [incidentOptions, selectedIncidentCode]
  );

  const activeObservedGeoJson = useMemo(
    () => activeIncidentOption.geometry ?? DEFAULT_OBSERVED_GEOJSON,
    [activeIncidentOption]
  );

  const activeObservedPerimeter = useMemo(
    () =>
      extractOuterRingLatLon(activeIncidentOption.geometry) ??
      DEFAULT_OBSERVED_PERIMETER,
    [activeIncidentOption]
  );

  const activeFireCentroid = useMemo(
    () => computeCentroidLatLon(activeObservedPerimeter),
    [activeObservedPerimeter]
  );

  const nearestDepotId = useMemo(() => {
    if (depots.length === 0) return "DEPOT-TIZI";
    let bestId = depots[0].depot_id;
    let bestDist = Number.POSITIVE_INFINITY;
    for (const d of depots) {
      const dist = haversineKm(
        d.lat,
        d.lon,
        activeFireCentroid[0],
        activeFireCentroid[1]
      );
      if (dist < bestDist) {
        bestDist = dist;
        bestId = d.depot_id;
      }
    }
    return bestId;
  }, [depots, activeFireCentroid]);

  useEffect(() => {
    if (selectedIncidentCode === "KAB-0412") {
      return;
    }
    let cancelled = false;
    const lats = activeObservedPerimeter.map(([lat]) => lat);
    const lons = activeObservedPerimeter.map(([, lon]) => lon);
    const bbox = [
      Math.min(...lons).toFixed(4),
      Math.min(...lats).toFixed(4),
      Math.max(...lons).toFixed(4),
      Math.max(...lats).toFixed(4),
    ].join(",");

    const fallbackSpots = (): CockpitHotspot[] => {
      const pts: CockpitHotspot[] = [
        {
          id: `${selectedIncidentCode}-H1`,
          lat: activeFireCentroid[0],
          lon: activeFireCentroid[1],
          frpMw: 86.4,
          time: "14:25 UTC",
        },
      ];
      const step = Math.max(1, Math.floor(activeObservedPerimeter.length / 4));
      for (let i = 0; i < activeObservedPerimeter.length && pts.length < 5; i += step) {
        const [vLat, vLon] = activeObservedPerimeter[i];
        const candidate: LatLon = [
          (vLat + activeFireCentroid[0]) / 2,
          (vLon + activeFireCentroid[1]) / 2,
        ];
        if (!pointInPolygon(candidate, activeObservedPerimeter)) continue;
        pts.push({
          id: `${selectedIncidentCode}-H${pts.length + 1}`,
          lat: candidate[0],
          lon: candidate[1],
          frpMw: Math.round((58 + pts.length * 9.5) * 10) / 10,
          time: "14:30 UTC",
        });
      }
      return pts;
    };

    fetch(`/backend/api/v1/detections?bbox=${encodeURIComponent(bbox)}&limit=120`)
      .then((r) => (r.ok ? r.json() : []))
      .then((rows: Array<{
        id?: string;
        lat?: number;
        lon?: number;
        frp_mw?: number | null;
        acquired_at?: string;
      }>) => {
        if (cancelled) return;
        const insideRows = Array.isArray(rows)
          ? rows.filter(
              (row) =>
                typeof row.lat === "number" &&
                typeof row.lon === "number" &&
                pointInPolygon([row.lat, row.lon], activeObservedPerimeter)
            )
          : [];
        if (insideRows.length > 0) {
          setHotspots(
            insideRows.slice(0, 80).map((row, idx) => ({
              id: row.id ?? `${selectedIncidentCode}-${idx + 1}`,
              lat: row.lat as number,
              lon: row.lon as number,
              frpMw:
                typeof row.frp_mw === "number" && Number.isFinite(row.frp_mw)
                  ? Math.round(row.frp_mw * 10) / 10
                  : 48.0,
              time: row.acquired_at
                ? `${row.acquired_at.slice(11, 16)} UTC`
                : "14:30 UTC",
            }))
          );
        } else {
          setHotspots(fallbackSpots());
        }
      })
      .catch(() => {
        if (!cancelled) setHotspots(fallbackSpots());
      });

    return () => {
      cancelled = true;
    };
  }, [selectedIncidentCode, activeObservedPerimeter, activeFireCentroid]);

  // Load real depots & initial coverage plan from OEW Drone Ops backend (:8001)
  const runCoveragePlan = useCallback(
    async (opts?: {
      depotId?: string;
      avail?: boolean;
      batt?: number;
      gustKmh?: number | null;
    }) => {
      const targetDepot = opts?.depotId ?? selectedDepotId;
      const targetAvail = opts?.avail ?? depotAvailable;
      const targetBatt = opts?.batt ?? batteryPct;
      const targetGust = opts?.gustKmh !== undefined ? opts.gustKmh : maxGustKmh;

      try {
        const plan = await DroneApi.planCoverage({
          ...(activeIncidentOption.sourceKind === "synthetic"
            ? { incidentId: activeIncidentOption.id }
            : { incidentGeometry: activeObservedGeoJson }),
          depotId: targetDepot,
          available: targetAvail,
          batteryPct: targetBatt,
          maxGustMs: targetGust !== null ? targetGust / 3.6 : null,
        });
        setCoveragePlan(plan);
        setDroneBackendOnline(true);
      } catch {
        // Keep clean fallback if offline
      }
    },
    [
      selectedDepotId,
      depotAvailable,
      batteryPct,
      maxGustKmh,
      activeIncidentOption,
      activeObservedGeoJson,
    ]
  );

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [, fetchedDepots, syntheticList, firmsList] = await Promise.all([
          DroneApi.health(),
          DroneApi.listDepots(),
          DroneApi.listSyntheticIncidents().catch(() => []),
          fetch("/backend/api/v1/incidents")
            .then((r) => (r.ok ? r.json() : []))
            .catch(() => []),
        ]);
        if (cancelled) return;
        setDroneBackendOnline(true);
        if (fetchedDepots.length > 0) setDepots(fetchedDepots);

        const merged: CockpitIncidentOption[] = [];
        const seen = new Set<string>();

        if (Array.isArray(firmsList)) {
          for (const item of firmsList as Array<{
            id?: string;
            current_state?: string;
            observed_geometry?: { type: string; coordinates: unknown };
          }>) {
            if (!item?.id || seen.has(item.id)) continue;
            seen.add(item.id);
            merged.push({
              id: item.id,
              label: `FIRMS ${item.id}${item.current_state ? ` (${item.current_state})` : ""}`,
              sourceKind: "firms",
              geometry: item.observed_geometry ?? null,
            });
          }
        }

        if (Array.isArray(syntheticList)) {
          for (const item of syntheticList) {
            if (!item?.incident_id || seen.has(item.incident_id)) continue;
            seen.add(item.incident_id);
            merged.push({
              id: item.incident_id,
              label: `Incident ${item.incident_id}`,
              sourceKind: "synthetic",
              geometry: item.geometry ?? null,
            });
          }
        }

        for (const preset of PRESET_INCIDENT_OPTIONS) {
          if (!seen.has(preset.id)) {
            seen.add(preset.id);
            merged.push(preset);
          }
        }

        if (merged.length > 0) setIncidentOptions(merged);

        await runCoveragePlan({
          depotId: nearestDepotId,
          avail: true,
          batt: 100,
        });
      } catch {
        if (!cancelled) setDroneBackendOnline(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [runCoveragePlan, nearestDepotId]);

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
    const activeDepot =
      depots.find((d) => d.depot_id === selectedDepotId) ?? depots[0];
    const depotLonLat: [number, number] = activeDepot
      ? [activeDepot.lon, activeDepot.lat]
      : [4.0459, 36.7118];
    return buildFallbackLawnmower(activeFireCentroid, depotLonLat);
  }, [coveragePlan, depots, selectedDepotId, activeFireCentroid]);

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
        activeObservedPerimeter,
        activeFireCentroid,
        1,
        envConditions
      ),
    [activeObservedPerimeter, activeFireCentroid, envConditions]
  );
  const forecast3h = useMemo(
    () =>
      buildPhysicalSpreadContour(
        activeObservedPerimeter,
        activeFireCentroid,
        3,
        envConditions
      ),
    [activeObservedPerimeter, activeFireCentroid, envConditions]
  );
  const forecast6h = useMemo(
    () =>
      buildPhysicalSpreadContour(
        activeObservedPerimeter,
        activeFireCentroid,
        6,
        envConditions
      ),
    [activeObservedPerimeter, activeFireCentroid, envConditions]
  );

  const spreadAreasHa = useMemo(
    () => ({
      obs: computePolygonAreaHa(activeObservedPerimeter),
      h1: computePolygonAreaHa(forecast1h),
      h3: computePolygonAreaHa(forecast3h),
      h6: computePolygonAreaHa(forecast6h),
    }),
    [activeObservedPerimeter, forecast1h, forecast3h, forecast6h]
  );

  const downwindRosMMin = useMemo(
    () => computeDirectionalRosMMin((windFromDeg + 180) % 360, envConditions),
    [windFromDeg, envConditions]
  );

  const gf02Threat = useMemo(
    () =>
      estimateZoneThreat(
        activeObservedPerimeter,
        activeFireCentroid,
        DEFAULT_ZONES[1].polygon,
        envConditions
      ),
    [activeObservedPerimeter, activeFireCentroid, envConditions]
  );

  const gf01Threat = useMemo(
    () =>
      estimateZoneThreat(
        activeObservedPerimeter,
        activeFireCentroid,
        DEFAULT_ZONES[0].polygon,
        envConditions
      ),
    [activeObservedPerimeter, activeFireCentroid, envConditions]
  );

  // Automatic danger notifications + per-place signal history
  const [placeNotifications, setPlaceNotifications] = useState<
    Record<string, PlaceNotificationState>
  >({
    "GF-02": {
      zoneId: "GF-02",
      zoneName: DEFAULT_ZONES[1].name,
      notified: true,
      count: 1,
      lastSentAt: "Auto",
    },
    "GF-03": {
      zoneId: "GF-03",
      zoneName: "Parc National El Kala",
      notified: true,
      count: 1,
      lastSentAt: "Auto",
    },
  });

  const [signalHistory, setSignalHistory] = useState<SignalHistoryEntry[]>([
    {
      id: "sig-init-tizi",
      placeId: "TIZI",
      zoneId: "GF-02",
      targetName: DEFAULT_ZONES[1].name,
      triggerType: "AUTO",
      attempt: 1,
      sentAt: "12:00:00",
    },
    {
      id: "sig-init-kala",
      placeId: "KALA",
      zoneId: "GF-03",
      targetName: "Parc National El Kala",
      triggerType: "AUTO",
      attempt: 1,
      sentAt: "12:00:00",
    },
  ]);

  useEffect(() => {
    const checks = [
      { zone: DEFAULT_ZONES[1], threat: gf02Threat },
      { zone: DEFAULT_ZONES[0], threat: gf01Threat },
    ];
    const newlyEndangered = checks.filter(({ zone, threat }) => {
      const inDanger =
        zone.critical ||
        threat.criticality === "CRITIQUE" ||
        threat.criticality === "MENACÉE";
      return inDanger && !placeNotifications[zone.id];
    });
    if (newlyEndangered.length === 0) return;

    const timer = window.setTimeout(() => {
      const nowLabel = new Date().toLocaleTimeString("fr-FR", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
      setPlaceNotifications((prev) => {
        const next = { ...prev };
        for (const { zone } of newlyEndangered) {
          if (!next[zone.id]) {
            next[zone.id] = {
              zoneId: zone.id,
              zoneName: zone.name,
              notified: true,
              count: 1,
              lastSentAt: nowLabel,
            };
          }
        }
        return next;
      });
      setSignalHistory((prev) => [
        ...newlyEndangered.map(({ zone }, idx) => ({
          id: `sig-auto-${zone.id}-${Date.now()}-${idx}`,
          placeId: (zone.id === "GF-03" ? "KALA" : "TIZI") as "TIZI" | "KALA",
          zoneId: zone.id,
          targetName: zone.name,
          triggerType: "AUTO" as const,
          attempt: 1,
          sentAt: nowLabel,
        })),
        ...prev,
      ]);
      const first = newlyEndangered[0];
      playAlertSound(
        first.threat.criticality === "CRITIQUE" ? "critical" : "warning"
      );
      showToast(`Alerte automatique envoyée → ${first.zone.name}`);
      void fetch("/backend/api/v1/threats/INC-SYN-001/assess", {
        method: "POST",
      }).catch(() => null);
    }, 0);

    return () => window.clearTimeout(timer);
  }, [gf01Threat, gf02Threat, placeNotifications, playAlertSound, showToast]);

  const handleResendPlaceAlert = useCallback(
    (zoneId: string, zoneName: string) => {
      const nowLabel = new Date().toLocaleTimeString("fr-FR", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
      const currentCount = placeNotifications[zoneId]?.count ?? 0;
      const nextCount = currentCount + 1;
      setPlaceNotifications((prev) => ({
        ...prev,
        [zoneId]: {
          zoneId,
          zoneName,
          notified: true,
          count: (prev[zoneId]?.count ?? 0) + 1,
          lastSentAt: nowLabel,
        },
      }));
      const placeId: "TIZI" | "KALA" = zoneId === "GF-03" ? "KALA" : "TIZI";
      setSignalHistory((prev) => [
        {
          id: `sig-manual-${zoneId}-${Date.now()}-${nextCount}`,
          placeId,
          zoneId,
          targetName: zoneName,
          triggerType: "RELANCE",
          attempt: nextCount,
          sentAt: nowLabel,
        },
        ...prev,
      ]);
      showToast(`Signal d'urgence relancé → ${zoneName} (×${nextCount})`);
      playAlertSound("critical");
      void fetch("/backend/api/v1/threats/INC-SYN-001/assess", {
        method: "POST",
      }).catch(() => null);
    },
    [placeNotifications, playAlertSound, showToast]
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

  const displayReturnBatteryPct = telemetry?.battery_pct !== undefined && telemetry?.battery_pct !== null
    ? Math.round(telemetry.battery_pct)
    : coveragePlan?.feasibility.battery_margin_pct !== undefined &&
        coveragePlan?.feasibility.battery_margin_pct !== null
      ? Math.max(0, Math.round(coveragePlan.feasibility.battery_margin_pct))
      : 24;

  const scannedAreaHa = coveragePlan
    ? (coveragePlan.target_area_m2 / 10000) * (displayCoveragePct / 100)
    : null;

  const missionDecision =
    windSpeedKmh > 42 ||
    (coveragePlan !== null && coveragePlan.coverage_fraction < 0.99)
      ? "SIMULATED_NO_GO"
      : coveragePlan?.feasibility.decision ?? "SIMULATED_GO";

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
            batteryPct,
          });
          setScenarioDiffRaw(diff);
        } catch {
          // ignore if scenario store resets
        }
      }
      await runCoveragePlan();
      showToast(`Vent mis à jour: ${Math.round(spd)} km/h (${dir}°)`);
    },
    [droneBackendOnline, selectedDepotId, batteryPct, runCoveragePlan, showToast]
  );

  const handleTogglePlay = async () => {
    const nextPlay = !isPlaying;
    if (nextPlay && !missionId && missionDecision === "SIMULATED_NO_GO") {
      showToast(
        "NO GO : batterie ou conditions insuffisantes pour couvrir tout le polygone"
      );
      return;
    }
    setIsPlaying(nextPlay);

    if (!droneBackendOnline) return;
    try {
      if (!missionId && nextPlay) {
        const created = await DroneApi.createMission({
          ...(activeIncidentOption.sourceKind === "synthetic"
            ? { incidentId: activeIncidentOption.id }
            : { incidentGeometry: activeObservedGeoJson }),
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
      className="cockpit-readable font-medium relative flex min-h-screen flex-col overflow-x-clip text-white"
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
        {/* Compact hanging command switcher — overlays the workspace without a full bar. */}
        <nav
          aria-label="Navigation du cockpit"
          className="no-print pointer-events-auto fixed left-1/2 top-0 z-[1050] flex max-w-[calc(100vw-24px)] -translate-x-1/2 items-center gap-1 rounded-b-2xl border border-t-0 border-[#38BDF8]/25 bg-[#050814]/88 p-1.5 shadow-[0_14px_38px_rgba(0,0,0,.48),0_0_24px_rgba(56,189,248,.10)] backdrop-blur-xl"
        >
          <Link
            href="/"
            aria-label="Retour à l’accueil M7ARI9"
            className="group flex shrink-0 items-center gap-2 rounded-xl px-2 py-1.5 focus-visible:outline-2 focus-visible:outline-[#38BDF8]"
          >
            <Image
              src="/images/logo.svg"
              alt=""
              width={24}
              height={24}
              className="h-6 w-6 object-contain"
            />
            <span className="font-display text-[14px] font-semibold tracking-[0.04em] text-white sm:text-[16px] sm:tracking-[0.06em]">
              M7ARI9
            </span>
          </Link>

          <span aria-hidden="true" className="mx-0.5 hidden h-6 w-px bg-white/12 sm:block" />

          <div className="astro-well flex items-center rounded-xl p-0.5 font-mono text-[11px]">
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
              <MapPin className="hidden h-3 w-3 sm:block" />
              <span className="hidden sm:inline">01 {tx(lang, "Carte", "Map", "الخريطة")}</span>
              <span className="sm:hidden">{tx(lang, "Carte", "Map", "الخريطة")}</span>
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
              <Activity className="hidden h-3 w-3 sm:block" />
              <span className="hidden sm:inline">02 {tx(lang, "Intel & Lieux", "Intelligence & Places", "المعلومات والمواقع")}</span>
              <span className="sm:hidden">{tx(lang, "Intel", "Intel", "المعلومات")}</span>
            </button>
          </div>

          <span aria-hidden="true" className="mx-0.5 hidden h-6 w-px bg-white/12 sm:block" />

          <button
            type="button"
            onClick={() =>
              setLang((current) =>
                current === "fr" ? "en" : current === "en" ? "ar" : "fr"
              )
            }
            title={tx(lang, "Changer la langue", "Change language", "تغيير اللغة")}
            aria-label={`${tx(lang, "Langue active", "Active language", "اللغة الحالية")} ${lang.toUpperCase()}`}
            className="astro-well astro-hover inline-flex shrink-0 items-center gap-1.5 rounded-xl px-2.5 py-2 font-mono text-[11px] font-semibold uppercase text-[#7DD3FC]"
          >
            <Languages className="hidden h-4 w-4 sm:block" />
            <span>{lang}</span>
          </button>

        </nav>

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
              lang={lang}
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
              observedPerimeter={activeObservedPerimeter}
              forecast1h={forecast1h}
              forecast3h={forecast3h}
              forecast6h={forecast6h}
              timelineHoursOffset={timelineMinutes / 60}
              hotspots={hotspots}
              zones={DEFAULT_ZONES}
              zoneThreats={{
                "GF-02": gf02Threat,
                "GF-01": gf01Threat,
              }}
              hoveredZoneId={highlightedZoneId}
              onHoverZone={setHoveredZoneId}
              focusRequest={mapFocusRequest}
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
              placeNotifications={placeNotifications}
              onResendPlaceAlert={handleResendPlaceAlert}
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
                    onChange={(e) => {
                      const nextId = e.target.value;
                      setSelectedIncidentCode(nextId);
                      setMissionId(null);
                      setTelemetry(null);
                      setIsPlaying(false);
                      if (nextId === "KAB-0412") {
                        setHotspots(DEFAULT_HOTSPOTS);
                      }
                      const nextOpt = incidentOptions.find(
                        (item) => item.id === nextId
                      );
                      const nextRing =
                        extractOuterRingLatLon(nextOpt?.geometry) ??
                        DEFAULT_OBSERVED_PERIMETER;
                      const nextCentroid = computeCentroidLatLon(nextRing);
                      let bestId = depots[0]?.depot_id ?? "DEPOT-TIZI";
                      let bestDist = Number.POSITIVE_INFINITY;
                      for (const d of depots) {
                        const dist = haversineKm(
                          d.lat,
                          d.lon,
                          nextCentroid[0],
                          nextCentroid[1]
                        );
                        if (dist < bestDist) {
                          bestDist = dist;
                          bestId = d.depot_id;
                        }
                      }
                      setSelectedDepotId(bestId);
                      setMapFocusRequest({
                        zoneId: nextId,
                        position: nextCentroid,
                        requestId: Date.now(),
                      });
                    }}
                    className="min-w-0 truncate bg-transparent font-display text-[17px] font-semibold text-white focus:outline-none cursor-pointer"
                  >
                    {incidentOptions.map((opt) => (
                      <option key={opt.id} value={opt.id} className="bg-[#080D1B]">
                        {opt.label}
                      </option>
                    ))}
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
                <span className="font-mono text-[#F6D583]">FIRMS + EONET</span>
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
                    {tx(lang, "Température", "Temperature", "درجة الحرارة")}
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
                    {tx(lang, "Humidité", "Humidity", "الرطوبة")}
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
                    {tx(lang, "Indice de danger d’incendie", "Fire danger index", "مؤشر خطر الحريق")}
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
                    {tx(lang, "Rafales", "Wind gusts", "هبات الرياح")}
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

          {/* FRP (MW) Sparkline Chart */}
          <div className="border-b border-[#E5B84B]/18 pb-3">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="font-light font-mono text-[11px] uppercase tracking-wider text-white">
                FRP (MW)
              </span>
              <span className="font-mono text-[12px] font-medium text-[#F6D583] tabular-nums">
                {frpSeries[frpSeries.length - 1]?.frp ?? 84} MW
              </span>
            </div>
            <div className="h-[104px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={frpSeries}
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
                    tick={{ fill: "#FFFFFF", fontSize: 12, fontWeight: 400 }}
                    axisLine={{ stroke: "rgba(229,184,75,0.2)" }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fill: "#FFFFFF", fontSize: 12, fontWeight: 400 }}
                    axisLine={false}
                    tickLine={false}
                    domain={[0, 120]}
                  />
                  <RechartsTooltip
                    contentStyle={{
                      backgroundColor: "rgba(7, 11, 24, 0.92)",
                      borderColor: "rgba(229, 184, 75, 0.32)",
                      borderRadius: "8px",
                      fontSize: "13px",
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
                  {[
                    { zone: DEFAULT_ZONES[1], threat: gf02Threat },
                    { zone: DEFAULT_ZONES[0], threat: gf01Threat },
                  ].map(({ zone, threat }) => {
                    const isHovered = highlightedZoneId === zone.id;
                    return (
                      <tr
                        key={zone.id}
                        tabIndex={0}
                        role="button"
                        aria-label={`Voir ${zone.name} sur la carte`}
                        onClick={() => {
                          setFocusedZoneId(zone.id);
                          setLayers((current) => ({ ...current, zones: true }));
                          setMapFocusRequest((current) => ({
                            zoneId: zone.id,
                            position: zone.labelPos,
                            requestId: (current?.requestId ?? 0) + 1,
                          }));
                          switchDesktop(0);
                        }}
                        onKeyDown={(event) => {
                          if (event.key !== "Enter" && event.key !== " ") return;
                          event.preventDefault();
                          setFocusedZoneId(zone.id);
                          setLayers((current) => ({ ...current, zones: true }));
                          setMapFocusRequest((current) => ({
                            zoneId: zone.id,
                            position: zone.labelPos,
                            requestId: (current?.requestId ?? 0) + 1,
                          }));
                          switchDesktop(0);
                        }}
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

              {/* Automatic Danger Alerts + Repeat Signal Controls */}
              <div className="mt-2.5 space-y-1.5">
                {[
                  { zone: DEFAULT_ZONES[1], threat: gf02Threat },
                  { zone: DEFAULT_ZONES[0], threat: gf01Threat },
                ]
                  .filter(
                    ({ zone, threat }) =>
                      zone.critical ||
                      threat.criticality === "CRITIQUE" ||
                      threat.criticality === "MENACÉE"
                  )
                  .map(({ zone }) => {
                    const notif = placeNotifications[zone.id];
                    return (
                      <div
                        key={`alert-${zone.id}`}
                        className="astro-well flex items-center justify-between gap-2 rounded-lg border border-[#EF4444]/35 px-2.5 py-1.5 font-mono text-[10px]"
                      >
                        <div className="min-w-0">
                          <div className="truncate font-semibold text-white">
                            {zone.name}
                          </div>
                          <div className="flex items-center gap-1 text-[9px] font-medium text-[#4ADE80]">
                            <CheckCircle2 className="h-3 w-3 shrink-0" />
                            <span>
                              {tx(lang, "Notifié", "Notified", "تم الإبلاغ")} ×{notif?.count ?? 1}
                              {notif?.lastSentAt ? ` • ${notif.lastSentAt}` : ""}
                            </span>
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() =>
                            handleResendPlaceAlert(zone.id, zone.name)
                          }
                          title={tx(lang, "Envoyer un nouveau signal d’alerte", "Send another alert", "إرسال تنبيه جديد")}
                          className="inline-flex shrink-0 items-center gap-1 rounded-md bg-[#EF4444] px-2 py-1 text-[9px] font-bold text-white shadow-[0_2px_8px_rgba(239,68,68,0.45)] transition hover:bg-[#DC2626] active:scale-95"
                        >
                          <BellRing className="h-2.5 w-2.5" />
                          <span>{tx(lang, "Signaler encore", "Send alert again", "إرسال التنبيه مجدداً")}</span>
                        </button>
                      </div>
                    );
                  })}
              </div>

              {/* Floating Place Information Card on Hover (row or map polygon) */}
              {highlightedZoneId &&
                (() => {
                  const zone = DEFAULT_ZONES.find(
                    (z) => z.id === highlightedZoneId
                  );
                  const threat =
                    highlightedZoneId === "GF-02" ? gf02Threat : gf01Threat;
                  if (!zone) return null;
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
              className={cn(
                "rounded px-1.5 py-0.5 font-mono text-[9px] font-semibold",
                missionDecision === "SIMULATED_GO"
                  ? "bg-[#22C55E]/20 text-[#4ADE80]"
                  : "bg-[#EF4444]/20 text-[#FCA5A5]"
              )}
            >
              {missionDecision === "SIMULATED_GO" ? "GO" : "NO"}
            </span>
          </div>
        )}

        {/* RIGHT DEDICATED DRONE MISSION + LIVE VIDEO SIDEBAR */}
        <DroneMissionSidebar
          lang={lang}
          copy={copy}
          onExport={() => window.print()}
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
          batteryRemainingMin={
            telemetry?.battery_time_remaining_s !== null &&
            telemetry?.battery_time_remaining_s !== undefined
              ? Math.round(telemetry.battery_time_remaining_s / 60)
              : coveragePlan?.feasibility.battery_remaining_s
                ? Math.round(coveragePlan.feasibility.battery_remaining_s / 60)
                : null
          }
          flightElapsedSec={flightElapsedSec}
          totalFlightSec={totalFlightSec}
        />
          </div>

          {/* DESKTOP 2: PER-PLACE WEATHER, INCIDENTS & INTEL DASHBOARD */}
          <div className="flex h-screen min-h-0 w-full shrink-0 flex-col overflow-hidden">
            <CockpitIntelDesktop
              lang={lang}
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
              gf02Threat={gf02Threat}
              gf01Threat={gf01Threat}
              droneBackendOnline={droneBackendOnline}
              missionDecision={missionDecision}
              selectedDepotId={selectedDepotId}
              batteryPct={displayReturnBatteryPct}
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
              hotspotsCount={hotspots.length}
              placeNotifications={placeNotifications}
              signalHistory={signalHistory}
              onResendPlaceAlert={handleResendPlaceAlert}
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
          const nextId = `FIRMS-SYN-${hotspots.length + 1}`;
          setHotspots((prev) => [
            ...prev,
            {
              id: nextId,
              lat: DEFAULT_CENTER[0] + dLat,
              lon: DEFAULT_CENTER[1] + dLon,
              frpMw,
              time: simClockText,
            },
          ]);
          setFrpSeries((prev) => [
            ...prev.slice(0, -1),
            { t: "15h", frp: Math.round(frpMw) },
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
          const res = await DroneApi.launchWindows({
            incidentId: "INC-SYN-001",
            depotId: selectedDepotId,
            available: depotAvailable,
            batteryPct,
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
          decision: missionDecision,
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
