"use client";

import React, { useMemo, useState } from "react";
import Image from "next/image";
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
  MOCK_SATELLITE_DETECTIONS,
  MOCK_WEATHER_BY_LOCATION,
} from "@/data/mockAlgeriaData";
import {
  PLACE_FIRE_ECOLOGY,
  type ZoneThreatEstimate,
} from "@/lib/fireSpreadModel";
import { cn, compassDirection, formatFlightDuration } from "@/lib/utils";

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

export interface PlaceNotificationState {
  zoneId: string;
  zoneName: string;
  notified: boolean;
  count: number;
  lastSentAt: string;
}

export interface SignalHistoryEntry {
  id: string;
  placeId: "TIZI" | "KALA";
  zoneId: string;
  targetName: string;
  triggerType: "AUTO" | "RELANCE";
  attempt: number;
  sentAt: string;
}

export interface CockpitIntelDesktopProps {
  onBackToMap: () => void;
  selectedIncidentCode: string;
  onSelectIncidentAndShowMap: (code: string) => void;
  onApplyPlacePresetToMap?: (placeId: "TIZI" | "KALA") => void;
  placeNotifications?: Record<string, PlaceNotificationState>;
  signalHistory?: SignalHistoryEntry[];
  onResendPlaceAlert?: (zoneId: string, zoneName: string) => void;
  windSpeedKmh: number;
  windFromDeg: number;
  temperatureC: number;
  humidityPct: number;
  slopeDeg: number;
  fwiScore: number;
  spreadAreasHa: { obs: number; h1: number; h3: number; h6: number };
  downwindRosMMin: number;
  gf02Threat: ZoneThreatEstimate;
  gf01Threat: ZoneThreatEstimate;
  droneBackendOnline: boolean;
  missionDecision: string;
  selectedDepotId: string;
  batteryPct: number;
  droneCoveragePct?: number;
  droneSpeedKmh?: number;
  droneAltM?: number;
  droneScannedHa?: number | null;
  flightElapsedSec?: number;
  totalFlightSec?: number;
  hotspotsCount: number;
}

