"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import type L from "leaflet";
import {
  CircleMarker,
  MapContainer,
  Polyline,
  ScaleControl,
  TileLayer,
  useMap,
  useMapEvents,
} from "react-leaflet";
import { getRegionById } from "@/data/mockAlgeriaData";
import { cn, formatCoord, haversineKm } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";
import type { BaseMapMode, LatLon } from "@/types/wildfire";
import { FireMarkers } from "./FireMarkers";
import { MapLegend } from "./MapLegend";
import { MapToolbar } from "./MapToolbar";
import { SpreadLayers } from "./SpreadLayers";

const CARTO_KEY = process.env.NEXT_PUBLIC_CARTO_API_KEY;

const TILE_PROVIDERS: Record<
  BaseMapMode,
  { url: string; overlayUrl?: string; attribution: string; maxZoom?: number }
> = {
  "dark-tactical": CARTO_KEY
    ? {
        url: `https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png?api_key=${CARTO_KEY}`,
        attribution: "&copy; OpenStreetMap &copy; CARTO",
        maxZoom: 19,
      }
    : {
        url: "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        overlayUrl:
          "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
        attribution: "Tiles &copy; Esri &mdash; Dark Gray Canvas",
        maxZoom: 16,
      },
  "osm-standard": {
    url: "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
    attribution: "&copy; OpenStreetMap contributors",
    maxZoom: 19,
  },
  satellite: {
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attribution: "Tiles &copy; Esri &mdash; Earthstar Geographics",
    maxZoom: 18,
  },
};

function MapController({
  onCursorMove,
  onMeasureClick,
  measureMode,
  mapRef,
  isFullscreen,
}: {
  onCursorMove: (pos: LatLon) => void;
  onMeasureClick: (pos: LatLon) => void;
  measureMode: boolean;
  mapRef: React.MutableRefObject<L.Map | null>;
  isFullscreen: boolean;
}) {
  const map = useMap();
  const {
    selectedRegionId,
    selectedIncidentId,
    incidents,
    mapResetTick,
    sidebarCollapsed,
  } = useCommandStore();

  useEffect(() => {
    mapRef.current = map;
  }, [map, mapRef]);

  // Invalidate Leaflet size on sidebar collapse or fullscreen toggle
  useEffect(() => {
    const t = setTimeout(() => {
      map.invalidateSize();
    }, 220);
    return () => clearTimeout(t);
  }, [map, sidebarCollapsed, isFullscreen]);

  // Fly to region when region selector or reset changes
  useEffect(() => {
    const reg = getRegionById(selectedRegionId);
    map.flyTo(reg.center, reg.zoom, { duration: 0.7 });
  }, [map, selectedRegionId, mapResetTick]);

  // Fly to incident when an incident is explicitly chosen
  const prevIncidentRef = useRef<string | null>(selectedIncidentId);
  useEffect(() => {
    if (
      selectedIncidentId &&
      selectedIncidentId !== prevIncidentRef.current
    ) {
      const inc = incidents.find((i) => i.id === selectedIncidentId);
      if (inc) {
        map.flyTo(inc.centroid, Math.max(map.getZoom(), 12), { duration: 0.65 });
      }
    }
    prevIncidentRef.current = selectedIncidentId;
  }, [map, selectedIncidentId, incidents]);

  useMapEvents({
    mousemove(e) {
      onCursorMove([e.latlng.lat, e.latlng.lng]);
    },
    click(e) {
      if (measureMode) {
        onMeasureClick([e.latlng.lat, e.latlng.lng]);
      }
    },
  });

  return null;
}

export interface FireMapProps {
  heightClass?: string;
  hideToolbar?: boolean;
  overrideIncidentId?: string | null;
}

