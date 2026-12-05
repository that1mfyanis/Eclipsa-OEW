"use client";

import { useEffect } from "react";
import {
  CircleMarker,
  MapContainer,
  Polygon,
  ScaleControl,
  TileLayer,
  Tooltip,
  useMap,
} from "react-leaflet";
import type { LatLon } from "@/types/wildfire";
import type {
  CoverageResult,
  GeoJsonGeometry,
  PrioritySector,
  RiskCellProperties,
  SmokePlume,
  TemporalFootprint,
} from "@/services/intelligenceApi";

export interface IntelligenceLayers {
  risk: boolean;
  smoke: boolean;
  severity: boolean;
  command: boolean;
  coverage: boolean;
  temporal: boolean;
}

export interface SeverityMapSector {
  sector_id: string;
  geometry: GeoJsonGeometry;
  severity: string;
  dnbr: number;
  area_km2: number;
  synthetic: boolean;
}

export interface IntelligenceMapProps {
  center: LatLon;
  zoom?: number;
  incidentGeometry?: GeoJsonGeometry | null;
  incidentId?: string | null;
  riskCells: Array<{
    cell_id: string;
    geometry: GeoJsonGeometry;
    properties: RiskCellProperties;
  }>;
  smokePlumes: SmokePlume[];
  severitySectors: SeverityMapSector[];
  residentialSectors: PrioritySector[];
  temporalFootprints: TemporalFootprint[];
  temporalFrame: number | null;
  coverage: CoverageResult | null;
  layers: IntelligenceLayers;
}

function Recenter({ center, zoom }: { center: LatLon; zoom: number }) {
  const map = useMap();
  useEffect(() => {
    map.setView(center, zoom, { animate: true });
  }, [center, zoom, map]);
  return null;
}

function ringsFromGeometry(
  geometry: GeoJsonGeometry | null | undefined
): LatLon[][][] {
  if (!geometry || !geometry.coordinates) return [];
  if (geometry.type === "Polygon") {
    const rings = geometry.coordinates as number[][][];
    return [
      rings.map((ring) =>
        ring.map(([lon, lat]) => [lat, lon] as LatLon)
      ),
    ];
  }
  if (geometry.type === "MultiPolygon") {
    const polygons = geometry.coordinates as number[][][][];
    return polygons.map((polygon) =>
      polygon.map((ring) => ring.map(([lon, lat]) => [lat, lon] as LatLon))
    );
  }
  return [];
}

function riskColor(category: string, score: number | null): string {
  if (category === "UNKNOWN" || score === null) return "#64748b";
  if (category === "VERY_HIGH" || score >= 0.8) return "#dc2626";
  if (category === "HIGH" || score >= 0.65) return "#f97316";
  if (category === "MODERATE" || score >= 0.45) return "#f59e0b";
  if (category === "LOW" || score >= 0.25) return "#84cc16";
  return "#22c55e";
}

function severityColor(severity: string): string {
  switch (severity) {
    case "HIGH_SEVERITY":
      return "#dc2626";
    case "MODERATE_HIGH_SEVERITY":
      return "#f97316";
    case "MODERATE_LOW_SEVERITY":
      return "#facc15";
    case "LOW_SEVERITY":
      return "#a3e635";
    case "UNBURNED_OR_MINIMAL_CHANGE":
      return "#22c55e";
    default:
      return "#64748b";
  }
}

function tierColor(tier: string): string {
  switch (tier) {
    case "P0":
      return "#ef4444";
    case "P1":
      return "#f97316";
    case "P2":
      return "#facc15";
    default:
      return "#38bdf8";
  }
}

function riskLabel(category: string, score: number | null): string {
  if (category === "UNKNOWN" || score === null) return "UNKNOWN";
  return `${category.replaceAll("_", " ")} · ${score.toFixed(2)}`;
}