export function CockpitIntelDesktop({
  onSelectIncidentAndShowMap,
  onApplyPlacePresetToMap,
  placeNotifications,
  signalHistory,
  onResendPlaceAlert,
  windSpeedKmh,
  windFromDeg,
  temperatureC,
  humidityPct,
  slopeDeg,
  fwiScore,
  spreadAreasHa,
  downwindRosMMin,
  gf02Threat,
  gf01Threat,
  missionDecision,
  batteryPct,
  droneCoveragePct = 96,
  droneSpeedKmh = 65,
  droneAltM = 410,
  droneScannedHa = 270,
  flightElapsedSec,
  totalFlightSec,
  hotspotsCount,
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
      areaLabel: `+3h: ${Math.round(spreadAreasHa.h3)} ha • ROS ${downwindRosMMin.toFixed(1)} m/m`,
      extraNote: `Pente ${slopeDeg}° • ${hotspotsCount} points chauds détectés`,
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
      areaLabel: `${kalaIncident?.observedAreaHa ?? 96} ha • FRP ${kalaIncident?.frpMw ?? 112.4} MW`,
      extraNote: `Pente ${kalaIncident?.slopeDeg ?? 11.4}° • ROS ${kalaIncident?.spreadRateMMin ?? 2.1} m/min`,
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
  ]);

  const activePlace =
    places.find((p) => p.id === selectedPlaceId) ?? places[0];

  const weatherSeries = useMemo(() => {
    const station =
      MOCK_WEATHER_BY_LOCATION[activePlace.weatherStationKey] ??
      MOCK_WEATHER_BY_LOCATION.ALL_NORTH;
    return station.forecast;
  }, [activePlace.weatherStationKey]);

  const matchingDetections = useMemo(() => {
    const byIncident = MOCK_SATELLITE_DETECTIONS.filter(
      (d) => d.incidentId === activePlace.detectionIncidentId
    );
    return (byIncident.length > 0 ? byIncident : MOCK_SATELLITE_DETECTIONS).slice(
      0,
      6
    );
  }, [activePlace.detectionIncidentId]);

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
            {/* 1. Protected Zones Card (Separated from Drone) */}
            <div className="astro-glass rounded-xl p-4">
              <div className="mb-2.5 flex items-center gap-2 font-mono text-[11px] uppercase tracking-wider text-[#F6D583]">
                <ShieldAlert className="h-3.5 w-3.5 text-[#EF4444]" />
                <span>Zones Protégées</span>
              </div>
              <div className="space-y-2 font-mono text-[11px] tabular-nums">
                {(
                  [
                    {
                      id: "GF-02",
                      name: "Hôpital Azazga",
                      threat: gf02Threat,
                      colorClass: "text-[#FCA5A5]",
                      criticalZone: true,
                    },
                    {
                      id: "GF-01",
                      name: "Réserve Yakouren",
                      threat: gf01Threat,
                      colorClass: "text-[#7DD3FC]",
                      criticalZone: false,
                    },
                  ] as const
                ).map((item) => {
                  const notif = placeNotifications?.[item.id];
                  const inDanger =
                    item.criticalZone ||
                    item.threat.criticality === "CRITIQUE" ||
                    item.threat.criticality === "MENACÉE";
                  return (
                    <div
                      key={item.id}
                      className="astro-well space-y-1.5 rounded-lg px-3 py-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-white">
                          {item.name}
                        </span>
                        <span className={item.colorClass}>
                          {item.threat.criticality} • {item.threat.label}
                        </span>
                      </div>
                      {inDanger && (
                        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/10 pt-1.5 text-[10px]">
                          <span className="inline-flex items-center gap-1 font-medium text-[#4ADE80]">
                            <CheckCircle2 className="h-3 w-3 shrink-0" />
                            <span>
                              Notifié{notif ? ` ×${notif.count}` : ""}
                              {notif?.lastSentAt
                                ? ` • ${notif.lastSentAt}`
                                : ""}
                            </span>
                          </span>
                          {onResendPlaceAlert && (
                            <button
                              type="button"
                              onClick={() =>
                                onResendPlaceAlert(item.id, item.name)
                              }
                              className="inline-flex items-center gap-1 rounded-md bg-[#EF4444] px-2 py-0.5 text-[9px] font-bold text-white transition hover:bg-[#DC2626] active:scale-95"
                            >
                              <BellRing className="h-2.5 w-2.5" />
                              <span>Signaler encore</span>
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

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
                      : "border-[#EF4444]/40 bg-[#EF4444]/20 text-[#FCA5A5]"
                  )}
                >
                  {missionDecision === "SIMULATED_GO" ? "GO" : "NO GO"}
                </span>
              </div>

              <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                <div className="astro-well relative h-24 w-full shrink-0 overflow-hidden rounded-xl bg-[radial-gradient(ellipse_at_center,rgba(229,184,75,0.16)_0%,rgba(8,13,27,0.88)_65%,rgba(5,8,20,0.96)_100%)] sm:w-36">
                  <Image
                    src="/images/drone.png"
                    alt="Atlas-Recon-X1 UAV"
                    fill
                    sizes="144px"
                    className="object-contain p-2 drop-shadow-[0_8px_16px_rgba(0,0,0,0.75)]"
                  />
                  <span className="absolute bottom-1.5 left-2 rounded bg-[#050814]/80 px-1.5 py-0.5 font-mono text-[8px] font-semibold text-[#F6D583]">
                    ATLAS-RECON-X1
                  </span>
                </div>

                <div className="grid flex-1 grid-cols-2 gap-1.5 font-mono text-[10px] tabular-nums">
                  <div className="astro-well flex items-center gap-2 rounded-lg px-2.5 py-2">
                    <Battery className="h-3.5 w-3.5 shrink-0 text-[#F6D583]" />
                    <div>
                      <div className="text-[12px] font-semibold text-[#F6D583]">
                        {batteryPct}%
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
                        {droneSpeedKmh} km/h
                      </div>
                      <div className="text-[9px] font-light text-white">
                        Alt {droneAltM} m
                      </div>
                    </div>
                  </div>
                  <div className="astro-well flex items-center gap-2 rounded-lg px-2.5 py-2">
                    <Crosshair className="h-3.5 w-3.5 shrink-0 text-[#38BDF8]" />
                    <div>
                      <div className="text-[12px] font-semibold text-[#38BDF8]">
                        {droneCoveragePct}%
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
              <div className="space-y-1.5 max-h-[155px] overflow-y-auto pr-1 font-mono text-[10px] tabular-nums">
                {matchingDetections.map((det) => (
                  <div
                    key={det.id}
                    className="astro-well flex items-center justify-between rounded-lg px-2.5 py-1.5"
                  >
                    <span className="font-normal text-white">
                      {det.satellite}
                    </span>
                    <span className="font-semibold text-[#F6D583]">
                      {det.frpMw.toFixed(1)} MW
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {/* Per-Place Signal Dispatch History */}
            <div className="astro-glass rounded-xl p-4">
              <div className="mb-2.5 flex items-center justify-between gap-2 font-mono text-[11px] uppercase tracking-wider text-[#F6D583]">
                <span className="flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5 text-[#4ADE80]" />
                  <span>Historique signaux</span>
                </span>
                {onResendPlaceAlert && (
                  <button
                    type="button"
                    onClick={() =>
                      activePlace.id === "TIZI"
                        ? onResendPlaceAlert("GF-02", "Hôpital Azazga")
                        : onResendPlaceAlert("GF-03", "Parc National El Kala")
                    }
                    className="inline-flex items-center gap-1 rounded-md bg-[#EF4444] px-2 py-0.5 text-[9px] font-bold normal-case tracking-normal text-white transition hover:bg-[#DC2626] active:scale-95"
                  >
                    <BellRing className="h-2.5 w-2.5" />
                    <span>Signaler</span>
                  </button>
                )}
              </div>
              <div className="space-y-1.5 max-h-[155px] overflow-y-auto pr-1 font-mono text-[10px] tabular-nums">
                {(signalHistory ?? [])
                  .filter((entry) => entry.placeId === activePlace.id)
                  .map((entry) => (
                    <div
                      key={entry.id}
                      className="astro-well flex items-center justify-between gap-2 rounded-lg px-2.5 py-1.5"
                    >
                      <div className="min-w-0">
                        <div className="truncate font-semibold text-white">
                          {entry.targetName}
                        </div>
                        <div className="flex items-center gap-1.5 text-[9px] font-light text-white">
                          <span
                            className={cn(
                              "font-semibold",
                              entry.triggerType === "AUTO"
                                ? "text-[#4ADE80]"
                                : "text-[#FCA5A5]"
                            )}
                          >
                            {entry.triggerType === "AUTO" ? "AUTO" : "RELANCE"}
                          </span>
                          <span>• ×{entry.attempt}</span>
                        </div>
                      </div>
                      <span className="shrink-0 font-light text-[9px] text-white">
                        {entry.sentAt}
                      </span>
                    </div>
                  ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
