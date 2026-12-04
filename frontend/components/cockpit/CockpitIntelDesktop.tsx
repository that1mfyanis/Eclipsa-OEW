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
  ReferenceLine,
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
import type { UILang } from "@/lib/i18n";
import { cn, compassDirection, formatFlightDuration } from "@/lib/utils";

function tr(lang: UILang, fr: string, en: string, ar: string) {
  return lang === "en" ? en : lang === "ar" ? ar : fr;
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
  lang: UILang;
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
  lang,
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
      subtitle: tr(lang, "Djurdjura • Massif de Kabylie et Yakouren", "Djurdjura • Kabylie Massif and Yakouren", "جرجرة • جبال القبائل وياكوران"),
      image: "/images/places/tizi-ouzou.jpg",
      badge: tr(lang, "ACTIF", "ACTIVE", "نشط"),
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
      speciesLabel: tr(lang, tiziEco.speciesLabel, "Cork oak, Algerian oak and Atlas cedar", "بلوط الفلين والبلوط الجزائري وأرز الأطلس"),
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
      subtitle: tr(lang, "Parc national d’El Kala et lac Tonga • El Tarf", "El Kala National Park and Lake Tonga • El Tarf", "الحظيرة الوطنية للقالة وبحيرة طونغا • الطارف"),
      image: "/images/places/el-kala.jpg",
      badge: tr(lang, "SURVEILLÉE", "MONITORED", "تحت المراقبة"),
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
      speciesLabel: tr(lang, kalaEco.speciesLabel, "Coastal cork oak, maritime pine and shrubland", "بلوط الفلين الساحلي والصنوبر البحري والأحراش"),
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
    lang,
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
    <div className="flex h-full min-h-0 flex-1 flex-col gap-3 overflow-y-auto p-3.5 lg:overflow-hidden lg:px-5">
      {/* Main Split: Vertical Places List with Photos (Left) + Detailed Infos (Right) */}
      <div className="flex min-h-0 flex-1 flex-col gap-3 lg:overflow-hidden lg:flex-row">
        {/* LEFT COLUMN: Vertical Places Selector (Tizi Ouzou & El Kala) */}
        <aside className="flex w-full shrink-0 flex-col gap-3 lg:h-full lg:min-h-0 lg:w-[296px] lg:overflow-y-auto lg:overscroll-contain lg:pr-1">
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
                    <span>{pl.tempC.toFixed(0)}°C • {pl.windKmh} km/h</span>
                    <span className="font-semibold text-[#F6D583]">
                      {tr(lang, "Danger feu", "Fire danger", "خطر الحريق")} {pl.fwi}
                    </span>
                  </div>
                  <div className="truncate text-[9px] text-white/75">
                    {pl.lfmcPct}% {tr(lang, "d’humidité du combustible vivant", "live fuel moisture content", "رطوبة الوقود النباتي الحي")}
                  </div>
                </div>
              </button>
            );
          })}
        </aside>

        {/* RIGHT PANEL: Detailed Infos, Weather, 12h Chart, Threats & Detections */}
        <div className="flex min-w-0 flex-1 flex-col gap-3 lg:h-full lg:min-h-0 lg:overflow-y-auto lg:overscroll-contain lg:pr-1">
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
                    {tr(lang, "Appliquer ces données à la carte", "Apply these data to the map", "تطبيق هذه البيانات على الخريطة")}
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
                    {tr(lang, "Localiser sur la carte", "Locate on the map", "تحديد الموقع على الخريطة")}
                  </button>
                )}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2.5 font-mono tabular-nums lg:grid-cols-4">
              <div className="astro-well rounded-xl p-3">
                <span className="flex items-center gap-1.5 text-[10px] font-light uppercase text-white">
                  <Thermometer className="h-3.5 w-3.5 text-[#FB923C]" />
                  {tr(lang, "Température de l’air", "Air temperature", "درجة حرارة الهواء")}
                </span>
                <span className="mt-1 block text-[18px] font-semibold text-white">
                  {activePlace.tempC.toFixed(1)}°C
                </span>
              </div>

              <div className="astro-well rounded-xl p-3">
                <span className="flex items-center gap-1.5 text-[10px] font-light uppercase text-white">
                  <Droplets className="h-3.5 w-3.5 text-[#38BDF8]" />
                  {tr(lang, "Humidité relative", "Relative humidity", "الرطوبة النسبية")}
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
                  {tr(lang, "Vent et rafales", "Wind speed and gusts", "سرعة الرياح والهبات")}
                </span>
                <span className="mt-1 block text-[16px] font-semibold text-[#F6D583]">
                  {activePlace.windKmh} / {activePlace.gustKmh} km/h
                </span>
                <span className="text-[10px] font-light text-white">
                  {lang === "fr" ? compassDirection(activePlace.windFromDeg) : tr(lang, "", ["north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest"][Math.round(activePlace.windFromDeg / 45) % 8], ["شمال", "شمال شرقي", "شرق", "جنوب شرقي", "جنوب", "جنوب غربي", "غرب", "شمال غربي"][Math.round(activePlace.windFromDeg / 45) % 8])} ({activePlace.windFromDeg}°)
                </span>
              </div>

              <div className="astro-well rounded-xl p-3">
                <span className="flex items-center gap-1.5 text-[10px] font-light uppercase text-white">
                  <Activity className="h-3.5 w-3.5 text-[#F59E0B]" />
                  {tr(lang, "Indice météorologique de danger d’incendie", "Fire Weather Index", "مؤشر طقس حرائق الغابات")}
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
                    ? tr(lang, "Danger extrême", "Extreme danger", "خطر شديد جداً")
                    : activePlace.fwi >= 30
                      ? tr(lang, "Danger élevé", "High danger", "خطر مرتفع")
                      : tr(lang, "Danger modéré", "Moderate danger", "خطر متوسط")}
                </span>
              </div>
            </div>

            {/* Tree Quality & Fire Spread Ecological Criteria */}
            <div className="astro-well rounded-xl p-4">
              <div className="mb-3.5 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <Trees className="h-5 w-5 text-[#4ADE80]" />
                  <span className="font-display text-[18px] font-semibold text-white">
                    {tr(lang, "Santé des arbres et facteurs de propagation du feu", "Tree health and wildfire spread factors", "صحة الأشجار وعوامل انتشار الحريق")}
                  </span>
                </div>
                <span className="max-w-xl text-right font-mono text-[16px] font-semibold leading-snug text-[#4ADE80]">
                  {activePlace.speciesLabel}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2.5 font-mono tabular-nums sm:grid-cols-3 lg:grid-cols-6">
                <div className="rounded-lg border border-white/10 bg-[#050814]/55 px-3 py-2.5">
                  <div className="text-[12px] font-medium text-white">{tr(lang, "Humidité du feuillage vivant", "Live foliage moisture", "رطوبة الأوراق الحية")}</div>
                  <div className="mt-1 text-[16px] font-semibold text-[#4ADE80]">
                    {activePlace.lfmcPct}% {tr(lang, "d’humidité du combustible vivant", "live fuel moisture content", "رطوبة الوقود النباتي الحي")}
                  </div>
                </div>
                <div className="rounded-lg border border-white/10 bg-[#050814]/55 px-3 py-2.5">
                  <div className="text-[12px] font-medium text-white">{tr(lang, "Couverture de la canopée", "Tree canopy cover", "تغطية تيجان الأشجار")}</div>
                  <div className="mt-1 text-[16px] font-semibold text-[#F6D583]">
                    {activePlace.canopyCoverPct}%
                  </div>
                </div>
                <div className="rounded-lg border border-white/10 bg-[#050814]/55 px-3 py-2.5">
                  <div className="text-[12px] font-medium text-white">{tr(lang, "Charge de combustible végétal", "Vegetation fuel load", "كمية الوقود النباتي")}</div>
                  <div className="mt-1 text-[16px] font-semibold text-[#FB923C]">
                    {activePlace.fuelLoadTHa.toFixed(1)} {tr(lang, "tonnes par hectare", "tonnes per hectare", "طن لكل هكتار")}
                  </div>
                </div>
                <div className="rounded-lg border border-white/10 bg-[#050814]/55 px-3 py-2.5">
                  <div className="text-[12px] font-medium text-white">{tr(lang, "Profondeur de la litière au sol", "Ground litter depth", "عمق الفرشة النباتية")}</div>
                  <div className="mt-1 text-[16px] font-semibold text-white">
                    {activePlace.litterDepthCm} {tr(lang, "centimètres", "centimetres", "سنتيمتر")}
                  </div>
                </div>
                <div className="rounded-lg border border-white/10 bg-[#050814]/55 px-3 py-2.5">
                  <div className="text-[12px] font-medium text-white">{tr(lang, "Indice de sécheresse", "Drought index", "مؤشر الجفاف")}</div>
                  <div className="mt-1 text-[16px] font-semibold text-[#FCA5A5]">
                    {Math.round(activePlace.drynessIndex * 100)}%
                  </div>
                </div>
                <div className="rounded-lg border border-white/10 bg-[#050814]/55 px-3 py-2.5">
                  <div className="text-[12px] font-medium text-white">{tr(lang, "Pente et vitesse de propagation", "Slope and fire spread rate", "الانحدار وسرعة انتشار الحريق")}</div>
                  <div className="mt-1 text-[16px] font-semibold text-[#38BDF8]">
                    {activePlace.slopeDeg}° • {activePlace.rosMMin.toFixed(1)} {tr(lang, "mètres par minute", "metres per minute", "متر في الدقيقة")}
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* 12h Weather Trajectory */}
          <div className="astro-glass rounded-xl p-4">
            <div className="mb-3 flex items-center gap-2">
              <div className="flex items-center gap-2">
                <CloudSun className="h-4 w-4 text-[#F6D583]" />
                <h3 className="font-display text-[13px] font-medium text-white">
                  {tr(lang, "Météo sur 12 heures", "12-hour weather forecast", "توقعات الطقس خلال 12 ساعة")} — {activePlace.name}
                </h3>
              </div>
            </div>
            <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
              {[
                {
                  key: "temperatureC",
                  label: tr(lang, "Température", "Temperature", "درجة الحرارة"),
                  name: tr(lang, "Température (°C)", "Temperature (°C)", "درجة الحرارة (°م)"),
                  unit: "°C",
                  color: "#FB923C",
                  Icon: Thermometer,
                  value: activePlace.tempC.toFixed(1),
                  criticalY: null,
                },
                {
                  key: "windSpeedKmh",
                  label: tr(lang, "Vent", "Wind", "الرياح"),
                  name: tr(lang, "Vent (km/h)", "Wind (km/h)", "الرياح (كم/س)"),
                  unit: "km/h",
                  color: "#F6D583",
                  Icon: Wind,
                  value: Math.round(activePlace.windKmh).toString(),
                  criticalY: 35,
                },
                {
                  key: "relativeHumidityPct",
                  label: tr(lang, "Humidité", "Humidity", "الرطوبة"),
                  name: tr(lang, "Humidité (%)", "Humidity (%)", "الرطوبة (%)"),
                  unit: "%",
                  color: "#38BDF8",
                  Icon: Droplets,
                  value: Math.round(activePlace.humidityPct).toString(),
                  criticalY: 25,
                },
              ].map(
                ({ key, label, name, unit, color, Icon, value, criticalY }) => (
                <section
                  key={key}
                  aria-label={`Prévision ${label.toLowerCase()} sur 12 heures`}
                  className="rounded-xl border border-white/10 bg-[#050814]/55 p-3"
                >
                  <div className="mb-1.5 flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span
                        className="grid h-8 w-8 place-items-center rounded-lg border"
                        style={{
                          color,
                          borderColor: `${color}45`,
                          backgroundColor: `${color}12`,
                        }}
                      >
                        <Icon className="h-4 w-4" aria-hidden="true" />
                      </span>
                      <div>
                        <div className="font-display text-[12px] font-medium text-white">
                          {label}
                        </div>
                        <div className="font-mono text-[9px] text-white/55">
                          {tr(lang, "Prévision 12 h", "12-hour forecast", "توقع 12 ساعة")}
                        </div>
                      </div>
                    </div>
                    <div className="font-mono text-[15px] font-semibold" style={{ color }}>
                      {value}
                      <span className="ml-1 text-[10px] font-medium text-white/65">
                        {unit}
                      </span>
                    </div>
                  </div>

                  <div className="h-[150px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart
                        data={weatherSeries}
                        margin={{ top: 10, right: 10, left: 4, bottom: 0 }}
                      >
                        <CartesianGrid
                          stroke="rgba(148,163,184,0.12)"
                          strokeDasharray="3 3"
                          vertical={false}
                        />
                        <XAxis
                          dataKey="timeLabel"
                          tick={{ fill: "#CBD5E1", fontSize: 10, fontWeight: 500 }}
                          axisLine={{ stroke: "rgba(148,163,184,0.18)" }}
                          tickLine={false}
                          minTickGap={12}
                        />
                        <YAxis
                          tick={{ fill: "#F8FAFC", fontSize: 12, fontWeight: 600 }}
                          axisLine={false}
                          tickLine={false}
                          tickMargin={7}
                          width={46}
                          domain={["dataMin - 2", "dataMax + 2"]}
                        />
                        {criticalY !== null && (
                          <ReferenceLine
                            y={criticalY}
                            stroke="#EF4444"
                            strokeWidth={1.5}
                            strokeDasharray="5 4"
                            ifOverflow="extendDomain"
                            label={{
                              value: tr(lang, "Critique", "Critical", "حرج"),
                              position: "insideTopRight",
                              fill: "#FCA5A5",
                              fontSize: 10,
                              fontWeight: 600,
                            }}
                          />
                        )}
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "rgba(7, 11, 24, 0.96)",
                            borderColor: `${color}65`,
                            borderRadius: "8px",
                            fontSize: "12px",
                          }}
                          itemStyle={{ color }}
                          formatter={(tooltipValue) => [
                            `${tooltipValue} ${unit}`,
                            label,
                          ]}
                        />
                        <Line
                          type="monotone"
                          dataKey={key}
                          name={name}
                          stroke={color}
                          strokeWidth={2.5}
                          dot={false}
                          activeDot={{ r: 4, fill: color, stroke: "#050814", strokeWidth: 2 }}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </section>
                )
              )}
            </div>
          </div>

          <div className="grid flex-1 grid-cols-1 gap-3 md:grid-cols-2">
            {/* 1. Protected Zones Card (Separated from Drone) */}
            <div className="astro-glass rounded-xl p-4">
              <div className="mb-2.5 flex items-center gap-2 font-mono text-[11px] uppercase tracking-wider text-[#F6D583]">
                <ShieldAlert className="h-3.5 w-3.5 text-[#EF4444]" />
                <span>{tr(lang, "Zones protégées", "Protected zones", "المناطق المحمية")}</span>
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
                          {item.threat.criticality === "CRITIQUE"
                            ? tr(lang, "CRITIQUE", "CRITICAL", "حرج")
                            : item.threat.criticality === "MENACÉE"
                              ? tr(lang, "MENACÉE", "THREATENED", "مهددة")
                              : tr(lang, "SURVEILLÉE", "MONITORED", "تحت المراقبة")} • {item.threat.label}
                        </span>
                      </div>
                      {inDanger && (
                        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/10 pt-1.5 text-[10px]">
                          <span className="inline-flex items-center gap-1 font-medium text-[#4ADE80]">
                            <CheckCircle2 className="h-3 w-3 shrink-0" />
                            <span>
                              {tr(lang, "Notifié", "Notified", "تم الإبلاغ")}{notif ? ` ×${notif.count}` : ""}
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
                              <span>{tr(lang, "Signaler encore", "Send alert again", "إرسال التنبيه مجدداً")}</span>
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
                  <span>{tr(lang, "Reconnaissance par drone", "Drone reconnaissance", "استطلاع بالطائرة المسيرة")}</span>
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
                        {tr(lang, "Batterie", "Battery", "البطارية")}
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
                        {tr(lang, "Altitude", "Altitude", "الارتفاع")} {droneAltM} m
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
                        {tr(lang, "Couverture", "Coverage", "التغطية")}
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
                        {tr(lang, "Surface analysée", "Area scanned", "المساحة الممسوحة")}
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
                          {tr(lang, "Temps de vol", "Flight time", "مدة الطيران")}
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
                  {tr(lang, "Détections satellitaires", "Satellite detections", "الرصد بالأقمار الصناعية")}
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
                  <span>{tr(lang, "Historique des alertes", "Alert history", "سجل التنبيهات")}</span>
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
                    <span>{tr(lang, "Signaler", "Send alert", "إرسال تنبيه")}</span>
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
                            {entry.triggerType === "AUTO"
                              ? tr(lang, "AUTOMATIQUE", "AUTOMATIC", "تلقائي")
                              : tr(lang, "RELANCE", "RESENT", "إعادة إرسال")}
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
