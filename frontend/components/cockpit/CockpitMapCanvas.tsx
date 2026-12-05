"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import {
  Crosshair,
  Flame,
  Fuel,
  Hexagon,
  Layers,
  Radio,
  ShieldAlert,
  SquareDashed,
  Wind,
} from "lucide-react";
import {
  CircleMarker,
  MapContainer,
  Marker,
  Polygon,
  Polyline,
  ScaleControl,
  TileLayer,
  Tooltip,
  useMap,
} from "react-leaflet";
import {
  PLACE_FIRE_ECOLOGY,
  type FuelClass,
  type ZoneThreatEstimate,
} from "@/lib/fireSpreadModel";
import { compassDirection, formatCoord, formatFlightDuration, geoJsonPolygons } from "@/lib/utils";
import type { CockpitCopy } from "@/lib/i18n";
import {
  baselineFlagLabel,
  type DroneDepot,
  type BaselineEventPage,
  type DroneRouteSegment,
} from "@/services/droneApi";
import type { LatLon } from "@/types/wildfire";

export interface CockpitLayerState {
  detections: boolean;
  events: boolean;
  footprint: boolean;
  forecasts: boolean;
  zones: boolean;
  wind: boolean;
  depots: boolean;
  dronePath: boolean;
  coverage: boolean;
}

export interface CockpitHotspot {
  id: string;
  lat: number;
  lon: number;
  /** null when the source has no valid FRP: M0 keeps it unknown. */
  frpMw: number | null;
  /** Acquisition time as display text (UTC). */
  time: string;
  /** Set for M0 detections (null when unknown); absent for hotspots injected in the cockpit. */
  confidence?: string | null;
  satellite?: string | null;
  qualityFlags?: string[];
  synthetic?: boolean;
  /** Where the record comes from (file and row, or the cockpit injection). */
  sourceLabel?: string;
}

export interface CockpitIncidentFootprint {
  id: string;
  /** Outer ring of each polygon part, [lat, lon]. */
  rings: LatLon[][];
  tooltip: string[];
}

export interface CockpitZone {
  id: string;
  name: string;
  critical: boolean;
  /** Organizer criticality, as shown. */
  criticalityLabel: string;
  category: string;
  exposureNote: string;
  polygon: LatLon[];
  labelPos: LatLon;
}

export interface CockpitMapProps {
  copy: CockpitCopy;
  layers: CockpitLayerState;
  onToggleLayer: (key: keyof CockpitLayerState) => void;
  onEnableAllLayers: () => void;
  droneBackendOnline: boolean;
  center: LatLon;
  observedPerimeter: LatLon[][][];
  footprintLabel: string;
  showBrowserForecast: boolean;
  forecast1h: LatLon[];
  forecast3h: LatLon[];
  forecast6h: LatLon[];
  timelineHoursOffset: number; // 0..6 hours from 12:00
  hotspots: CockpitHotspot[];
  events: BaselineEventPage | null;
  eventError: boolean;
  /** M0 detections in the map's box: null when unavailable, undefined while loading. */
  hotspotTotal?: number | null;
  zones: CockpitZone[];
  zoneThreats: Record<string, ZoneThreatEstimate>;
  hoveredZoneId: string | null;
  onHoverZone: (zoneId: string | null) => void;
  depots: DroneDepot[];
  selectedDepotId: string;
  routeSegments: DroneRouteSegment[];
  coverageLabel: string;
  uncoveredGeometry: { type: string; coordinates: unknown } | null;
  coveredGeometry: { type: string; coordinates: unknown } | null;
  dronePosition: LatLon | null;
  windSpeedKmh: number;
  windFromDeg: number;
  slopeDeg: number;
  uphillDeg: number;
  temperatureC: number;
  humidityPct: number;
  fuelType: FuelClass;
  drynessIndex: number;
  lfmcPct: number;
  canopyCoverPct: number;
  fuelLoadTHa: number;
  onEnvChange: (
    patch: Partial<{
      slopeDeg: number;
      uphillDeg: number;
      temperatureC: number;
      humidityPct: number;
      fuelType: FuelClass;
      drynessIndex: number;
      lfmcPct: number;
      canopyCoverPct: number;
      fuelLoadTHa: number;
    }>
  ) => void;
  onApplyPlacePreset: (placeId: "TIZI" | "KALA") => void;
  spreadAreasHa: { obs: number; h1: number | null; h3: number | null; h6: number | null };
  downwindRosMMin: number;
  windEditorOpen: boolean;
  onToggleWindEditor: () => void;
  onWindPreview: (speedKmh: number, fromDeg: number) => void;
  onWindCommit: (speedKmh: number, fromDeg: number) => void;
  baseMap: "satellite" | "dark" | "osm";
  onChangeBaseMap: (mode: "satellite" | "dark" | "osm") => void;
  onSelectDepot: (depotId: string) => void;
  /** Audit 4B: P2/P3's threat to each zone, as one line of text. */
  zoneP3Status?: Record<string, string>;
  /** Audit 4B: estimated incident footprints held by P3 (P1 output), drawn in the footprint layer. */
  incidentFootprints?: CockpitIncidentFootprint[];
  /** Audit 4C: one depot's modelled reachability envelope (M8), when the operator asks for it. */
  reachabilityArea?: CockpitIncidentFootprint | null;
  /** Audit 4G/7: P2 spread projections (SIMULATED), largest horizon first. */
  forecastAreas?: CockpitIncidentFootprint[];
  flightElapsedSec?: number;
  totalFlightSec?: number;
}

function RecenterMap({ center, footprint }: { center: LatLon; footprint: LatLon[][][] }) {
  const map = useMap();
  useEffect(() => {
    const points = footprint.flat(2);
    if (points.length) {
      map.fitBounds(L.latLngBounds(points), { padding: [32, 32], maxZoom: 11, animate: false });
    } else {
      map.setView(center, 11, { animate: false });
    }
  }, [map, center, footprint]);

  useEffect(() => {
    const container = map.getContainer();
    if (!container || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => {
      map.invalidateSize({ animate: false });
    });
    ro.observe(container);
    return () => ro.disconnect();
  }, [map]);

  return null;
}

function makePillLabel(html: string, size: [number, number] = [120, 24]) {
  return L.divIcon({
    className: "oew-pill-label",
    iconSize: size,
    iconAnchor: [size[0] / 2, size[1] / 2],
    html,
  });
}

function makeDroneIcon(headingDeg = 115) {
  return L.divIcon({
    className: "oew-drone-marker",
    iconSize: [52, 52],
    iconAnchor: [26, 26],
    html: `
      <div style="position:relative;width:52px;height:52px;display:flex;align-items:center;justify-content:center;">
        <span class="incident-pulse-ring" style="position:absolute;inset:6px;border-radius:9999px;border:1.5px solid #22C55E;background:rgba(34,197,94,0.12);"></span>
        <img src="/images/atlas-recon-drone.png" alt="Atlas-Recon-X1" style="position:relative;width:46px;height:46px;object-fit:contain;filter:drop-shadow(0 0 8px rgba(34,197,94,0.75)) drop-shadow(0 3px 6px rgba(0,0,0,0.85));transform:rotate(${headingDeg - 110}deg);" />
      </div>
    `,
  });
}

function makeDepotIcon(depotId: string, selected: boolean) {
  return L.divIcon({
    className: "oew-depot-marker",
    iconSize: [116, 26],
    iconAnchor: [58, 13],
    html: `
      <div style="display:inline-flex;align-items:center;gap:5px;padding:3px 8px;border-radius:5px;background:rgba(13,21,32,0.92);border:1px solid ${selected ? "#F59E0B" : "#475569"};color:#F1F5F9;font-family:var(--font-gotham),system-ui,sans-serif;font-size:10px;font-weight:600;box-shadow:0 4px 12px rgba(0,0,0,0.45);white-space:nowrap;">
        <span style="display:inline-flex;width:14px;height:14px;border-radius:3px;background:#F59E0B;color:#090F17;align-items:center;justify-content:center;font-weight:800;font-size:9px;">⛽</span>
        <span>${depotId}</span>
      </div>
    `,
  });
}

