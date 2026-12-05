"use client";

import React, { useEffect, useMemo, useState } from "react";
import { MedicalResponseCard } from "./MedicalResponseCard";
import Image from "next/image";
import { BaselineQualityDetails } from "./BaselineQualityDetails";
import {
  Activity,
  AlertTriangle,
  Battery,
  BellRing,
  CheckCircle2,
  Clock,
  CloudSun,
  Crosshair,
  Droplets,
  Gauge,
  MapPin,
  Satellite,
  Scan,
  ShieldAlert,
  Thermometer,
  Trees,
  Wind,
} from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  MOCK_INCIDENTS,
  MOCK_WEATHER_BY_LOCATION,
} from "@/data/mockAlgeriaData";
import { PLACE_FIRE_ECOLOGY } from "@/lib/fireSpreadModel";
import {
  cn,
  compassDirection,
  formatDateTimeUtc,
  formatFlightDuration,
} from "@/lib/utils";
import {
  DroneApi,
  P4_DECISION_LABELS,
  baselineFlagLabel,
  type BaselineDetection,
  type BaselineStatus,
  type DroneDecision,
} from "@/services/droneApi";
import {
  P3Api,
  P3_ALERT_TYPE_LABELS,
  P3_SEVERITY_LABELS,
  p3CategoryLabel,
  p3EventLabel,
  p3ScoreParts,
  p3ZoneImpacts,
  p3ZoneStatusText,
  type P3Alert,
  type P3AlertEvent,
  type P3Severity,
  type P3Snapshot,
} from "@/services/p3Api";

// Audit 4A: M0 detections shown for the active place: the newest ones within
// ±PLACE_DETECTION_BOX_DEG of its coordinates (about 11 km north-south), with the total.
const PLACE_DETECTION_BOX_DEG = 0.1;
const PLACE_DETECTION_LIMIT = 6;

function formatCount(n: number): string {
  return n.toLocaleString("fr-FR");
}

interface PlaceDashboardItem {
  id: "TIZI" | "KALA";
  name: string;
  subtitle: string;
  image: string;
  badge: string;
  tone: "critical" | "warning" | "info" | "gold";
  coords: [number, number];
  tempC: number;
  humidityPct: number;
  windKmh: number;
  windFromDeg: number;
  gustKmh: number;
  precipMm: number;
  pressureHpa: number;
  fwi: number;
  speciesLabel: string;
  fuelLabel: string;
  lfmcPct: number;
  canopyCoverPct: number;
  fuelLoadTHa: number;
  litterDepthCm: number;
  drynessIndex: number;
  slopeDeg: number;
  uphillDeg: number;
  rosMMin: number;
  areaLabel: string;
  extraNote: string;
  weatherStationKey: string;
  detectionIncidentId: string;
  incidentId?: string;
}

export interface CockpitIntelDesktopProps {
  onBackToMap: () => void;
  selectedIncidentCode: string;
  onSelectIncidentAndShowMap: (code: string) => void;
  onApplyPlacePresetToMap?: (placeId: "TIZI" | "KALA") => void;
  windSpeedKmh: number;
  windFromDeg: number;
  temperatureC: number;
  humidityPct: number;
  slopeDeg: number;
  fwiScore: number;
  spreadAreasHa: { obs: number; h1: number | null; h3: number | null; h6: number | null };
  downwindRosMMin: number;
  droneBackendOnline: boolean;
  missionDecision: DroneDecision | null;
  selectedDepotId: string;
  /** Telemetry battery in flight, else the battery the P4 plan expects at landing; null = unknown. */
  batteryPct: number | null;
  droneModel?: string | null;
  droneCoveragePct?: number | null;
  droneSpeedKmh?: number;
  droneAltM?: number;
  droneScannedHa?: number | null;
  flightElapsedSec?: number;
  totalFlightSec?: number;
  /** FIRMS detections of the M0 baseline in the map's box; null when unavailable. */
  hotspotsCount: number | null;
  mapDetectionsShown?: number;
  baselineStatus?: BaselineStatus | null;
  /** Audit 4B: protected zones, threats and alerts from P2/P3. */
  p3: P3Snapshot;
  onAcknowledgeAlert?: (alertId: string) => Promise<void>;
}

