"use client";

import React from "react";
import { CircleMarker, Polygon, Polyline, Tooltip } from "react-leaflet";
import { getThreatColor } from "@/lib/utils";
import type {
  FireForecast,
  FireIncident,
  ForecastScenario,
  ForestZone,
  GeographicAsset,
  LayerVisibility,
  ProtectedArea,
  RoadInfrastructure,
} from "@/types/wildfire";

interface SpreadLayersProps {
  incidents: FireIncident[];
  forecasts: Record<string, Record<ForecastScenario, FireForecast>>;
  forecastScenario: ForecastScenario;
  forestZones: ForestZone[];
  protectedAreas: ProtectedArea[];
  assets: GeographicAsset[];
  roads: RoadInfrastructure[];
  layers: LayerVisibility;
  selectedIncidentId: string | null;
  onSelectIncident: (id: string) => void;
}

export function SpreadLayers({
  incidents,
  forecasts,
  forecastScenario,
  forestZones,
  protectedAreas,
  assets,
  roads,
  layers,
  selectedIncidentId,
  onSelectIncident,
}: SpreadLayersProps) {
  return (
    <>
      {/* 1. Forest Coverage Polygons */}
      {layers.forestCoverage &&
        forestZones.map((fz) => (
          <Polygon
            key={fz.id}
            positions={fz.polygon}
            pathOptions={{
              color: "#22C55E",
              weight: 1,
              opacity: 0.45,
              fillColor: "#22C55E",
              fillOpacity: 0.08,
            }}
          >
            <Tooltip sticky className="forestguard-tooltip">
              <div>
                <div className="font-semibold text-[#22C55E]">{fz.name}</div>
                <div className="text-[#CBD5E1]">
                  {fz.species} • Canopy {fz.canopyDensityPct}%
                </div>
              </div>
            </Tooltip>
          </Polygon>
        ))}

      {/* 2. Protected Areas */}
      {layers.protectedAreas &&
        protectedAreas.map((pa) => (
          <Polygon
            key={pa.id}
            positions={pa.polygon}
            pathOptions={{
              color: "#10B981",
              weight: 1.5,
              dashArray: "6 4",
              fillColor: "#10B981",
              fillOpacity: 0.12,
            }}
          >
            <Tooltip sticky className="forestguard-tooltip">
              <div>
                <div className="font-semibold text-[#10B981]">{pa.name}</div>
                <div className="text-[#CBD5E1]">
                  {pa.designation} • {pa.areaHa.toLocaleString()} ha
                </div>
              </div>
            </Tooltip>
          </Polygon>
        ))}

      {/* 3. Roads & Critical Linear Infrastructure */}
      {layers.roadsInfrastructure &&
        roads.map((road) => (
          <Polyline
            key={road.id}
            positions={road.coordinates}
            pathOptions={{
              color:
                road.status === "AT_RISK"
                  ? "#EF4444"
                  : road.status === "ADVISORY"
                    ? "#F59E0B"
                    : "#94A3B8",
              weight: road.kind === "POWER_LINE" ? 2 : 2.5,
              dashArray: road.kind === "POWER_LINE" ? "4 4" : undefined,
              opacity: 0.85,
            }}
          >
            <Tooltip sticky className="forestguard-tooltip">
              <div>
                <div className="font-semibold text-[#F1F5F9]">{road.name}</div>
                <div className="font-mono text-[10px] text-[#94A3B8]">
                  {road.kind.replace("_", " ")} • Status: {road.status}
                </div>
              </div>
            </Tooltip>
          </Polyline>
        ))}

      {/* 4. Simulated Predicted Spread Zones (+6h, +3h, +1h ordered outside-in) */}
      {incidents.map((inc) => {
        if (inc.status === "CONTAINED") return null;
        const fc = forecasts[inc.id]?.[forecastScenario];
        if (!fc) return null;
        const isSelected = inc.id === selectedIncidentId;

        return (
          <React.Fragment key={`spread-${inc.id}`}>
            {layers.predicted6h && (
              <Polygon
                positions={fc.horizons[6].predictedPerimeter}
                pathOptions={{
                  color: "#38BDF8",
                  weight: isSelected ? 1.8 : 1.2,
                  dashArray: "2 5",
                  fillColor: "#38BDF8",
                  fillOpacity: isSelected ? 0.12 : 0.06,
                }}
              >
                <Tooltip sticky className="forestguard-tooltip">
                  <div>
                    <div className="font-mono text-[10px] font-semibold text-[#38BDF8]">
                      SIMULATED +6H SPREAD ({forecastScenario})
                    </div>
                    <div className="text-[#F1F5F9]">
                      Est. Area: {fc.horizons[6].predictedAreaHa} ha (±
                      {fc.horizons[6].uncertaintyPlusMinusHa} ha)
                    </div>
                    <div className="text-[10px] text-[#94A3B8]">
                      Hypothesis only — not verified burned perimeter
                    </div>
                  </div>
                </Tooltip>
              </Polygon>
            )}

            {layers.predicted3h && (
              <Polygon
                positions={fc.horizons[3].predictedPerimeter}
                pathOptions={{
                  color: "#FB923C",
                  weight: isSelected ? 2 : 1.3,
                  dashArray: "6 4",
                  fillColor: "#FB923C",
                  fillOpacity: isSelected ? 0.16 : 0.09,
                }}
              >
                <Tooltip sticky className="forestguard-tooltip">
                  <div>
                    <div className="font-mono text-[10px] font-semibold text-[#FB923C]">
                      SIMULATED +3H SPREAD ({forecastScenario})
                    </div>
                    <div className="text-[#F1F5F9]">
                      Est. Area: {fc.horizons[3].predictedAreaHa} ha (±
                      {fc.horizons[3].uncertaintyPlusMinusHa} ha)
                    </div>
                  </div>
                </Tooltip>
              </Polygon>
            )}

            {layers.predicted1h && (
              <Polygon
                positions={fc.horizons[1].predictedPerimeter}
                pathOptions={{
                  color: "#F59E0B",
                  weight: isSelected ? 2.2 : 1.5,
                  dashArray: "5 3",
                  fillColor: "#F59E0B",
                  fillOpacity: isSelected ? 0.22 : 0.12,
                }}
              >
                <Tooltip sticky className="forestguard-tooltip">
                  <div>
                    <div className="font-mono text-[10px] font-semibold text-[#F59E0B]">
                      SIMULATED +1H SPREAD ({forecastScenario})
                    </div>
                    <div className="text-[#F1F5F9]">
                      Est. Area: {fc.horizons[1].predictedAreaHa} ha (±
                      {fc.horizons[1].uncertaintyPlusMinusHa} ha)
                    </div>
                  </div>
                </Tooltip>
              </Polygon>
            )}
          </React.Fragment>
        );
      })}

      {/* 5. Current Observed Fire Perimeters (Solid Crimson) */}
      {layers.currentPerimeters &&
        incidents.map((inc) => (
          <Polygon
            key={`obs-${inc.id}`}
            positions={inc.observedPerimeter}
            pathOptions={{
              color: inc.status === "CONTAINED" ? "#22C55E" : "#EF4444",
              weight: inc.id === selectedIncidentId ? 2.6 : 1.8,
              fillColor: inc.status === "CONTAINED" ? "#22C55E" : "#EF4444",
              fillOpacity: inc.id === selectedIncidentId ? 0.36 : 0.26,
            }}
            eventHandlers={{
              click: () => onSelectIncident(inc.id),
            }}
          >
            <Tooltip sticky className="forestguard-tooltip">
              <div>
                <div className="font-mono text-[10px] font-semibold text-[#EF4444]">
                  OBSERVED PERIMETER • {inc.id}
                </div>
                <div className="text-[#F1F5F9]">{inc.title}</div>
                <div className="text-[#CBD5E1]">
                  Area: {inc.observedAreaHa} ha • {inc.source}
                </div>
              </div>
            </Tooltip>
          </Polygon>
        ))}

      {/* 6. Villages, Settlements, Hospitals, Schools */}
      {layers.settlements &&
        assets
          .filter((a) => a.category !== "PROTECTED_FOREST")
          .map((asset) => {
            const sev = getThreatColor(asset.threatLevel);
            return (
              <CircleMarker
                key={asset.id}
                center={asset.coordinates}
                radius={asset.category === "SETTLEMENT" ? 5.5 : 4.5}
                pathOptions={{
                  color: "#F1F5F9",
                  weight: 1.5,
                  fillColor: sev.hex,
                  fillOpacity: 0.9,
                }}
              >
                <Tooltip
                  direction="right"
                  offset={[6, 0]}
                  className="forestguard-tooltip"
                >
                  <div className="space-y-0.5">
                    <div className="text-[11px] font-semibold text-[#F1F5F9]">
                      {asset.name}
                    </div>
                    <div className="font-mono text-[10px] text-[#94A3B8]">
                      {asset.category.replace("_", " ")} • {asset.threatLevel}
                    </div>
                    <div className="font-mono text-[10px] text-[#F59E0B]">
                      Dist: {asset.distanceFromPredictedPerimeterM} m{" "}
                      {asset.estimatedTimeToImpactMin !== null
                        ? `• ETI ~${asset.estimatedTimeToImpactMin} min`
                        : ""}
                    </div>
                  </div>
                </Tooltip>
              </CircleMarker>
            );
          })}
    </>
  );
}