const WIND_FIELD_ANCHORS: Array<{ id: string; pos: LatLon; delayMs: number }> = [
  { id: "w1", pos: [36.77, 4.088], delayMs: 0 },
  { id: "w2", pos: [36.774, 4.21], delayMs: 250 },
  { id: "w3", pos: [36.768, 4.332], delayMs: 500 },
  { id: "w4", pos: [36.738, 4.095], delayMs: 350 },
  { id: "w5", pos: [36.742, 4.262], delayMs: 150 },
  { id: "w6", pos: [36.678, 4.088], delayMs: 600 },
  { id: "w7", pos: [36.664, 4.198], delayMs: 200 },
  { id: "w8", pos: [36.662, 4.312], delayMs: 440 },
];

function windStrokeColor(speedKmh: number): string {
  if (speedKmh > 42) return "#F87171";
  if (speedKmh > 35) return "#FB923C";
  if (speedKmh >= 20) return "#FACC15";
  return "#38BDF8";
}

function makeWindArrowIcon(
  windToDeg: number,
  windSpeedKmh: number,
  delayMs: number
) {
  const stroke = windStrokeColor(windSpeedKmh);
  const durS = Math.max(0.75, 2.7 - windSpeedKmh * 0.025).toFixed(2);
  const scale = windSpeedKmh > 42 ? 1.1 : windSpeedKmh > 32 ? 1.04 : 0.98;
  return L.divIcon({
    className: "oew-wind-vector",
    iconSize: [36, 36],
    iconAnchor: [18, 18],
    html: `
      <div style="width:36px;height:36px;display:flex;align-items:center;justify-content:center;pointer-events:none;">
        <div style="width:34px;height:34px;display:flex;align-items:center;justify-content:center;transform:rotate(${windToDeg}deg) scale(${scale});">
          <div class="wind-vector-glide" style="--wind-dur:${durS}s;animation-delay:${delayMs}ms;filter:drop-shadow(0 1px 2px rgba(4,6,14,0.95)) drop-shadow(0 0 7px ${stroke}AA);">
            <svg width="32" height="32" viewBox="0 0 36 36" fill="none">
              <path d="M13 31 C6 23, 25 16, 18 7" stroke="${stroke}" stroke-width="2.5" stroke-linecap="round" />
              <path d="M13 11.5 L18 5.5 L23 11.5" stroke="${stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
              <path d="M23 29 C19 23, 28 18, 24.5 12" stroke="${stroke}" stroke-width="1.5" stroke-dasharray="2.5 2.5" stroke-opacity="0.7" stroke-linecap="round" />
            </svg>
          </div>
        </div>
      </div>
    `,
  });
}