export default function IntelligenceMapCanvas({
  center,
  zoom = 13,
  incidentGeometry,
  incidentId,
  riskCells,
  smokePlumes,
  severitySectors,
  residentialSectors,
  temporalFootprints,
  temporalFrame,
  coverage,
  layers,
}: IntelligenceMapProps) {
  const temporal =
    temporalFrame !== null && temporalFootprints[temporalFrame]
      ? temporalFootprints[temporalFrame]
      : null;
  const coverageRings = coverage?.coverage_rings ?? [];

  return (
    <div className="relative h-full min-h-[420px] w-full overflow-hidden rounded-xl border border-white/10 bg-[#080d1b]">
      <MapContainer
        center={center}
        zoom={zoom}
        scrollWheelZoom
        className="h-full min-h-[420px] w-full"
        preferCanvas
      >
        <TileLayer
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>'
        />
        <ScaleControl position="bottomright" imperial={false} />
        <Recenter center={center} zoom={zoom} />

        {layers.risk &&
          riskCells.slice(0, 900).map((cell) => {
            const score = cell.properties.risk_score;
            const color = riskColor(cell.properties.risk_category, score);
            return ringsFromGeometry(cell.geometry).map((rings, index) => (
              <Polygon
                key={`${cell.cell_id}-${index}`}
                positions={rings}
                pathOptions={{
                  color,
                  weight: 1,
                  fillColor: color,
                  fillOpacity: 0.32,
                  opacity: 0.7,
                }}
              >
                <Tooltip sticky>
                  <span className="font-mono text-[10px] font-semibold">
                    {cell.cell_id}
                  </span>
                  <br />
                  Relative index: {riskLabel(cell.properties.risk_category, score)}
                  <br />
                  Factors:{" "}
                  {cell.properties.main_risk_factors
                    .slice(0, 3)
                    .map((factor) => factor.label)
                    .join(", ") || "No scored factor"}
                  <br />
                  Not a calibrated probability
                </Tooltip>
              </Polygon>
            ));
          })}

        {layers.temporal &&
          temporal &&
          ringsFromGeometry(temporal.geometry).map((rings, index) => (
            <Polygon
              key={`temporal-${temporal.snapshot_id}-${index}`}
              positions={rings}
              pathOptions={{
                color: "#38bdf8",
                weight: 2.5,
                dashArray: "6 3",
                fillColor: "#38bdf8",
                fillOpacity: 0.08,
              }}
            >
              <Tooltip sticky>
                <span className="font-mono text-[10px] font-semibold">
                  Thermal footprint
                </span>
                <br />
                {temporal.observed_at}
                <br />
                Detections: {temporal.detection_count}
                <br />
                Extent: {temporal.extent_area_km2?.toFixed(3) ?? "unknown"} km²
                <br />
                Not verified burned area
              </Tooltip>
            </Polygon>
          ))}

        {layers.severity &&
          severitySectors.map((sector) => {
            const color = severityColor(sector.severity);
            return ringsFromGeometry(sector.geometry).map((rings, index) => (
              <Polygon
                key={`severity-${sector.sector_id}-${index}`}
                positions={rings}
                pathOptions={{
                  color,
                  weight: 1.5,
                  fillColor: color,
                  fillOpacity: 0.28,
                  dashArray: sector.synthetic ? "5 4" : undefined,
                }}
              >
                <Tooltip sticky>
                  <span className="font-mono text-[10px] font-semibold">
                    {sector.sector_id}
                  </span>
                  <br />
                  {sector.severity.replaceAll("_", " ")}
                  <br />
                  dNBR: {sector.dnbr}
                  <br />
                  {sector.synthetic
                    ? "Synthetic demonstration — not satellite observed"
                    : "Imported dNBR"}
                </Tooltip>
              </Polygon>
            ));
          })}

        {layers.smoke &&
          smokePlumes.map((plume) => {
            const color = plume.relative_peak_index >= 0.7 ? "#c084fc" : "#a78bfa";
            return ringsFromGeometry(plume.geometry).map((rings, index) => (
              <Polygon
                key={`smoke-${plume.horizon_minutes}-${index}`}
                positions={rings}
                pathOptions={{
                  color,
                  weight: 1.5,
                  fillColor: color,
                  fillOpacity: 0.2,
                  dashArray: "4 4",
                }}
              >
                <Tooltip sticky>
                  <span className="font-mono text-[10px] font-semibold">
                    Smoke +{plume.horizon_minutes} min
                  </span>
                  <br />
                  Relative peak index: {plume.relative_peak_index.toFixed(2)}
                  <br />
                  Downwind extent: {plume.downwind_extent_km.toFixed(1)} km
                  <br />
                  Relative index only — not AQI
                </Tooltip>
              </Polygon>
            ));
          })}

        {layers.coverage &&
          coverageRings.map((ring, index) => {
            if (!ring.geometry) return null;
            return ringsFromGeometry(ring.geometry).map((rings, ringIndex) => (
              <Polygon
                key={`coverage-${index}-${ringIndex}`}
                positions={rings}
                pathOptions={{
                  color: "#94a3b8",
                  weight: 1,
                  dashArray: "3 5",
                  fillColor: "#94a3b8",
                  fillOpacity: 0.04,
                }}
              >
                <Tooltip sticky>
                  Coverage ring
                  {ring.minutes ? ` · ${ring.minutes} min` : ""}
                  <br />
                  Straight-line effective-speed approximation
                </Tooltip>
              </Polygon>
            ));
          })}

        {layers.command &&
          residentialSectors.map((sector) => {
            const color = tierColor(sector.sector_priority_tier);
            return ringsFromGeometry(sector.geometry).map((rings, index) => (
              <Polygon
                key={`sector-${sector.sector_id}-${index}`}
                positions={rings}
                pathOptions={{
                  color,
                  weight: 2,
                  fillColor: color,
                  fillOpacity: 0.22,
                }}
              >
                <Tooltip sticky>
                  <span className="font-mono text-[10px] font-semibold">
                    {sector.sector_priority_tier} · {sector.name}
                  </span>
                  <br />
                  Sector score: {sector.sector_priority_score.toFixed(1)}
                  <br />
                  Population:{" "}
                  {sector.population_estimate?.toLocaleString("en-US") ??
                    "unknown (not zero)"}
                  <br />
                  Human decision required
                </Tooltip>
              </Polygon>
            ));
          })}

        {incidentGeometry &&
          ringsFromGeometry(incidentGeometry).map((rings, index) => (
            <Polygon
              key={`incident-${index}`}
              positions={rings}
              pathOptions={{
                color: "#fb923c",
                weight: 2,
                dashArray: "8 4",
                fillColor: "#fb923c",
                fillOpacity: 0.05,
              }}
            >
              <Tooltip sticky>
                Observed incident footprint {incidentId ? `· ${incidentId}` : ""}
                <br />
                Observed outline — not a forecast
              </Tooltip>
            </Polygon>
          ))}

        {center && (
          <CircleMarker
            center={center}
            radius={5}
            pathOptions={{
              color: "#f8fafc",
              weight: 1,
              fillColor: "#38bdf8",
              fillOpacity: 0.9,
            }}
          >
            <Tooltip>Incident centre</Tooltip>
          </CircleMarker>
        )}
      </MapContainer>

      <div className="pointer-events-none absolute bottom-3 left-3 z-[500] rounded-lg border border-white/10 bg-[#050814]/85 px-3 py-2 font-mono text-[10px] text-white/70 backdrop-blur">
        <div className="mb-1 font-semibold uppercase tracking-wider text-white/90">
          Map overlays
        </div>
        <div className="flex flex-wrap gap-x-3 gap-y-1">
          {layers.risk && (
            <LegendDot color="#f97316" label="Fire-risk cell" />
          )}
          {layers.temporal && <LegendDot color="#38bdf8" label="Thermal footprint" />}
          {layers.smoke && <LegendDot color="#a78bfa" label="Smoke plume" />}
          {layers.severity && <LegendDot color="#dc2626" label="Burn severity" />}
          {layers.command && <LegendDot color="#facc15" label="Rescue sector" />}
          {layers.coverage && <LegendDot color="#94a3b8" label="Coverage ring" />}
        </div>
      </div>
    </div>
  );
}

function LegendDot({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className="inline-block h-2 w-2 rounded-sm"
        style={{ backgroundColor: color }}
      />
      {label}
    </span>
  );
}