export function CockpitIntelDesktop({
  selectedIncidentCode,
  onSelectIncidentAndShowMap,
  onApplyPlacePresetToMap,
  windSpeedKmh,
  windFromDeg,
  temperatureC,
  humidityPct,
  slopeDeg,
  fwiScore,
  spreadAreasHa,
  downwindRosMMin,
  missionDecision,
  batteryPct,
  droneModel = null,
  droneCoveragePct,
  droneSpeedKmh,
  droneAltM,
  droneScannedHa = null,
  flightElapsedSec,
  totalFlightSec,
  hotspotsCount,
  mapDetectionsShown,
  baselineStatus,
  droneBackendOnline,
  p3,
  onAcknowledgeAlert,
}: CockpitIntelDesktopProps) {
  const [selectedPlaceId, setSelectedPlaceId] = useState<"TIZI" | "KALA">("TIZI");

  const places = useMemo<PlaceDashboardItem[]>(() => {
    const tiziEco = PLACE_FIRE_ECOLOGY.TIZI;
    const tiziPlace: PlaceDashboardItem = {
      id: "TIZI",
      name: "Tizi Ouzou",
      subtitle: "Djurdjura • Massif Kabylie & Yakouren",
      image: "/images/places/tizi-ouzou.jpg",
      badge: "ACTIF",
      tone: "critical",
      coords: [36.715, 4.155],
      tempC: temperatureC,
      humidityPct,
      windKmh: Math.round(windSpeedKmh),
      windFromDeg,
      gustKmh: Math.round(windSpeedKmh * 1.35),
      precipMm: 0.0,
      pressureHpa: 1014,
      fwi: fwiScore,
      speciesLabel: tiziEco.speciesLabel,
      fuelLabel: "Futaie dense & sous-bois méditerranéen",
      lfmcPct: tiziEco.lfmcPct,
      canopyCoverPct: tiziEco.canopyCoverPct,
      fuelLoadTHa: tiziEco.fuelLoadTHa,
      litterDepthCm: tiziEco.litterDepthCm,
      drynessIndex: tiziEco.drynessIndex,
      slopeDeg,
      uphillDeg: tiziEco.uphillDeg,
      rosMMin: downwindRosMMin,
      areaLabel: `+3h: ${spreadAreasHa.h3 == null ? "—" : Math.round(spreadAreasHa.h3) + " ha"} • ROS ${downwindRosMMin.toFixed(1)} m/m`,
      extraNote: `Pente ${slopeDeg}° • ${
        hotspotsCount === null
          ? "détections FIRMS indisponibles"
          : `${formatCount(hotspotsCount)} détections FIRMS dans la zone carte${
              mapDetectionsShown !== undefined && mapDetectionsShown < hotspotsCount
                ? ` (${mapDetectionsShown} plus récentes affichées)`
                : ""
            }`
      }`,
      weatherStationKey: "INC-DZ-2601",
      detectionIncidentId: "INC-DZ-2601",
      incidentId: "KAB-0412",
    };

    const kalaEco = PLACE_FIRE_ECOLOGY.KALA;
    const kalaIncident = MOCK_INCIDENTS.find((i) => i.regionId === "EL_TARF");
    const kalaWeather =
      MOCK_WEATHER_BY_LOCATION["INC-DZ-2604"] ??
      MOCK_WEATHER_BY_LOCATION.ALL_NORTH;

    const kalaPlace: PlaceDashboardItem = {
      id: "KALA",
      name: "El Kala",
      subtitle: "Parc National & Lac Tonga • El Tarf",
      image: "/images/places/el-kala.jpg",
      badge: "SURVEILLÉE",
      tone: "warning",
      coords: kalaIncident?.centroid ?? [36.818, 8.436],
      tempC: kalaWeather.temperatureC,
      humidityPct: kalaWeather.relativeHumidityPct,
      windKmh: kalaWeather.windSpeedKmh,
      windFromDeg: kalaWeather.windDirectionFromDeg,
      gustKmh: kalaWeather.windGustsKmh,
      precipMm: kalaWeather.precipitationMm,
      pressureHpa: kalaWeather.pressureHpa,
      fwi: Math.round(kalaWeather.fireWeatherIndex),
      speciesLabel: kalaEco.speciesLabel,
      fuelLabel: "Subéraie côtière, pinède & zone humide",
      lfmcPct: kalaEco.lfmcPct,
      canopyCoverPct: kalaEco.canopyCoverPct,
      fuelLoadTHa: kalaEco.fuelLoadTHa,
      litterDepthCm: kalaEco.litterDepthCm,
      drynessIndex: kalaEco.drynessIndex,
      slopeDeg: kalaIncident?.slopeDeg ?? kalaEco.slopeDeg,
      uphillDeg: kalaIncident?.aspectDeg ?? kalaEco.uphillDeg,
      rosMMin: kalaIncident?.spreadRateMMin ?? 2.1,
      areaLabel: `${kalaIncident?.observedAreaHa ?? "—"} ha • FRP ${kalaIncident?.frpMw ?? "—"} MW`,
      extraNote: `Pente ${kalaIncident?.slopeDeg ?? "—"}° • ROS ${kalaIncident?.spreadRateMMin ?? "—"} m/min`,
      weatherStationKey: "INC-DZ-2604",
      detectionIncidentId: "INC-DZ-2604",
      incidentId: kalaIncident?.id ?? "INC-DZ-2604",
    };

    return [tiziPlace, kalaPlace];
  }, [
    temperatureC,
    humidityPct,
    windSpeedKmh,
    windFromDeg,
    fwiScore,
    spreadAreasHa.h3,
    downwindRosMMin,
    slopeDeg,
    hotspotsCount,
    mapDetectionsShown,
  ]);

  const activePlace =
    places.find((p) => p.id === selectedPlaceId) ?? places[0];

  const weatherSeries = useMemo(() => {
    const station =
      MOCK_WEATHER_BY_LOCATION[activePlace.weatherStationKey] ??
      MOCK_WEATHER_BY_LOCATION.ALL_NORTH;
    return station.forecast;
  }, [activePlace.weatherStationKey]);

  const placeKey = useMemo(() => {
    const [lat, lon] = activePlace.coords;
    const d = PLACE_DETECTION_BOX_DEG;
    return [lon - d, lat - d, lon + d, lat + d].map((v) => v.toFixed(4)).join(",");
  }, [activePlace.coords]);
  const [placeDetections, setPlaceDetections] = useState<{
    key: string;
    status: "ok" | "error";
    items: BaselineDetection[];
    total: number;
  } | null>(null);

  useEffect(() => {
    if (!droneBackendOnline) return;
    let cancelled = false;
    const bbox = placeKey.split(",").map(Number) as [number, number, number, number];
    DroneApi.listBaselineDetections({ bbox, limit: PLACE_DETECTION_LIMIT })
      .then((page) => {
        if (!cancelled)
          setPlaceDetections({ key: placeKey, status: "ok", items: page.items, total: page.total });
      })
      .catch(() => {
        if (!cancelled)
          setPlaceDetections({ key: placeKey, status: "error", items: [], total: 0 });
      });
    return () => {
      cancelled = true;
    };
  }, [droneBackendOnline, placeKey]);

  const detectionsState: "offline" | "loading" | "ok" | "error" = !droneBackendOnline
    ? "offline"
    : placeDetections?.key !== placeKey
      ? "loading"
      : placeDetections.status;
  const latestDetection = detectionsState === "ok" ? placeDetections?.items[0] : undefined;
  // Hours between the newest detection here and the baseline's own clock (as_of), not wall-clock time.
  const detectionLagH =
    latestDetection && baselineStatus?.as_of
      ? Math.round(
          (new Date(baselineStatus.as_of).getTime() -
            new Date(latestDetection.acquired_at).getTime()) /
            3_600_000
        )
      : null;
  const detectionCounts = baselineStatus?.counts?.detections;

  return (
    <div className="flex flex-1 flex-col gap-3 p-3.5 lg:px-5">
      {/* Main Split: Vertical Places List with Photos (Left) + Detailed Infos (Right) */}
      <div className="flex flex-1 flex-col gap-3 lg:flex-row">
        {/* LEFT COLUMN: Vertical Places Selector (Tizi Ouzou & El Kala) */}
        <aside className="flex w-full shrink-0 flex-col gap-3 lg:w-[296px]">
          {places.map((pl) => {
            const isSelected = pl.id === activePlace.id;
            return (
              <button
                key={pl.id}
                type="button"
                onClick={() => setSelectedPlaceId(pl.id)}
                className={cn(
                  "astro-glass astro-hover group flex w-full flex-col overflow-hidden rounded-xl text-left transition-all",
                  isSelected &&
                    "border-[#F6D583]/75 bg-[#E5B84B]/12 ring-1 ring-[#E5B84B]/40"
                )}
              >
                <div className="relative h-36 w-full overflow-hidden">
                  <Image
                    src={pl.image}
                    alt={pl.name}
                    fill
                    sizes="296px"
                    className="object-cover transition-transform duration-300 group-hover:scale-105"
                  />
                  <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#050814]/85 via-transparent to-transparent" />
                  <span
                    className={cn(
                      "absolute right-2.5 top-2.5 z-10 rounded-md border px-2.5 py-0.5 font-mono text-[9px] font-bold tracking-wider text-white shadow-[0_2px_10px_rgba(0,0,0,0.75)]",
                      pl.tone === "critical"
                        ? "border-white/80 bg-[#DC2626]"
                        : "border-white/80 bg-[#D97706]"
                    )}
                  >
                    {pl.badge}
                  </span>
                  <div className="absolute bottom-2.5 left-3 right-3 z-10">
                    <div className="font-display text-[15px] font-semibold text-white">
                      {pl.name}
                    </div>
                    <div className="truncate text-[11px] font-light text-white">
                      {pl.subtitle}
                    </div>
                  </div>
                </div>
                <div className="w-full space-y-1 px-3 py-2 font-mono text-[10px] text-white tabular-nums">
                  <div className="truncate font-medium text-[#4ADE80]">
                    {pl.speciesLabel}
                  </div>
                  <div className="flex w-full items-center justify-between font-light">
                    <span>
                      {pl.tempC.toFixed(0)}°C • {pl.windKmh} km/h • LFMC {pl.lfmcPct}%
                    </span>
                    <span className="font-semibold text-[#F6D583]">
                      FWI {pl.fwi}
                    </span>
                  </div>
                </div>
              </button>
            );
          })}
        </aside>

        {/* RIGHT PANEL: Detailed Infos, Weather, 12h Chart, Threats & Detections */}
        <div className="flex min-w-0 flex-1 flex-col gap-3">
          {/* Place Header + 4 Weather Cards */}
          <div className="astro-glass flex flex-col gap-3 rounded-xl p-4">
            <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[#E5B84B]/18 pb-3">
              <div>
                <div className="flex items-center gap-2">
                  <MapPin className="h-4 w-4 text-[#E5B84B]" />
                  <h3 className="font-display text-[17px] font-semibold text-white">
                    {activePlace.name}
                  </h3>
                </div>
                <p className="mt-0.5 text-[11px] font-light text-white">
                  {activePlace.subtitle} • {activePlace.coords[0].toFixed(3)}°N,{" "}
                  {activePlace.coords[1].toFixed(3)}°E
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {onApplyPlacePresetToMap && (
                  <button
                    type="button"
                    onClick={() => onApplyPlacePresetToMap(activePlace.id)}
                    className="astro-btn-gold shrink-0 rounded-lg px-3 py-1 font-mono text-[10px] font-semibold"
                  >
                    Appliquer sur la carte
                  </button>
                )}
                {activePlace.incidentId && (
                  <button
                    type="button"
                    onClick={() =>
                      onSelectIncidentAndShowMap(activePlace.incidentId!)
                    }
                    className="astro-well astro-hover shrink-0 rounded-lg px-3 py-1 font-mono text-[10px] font-medium text-[#F6D583]"
                  >
                    Voir sur carte
                  </button>
                )}
              </div>
            </div>

            <p className="text-[11px] font-light text-[#FCD34D]">
              Météo et végétation de ce lieu : données de démonstration du cockpit (non observées, pas dans la base M0).
            </p>
            <div className="grid grid-cols-2 gap-2.5 font-mono tabular-nums lg:grid-cols-4">
              <div className="astro-well rounded-xl p-3">
                <span className="flex items-center gap-1.5 text-[10px] font-light uppercase text-white">
                  <Thermometer className="h-3.5 w-3.5 text-[#FB923C]" />
                  Température
                </span>
                <span className="mt-1 block text-[18px] font-semibold text-white">
                  {activePlace.tempC.toFixed(1)}°C
                </span>
              </div>

              <div className="astro-well rounded-xl p-3">
                <span className="flex items-center gap-1.5 text-[10px] font-light uppercase text-white">
                  <Droplets className="h-3.5 w-3.5 text-[#38BDF8]" />
                  Humidité
                </span>
                <span
                  className={cn(
                    "mt-1 block text-[18px] font-semibold",
                    activePlace.humidityPct <= 25
                      ? "text-[#FCA5A5]"
                      : "text-[#38BDF8]"
                  )}
                >
                  {activePlace.humidityPct}%
                </span>
              </div>

              <div className="astro-well rounded-xl p-3">
                <span className="flex items-center gap-1.5 text-[10px] font-light uppercase text-white">
                  <Wind className="h-3.5 w-3.5 text-[#F6D583]" />
                  Vent / Rafales
                </span>
                <span className="mt-1 block text-[16px] font-semibold text-[#F6D583]">
                  {activePlace.windKmh} / {activePlace.gustKmh} km/h
                </span>
                <span className="text-[10px] font-light text-white">
                  {compassDirection(activePlace.windFromDeg)} (
                  {activePlace.windFromDeg}°)
                </span>
              </div>

              <div className="astro-well rounded-xl p-3">
                <span className="flex items-center gap-1.5 text-[10px] font-light uppercase text-white">
                  <Activity className="h-3.5 w-3.5 text-[#F59E0B]" />
                  Indice feu
                </span>
                <span
                  className={cn(
                    "mt-1 block text-[18px] font-semibold",
                    activePlace.fwi >= 40 ? "text-[#FCA5A5]" : "text-[#F6D583]"
                  )}
                >
                  {activePlace.fwi}
                </span>
                <span className="text-[10px] font-light text-white">
                  {activePlace.fwi >= 45
                    ? "Extrême"
                    : activePlace.fwi >= 30
                      ? "Élevé"
                      : "Modéré"}
                </span>
              </div>
            </div>

            {/* Tree Quality & Fire Spread Ecological Criteria */}
            <div className="astro-well rounded-xl p-3.5">
              <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Trees className="h-4 w-4 text-[#4ADE80]" />
                  <span className="font-display text-[12px] font-semibold text-white">
                    Qualité des arbres &amp; Critères de propagation
                  </span>
                </div>
                <span className="font-mono text-[10px] font-medium text-[#4ADE80]">
                  {activePlace.speciesLabel}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2 font-mono text-[10px] tabular-nums sm:grid-cols-3 lg:grid-cols-6">
                <div className="rounded-lg border border-white/10 bg-[#050814]/55 px-2.5 py-1.5">
                  <div className="font-light text-white">Hum. foliaire</div>
                  <div className="mt-0.5 font-semibold text-[#4ADE80]">
                    {activePlace.lfmcPct}% LFMC
                  </div>
                </div>
                <div className="rounded-lg border border-white/10 bg-[#050814]/55 px-2.5 py-1.5">
                  <div className="font-light text-white">Canopée</div>
                  <div className="mt-0.5 font-semibold text-[#F6D583]">
                    {activePlace.canopyCoverPct}%
                  </div>
                </div>
                <div className="rounded-lg border border-white/10 bg-[#050814]/55 px-2.5 py-1.5">
                  <div className="font-light text-white">Combustible</div>
                  <div className="mt-0.5 font-semibold text-[#FB923C]">
                    {activePlace.fuelLoadTHa.toFixed(1)} t/ha
                  </div>
                </div>
                <div className="rounded-lg border border-white/10 bg-[#050814]/55 px-2.5 py-1.5">
                  <div className="font-light text-white">Litière / Sol</div>
                  <div className="mt-0.5 font-semibold text-white">
                    {activePlace.litterDepthCm} cm
                  </div>
                </div>
                <div className="rounded-lg border border-white/10 bg-[#050814]/55 px-2.5 py-1.5">
                  <div className="font-light text-white">Sécheresse</div>
                  <div className="mt-0.5 font-semibold text-[#FCA5A5]">
                    {Math.round(activePlace.drynessIndex * 100)}%
                  </div>
                </div>
                <div className="rounded-lg border border-white/10 bg-[#050814]/55 px-2.5 py-1.5">
                  <div className="font-light text-white">Pente / ROS</div>
                  <div className="mt-0.5 font-semibold text-[#38BDF8]">
                    {activePlace.slopeDeg}° • {activePlace.rosMMin.toFixed(1)} m/m
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* 12h Weather Trajectory */}
          <div className="astro-glass rounded-xl p-4">
            <div className="mb-2 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <CloudSun className="h-4 w-4 text-[#F6D583]" />
                <h3 className="font-display text-[13px] font-medium text-white">
                  Prévision Vent &amp; Humidité (12h) — {activePlace.name}
                </h3>
              </div>
              <span className="font-mono text-[10px] text-[#38BDF8]">
                Seuil critique: Vent &gt; 35 km/h | HR &lt; 25%
              </span>
            </div>
            <div className="h-[180px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={weatherSeries}
                  margin={{ top: 8, right: 10, left: -16, bottom: 0 }}
                >
                  <CartesianGrid
                    stroke="rgba(148,163,184,0.12)"
                    strokeDasharray="3 3"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="timeLabel"
                    tick={{ fill: "#FFFFFF", fontSize: 10, fontWeight: 300 }}
                    axisLine={{ stroke: "rgba(229,184,75,0.2)" }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fill: "#FFFFFF", fontSize: 10, fontWeight: 300 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "rgba(7, 11, 24, 0.94)",
                      borderColor: "rgba(229, 184, 75, 0.35)",
                      borderRadius: "8px",
                      fontSize: "11px",
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="windSpeedKmh"
                    name="Vent (km/h)"
                    stroke="#F6D583"
                    strokeWidth={2}
                    dot={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="relativeHumidityPct"
                    name="Humidité (%)"
                    stroke="#38BDF8"
                    strokeWidth={2}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="grid flex-1 grid-cols-1 gap-3 md:grid-cols-2">
            {/* 1. Protected zones: organizer criticality and the P2 threats (audit 4B) */}
            <P3ZonesCard p3={p3} />

            {/* 2. Separate Drone Showcase + Statistics Card */}
            <div className="astro-glass rounded-xl p-4">
              <div className="mb-2.5 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-wider text-[#F6D583]">
                  <Crosshair className="h-3.5 w-3.5 text-[#E5B84B]" />
                  <span>Drone Reconnaissance</span>
                </div>
                <span
                  className={cn(
                    "rounded-md border px-2 py-0.5 font-mono text-[9px] font-bold",
                    missionDecision === "SIMULATED_GO"
                      ? "border-[#22C55E]/40 bg-[#22C55E]/20 text-[#4ADE80]"
                      : missionDecision === "SIMULATED_NO_GO"
                        ? "border-[#EF4444]/40 bg-[#EF4444]/20 text-[#FCA5A5]"
                        : missionDecision === "SIMULATED_UNDETERMINED"
                          ? "border-[#F59E0B]/40 bg-[#F59E0B]/20 text-[#FCD34D]"
                          : "border-white/25 bg-white/10 text-white"
                  )}
                >
                  {missionDecision ? P4_DECISION_LABELS[missionDecision] : "Décision P4 indisponible"}
                </span>
              </div>

              <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                <div className="astro-well relative h-24 w-full shrink-0 overflow-hidden rounded-xl bg-[radial-gradient(ellipse_at_center,rgba(229,184,75,0.16)_0%,rgba(8,13,27,0.88)_65%,rgba(5,8,20,0.96)_100%)] sm:w-36">
                  <Image
                    src="/images/drone.png"
                    alt={`${droneModel ?? "UAV"} (illustration)`}
                    fill
                    sizes="144px"
                    className="object-contain p-2 drop-shadow-[0_8px_16px_rgba(0,0,0,0.75)]"
                  />
                  <span className="absolute bottom-1.5 left-2 rounded bg-[#050814]/80 px-1.5 py-0.5 font-mono text-[8px] font-semibold text-[#F6D583]">
                    {(droneModel ?? "UAV").toUpperCase()}
                  </span>
                </div>

                <div className="grid flex-1 grid-cols-2 gap-1.5 font-mono text-[10px] tabular-nums">
                  <div className="astro-well flex items-center gap-2 rounded-lg px-2.5 py-2">
                    <Battery className="h-3.5 w-3.5 shrink-0 text-[#F6D583]" />
                    <div>
                      <div className="text-[12px] font-semibold text-[#F6D583]">
                        {batteryPct !== null ? `${batteryPct}%` : "—"}
                      </div>
                      <div className="text-[9px] font-light text-white">
                        Batterie
                      </div>
                    </div>
                  </div>
                  <div className="astro-well flex items-center gap-2 rounded-lg px-2.5 py-2">
                    <Gauge className="h-3.5 w-3.5 shrink-0 text-white" />
                    <div>
                      <div className="text-[12px] font-semibold text-white">
                        {droneSpeedKmh ?? "—"} km/h
                      </div>
                      <div className="text-[9px] font-light text-white">
                        Alt AMSL {droneAltM ?? "—"} m
                      </div>
                    </div>
                  </div>
                  <div className="astro-well flex items-center gap-2 rounded-lg px-2.5 py-2">
                    <Crosshair className="h-3.5 w-3.5 shrink-0 text-[#38BDF8]" />
                    <div>
                      <div className="text-[12px] font-semibold text-[#38BDF8]">
                        {droneCoveragePct == null ? "—" : droneCoveragePct + "%"}
                      </div>
                      <div className="text-[9px] font-light text-white">
                        Couverture
                      </div>
                    </div>
                  </div>
                  <div className="astro-well flex items-center gap-2 rounded-lg px-2.5 py-2">
                    <Scan className="h-3.5 w-3.5 shrink-0 text-[#4ADE80]" />
                    <div>
                      <div className="text-[12px] font-semibold text-[#4ADE80]">
                        {droneScannedHa !== null ? `${droneScannedHa} ha` : "—"}
                      </div>
                      <div className="text-[9px] font-light text-white">
                        Scannée
                      </div>
                    </div>
                  </div>
                  <div className="astro-well col-span-2 flex items-center justify-between gap-2 rounded-lg px-2.5 py-2">
                    <div className="flex items-center gap-2">
                      <Clock className="h-3.5 w-3.5 shrink-0 text-[#F6D583]" />
                      <div className="min-w-0">
                        <div className="text-[12px] font-semibold text-[#F6D583]">
                          {formatFlightDuration(flightElapsedSec)}
                        </div>
                        <div className="text-[9px] font-light text-white">
                          Temps de vol
                        </div>
                      </div>
                    </div>
                    {totalFlightSec !== undefined && (
                      <span className="font-mono text-[10px] font-light text-white">
                        / {formatFlightDuration(totalFlightSec)}
                      </span>
                    )}
                  </div>
                </div>
              </div>
            </div>

            {/* Orbital Thermal Feed for Place */}
            <div className="astro-glass rounded-xl p-4">
              <div className="mb-2.5 flex items-center justify-between font-mono text-[11px] uppercase tracking-wider text-[#F6D583]">
                <span className="flex items-center gap-1.5">
                  <Satellite className="h-3.5 w-3.5" />
                  Détections Satellites
                </span>
                <AlertTriangle className="h-3.5 w-3.5 text-[#F59E0B]" />
              </div>
              <p className="mb-1 font-mono text-[9px] leading-snug text-white/60">
                {baselineStatus
                  ? `FIRMS • jeu organisateur • base M0 : scénario ${
                      baselineStatus.scenario_id ?? "inconnu"
                    }, révision ${baselineStatus.revision ?? "inconnue"}, ${
                      baselineStatus.status === "LOADED"
                        ? "empreintes vérifiées"
                        : "contrôle d'intégrité en échec"
                    } • données au ${
                      baselineStatus.as_of
                        ? formatDateTimeUtc(baselineStatus.as_of)
                        : "date inconnue"
                    }`
                  : "Source : base M0 non disponible"}
              </p>
              {detectionCounts && (
                <p className="mb-2 font-mono text-[9px] leading-snug text-white/60">
                  {`${formatCount(detectionCounts.accepted)} retenues • ${formatCount(
                    detectionCounts.duplicates_removed
                  )} doublons écartés • ${formatCount(detectionCounts.rejected)} rejetées`}
                </p>
              )}
              {baselineStatus && <BaselineQualityDetails key={baselineStatus.manifest_sha256} status={baselineStatus} />}
              <div className="space-y-1.5 max-h-[155px] overflow-y-auto pr-1 font-mono text-[10px] tabular-nums">
                {detectionsState === "offline" && (
                  <p className="text-white/70">API drone hors ligne : détections indisponibles</p>
                )}
                {detectionsState === "loading" && (
                  <p className="text-white/70">Chargement des détections…</p>
                )}
                {detectionsState === "error" && (
                  <p className="text-[#FCA5A5]">Détections indisponibles (erreur de l&apos;API drone)</p>
                )}
                {detectionsState === "ok" && placeDetections?.items.length === 0 && (
                  <p className="text-white/70">Aucune détection à ±0,1° de ce lieu</p>
                )}
                {detectionsState === "ok" &&
                  placeDetections?.items.map((det) => (
                    <div
                      key={det.id}
                      className="astro-well rounded-lg px-2.5 py-1.5"
                      title={`${det.id} • ${det.source ?? "source inconnue"}`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-normal text-white">
                          {formatDateTimeUtc(det.acquired_at)}
                        </span>
                        <span className="font-semibold text-[#F6D583]">
                          {det.frp_mw !== null ? `${det.frp_mw.toFixed(1)} MW` : "FRP inconnue"}
                        </span>
                      </div>
                      <div className="flex items-center justify-between text-white/60">
                        <span>
                          {det.satellite ?? "satellite inconnu"} • conf.{" "}
                          {det.confidence_level ?? "inconnue"}
                        </span>
                        <span>
                          {det.lat.toFixed(3)}°, {det.lon.toFixed(3)}°
                        </span>
                      </div>
                      {det.quality_flags.length > 0 && (
                        <div className="text-[#FCA5A5]">
                          {det.quality_flags.map(baselineFlagLabel).join(" • ")}
                        </div>
                      )}
                    </div>
                  ))}
              </div>
              {detectionsState === "ok" && placeDetections && placeDetections.total > 0 && (
                <p className="mt-2 font-mono text-[9px] leading-snug text-white/60">
                  {`${placeDetections.items.length} plus récentes sur ${formatCount(
                    placeDetections.total
                  )} à ±0,1° (≈ 11 km)`}
                  {detectionLagH !== null && (
                    <span className={detectionLagH > 6 ? "text-[#F59E0B]" : undefined}>
                      {` • dernière détection ${detectionLagH} h avant l'heure de la base`}
                    </span>
                  )}
                </p>
              )}
            </div>

            {/* P3 alerts: what P3 recorded, acknowledgement, history (audit 4B) */}
            <P3AlertsCard p3={p3} onAcknowledge={onAcknowledgeAlert} />

            {/* M22 medical access, advisory and simulated (audit 4F) */}
            <MedicalResponseCard incidentId={selectedIncidentCode || null} online={droneBackendOnline} />
          </div>
        </div>
      </div>
    </div>
  );
}

const P3_SEVERITY_ORDER: Record<P3Severity, number> = { INFO: 0, WARNING: 1, HIGH: 2, CRITICAL: 3 };
const P3_SEVERITY_CLASS: Record<P3Severity, string> = {
  INFO: "bg-[#38BDF8]/20 text-[#7DD3FC]",
  WARNING: "bg-[#F59E0B]/20 text-[#FCD34D]",
  HIGH: "bg-[#F97316]/25 text-[#FDBA74]",
  CRITICAL: "bg-[#EF4444]/25 text-[#FCA5A5]",
};

type P3MeasurementRecord = Record<string, unknown> | undefined;

/** Where the alert's inputs came from: the footprint and the weather recorded in its snapshot. */
function p3AlertSourceLines(alert: P3Alert): string[] {
  const m = alert.triggering_measurements?.measurements as P3MeasurementRecord;
  const lines: string[] = [];
  const missing = alert.triggering_measurements?.missing_score_inputs;
  if (Array.isArray(missing) && missing.length) {
    lines.push(`Entrées manquantes pour l’indice P3 : ${missing.join(", ")}`);
  }
  const fp = m?.footprint as P3MeasurementRecord;
  if (fp) {
    lines.push(
      `Emprise estimée (${String(fp.file ?? "—")}, révision ${String(fp.revision ?? "—")}), pas un périmètre vérifié`
    );
  }
  const wx = m?.weather as P3MeasurementRecord;
  if (wx && typeof wx.unavailable === "string") {
    lines.push(`Météo indisponible : pas de propagation P2 (${wx.unavailable})`);
  } else if (wx && typeof wx.grid_id === "string") {
    const km = typeof wx.distance_m === "number" ? (wx.distance_m / 1000).toFixed(1).replace(".", ",") : "?";
    const at = typeof wx.valid_at === "string" ? formatDateTimeUtc(wx.valid_at) : "?";
    lines.push(
      `Météo : grille ${wx.grid_id} à ${km} km, ${at}, vent ${String(wx.wind_speed_kmh)} km/h du ${String(wx.wind_from_deg)}° (classée ${String(wx.classification)} par P2)`
    );
  }
  return lines;
}

/** French count: 0 and 1 take the singular. */
function frCount(n: number, one: string, many: string): string {
  return `${n} ${n > 1 ? many : one}`;
}

function P3ZonesCard({ p3 }: { p3: P3Snapshot }) {
  const rows = useMemo(() => {
    const impacts = p3ZoneImpacts(p3.threats);
    const alerted = new Set(
      p3.alerts
        .filter((a) => a.lifecycle === "ACTIVE" && a.protected_zone_id)
        .map((a) => a.protected_zone_id as string)
    );
    return p3.zones
      .map((zone) => ({
        zone,
        impact: impacts.impact[zone.id] ?? null,
        status: p3ZoneStatusText(zone.id, impacts),
        alerted: alerted.has(zone.id),
      }))
      .sort(
        (a, b) =>
          (a.impact?.eti_minutes ?? Infinity) - (b.impact?.eti_minutes ?? Infinity) ||
          a.zone.id.localeCompare(b.zone.id)
      );
  }, [p3.threats, p3.zones, p3.alerts]);

  return (
    <div className="astro-glass rounded-xl p-4">
      <div className="mb-2.5 flex items-center justify-between gap-2 font-mono text-[11px] uppercase tracking-wider text-[#F6D583]">
        <span className="flex items-center gap-2">
          <ShieldAlert className="h-3.5 w-3.5 text-[#EF4444]" />
          <span>Zones Protégées</span>
        </span>
        <span className="text-[9px] normal-case tracking-normal text-white/60">P2/P3</span>
      </div>
      {p3.status !== "ok" ? (
        <p className="font-mono text-[10px] text-white/70">
          {p3.status === "loading"
            ? "Chargement des zones P2/P3…"
            : "P2/P3 hors ligne : zones et menaces indisponibles"}
        </p>
      ) : (
        <div className="space-y-2 font-mono text-[11px] tabular-nums">
          {rows.map(({ zone, impact, status, alerted }) => (
            <div key={zone.id} className="astro-well space-y-1 rounded-lg px-3 py-2">
              <div className="flex items-center justify-between gap-2">
                <span
                  className="truncate font-medium text-white"
                  title={`${zone.id} • ${p3CategoryLabel(zone.category)}`}
                >
                  {zone.name}
                </span>
                <span
                  className={cn(
                    "shrink-0 rounded px-1.5 py-0.5 text-[9px] font-semibold",
                    P3_SEVERITY_CLASS[zone.criticality]
                  )}
                >
                  {P3_SEVERITY_LABELS[zone.criticality]}
                </span>
              </div>
              <div className={cn("text-[10px]", impact ? "text-[#FCA5A5]" : "text-white/70")}>
                {status}
              </div>
              {alerted && (
                <div className="text-[9px] text-[#F6D583]">Alerte P3 active (voir Alertes P3)</div>
              )}
            </div>
          ))}
        </div>
      )}
      <p className="mt-2 font-mono text-[9px] leading-snug text-white/60">
        Criticité : données organisateur. Menaces : propagation P2 sur 6 h depuis les emprises
        estimées, 3 scénarios ; ETI 0 = l&apos;emprise recoupe déjà la zone.
      </p>
    </div>
  );
}

function P3AlertsCard({
  p3,
  onAcknowledge,
}: {
  p3: P3Snapshot;
  onAcknowledge?: (alertId: string) => Promise<void>;
}) {
  const [openId, setOpenId] = useState<string | null>(null);
  const [history, setHistory] = useState<{
    id: string;
    status: "loading" | "ok" | "error";
    events: P3AlertEvent[];
  } | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const zoneNames = useMemo(
    () => Object.fromEntries(p3.zones.map((z) => [z.id, z.name])) as Record<string, string>,
    [p3.zones]
  );
  const alerts = useMemo(
    () =>
      [...p3.alerts].sort(
        (a, b) =>
          Number(b.lifecycle === "ACTIVE") - Number(a.lifecycle === "ACTIVE") ||
          P3_SEVERITY_ORDER[b.severity] - P3_SEVERITY_ORDER[a.severity] ||
          b.created_at.localeCompare(a.created_at)
      ),
    [p3.alerts]
  );

  const loadHistory = (alertId: string) => {
    setHistory({ id: alertId, status: "loading", events: [] });
    P3Api.alertHistory(alertId)
      .then((events) => setHistory({ id: alertId, status: "ok", events }))
      .catch(() => setHistory({ id: alertId, status: "error", events: [] }));
  };
  const toggle = (alertId: string) => {
    if (openId === alertId) {
      setOpenId(null);
      return;
    }
    setOpenId(alertId);
    loadHistory(alertId);
  };
  const acknowledge = async (alertId: string) => {
    if (!onAcknowledge) return;
    setBusyId(alertId);
    try {
      await onAcknowledge(alertId);
    } finally {
      setBusyId(null);
    }
    if (openId === alertId) loadHistory(alertId);
  };
  const m = p3.metrics;

  return (
    <div className="astro-glass rounded-xl p-4">
      <div className="mb-2 flex items-center justify-between gap-2 font-mono text-[11px] uppercase tracking-wider text-[#F6D583]">
        <span className="flex items-center gap-1.5">
          <BellRing className="h-3.5 w-3.5 text-[#EF4444]" />
          <span>Alertes P3</span>
        </span>
        {p3.checkedAt && (
          <span className="text-[9px] normal-case tracking-normal text-white/60">
            lu à {formatDateTimeUtc(p3.checkedAt).slice(11)}
          </span>
        )}
      </div>
      {m && (
        <p className="mb-2 font-mono text-[9px] leading-snug text-white/70">
          {[
            frCount(m.total_generated_alerts, "générée", "générées"),
            frCount(m.total_suppressed_repetitions, "répétition supprimée", "répétitions supprimées"),
            frCount(m.total_acknowledged_alerts, "acquittée", "acquittées"),
            frCount(m.total_unresolved_critical_alerts, "critique non résolue", "critiques non résolues"),
          ].join(" • ")}
        </p>
      )}
      {p3.status === "offline" && (
        <p className="mb-2 font-mono text-[9px] text-[#F59E0B]">
          {p3.alerts.length > 0
            ? "P2/P3 ne répond plus : dernière liste lue, acquittement impossible"
            : "P2/P3 hors ligne : alertes indisponibles"}
        </p>
      )}
      {p3.status === "loading" ? (
        <p className="font-mono text-[10px] text-white/70">Chargement des alertes P3…</p>
      ) : alerts.length === 0 ? (
        p3.status === "ok" && <p className="font-mono text-[10px] text-white/70">Aucune alerte P3</p>
      ) : (
        <div className="max-h-[260px] space-y-1.5 overflow-y-auto pr-1 font-mono text-[10px] tabular-nums">
          {alerts.map((a) => {
            const zoneName = a.protected_zone_id
              ? (zoneNames[a.protected_zone_id] ?? a.protected_zone_id)
              : null;
            const observedAt =
              typeof a.triggering_measurements?.timestamp === "string"
                ? a.triggering_measurements.timestamp
                : null;
            const suppressed = a.suppressed_repetitions ?? 0;
            return (
              <div
                key={a.id}
                className={cn("astro-well rounded-lg px-2.5 py-1.5", a.lifecycle !== "ACTIVE" && "opacity-60")}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="min-w-0 truncate font-semibold text-white">
                    {P3_ALERT_TYPE_LABELS[a.alert_type] ?? a.alert_type}
                    {zoneName ? ` — ${zoneName}` : ""}
                  </span>
                  <span
                    className={cn(
                      "shrink-0 rounded px-1.5 py-0.5 text-[9px] font-semibold",
                      P3_SEVERITY_CLASS[a.severity]
                    )}
                  >
                    {P3_SEVERITY_LABELS[a.severity] ?? a.severity}
                  </span>
                </div>
                <div className="text-[9px] text-white/80">
                  {`${a.incident_id} • indice ${a.score}/100${a.lifecycle === "RESOLVED" ? " • résolue" : ""}`}
                </div>
                <div className="text-[9px] text-white/60">
                  {`créée ${formatDateTimeUtc(a.created_at)}${
                    a.last_notification_at
                      ? ` • notifiée ${formatDateTimeUtc(a.last_notification_at).slice(11)}`
                      : ""
                  }`}
                </div>
                {observedAt && (
                  <div className="text-[9px] text-white/60">{`observation ${formatDateTimeUtc(observedAt)}`}</div>
                )}
                {suppressed > 0 && (
                  <div className="text-[9px] text-white/60">
                    {`${suppressed} répétition${suppressed > 1 ? "s" : ""} supprimée${suppressed > 1 ? "s" : ""}${
                      a.last_suppressed_at ? `, dernière ${formatDateTimeUtc(a.last_suppressed_at)}` : ""
                    }`}
                  </div>
                )}
                <div className="mt-1 flex flex-wrap items-center justify-between gap-2 text-[9px]">
                  {a.acknowledged ? (
                    <span className="inline-flex items-center gap-1 text-[#4ADE80]">
                      <CheckCircle2 className="h-3 w-3 shrink-0" />
                      {`Acquittée par ${a.acknowledged_by ?? "—"}${
                        a.acknowledged_at ? ` • ${formatDateTimeUtc(a.acknowledged_at)}` : ""
                      }`}
                    </span>
                  ) : onAcknowledge && p3.status === "ok" ? (
                    <button
                      type="button"
                      disabled={busyId === a.id}
                      onClick={() => void acknowledge(a.id)}
                      className="rounded-md border border-[#E5B84B]/50 px-2 py-0.5 font-semibold text-[#F6D583] transition hover:bg-[#E5B84B]/15 disabled:opacity-50"
                    >
                      {busyId === a.id ? "Acquittement…" : "Acquitter"}
                    </button>
                  ) : (
                    <span className="text-white/60">Non acquittée</span>
                  )}
                  <button
                    type="button"
                    onClick={() => toggle(a.id)}
                    className="text-white/80 underline-offset-2 hover:underline"
                  >
                    {openId === a.id ? "Masquer" : "Détails"}
                  </button>
                </div>
                {openId === a.id && (
                  <div className="mt-1.5 space-y-1 border-t border-white/10 pt-1.5 text-[9px] text-white/80">
                    <div>{`Indice P3 : ${p3ScoreParts(a.factors) || "aucun facteur"} = ${a.score}`}</div>
                    <div className="text-white/60">{`Explication P3 : ${a.explanation}`}</div>
                    {p3AlertSourceLines(a).map((line) => (
                      <div key={line} className="text-white/60">
                        {line}
                      </div>
                    ))}
                    {history?.id === a.id && history.status === "loading" && <div>Chargement de l&apos;historique…</div>}
                    {history?.id === a.id && history.status === "error" && (
                      <div className="text-[#FCA5A5]">Historique indisponible</div>
                    )}
                    {history?.id === a.id &&
                      history.status === "ok" &&
                      history.events.map((ev) => (
                        <div key={ev.id}>{`${formatDateTimeUtc(ev.created_at)} • ${p3EventLabel(ev.event_type)}`}</div>
                      ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
      <p className="mt-2 font-mono text-[9px] leading-snug text-white/60">
        Alertes du tableau de bord : P3 les enregistre et journalise leurs notifications comme
        simulées ; rien n&apos;est envoyé.
      </p>
    </div>
  );
}