export default function FireMapCanvas({
  heightClass = "h-[520px] lg:h-[580px]",
  hideToolbar = false,
  overrideIncidentId,
}: FireMapProps) {
  const {
    incidents,
    detections,
    forecasts,
    forecastScenario,
    forestZones,
    protectedAreas,
    assets,
    roadsInfrastructure,
    layers,
    baseMapMode,
    measureMode,
    selectedIncidentId,
    focusIncidentOnMap,
    triggerMapReset,
    selectedRegionId,
  } = useCommandStore();

  const mapRef = useRef<L.Map | null>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [cursorCoord, setCursorCoord] = useState<LatLon>([36.732, 4.412]);
  const [measurePoints, setMeasurePoints] = useState<LatLon[]>([]);

  const effectiveIncidentId =
    overrideIncidentId !== undefined ? overrideIncidentId : selectedIncidentId;

  const measuredDistanceKm = useMemo(() => {
    if (measurePoints.length < 2) return null;
    let total = 0;
    for (let i = 1; i < measurePoints.length; i++) {
      total += haversineKm(
        measurePoints[i - 1][0],
        measurePoints[i - 1][1],
        measurePoints[i][0],
        measurePoints[i][1]
      );
    }
    return total;
  }, [measurePoints]);

  const tile = TILE_PROVIDERS[baseMapMode];
  const initialCenter = getRegionById(selectedRegionId).center;
  const initialZoom = getRegionById(selectedRegionId).zoom;

  return (
    <div
      className={cn(
        "relative overflow-hidden rounded-lg border border-[#253347] bg-[#080D14]",
        isFullscreen
          ? "fixed inset-3 z-50 h-[calc(100vh-24px)] shadow-2xl"
          : heightClass
      )}
    >
      {!hideToolbar && (
        <MapToolbar
          onZoomIn={() => mapRef.current?.zoomIn()}
          onZoomOut={() => mapRef.current?.zoomOut()}
          onResetView={() => {
            setMeasurePoints([]);
            triggerMapReset();
          }}
          isFullscreen={isFullscreen}
          onToggleFullscreen={() => setIsFullscreen((f) => !f)}
          measuredDistanceKm={measuredDistanceKm}
          onClearMeasure={() => setMeasurePoints([])}
        />
      )}

      {measureMode && (
        <div className="pointer-events-none absolute left-1/2 top-14 z-[500] -translate-x-1/2 rounded border border-[#38BDF8]/40 bg-[#0B111B]/95 px-3 py-1 font-mono text-[11px] text-[#38BDF8] shadow-lg">
          Measure Mode Active: Click map points to calculate distance
          {measuredDistanceKm !== null &&
            ` (${measuredDistanceKm.toFixed(2)} km)`}
        </div>
      )}

      <MapContainer
        center={initialCenter}
        zoom={initialZoom}
        zoomControl={false}
        className={cn(
          "h-full w-full",
          measureMode ? "cursor-crosshair" : "cursor-grab"
        )}
      >
        <TileLayer
          key={baseMapMode}
          url={tile.url}
          attribution={tile.attribution}
          maxZoom={tile.maxZoom ?? 18}
        />
        {tile.overlayUrl && (
          <TileLayer
            key={`${baseMapMode}-overlay`}
            url={tile.overlayUrl}
            maxZoom={tile.maxZoom ?? 16}
          />
        )}
        <ScaleControl position="bottomleft" imperial={false} metric />

        <MapController
          onCursorMove={setCursorCoord}
          onMeasureClick={(pt) =>
            setMeasurePoints((prev) =>
              prev.length >= 6 ? [pt] : [...prev, pt]
            )
          }
          measureMode={measureMode}
          mapRef={mapRef}
          isFullscreen={isFullscreen}
        />

        <SpreadLayers
          incidents={incidents}
          forecasts={forecasts}
          forecastScenario={forecastScenario}
          forestZones={forestZones}
          protectedAreas={protectedAreas}
          assets={assets}
          roads={roadsInfrastructure}
          layers={layers}
          selectedIncidentId={effectiveIncidentId}
          onSelectIncident={(id) => focusIncidentOnMap(id, true)}
        />

        <FireMarkers
          incidents={incidents}
          detections={detections}
          selectedIncidentId={effectiveIncidentId}
          showIncidents={layers.activeIncidents}
          showDetections={layers.satelliteDetections}
          onSelectIncident={(id) => focusIncidentOnMap(id, true)}
        />

        {/* Measurement overlay */}
        {measurePoints.length > 0 && (
          <>
            {measurePoints.map((pt, idx) => (
              <CircleMarker
                key={`mp-${idx}`}
                center={pt}
                radius={4}
                pathOptions={{
                  color: "#38BDF8",
                  fillColor: "#080D14",
                  fillOpacity: 1,
                  weight: 2,
                }}
              />
            ))}
            {measurePoints.length >= 2 && (
              <Polyline
                positions={measurePoints}
                pathOptions={{
                  color: "#38BDF8",
                  weight: 2,
                  dashArray: "5 4",
                }}
              />
            )}
          </>
        )}
      </MapContainer>

      {/* Bottom Right: Legend + Live Cursor Coordinate Readout */}
      <div className="pointer-events-none absolute bottom-3 right-3 z-[500] flex flex-col items-end gap-2">
        <MapLegend />
        <div className="pointer-events-auto flex items-center gap-3 rounded-md border border-[#253347] bg-[#0B111B]/92 px-2.5 py-1 font-mono text-[10px] text-[#CBD5E1] tabular-nums backdrop-blur-xs">
          <span>WGS84</span>
          <span>{formatCoord(cursorCoord[0], cursorCoord[1])}</span>
        </div>
      </div>
    </div>
  );
}