export default function CockpitMapCanvas({
  copy,
  layers,
  onToggleLayer,
  onEnableAllLayers,
  droneBackendOnline,
  center,
  observedPerimeter,
  footprintLabel,
  showBrowserForecast,
  forecast1h,
  forecast3h,
  forecast6h,
  timelineHoursOffset,
  hotspots,
  events,
  eventError,
  hotspotTotal,
  zones,
  zoneThreats,
  hoveredZoneId,
  onHoverZone,
  depots,
  selectedDepotId,
  routeSegments,
  coveredGeometry,
  coverageLabel,
  uncoveredGeometry,
  dronePosition,
  windSpeedKmh,
  windFromDeg,
  slopeDeg,
  uphillDeg,
  temperatureC,
  humidityPct,
  fuelType,
  drynessIndex,
  lfmcPct,
  canopyCoverPct,
  fuelLoadTHa,
  onEnvChange,
  onApplyPlacePreset,
  spreadAreasHa,
  downwindRosMMin,
  windEditorOpen,
  onToggleWindEditor,
  onWindPreview,
  onWindCommit,
  baseMap,
  onChangeBaseMap,
  onSelectDepot,
  zoneP3Status,
  incidentFootprints,
  reachabilityArea,
  forecastAreas,
  flightElapsedSec,
  totalFlightSec,
}: CockpitMapProps) {
  const windToDeg = (windFromDeg + 180) % 360;
  const coveredRings = geoJsonPolygons(coveredGeometry);

  const dialRef = useRef<HTMLDivElement | null>(null);
  const [draggingDial, setDraggingDial] = useState(false);
  const [envTab, setEnvTab] = useState<"wind" | "topo">("wind");
  const [layersMenuOpen, setLayersMenuOpen] = useState(false);
  const layersMenuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!layersMenuOpen) return;
    const handleOutside = (e: MouseEvent) => {
      if (
        layersMenuRef.current &&
        !layersMenuRef.current.contains(e.target as Node)
      ) {
        setLayersMenuOpen(false);
      }
    };
    window.addEventListener("mousedown", handleOutside);
    return () => window.removeEventListener("mousedown", handleOutside);
  }, [layersMenuOpen]);

  const layerItems: Array<{
    key: keyof CockpitLayerState;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    color: string;
  }> = [
    { key: "events", label: "EONET · " + (events?.total ?? (eventError ? "indisponible" : "chargement…")), icon: Radio, color: "text-[#22D3EE]" },
    { key: "detections", label: copy.layers.detections, icon: Flame, color: "text-[#EF4444]" },
    { key: "footprint", label: copy.layers.footprint, icon: Hexagon, color: "text-[#F97316]" },
    { key: "forecasts", label: copy.layers.forecasts, icon: SquareDashed, color: "text-[#22D3EE]" },
    { key: "zones", label: copy.layers.zones, icon: ShieldAlert, color: "text-[#38BDF8]" },
    { key: "wind", label: copy.layers.wind, icon: Wind, color: "text-[#38BDF8]" },
    { key: "depots", label: copy.layers.depots, icon: Fuel, color: "text-[#F59E0B]" },
    { key: "dronePath", label: copy.layers.dronePath, icon: Crosshair, color: "text-[#22C55E]" },
    { key: "coverage", label: coverageLabel, icon: Radio, color: "text-[#A855F7]" },
  ];

  const computeFromDegFromPointer = (clientX: number, clientY: number) => {
    const el = dialRef.current;
    if (!el) return windFromDeg;
    const rect = el.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const dx = clientX - cx;
    const dy = clientY - cy;
    // Pointer points in the direction wind flows TOWARD (windToDeg)
    const rad = Math.atan2(dx, -dy);
    const toDeg = (Math.round((rad * 180) / Math.PI) + 360) % 360;
    return (toDeg + 180) % 360;
  };

  const tileUrl =
    baseMap === "satellite"
      ? "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
      : baseMap === "osm"
        ? "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        : "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}";

  const tileAttr =
    baseMap === "osm"
      ? "&copy; OpenStreetMap contributors"
      : "Tiles &copy; Esri";

  // Split UAV route segments into outbound/return (dashed) vs survey (bright green solid)
  const surveyLines: LatLon[][] = routeSegments
    .filter((s) => s.kind === "SURVEY" || s.kind === "TURN" || s.kind === "TRANSIT")
    .map((s) => [
      [s.start.lat, s.start.lon],
      [s.end.lat, s.end.lon],
    ]);

  const transitLines: LatLon[][] = routeSegments
    .filter((s) => s.kind === "OUTBOUND" || s.kind === "RETURN")
    .map((s) => [
      [s.start.lat, s.start.lon],
      [s.end.lat, s.end.lon],
    ]);

  const downwindRayIdx =
    Math.round(((windToDeg % 360) / 360) * Math.max(1, forecast1h.length - 1)) %
    Math.max(1, forecast1h.length - 1);
  const horizon1LabelPos: LatLon =
    forecast1h[downwindRayIdx] ?? forecast1h[2] ?? [36.705, 4.445];
  const horizon3LabelPos: LatLon =
    forecast3h[downwindRayIdx] ?? forecast3h[2] ?? [36.685, 4.475];
  const horizon6LabelPos: LatLon =
    forecast6h[downwindRayIdx] ?? forecast6h[2] ?? [36.655, 4.51];
  const obsLabelPos = observedPerimeter[0]?.[0]?.[0];

  // Memoized: a few hundred markers must not be rebuilt on every clock or telemetry tick.
  const hotspotMarkers = useMemo(
    () =>
      hotspots.map((hs) => {
        const strong = hs.frpMw !== null && hs.frpMw >= 80;
        const observedFields =
          hs.confidence !== undefined || hs.satellite !== undefined;
        return (
          <CircleMarker
            key={hs.id}
            center={[hs.lat, hs.lon]}
            radius={strong ? 5.5 : 4}
            pathOptions={{
              color: hs.synthetic ? "#E879F9" : "#FEF08A",
              weight: 1,
              dashArray: hs.synthetic ? "2 2" : undefined,
              // Grey when the FRP is unknown: an unknown value is not drawn as a weak fire.
              fillColor:
                hs.frpMw === null ? "#94A3B8" : strong ? "#F97316" : "#FACC15",
              fillOpacity: 0.92,
            }}
          >
            <Tooltip direction="top" className="forestguard-tooltip">
              <div className="font-mono text-[10px]">
                <div className="font-semibold text-[#F59E0B]">{hs.id}</div>
                {hs.synthetic && <div className="text-[#E879F9]">SYNTHÉTIQUE</div>}
                <div>
                  FRP : {hs.frpMw !== null ? `${hs.frpMw.toFixed(1)} MW` : "inconnue"} •{" "}
                  {hs.time}
                </div>
                {observedFields && (
                  <div>
                    Confiance : {hs.confidence ?? "inconnue"} •{" "}
                    {hs.satellite ?? "satellite inconnu"}
                  </div>
                )}
                <div>{formatCoord(hs.lat, hs.lon)}</div>
                {hs.qualityFlags && hs.qualityFlags.length > 0 && (
                  <div className="text-[#FCA5A5]">
                    Qualité : {hs.qualityFlags.map(baselineFlagLabel).join(" • ")}
                  </div>
                )}
                {hs.sourceLabel && (
                  <div className="text-white/60">{hs.sourceLabel}</div>
                )}
              </div>
            </Tooltip>
          </CircleMarker>
        );
      }),
    [hotspots]
  );

  return (
    <div className="astro-map-frame relative h-full min-h-[430px] w-full overflow-hidden rounded-xl">
      {/* Subtle Astronomical Observatory Corner Reticles */}
      <span
        aria-hidden="true"
        className="pointer-events-none absolute left-2 top-2 z-[500] h-3 w-3 rounded-tl border-l border-t border-[#F6D583]/45"
      />
      <span
        aria-hidden="true"
        className="pointer-events-none absolute right-2 top-2 z-[500] h-3 w-3 rounded-tr border-r border-t border-[#F6D583]/45"
      />
      <span
        aria-hidden="true"
        className="pointer-events-none absolute bottom-2 left-2 z-[500] h-3 w-3 rounded-bl border-b border-l border-[#F6D583]/45"
      />
      <span
        aria-hidden="true"
        className="pointer-events-none absolute bottom-2 right-2 z-[500] h-3 w-3 rounded-br border-b border-r border-[#F6D583]/45"
      />

      {/* Top-left floating North & Interactive Wind HUD */}
      <div className="pointer-events-none absolute left-3.5 top-3.5 z-[500] flex flex-col items-start gap-2">
        <div className="flex items-center gap-2.5">
          {/* Floating Cartographic North Arrow (no square box) */}
          <div
            aria-label="North"
            className="flex flex-col items-center justify-center select-none"
            style={{
              filter: "drop-shadow(0 2px 6px rgba(4, 6, 14, 0.92))",
            }}
          >
            <span className="font-mono text-[10px] font-bold leading-none tracking-wider text-[#F6D583]">
              N
            </span>
            <svg
              width="20"
              height="22"
              viewBox="0 0 24 28"
              fill="none"
              className="mt-0.5"
            >
              <path
                d="M12 2L4 24L12 19V2Z"
                fill="#F6D583"
                stroke="#F6D583"
                strokeWidth="1.2"
                strokeLinejoin="round"
              />
              <path
                d="M12 2L20 24L12 19V2Z"
                fill="rgba(7, 11, 24, 0.72)"
                stroke="#F6D583"
                strokeWidth="1.2"
                strokeLinejoin="round"
              />
            </svg>
          </div>
          {layers.wind && (
            <button
              type="button"
              onClick={onToggleWindEditor}
              title="Cliquer pour orienter la flèche ou modifier le vent"
              className={`astro-glass-elevated astro-hover pointer-events-auto flex items-center gap-2 rounded-lg px-2.5 py-1.5 text-[11px] font-medium text-white ${
                windEditorOpen ? "border-[#F6D583]/60 ring-1 ring-[#E5B84B]/35" : ""
              }`}
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke={windStrokeColor(windSpeedKmh)}
                strokeWidth="2.3"
                style={{ transform: `rotate(${windToDeg}deg)` }}
                className="transition-transform duration-100"
              >
                <path
                  d="M9 20 C5 15, 16 11, 12 4.5"
                  strokeLinecap="round"
                />
                <path
                  d="M8.5 7.5 L12 3.5 L15.5 7.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <span className="font-mono tabular-nums">
                {copy.layers.wind} {Math.round(windSpeedKmh)} km/h{" "}
                {compassDirection(windFromDeg)}
              </span>
              <span className="ml-0.5 font-mono text-[9px] text-[#F6D583]">
                {windEditorOpen ? "▲" : "✎"}
              </span>
            </button>
          )}
        </div>

        {/* Inline On-Map Rotatable Wind Arrow, Topo & Conditions HUD (No Modal Popup) */}
        {layers.wind && windEditorOpen && (
          <div
            onMouseDown={(e) => e.stopPropagation()}
            onPointerDown={(e) => e.stopPropagation()}
            className="font-medium astro-glass-elevated pointer-events-auto w-[308px] rounded-xl p-3 text-[11px] text-white"
          >
            <div className="mb-2 flex items-center justify-between border-b border-[#E5B84B]/20 pb-1.5">
              <div className="flex items-center gap-1 rounded-lg bg-[#050814]/60 p-0.5 font-mono text-[9px]">
                <button
                  type="button"
                  onClick={() => setEnvTab("wind")}
                  className={`rounded-md px-2 py-0.5 uppercase tracking-wider transition-colors ${
                    envTab === "wind"
                      ? "bg-[#E5B84B]/22 font-semibold text-[#F6D583]"
                      : "font-light text-white hover:font-medium"
                  }`}
                >
                  Vent
                </button>
                <button
                  type="button"
                  onClick={() => setEnvTab("topo")}
                  className={`rounded-md px-2 py-0.5 uppercase tracking-wider transition-colors ${
                    envTab === "topo"
                      ? "bg-[#E5B84B]/22 font-semibold text-[#F6D583]"
                      : "font-light text-white hover:font-medium"
                  }`}
                >
                  Critères Feu &amp; Arbres
                </button>
              </div>
              <button
                type="button"
                onClick={onToggleWindEditor}
                className="font-light rounded px-1.5 py-0.5 font-mono text-[10px] text-white hover:bg-[#E5B84B]/15 hover:text-[#F6D583]"
              >
                ✕
              </button>
            </div>

            {envTab === "wind" ? (
              <div className="flex items-center gap-3">
                {/* Interactive Rotatable Compass Arrow Dial */}
                <div
                  ref={dialRef}
                  role="slider"
                  aria-label="Tourner la flèche du vent"
                  aria-valuemin={0}
                  aria-valuemax={359}
                  aria-valuenow={windFromDeg}
                  tabIndex={0}
                  onPointerDown={(e) => {
                    e.stopPropagation();
                    e.currentTarget.setPointerCapture(e.pointerId);
                    setDraggingDial(true);
                    const nextFrom = computeFromDegFromPointer(
                      e.clientX,
                      e.clientY
                    );
                    onWindPreview(windSpeedKmh, nextFrom);
                  }}
                  onPointerMove={(e) => {
                    if (!draggingDial) return;
                    const nextFrom = computeFromDegFromPointer(
                      e.clientX,
                      e.clientY
                    );
                    onWindPreview(windSpeedKmh, nextFrom);
                  }}
                  onPointerUp={(e) => {
                    if (!draggingDial) return;
                    setDraggingDial(false);
                    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
                      e.currentTarget.releasePointerCapture(e.pointerId);
                    }
                    const nextFrom = computeFromDegFromPointer(
                      e.clientX,
                      e.clientY
                    );
                    onWindCommit(windSpeedKmh, nextFrom);
                  }}
                  onPointerCancel={() => setDraggingDial(false)}
                  className="relative flex h-[104px] w-[104px] shrink-0 touch-none select-none items-center justify-center rounded-full border border-[#E5B84B]/35 bg-[#050814]/70 shadow-[inset_0_0_20px_rgba(229,184,75,0.12)] cursor-grab active:cursor-grabbing"
                >
                  <span className="pointer-events-none absolute top-1 font-mono text-[8px] font-semibold text-[#F6D583]">
                    N
                  </span>
                  <span className="font-light pointer-events-none absolute right-1.5 font-mono text-[8px] text-white">
                    E
                  </span>
                  <span className="font-light pointer-events-none absolute bottom-1 font-mono text-[8px] text-white">
                    S
                  </span>
                  <span className="font-light pointer-events-none absolute left-1.5 font-mono text-[8px] text-white">
                    O
                  </span>

                  {/* Dashed inner astronomical reticle ring */}
                  <span className="pointer-events-none absolute inset-3 rounded-full border border-dashed border-[#E5B84B]/20" />

                  {/* Turnable Curved Vector Arrow pointing downwind (windToDeg) */}
                  <div
                    className="pointer-events-none flex h-full w-full items-center justify-center"
                    style={{ transform: `rotate(${windToDeg}deg)` }}
                  >
                    <svg width="68" height="68" viewBox="0 0 64 64" fill="none">
                      <path
                        d="M25 53 C13 40, 44 26, 32 11"
                        stroke={windStrokeColor(windSpeedKmh)}
                        strokeWidth="3"
                        strokeLinecap="round"
                      />
                      <path
                        d="M24 18.5 L32 9.5 L40 18.5"
                        stroke={windStrokeColor(windSpeedKmh)}
                        strokeWidth="3"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                      <path
                        d="M39 49 C33 40, 47 32, 41 21"
                        stroke={windStrokeColor(windSpeedKmh)}
                        strokeWidth="1.8"
                        strokeDasharray="3 3"
                        strokeOpacity="0.6"
                        strokeLinecap="round"
                      />
                      <circle
                        cx="32"
                        cy="32"
                        r="3.2"
                        fill="#050814"
                        stroke="#F6D583"
                        strokeWidth="1.8"
                      />
                    </svg>
                  </div>
                </div>

                {/* Direct Numeric Inputs */}
                <div className="min-w-0 flex-1 space-y-2">
                  <div>
                    <div className="flex items-center justify-between text-[10px]">
                      <span className="font-light font-mono uppercase text-white">
                        Vitesse
                      </span>
                      <span
                        className={`font-mono font-semibold tabular-nums ${
                          windSpeedKmh > 42 ? "text-[#FCA5A5]" : "text-[#F6D583]"
                        }`}
                      >
                        {Math.round(windSpeedKmh)} km/h
                      </span>
                    </div>
                    <input
                      type="range"
                      aria-label="Vitesse du vent en km/h"
                      min={0}
                      max={80}
                      value={windSpeedKmh}
                      onChange={(e) =>
                        onWindPreview(Number(e.target.value), windFromDeg)
                      }
                      onPointerUp={(e) =>
                        onWindCommit(
                          Number((e.target as HTMLInputElement).value),
                          windFromDeg
                        )
                      }
                      className="mt-1 w-full accent-[#E5B84B]"
                    />
                    <div className="mt-1 flex items-center gap-1.5">
                      <input
                        type="number"
                        aria-label="Valeur vitesse km/h"
                        min={0}
                        max={95}
                        value={Math.round(windSpeedKmh)}
                        onChange={(e) => {
                          const val = Math.min(
                            95,
                            Math.max(0, Number(e.target.value) || 0)
                          );
                          onWindPreview(val, windFromDeg);
                        }}
                        onBlur={(e) => {
                          const val = Math.min(
                            95,
                            Math.max(0, Number(e.target.value) || 0)
                          );
                          onWindCommit(val, windFromDeg);
                        }}
                        className="font-medium astro-well w-16 rounded px-1.5 py-0.5 font-mono text-[11px] text-white focus:border-[#E5B84B] focus:outline-none tabular-nums"
                      />
                      <span className="font-light font-mono text-[9px] text-white">
                        {showBrowserForecast ? "Vent de démonstration" : "Vent synthétique"}
                      </span>
                    </div>
                  </div>

                  <div>
                    <div className="flex items-center justify-between text-[10px]">
                      <span className="font-light font-mono uppercase text-white">
                        Origine (°)
                      </span>
                      <span className="font-mono text-[#38BDF8] tabular-nums">
                        {compassDirection(windFromDeg)} →{" "}
                        {compassDirection(windToDeg)}
                      </span>
                    </div>
                    <div className="mt-1 flex items-center gap-1.5">
                      <input
                        type="number"
                        aria-label="Direction vent degrés"
                        min={0}
                        max={359}
                        value={windFromDeg}
                        onChange={(e) => {
                          const deg =
                            ((Math.round(Number(e.target.value) || 0) % 360) +
                              360) %
                            360;
                          onWindPreview(windSpeedKmh, deg);
                        }}
                        onBlur={(e) => {
                          const deg =
                            ((Math.round(Number(e.target.value) || 0) % 360) +
                              360) %
                            360;
                          onWindCommit(windSpeedKmh, deg);
                        }}
                        className="font-medium astro-well w-16 rounded px-1.5 py-0.5 font-mono text-[11px] text-white focus:border-[#E5B84B] focus:outline-none tabular-nums"
                      />
                      <button
                        type="button"
                        onClick={() => onWindCommit(28, 315)}
                        className="astro-well rounded px-2 py-0.5 font-mono text-[9px] text-[#F6D583] hover:border-[#F6D583]/45"
                      >
                        Reset
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              <div className="space-y-2.5 text-[10px]">
                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <div className="font-light flex justify-between font-mono text-white">
                      <span>Pente topo</span>
                      <span className="text-[#F6D583]">{slopeDeg}°</span>
                    </div>
                    <input
                      type="range"
                      aria-label="Pente topographique"
                      min={0}
                      max={40}
                      value={slopeDeg}
                      onChange={(e) =>
                        onEnvChange({ slopeDeg: Number(e.target.value) })
                      }
                      className="mt-1 w-full accent-[#E5B84B]"
                    />
                  </div>
                  <div>
                    <div className="font-light flex justify-between font-mono text-white">
                      <span>Montée crête</span>
                      <span className="text-[#38BDF8]">
                        {uphillDeg}° ({compassDirection(uphillDeg)})
                      </span>
                    </div>
                    <input
                      type="range"
                      aria-label="Azimut montée topographique"
                      min={0}
                      max={355}
                      step={5}
                      value={uphillDeg}
                      onChange={(e) =>
                        onEnvChange({ uphillDeg: Number(e.target.value) })
                      }
                      className="mt-1 w-full accent-[#38BDF8]"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <div className="font-light flex justify-between font-mono text-white">
                      <span>Température</span>
                      <span className="text-[#FB923C]">{temperatureC}°C</span>
                    </div>
                    <input
                      type="range"
                      aria-label="Température ambiante"
                      min={12}
                      max={48}
                      value={temperatureC}
                      onChange={(e) =>
                        onEnvChange({ temperatureC: Number(e.target.value) })
                      }
                      className="mt-1 w-full accent-[#FB923C]"
                    />
                  </div>
                  <div>
                    <div className="font-light flex justify-between font-mono text-white">
                      <span>Humidité air</span>
                      <span className="text-[#38BDF8]">{humidityPct}%</span>
                    </div>
                    <input
                      type="range"
                      aria-label="Humidité relative"
                      min={8}
                      max={85}
                      value={humidityPct}
                      onChange={(e) =>
                        onEnvChange({ humidityPct: Number(e.target.value) })
                      }
                      className="mt-1 w-full accent-[#38BDF8]"
                    />
                  </div>
                </div>

                <div>
                  <div className="font-light mb-1 flex items-center justify-between font-mono text-white">
                    <span>Qualité des arbres / Essences</span>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => onApplyPlacePreset("TIZI")}
                        className="rounded border border-[#E5B84B]/30 px-1.5 py-0.5 text-[9px] text-[#F6D583] hover:bg-[#E5B84B]/15"
                      >
                        Tizi Ouzou
                      </button>
                      <button
                        type="button"
                        onClick={() => onApplyPlacePreset("KALA")}
                        className="rounded border border-[#38BDF8]/30 px-1.5 py-0.5 text-[9px] text-[#7DD3FC] hover:bg-[#38BDF8]/15"
                      >
                        El Kala
                      </button>
                    </div>
                  </div>
                  <div className="astro-well grid grid-cols-3 gap-1 rounded-lg p-0.5 font-mono text-[9px]">
                    {(
                      [
                        [
                          "FOREST",
                          "Chêne & Cèdre",
                          PLACE_FIRE_ECOLOGY.TIZI.lfmcPct,
                          PLACE_FIRE_ECOLOGY.TIZI.canopyCoverPct,
                          PLACE_FIRE_ECOLOGY.TIZI.fuelLoadTHa,
                          PLACE_FIRE_ECOLOGY.TIZI.drynessIndex,
                        ],
                        [
                          "SHRUBLAND",
                          "Pin & Maquis",
                          PLACE_FIRE_ECOLOGY.KALA.lfmcPct,
                          PLACE_FIRE_ECOLOGY.KALA.canopyCoverPct,
                          PLACE_FIRE_ECOLOGY.KALA.fuelLoadTHa,
                          PLACE_FIRE_ECOLOGY.KALA.drynessIndex,
                        ],
                        ["GRASSLAND", "Maquis sec", 48, 22, 6.5, 0.9],
                      ] as const
                    ).map(([fc, label, presetLfmc, presetCanopy, presetLoad, presetDry]) => (
                      <button
                        key={fc}
                        type="button"
                        onClick={() =>
                          onEnvChange({
                            fuelType: fc,
                            lfmcPct: presetLfmc,
                            canopyCoverPct: presetCanopy,
                            fuelLoadTHa: presetLoad,
                            drynessIndex: presetDry,
                          })
                        }
                        className={`rounded py-1 px-1 truncate transition-colors ${
                          fuelType === fc
                            ? "border border-[#E5B84B]/35 bg-[#E5B84B]/20 text-[#F6D583]"
                            : "font-light text-white hover:font-medium"
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <div className="font-light flex justify-between font-mono text-white">
                      <span>Humidité foliaire</span>
                      <span className="text-[#4ADE80]">{lfmcPct}%</span>
                    </div>
                    <input
                      type="range"
                      aria-label="Humidité foliaire LFMC"
                      min={40}
                      max={110}
                      value={lfmcPct}
                      onChange={(e) =>
                        onEnvChange({ lfmcPct: Number(e.target.value) })
                      }
                      className="mt-1 w-full accent-[#4ADE80]"
                    />
                  </div>
                  <div>
                    <div className="font-light flex justify-between font-mono text-white">
                      <span>Canopée arbres</span>
                      <span className="text-[#F6D583]">{canopyCoverPct}%</span>
                    </div>
                    <input
                      type="range"
                      aria-label="Densité de la canopée"
                      min={15}
                      max={95}
                      value={canopyCoverPct}
                      onChange={(e) =>
                        onEnvChange({ canopyCoverPct: Number(e.target.value) })
                      }
                      className="mt-1 w-full accent-[#E5B84B]"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <div className="font-light flex justify-between font-mono text-white">
                      <span>Charge combustible</span>
                      <span className="text-[#FB923C]">
                        {fuelLoadTHa.toFixed(1)} t/ha
                      </span>
                    </div>
                    <input
                      type="range"
                      aria-label="Charge combustible en tonnes par hectare"
                      min={4}
                      max={25}
                      step={0.5}
                      value={fuelLoadTHa}
                      onChange={(e) =>
                        onEnvChange({ fuelLoadTHa: Number(e.target.value) })
                      }
                      className="mt-1 w-full accent-[#FB923C]"
                    />
                  </div>
                  <div>
                    <div className="font-light flex justify-between font-mono text-white">
                      <span>Sécheresse sol</span>
                      <span className="text-[#FCA5A5]">
                        {Math.round(drynessIndex * 100)}%
                      </span>
                    </div>
                    <input
                      type="range"
                      aria-label="Indice de sécheresse"
                      min={30}
                      max={98}
                      value={Math.round(drynessIndex * 100)}
                      onChange={(e) =>
                        onEnvChange({
                          drynessIndex: Number(e.target.value) / 100,
                        })
                      }
                      className="mt-1 w-full accent-[#EF4444]"
                    />
                  </div>
                </div>
              </div>
            )}

            {/* Live Physical Impact Bar: ROS + +1h/+3h/+6h Surface Areas */}
            <div className="mt-2.5 grid grid-cols-4 gap-1 rounded-lg border border-[#E5B84B]/18 bg-[#050814]/70 px-2 py-1.5 text-center font-mono text-[9px] tabular-nums">
              <div>
                <div className="font-light text-white">ROS max</div>
                <div className="font-semibold text-[#F6D583]">
                  {downwindRosMMin.toFixed(1)} m/m
                </div>
              </div>
              <div>
                <div className="font-light text-white">+1h</div>
                <div className="font-semibold text-[#38BDF8]">
                  {spreadAreasHa.h1 == null ? "—" : Math.round(spreadAreasHa.h1) + " ha"}
                </div>
              </div>
              <div>
                <div className="font-light text-white">+3h</div>
                <div className="font-semibold text-[#22D3EE]">
                  {spreadAreasHa.h3 == null ? "—" : Math.round(spreadAreasHa.h3) + " ha"}
                </div>
              </div>
              <div>
                <div className="font-light text-white">+6h</div>
                <div className="font-semibold text-[#A5F3FC]">
                  {spreadAreasHa.h6 == null ? "—" : Math.round(spreadAreasHa.h6) + " ha"}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Top-Right Floating Controls Inside the Map: Fond Switcher + Couches Dropdown */}
      <div
        onMouseDown={(e) => e.stopPropagation()}
        onPointerDown={(e) => e.stopPropagation()}
        className="pointer-events-auto absolute right-3.5 top-3.5 z-[500] flex items-center gap-2"
      >
        <div className="astro-glass-elevated flex items-center gap-1 rounded-xl p-1 font-mono text-[10px]">
          {(
            [
              ["satellite", "Sat"],
              ["dark", "Dark"],
              ["osm", "OSM"],
            ] as const
          ).map(([mode, lbl]) => (
            <button
              key={mode}
              type="button"
              onClick={() => onChangeBaseMap(mode)}
              className={`rounded-lg px-2.5 py-1 font-medium transition-colors ${
                baseMap === mode
                  ? "border border-[#E5B84B]/40 bg-[#E5B84B]/22 text-[#F6D583] shadow-[0_0_10px_rgba(229,184,75,0.18)]"
                  : "font-light text-white hover:font-medium"
              }`}
            >
              {lbl}
            </button>
          ))}
        </div>

        {/* Layers / Couches Toggle Button + Floating Details Dropdown Inside Map */}
        <div ref={layersMenuRef} className="relative">
          <button
            type="button"
            onClick={() => setLayersMenuOpen((v) => !v)}
            aria-expanded={layersMenuOpen}
            className={`astro-glass-elevated astro-hover inline-flex items-center gap-2 rounded-xl px-3 py-1.5 text-[11px] font-medium text-white ${
              layersMenuOpen
                ? "border-[#F6D583]/60 text-[#F6D583] ring-1 ring-[#E5B84B]/30"
                : ""
            }`}
          >
            <Layers className="h-3.5 w-3.5 text-[#E5B84B]" />
            <span>{copy.layersTitle}</span>
            <span className="rounded bg-[#E5B84B]/18 px-1.5 py-0.5 font-mono text-[9px] text-[#F6D583] tabular-nums">
              {Object.values(layers).filter(Boolean).length}/{layerItems.length}
            </span>
            <span
              title={
                droneBackendOnline
                  ? "Backend UAV M8-M11 connecté"
                  : "Mode simulation local"
              }
              className={`h-2 w-2 rounded-full ${
                droneBackendOnline
                  ? "bg-[#22C55E] shadow-[0_0_8px_rgba(34,197,94,0.7)]"
                  : "bg-[#E5B84B] shadow-[0_0_8px_rgba(229,184,75,0.65)]"
              }`}
            />
          </button>

          {layersMenuOpen && (
            <div className="astro-glass-elevated absolute right-0 top-full z-[600] mt-2 w-[252px] rounded-xl p-3.5 shadow-2xl">
              <div className="mb-2.5 flex items-center justify-between border-b border-[#E5B84B]/18 pb-2">
                <div className="flex items-center gap-2">
                  <Layers className="h-3.5 w-3.5 text-[#E5B84B]" />
                  <span className="font-display text-[12px] font-medium text-white">
                    {copy.layersTitle}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={onEnableAllLayers}
                  className="font-mono text-[9px] text-[#F6D583] hover:underline"
                >
                  Tout activer
                </button>
              </div>

              <div className="space-y-1">
                {layerItems.map((item) => {
                  const Icon = item.icon;
                  const active = layers[item.key];
                  return (
                    <button
                      key={item.key}
                      type="button"
                      onClick={() => onToggleLayer(item.key)}
                      className="flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-[12px] transition-colors hover:bg-[#E5B84B]/10"
                    >
                      <span className="flex items-center gap-2">
                        <Icon className={`h-3.5 w-3.5 ${item.color}`} />
                        <span className="font-medium text-white">{item.label}</span>
                      </span>
                      <span
                        className={`relative inline-flex h-4 w-8 shrink-0 items-center rounded-full transition-colors ${
                          active
                            ? "bg-[#E5B84B] shadow-[0_0_8px_rgba(229,184,75,0.35)]"
                            : "bg-[#1E293B]/80"
                        }`}
                      >
                        <span
                          className={`inline-block h-3 w-3 transform rounded-full transition-transform ${
                            active
                              ? "translate-x-4 bg-[#070B18]"
                              : "translate-x-0.5 bg-[#CBD5E1]"
                          }`}
                        />
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Map Canvas (Full Width & Height) */}

      <MapContainer
        center={center}
        zoom={11}
        zoomControl={false}
        className="h-full w-full"
      >
        <TileLayer key={baseMap} url={tileUrl} attribution={tileAttr} />
        <ScaleControl position="bottomright" imperial={false} metric />
        <RecenterMap center={center} footprint={observedPerimeter} />

        {/* 1. Protected Zones (GF-01 Yakouren Blue, GF-02 Azazga Red) */}
        {layers.zones &&
          zones.map((z) => {
            const threat = zoneThreats[z.id];
            const isHovered = hoveredZoneId === z.id;
            const tooltipBody = (
              <div className="min-w-[215px] space-y-1 font-mono text-[10px]">
                <div className="flex items-center justify-between gap-2 border-b border-[#E5B84B]/20 pb-1">
                  <span className="font-semibold text-[#F6D583]">
                    {z.name}
                  </span>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[9px] font-semibold ${
                      z.critical ? "bg-[#EF4444]/25 text-[#FCA5A5]" : "bg-[#F59E0B]/20 text-[#FCD34D]"
                    }`}
                    title="Criticité de la zone (données organisateur)"
                  >
                    {z.criticalityLabel}
                  </span>
                </div>
                <div className="pt-0.5 text-[9px] text-white">
                  {zoneP3Status?.[z.id] ?? "Menace P2/P3 : non disponible"}
                </div>
                <div className="text-[8px] font-light text-white/70">
                  Estimation navigateur (périmètre constant, non observé) :
                </div>
                <div className="grid grid-cols-2 gap-1 text-[9px] tabular-nums">
                  <span>
                    ETI:{" "}
                    <strong className="text-[#F6D583]">
                      {threat?.label ?? "—"}
                    </strong>
                  </span>
                  <span className="text-right">
                    Dist:{" "}
                    <strong className="text-[#38BDF8]">
                      {threat ? `${threat.distanceKm} km` : "—"}
                    </strong>
                  </span>
                  <span>
                    ROS:{" "}
                    <strong className="font-medium text-white">
                      {threat ? `${threat.rosMMin.toFixed(1)} m/m` : "—"}
                    </strong>
                  </span>
                  <span className="font-light text-right text-white">
                    {z.labelPos[0].toFixed(3)}°, {z.labelPos[1].toFixed(3)}°
                  </span>
                </div>
              </div>
            );
            return (
              <React.Fragment key={z.id}>
                <Polygon
                  positions={z.polygon}
                  pathOptions={{
                    color: isHovered
                      ? "#F6D583"
                      : z.critical
                        ? "#EF4444"
                        : "#38BDF8",
                    weight: isHovered ? 3 : 1.8,
                    fillColor: z.critical ? "#EF4444" : "#38BDF8",
                    fillOpacity: isHovered
                      ? 0.36
                      : z.critical
                        ? 0.24
                        : 0.2,
                  }}
                  eventHandlers={{
                    mouseover: () => onHoverZone(z.id),
                    mouseout: () => onHoverZone(null),
                  }}
                >
                  <Tooltip sticky className="forestguard-tooltip">
                    {tooltipBody}
                  </Tooltip>
                </Polygon>
                <Marker
                  position={z.labelPos}
                  interactive
                  eventHandlers={{
                    mouseover: () => onHoverZone(z.id),
                    mouseout: () => onHoverZone(null),
                  }}
                  icon={makePillLabel(
                    z.critical
                      ? `<div style="display:inline-flex;align-items:center;gap:5px;padding:3px 8px;border-radius:5px;background:rgba(127,29,29,0.92);border:1px solid ${isHovered ? "#F6D583" : "#EF4444"};color:#FEE2E2;font-size:10px;font-weight:600;white-space:nowrap;box-shadow:${isHovered ? "0 0 12px rgba(246,213,131,0.55)" : "none"};"><span style="background:#EF4444;color:white;border-radius:9999px;width:13px;height:13px;display:inline-flex;align-items:center;justify-content:center;font-weight:800;">+</span>${z.name}</div>`
                      : `<div style="display:inline-flex;align-items:center;gap:5px;padding:3px 8px;border-radius:5px;background:rgba(12,45,72,0.9);border:1px solid ${isHovered ? "#F6D583" : "#38BDF8"};color:#E0F2FE;font-size:10px;font-weight:600;white-space:nowrap;box-shadow:${isHovered ? "0 0 12px rgba(246,213,131,0.55)" : "none"};"><span style="width:7px;height:7px;border-radius:9999px;background:#38BDF8;"></span>${z.name}</div>`,
                    [148, 30]
                  )}
                >
                  <Tooltip direction="top" className="forestguard-tooltip">
                    {tooltipBody}
                  </Tooltip>
                </Marker>
              </React.Fragment>
            );
          })}

        {/* 2. Forecast Ellipses (+1h, +3h, +6h) */}
        {layers.forecasts && showBrowserForecast && forecast1h.length > 0 && (
          <>
            <Polygon
              positions={forecast6h}
              pathOptions={{
                color: "#22D3EE",
                weight: timelineHoursOffset >= 5 ? 2.2 : 1.5,
                dashArray: "5 5",
                fillColor: "#22D3EE",
                fillOpacity: timelineHoursOffset >= 5 ? 0.14 : 0.05,
              }}
            />
            <Polygon
              positions={forecast3h}
              pathOptions={{
                color: "#22D3EE",
                weight: timelineHoursOffset >= 2.5 ? 2.2 : 1.6,
                dashArray: "5 4",
                fillColor: "#22D3EE",
                fillOpacity: timelineHoursOffset >= 2.5 ? 0.16 : 0.07,
              }}
            />
            <Polygon
              positions={forecast1h}
              pathOptions={{
                color: "#38BDF8",
                weight: 2,
                dashArray: "4 3",
                fillColor: "#38BDF8",
                fillOpacity: 0.14,
              }}
            />

            <Marker
              position={horizon1LabelPos}
              interactive={false}
              icon={makePillLabel(
                `<span style="padding:1px 6px;border-radius:4px;background:rgba(9,15,23,0.92);border:1px solid #22D3EE;color:#E0F2FE;font-family:var(--font-gotham),system-ui,sans-serif;font-size:10px;font-weight:700;white-space:nowrap;">+1h • ${spreadAreasHa.h1 == null ? "—" : Math.round(spreadAreasHa.h1) + " ha"}</span>`,
                [92, 20]
              )}
            />
            <Marker
              position={horizon3LabelPos}
              interactive={false}
              icon={makePillLabel(
                `<span style="padding:1px 6px;border-radius:4px;background:rgba(9,15,23,0.92);border:1px solid #22D3EE;color:#E0F2FE;font-family:var(--font-gotham),system-ui,sans-serif;font-size:10px;font-weight:700;white-space:nowrap;">+3h • ${spreadAreasHa.h3 == null ? "—" : Math.round(spreadAreasHa.h3) + " ha"}</span>`,
                [96, 20]
              )}
            />
            <Marker
              position={horizon6LabelPos}
              interactive={false}
              icon={makePillLabel(
                `<span style="padding:1px 6px;border-radius:4px;background:rgba(9,15,23,0.92);border:1px solid #22D3EE;color:#E0F2FE;font-family:var(--font-gotham),system-ui,sans-serif;font-size:10px;font-weight:700;white-space:nowrap;">+6h • ${spreadAreasHa.h6 == null ? "—" : Math.round(spreadAreasHa.h6) + " ha"}</span>`,
                [100, 20]
              )}
            />
          </>
        )}

        {/* 3. Observed/Estimated Footprint */}
        {layers.footprint && obsLabelPos && (
          <>
            <Polygon
              className="active-incident-footprint"
              positions={observedPerimeter}
              pathOptions={{
                color: "#EF4444",
                weight: 2.5,
                fillColor: "#EA580C",
                fillOpacity: 0.28,
              }}
            />
            <Marker
              position={obsLabelPos}
              interactive={false}
              icon={makePillLabel(
                `<span style="padding:2px 8px;border-radius:4px;background:rgba(127,29,29,0.92);border:1px solid #EF4444;color:#FEE2E2;font-size:10px;font-weight:700;white-space:nowrap;">${footprintLabel}</span>`,
                [128, 22]
              )}
            />
          </>
        )}

        {/* 3b. Estimated incident footprints held by P3 (P1 output; not verified perimeters) */}
        {layers.footprint &&
          (incidentFootprints ?? []).map((f) =>
            f.rings.map((ring, idx) => (
              <Polygon
                key={`p3-fp-${f.id}-${idx}`}
                positions={ring}
                pathOptions={{
                  color: "#FB923C",
                  weight: 2,
                  dashArray: "6 4",
                  fillColor: "#F97316",
                  fillOpacity: 0.16,
                }}
              >
                <Tooltip sticky className="forestguard-tooltip">
                  <div className="min-w-[220px] space-y-0.5 font-mono text-[10px]">
                    {f.tooltip.map((line, i) => (
                      <div key={i} className={i === 0 ? "font-semibold text-[#F6D583]" : "text-white"}>
                        {line}
                      </div>
                    ))}
                  </div>
                </Tooltip>
              </Polygon>
            ))
          )}

        {reachabilityArea &&
          reachabilityArea.rings.map((ring, idx) => (
            <Polygon
              key={`reach-${reachabilityArea.id}-${idx}`}
              positions={ring}
              pathOptions={{ color: "#22D3EE", weight: 1.5, dashArray: "3 5", fillColor: "#22D3EE", fillOpacity: 0.05 }}
            >
              <Tooltip sticky className="forestguard-tooltip">
                <div className="min-w-[220px] space-y-0.5 font-mono text-[10px]">
                  {reachabilityArea.tooltip.map((line, i) => (
                    <div key={i} className={i === 0 ? "font-semibold text-[#F6D583]" : "text-white"}>
                      {line}
                    </div>
                  ))}
                </div>
              </Tooltip>
            </Polygon>
          ))}

        {/* P2 spread projections (SIMULATED): dotted outlines, never filled like an observed perimeter */}
        {layers.forecasts && forecastAreas?.flatMap((area) =>
          area.rings.map((ring, idx) => (
            <Polygon
              key={`p2f-${area.id}-${idx}`}
              positions={ring}
              pathOptions={{ color: "#FB923C", weight: 1.2, dashArray: "1 6", fill: false }}
            >
              <Tooltip sticky className="forestguard-tooltip">
                <div className="min-w-[220px] space-y-0.5 font-mono text-[10px]">
                  {area.tooltip.map((line, i) => (
                    <div key={i} className={i === 0 ? "font-semibold text-[#F6D583]" : "text-white"}>
                      {line}
                    </div>
                  ))}
                </div>
              </Tooltip>
            </Polygon>
          ))
        )}

        {/* 4. Scanned UAV Coverage Swath Overlay */}
        {layers.coverage &&
          coveredRings.map((ring, idx) => (
            <Polygon
              key={`cov-${idx}`}
              positions={ring}
              pathOptions={{
                color: "#A855F7",
                weight: 1.5,
                fillColor: "#A855F7",
                fillOpacity: 0.2,
              }}
            />
          ))}

        {layers.coverage && geoJsonPolygons(uncoveredGeometry).map((polygon, idx) => (
          <Polygon key={`gap-${idx}`} positions={polygon} pathOptions={{color: "#F59E0B", dashArray: "4 4", fillOpacity: 0.12}}>
            <Tooltip>Lacune de couverture prévue</Tooltip>
          </Polygon>
        ))}

        {layers.events && events?.items.map(event => event.geometries.map(item => {
          const { geometry } = item;
          const key = event.id + "/" + item.geometry_index;
          const info = <Tooltip>
            <strong>{event.title}</strong><br />{event.id} · {event.categories?.map(c => c.title ?? c.id).join(", ") || "catégorie inconnue"}<br />
            EONET · jeu organisateur M0 · {item.valid_at ?? "date inconnue"}<br />{event.source ?? "source inconnue"}
          </Tooltip>;
          if (geometry.type === "Point") {
            const coords = geometry.coordinates;
            if (!Array.isArray(coords) || !Number.isFinite(coords[0]) || !Number.isFinite(coords[1])) return null;
            return <CircleMarker key={key} className="eonet-event" center={[coords[1], coords[0]]} radius={6} pathOptions={{color: "#22D3EE"}}>{info}</CircleMarker>;
          }
          return geoJsonPolygons(geometry).map((polygon, i) => (
            <Polygon key={key + "/" + i} className="eonet-event" positions={polygon} pathOptions={{color: "#22D3EE", fillOpacity: 0.1}}>{info}</Polygon>
          ));
        }))}

        {/* 5. Satellite Hotspots */}
        {layers.detections && hotspotMarkers}

        {/* 6. UAV Depots */}
        {layers.depots &&
          depots.map((d) => (
            <Marker
              key={d.depot_id}
              position={[d.lat, d.lon]}
              icon={makeDepotIcon(d.depot_id, d.depot_id === selectedDepotId)}
              eventHandlers={{
                click: () => onSelectDepot(d.depot_id),
              }}
            >
              <Tooltip direction="top" className="forestguard-tooltip">
                <div className="space-y-0.5 text-[11px]">
                  <div className="font-semibold text-[#F59E0B]">
                    {d.name} ({d.depot_id})
                  </div>
                  <div className="font-normal font-mono text-[10px] text-white">
                    UAV: {d.profile.model} • Max Battery:{" "}
                    {Math.round(d.profile.max_battery_s / 60)} min
                  </div>
                  <div className="font-light font-mono text-[10px] text-white">
                    Max Safe Wind:{" "}
                    {(d.profile.max_sustained_wind_ms * 3.6).toFixed(0)} km/h •
                    RTB Reserve:{" "}
                    {Math.round(d.profile.return_reserve_fraction * 100)}%
                  </div>
                  {/* Audit 4C: the launch state is unknown in the organizer file; say so. */}
                  <div className="font-light font-mono text-[10px] text-white">
                    Disponibilité :{" "}
                    {d.available === null ? "inconnue" : d.available ? "oui" : "non"} • Batterie :{" "}
                    {d.battery_pct === null ? "inconnue" : `${d.battery_pct} %`}
                  </div>
                  <div className="font-light text-[10px] text-white/80">
                    {droneBackendOnline
                      ? "Fichier dépôt de la base M0 (API drone)"
                      : "API drone hors ligne : copie locale du fichier dépôt"}
                  </div>
                </div>
              </Tooltip>
            </Marker>
          ))}

        {/* 7. Green Lawnmower Drone Route + Live Moving Drone */}
        {layers.dronePath && (
          <>
            {transitLines.map((seg, i) => (
              <Polyline
                key={`tr-${i}`}
                positions={seg}
                pathOptions={{
                  color: "#22C55E",
                  weight: 1.8,
                  dashArray: "5 5",
                  opacity: 0.75,
                }}
              />
            ))}
            {surveyLines.map((seg, i) => (
              <Polyline
                key={`sv-${i}`}
                positions={seg}
                pathOptions={{
                  color: "#22C55E",
                  weight: 2.6,
                  opacity: 0.95,
                }}
              />
            ))}
            {dronePosition && (
              <Marker position={dronePosition} icon={makeDroneIcon(110)}>
                <Tooltip direction="top" className="forestguard-tooltip">
                  <div className="font-mono text-[10px] text-[#22C55E]">
                    <div>Atlas-Recon-X1 (Simulated Telemetry)</div>
                    {flightElapsedSec !== undefined && (
                      <div className="text-[#F6D583]">
                        Temps de vol: {formatFlightDuration(flightElapsedSec)}
                        {totalFlightSec ? ` / ${formatFlightDuration(totalFlightSec)}` : ""}
                      </div>
                    )}
                  </div>
                </Tooltip>
              </Marker>
            )}
          </>
        )}
        {/* 8. Dynamic Spatial Wind Vector Field Arrows Across Map */}
        {/* Audit 7: one browser wind value at fixed points is not a wind field; demonstration incident only. */}
        {layers.wind && showBrowserForecast &&
          WIND_FIELD_ANCHORS.map((anchor) => (
            <Marker
              key={anchor.id}
              position={anchor.pos}
              interactive={false}
              icon={makeWindArrowIcon(windToDeg, windSpeedKmh, anchor.delayMs)}
            />
          ))}
      </MapContainer>

      {/* Bottom Floating Horizontal Légende Strip */}
      <div className="astro-glass-elevated pointer-events-auto absolute bottom-3 left-3.5 z-[500] flex max-w-[calc(100%-8.5rem)] flex-wrap items-center gap-x-3.5 gap-y-1 rounded-xl px-3.5 py-2 text-[10px] font-medium text-white">
        <span className="font-display text-[10px] font-semibold uppercase tracking-wider text-[#F6D583]">
          {copy.legendTitle}
        </span>
        <span className="h-3 w-px bg-[#E5B84B]/25" />
        <div className="flex items-center gap-1.5">
          <span className="h-0.5 w-3.5 bg-[#EF4444]" />
          <span>{copy.legendEstimated}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="h-0.5 w-3.5 border-t-2 border-dashed border-[#FB923C]" />
          <span>{copy.legendIncidentFootprints}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="h-0.5 w-3.5 border-t-2 border-dashed border-[#22D3EE]" />
          <span>{copy.legendForecasts}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="h-2.5 w-3.5 rounded-[2px] border border-[#38BDF8] bg-[#38BDF8]/25" />
          <span>{copy.legendZones}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="h-0.5 w-3.5 bg-[#22C55E]" />
          <span>{copy.legendDronePath}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-[#F59E0B] shadow-[0_0_6px_#F59E0B]" />
          <span>
            {copy.legendHotspots}
            {hotspotTotal === null
              ? ` · ${copy.legendHotspotsUnavailable}`
              : hotspotTotal !== undefined
                ? ` · ${copy.legendHotspotsShown
                    .replace("{shown}", String(hotspots.filter((h) => !h.synthetic).length))
                    .replace("{total}", String(hotspotTotal))}`
                : ""}
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-[#94A3B8]" />
          <span>{copy.legendFrpUnknown}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <svg
            width="13"
            height="13"
            viewBox="0 0 24 24"
            fill="none"
            stroke={windStrokeColor(windSpeedKmh)}
            strokeWidth="2.3"
            className="shrink-0"
            style={{ transform: `rotate(${windToDeg}deg)` }}
          >
            <path d="M9 20 C5 15, 16 11, 12 4.5" strokeLinecap="round" />
            <path
              d="M8.5 7.5 L12 3.5 L15.5 7.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <span>{copy.layers.wind}</span>
        </div>
        <span className="h-3 w-px bg-[#E5B84B]/25" />
        <div
          title="Scénario tactique simulé (données et prévisions modélisées, hors urgence réelle)"
          className="flex items-center gap-1.5 font-mono text-[10px] text-[#F6D583]"
        >
          <span className="inline-block h-2 w-2 rotate-45 bg-[#E5B84B] shadow-[0_0_8px_rgba(229,184,75,0.65)]" />
          <span>SYNTHÉTIQUE</span>
        </div>
      </div>
    </div>
  );
}
