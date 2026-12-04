"use client";

import React, { useEffect } from "react";
import {
  MapContainer,
  Polygon,
  ScaleControl,
  TileLayer,
  Tooltip,
  CircleMarker,
  useMap,
} from "react-leaflet";
import { formatCoord } from "@/lib/utils";
import type {
  FireForecast,
  FireIncident,
  ForecastHorizon,
  GeographicAsset,
} from "@/types/wildfire";

function Recenter({ center }: { center: [number, number] }) {
  const map = useMap();
  useEffect(() => {
    map.flyTo(center, 13, { duration: 0.55 });
  }, [map, center]);
  return null;
}

export default function PredictionMapCanvas({
  incident,
  forecast,
  horizon,
  assets,
}: {
  incident: FireIncident;
  forecast: FireForecast;
  horizon: ForecastHorizon;
  assets: GeographicAsset[];
}) {
  const activeHorizon = forecast.horizons[horizon];

  return (
    <div className="relative h-[420px] w-full overflow-hidden rounded-lg border border-[#253347] bg-[#080D14]">
      <MapContainer
        center={incident.centroid}
        zoom={13}
        className="h-full w-full"
      >
        <TileLayer
          url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}"
          attribution="Tiles &copy; Esri &mdash; Dark Gray Canvas"
          maxZoom={16}
        />
        <TileLayer
          url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}"
          maxZoom={16}
        />
        <ScaleControl position="bottomleft" imperial={false} metric />
        <Recenter center={incident.centroid} />

        {/* Uncertainty Outer Envelope (Simulated Confidence Band) */}
        <Polygon
          positions={activeHorizon.uncertaintyOuterPerimeter}
          pathOptions={{
            color: "#38BDF8",
            weight: 1.2,
            dashArray: "3 5",
            fillColor: "#38BDF8",
            fillOpacity: 0.08,
          }}
        >
          <Tooltip sticky className="forestguard-tooltip">
            <div className="font-mono text-[10px]">
              <div className="font-semibold text-[#38BDF8]">
                UNCERTAINTY ENVELOPE (+{horizon}H)
              </div>
              <div>
                ±{activeHorizon.uncertaintyPlusMinusHa} ha spatial margin
              </div>
            </div>
          </Tooltip>
        </Polygon>

        {/* Predicted Perimeter at Selected Horizon */}
        <Polygon
          positions={activeHorizon.predictedPerimeter}
          pathOptions={{
            color: "#F59E0B",
            weight: 2.2,
            dashArray: "6 4",
            fillColor: "#F59E0B",
            fillOpacity: 0.22,
          }}
        >
          <Tooltip sticky className="forestguard-tooltip">
            <div className="font-mono text-[10px]">
              <div className="font-semibold text-[#F59E0B]">
                SIMULATED +{horizon}H PERIMETER ({forecast.scenario})
              </div>
              <div>
                Projected: {activeHorizon.predictedAreaHa} ha • Confidence{" "}
                {activeHorizon.confidencePct}%
              </div>
            </div>
          </Tooltip>
        </Polygon>

        {/* Observed Fire Perimeter (Solid Crimson) */}
        <Polygon
          positions={incident.observedPerimeter}
          pathOptions={{
            color: "#EF4444",
            weight: 2.4,
            fillColor: "#EF4444",
            fillOpacity: 0.38,
          }}
        >
          <Tooltip sticky className="forestguard-tooltip">
            <div className="font-mono text-[10px]">
              <div className="font-semibold text-[#EF4444]">
                OBSERVED PERIMETER • {incident.id}
              </div>
              <div>Verified Area: {incident.observedAreaHa} ha</div>
            </div>
          </Tooltip>
        </Polygon>

        {/* Threatened Assets Markers */}
        {assets.map((asset) => (
          <CircleMarker
            key={asset.id}
            center={asset.coordinates}
            radius={5}
            pathOptions={{
              color: "#F1F5F9",
              weight: 1.5,
              fillColor:
                asset.threatLevel === "CRITICAL"
                  ? "#EF4444"
                  : asset.threatLevel === "HIGH"
                    ? "#F59E0B"
                    : "#38BDF8",
              fillOpacity: 0.95,
            }}
          >
            <Tooltip direction="top" className="forestguard-tooltip">
              <div>
                <div className="font-semibold text-[#F1F5F9]">{asset.name}</div>
                <div className="font-mono text-[10px] text-[#F59E0B]">
                  {asset.distanceFromPredictedPerimeterM} m •{" "}
                  {asset.estimatedTimeToImpactMin !== null
                    ? `ETI ~${asset.estimatedTimeToImpactMin} min`
                    : asset.threatLevel}
                </div>
              </div>
            </Tooltip>
          </CircleMarker>
        ))}
      </MapContainer>

      {/* Distinction Banner Overlay */}
      <div className="pointer-events-none absolute right-3 top-3 z-[500] rounded-md border border-[#253347] bg-[#0B111B]/92 px-3 py-2 text-[10px] backdrop-blur-xs">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="h-2.5 w-3.5 rounded-[2px] border border-[#EF4444] bg-[#EF4444]/40" />
            <span className="text-[#F1F5F9]">Observed Footprint (Actual)</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="h-2.5 w-3.5 rounded-[2px] border border-dashed border-[#F59E0B] bg-[#F59E0B]/20" />
            <span className="text-[#F59E0B]">
              Predicted +{horizon}h (Simulated)
            </span>
          </div>
          <div className="flex items-center gap-2">
            <span className="h-2.5 w-3.5 rounded-[2px] border border-dotted border-[#38BDF8] bg-[#38BDF8]/10" />
            <span className="text-[#38BDF8]">Uncertainty Confidence Band</span>
          </div>
        </div>
      </div>

      <div className="pointer-events-none absolute bottom-3 right-3 z-[500] rounded border border-[#253347] bg-[#0B111B]/90 px-2 py-1 font-mono text-[10px] text-[#94A3B8]">
        Centroid: {formatCoord(incident.centroid[0], incident.centroid[1])}
      </div>
    </div>
  );
}
