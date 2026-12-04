"use client";

import React, { useState } from "react";
import {
  Compass,
  Layers,
  Map as MapIcon,
  Maximize2,
  Minimize2,
  Minus,
  Plus,
  RotateCcw,
  Ruler,
  Satellite,
  Search,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";
import type { BaseMapMode, LayerVisibility, RegionId } from "@/types/wildfire";

interface MapToolbarProps {
  onZoomIn: () => void;
  onZoomOut: () => void;
  onResetView: () => void;
  isFullscreen: boolean;
  onToggleFullscreen: () => void;
  measuredDistanceKm: number | null;
  onClearMeasure: () => void;
}

const LAYER_LABELS: Array<{
  key: keyof LayerVisibility;
  label: string;
  swatch: string;
  tag?: string;
}> = [
  { key: "satelliteDetections", label: "Satellite Detections", swatch: "#F59E0B" },
  { key: "activeIncidents", label: "Active Incident Markers", swatch: "#EF4444" },
  { key: "currentPerimeters", label: "Observed Perimeters", swatch: "#EF4444", tag: "OBS" },
  { key: "predicted1h", label: "Predicted +1h Spread", swatch: "#F59E0B", tag: "SIM" },
  { key: "predicted3h", label: "Predicted +3h Spread", swatch: "#FB923C", tag: "SIM" },
  { key: "predicted6h", label: "Predicted +6h Spread", swatch: "#38BDF8", tag: "SIM" },
  { key: "forestCoverage", label: "Forest Coverage", swatch: "#22C55E" },
  { key: "protectedAreas", label: "Protected Areas", swatch: "#10B981" },
  { key: "settlements", label: "Villages & Facilities", swatch: "#E2E8F0" },
  { key: "roadsInfrastructure", label: "Roads & Power Lines", swatch: "#94A3B8" },
];

export function MapToolbar({
  onZoomIn,
  onZoomOut,
  onResetView,
  isFullscreen,
  onToggleFullscreen,
  measuredDistanceKm,
  onClearMeasure,
}: MapToolbarProps) {
  const {
    layers,
    toggleLayer,
    baseMapMode,
    setBaseMapMode,
    measureMode,
    setMeasureMode,
    regions,
    selectedRegionId,
    setSelectedRegionId,
    incidents,
    focusIncidentOnMap,
  } = useCommandStore();

  const [layersOpen, setLayersOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [locationQuery, setLocationQuery] = useState("");

  const matchingRegions = regions.filter((r) =>
    r.name.toLowerCase().includes(locationQuery.toLowerCase())
  );
  const matchingIncidents = incidents.filter(
    (i) =>
      i.title.toLowerCase().includes(locationQuery.toLowerCase()) ||
      i.id.toLowerCase().includes(locationQuery.toLowerCase()) ||
      i.wilaya.toLowerCase().includes(locationQuery.toLowerCase())
  );

  return (
    <div className="pointer-events-none absolute inset-x-3 top-3 z-[500] flex flex-wrap items-start justify-between gap-2">
      {/* Left Cluster: Region Quick Switcher & Search */}
      <div className="pointer-events-auto flex flex-wrap items-center gap-1.5">
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setSearchOpen((v) => !v);
              setLayersOpen(false);
            }}
            className="cosmic-glass-elevated flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[11px] font-medium text-[#E2E8F0] hover:border-[#38BDF8]/45"
          >
            <Search className="h-3.5 w-3.5 text-[#38BDF8]" />
            <span>Search Algeria Sector</span>
          </button>

          {searchOpen && (
            <div className="cosmic-glass-elevated absolute left-0 mt-1.5 w-72 rounded-xl p-2.5">
              <input
                type="text"
                autoFocus
                value={locationQuery}
                onChange={(e) => setLocationQuery(e.target.value)}
                placeholder="Béjaïa, Yakouren, Jijel, INC-..."
                className="cosmic-well w-full rounded-lg px-2.5 py-1.5 text-[12px] text-[#E2E8F0] placeholder-[#64748B] focus:border-[#38BDF8] focus:outline-none"
              />
              <div className="mt-2 max-h-52 space-y-1 overflow-y-auto text-[11px]">
                <p className="px-1 font-mono text-[9px] font-medium uppercase tracking-wider text-[#64748B]">
                  Regions
                </p>
                {matchingRegions.map((reg) => (
                  <button
                    key={reg.id}
                    type="button"
                    onClick={() => {
                      setSelectedRegionId(reg.id);
                      setSearchOpen(false);
                      setLocationQuery("");
                    }}
                    className={cn(
                      "flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left hover:bg-[#1E2D4B]/45",
                      selectedRegionId === reg.id
                        ? "text-[#38BDF8]"
                        : "text-[#CBD5E1]"
                    )}
                  >
                    <span>{reg.name}</span>
                    <span className="font-mono text-[10px] text-[#64748B]">
                      {reg.wilaya}
                    </span>
                  </button>
                ))}
                {matchingIncidents.length > 0 && (
                  <>
                    <p className="mt-1.5 px-1 font-mono text-[9px] font-medium uppercase tracking-wider text-[#64748B]">
                      Incidents
                    </p>
                    {matchingIncidents.map((inc) => (
                      <button
                        key={inc.id}
                        type="button"
                        onClick={() => {
                          focusIncidentOnMap(inc.id, false);
                          setSearchOpen(false);
                          setLocationQuery("");
                        }}
                        className="flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-[#CBD5E1] hover:bg-[#1E2D4B]/45"
                      >
                        <span className="truncate">{inc.title}</span>
                        <span className="ml-2 shrink-0 font-mono text-[10px] text-[#F59E0B]">
                          {inc.id}
                        </span>
                      </button>
                    ))}
                  </>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Region quick pills */}
        <div className="cosmic-glass-elevated hidden xl:flex items-center gap-1 rounded-lg p-1">
          {(
            [
              ["ALL_NORTH", "All North"],
              ["TIZI_OUZOU", "Tizi Ouzou"],
              ["BEJAIA", "Béjaïa"],
              ["JIJEL", "Jijel"],
              ["EL_TARF", "El Tarf"],
            ] as Array<[RegionId, string]>
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setSelectedRegionId(id)}
              className={cn(
                "rounded-md px-2 py-1 text-[11px] font-medium transition-colors",
                selectedRegionId === id
                  ? "border border-[#7DD3FC]/30 bg-[#38BDF8]/15 text-[#38BDF8]"
                  : "text-[#94A3B8] hover:text-[#E2E8F0]"
              )}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* Right Cluster: Base Map, Layers, Measure, Zoom, Reset, Fullscreen */}
      <div className="pointer-events-auto flex items-center gap-1.5">
        {/* Base Map Selector */}
        <div className="cosmic-glass-elevated flex items-center rounded-lg p-0.5">
          {(
            [
              { id: "dark-tactical", label: "Tactical", icon: Compass },
              { id: "osm-standard", label: "OSM", icon: MapIcon },
              { id: "satellite", label: "Satellite", icon: Satellite },
            ] as Array<{
              id: BaseMapMode;
              label: string;
              icon: React.ComponentType<{ className?: string }>;
            }>
          ).map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setBaseMapMode(item.id)}
                className={cn(
                  "flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium transition-colors",
                  baseMapMode === item.id
                    ? "bg-[#38BDF8]/18 text-[#38BDF8]"
                    : "text-[#94A3B8] hover:text-[#E2E8F0]"
                )}
              >
                <Icon className="h-3 w-3" />
                <span className="hidden sm:inline">{item.label}</span>
              </button>
            );
          })}
        </div>

        {/* Layer Selector Dropdown */}
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setLayersOpen((v) => !v);
              setSearchOpen(false);
            }}
            className={cn(
              "cosmic-glass-elevated flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[11px] font-medium",
              layersOpen
                ? "border-[#38BDF8]/50 text-[#38BDF8]"
                : "text-[#E2E8F0] hover:border-[#38BDF8]/40"
            )}
          >
            <Layers className="h-3.5 w-3.5 text-[#38BDF8]" />
            <span>Layers</span>
          </button>

          {layersOpen && (
            <div className="cosmic-glass-elevated absolute right-0 mt-1.5 w-64 rounded-xl p-2.5">
              <div className="mb-2 flex items-center justify-between border-b border-[#94A3B8]/13 pb-1.5">
                <span className="font-mono text-[10px] font-medium uppercase tracking-wider text-[#94A3B8]">
                  Geospatial Layers
                </span>
                <span className="font-mono text-[10px] text-[#64748B]">
                  {Object.values(layers).filter(Boolean).length}/
                  {LAYER_LABELS.length}
                </span>
              </div>
              <div className="space-y-1">
                {LAYER_LABELS.map((item) => (
                  <label
                    key={item.key}
                    className="flex cursor-pointer items-center justify-between rounded-md px-2 py-1 text-[11px] text-[#CBD5E1] hover:bg-[#1E2D4B]/45"
                  >
                    <span className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={layers[item.key]}
                        onChange={() => toggleLayer(item.key)}
                        className="h-3.5 w-3.5 rounded accent-[#38BDF8]"
                      />
                      <span
                        className="h-2 w-2 rounded-full"
                        style={{ backgroundColor: item.swatch }}
                      />
                      <span>{item.label}</span>
                    </span>
                    {item.tag && (
                      <span
                        className={cn(
                          "rounded px-1 font-mono text-[9px]",
                          item.tag === "OBS"
                            ? "bg-[#EF4444]/15 text-[#FCA5A5]"
                            : "bg-[#38BDF8]/15 text-[#7DD3FC]"
                        )}
                      >
                        {item.tag}
                      </span>
                    )}
                  </label>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Distance Measure Toggle */}
        <button
          type="button"
          onClick={() => {
            if (measureMode) {
              onClearMeasure();
            }
            setMeasureMode(!measureMode);
          }}
          title="Measure distance between two points on map"
          className={cn(
            "cosmic-glass-elevated flex items-center gap-1 rounded-lg px-2 py-1.5 text-[11px] font-medium",
            measureMode
              ? "border-[#38BDF8]/60 text-[#38BDF8]"
              : "text-[#94A3B8] hover:text-[#E2E8F0]"
          )}
        >
          <Ruler className="h-3.5 w-3.5" />
          {measuredDistanceKm !== null && (
            <span className="font-mono text-[10px] tabular-nums">
              {measuredDistanceKm.toFixed(2)} km
            </span>
          )}
        </button>

        {/* Zoom + Reset + Fullscreen */}
        <div className="cosmic-glass-elevated flex items-center rounded-lg">
          <button
            type="button"
            onClick={onZoomIn}
            aria-label="Zoom in"
            className="p-1.5 text-[#94A3B8] hover:text-[#E2E8F0]"
          >
            <Plus className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onZoomOut}
            aria-label="Zoom out"
            className="border-x border-[#94A3B8]/13 p-1.5 text-[#94A3B8] hover:text-[#E2E8F0]"
          >
            <Minus className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onResetView}
            aria-label="Reset map view"
            title="Reset map view"
            className="border-r border-[#94A3B8]/13 p-1.5 text-[#94A3B8] hover:text-[#E2E8F0]"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onToggleFullscreen}
            aria-label={isFullscreen ? "Exit fullscreen" : "Enter fullscreen"}
            title={isFullscreen ? "Exit fullscreen" : "Fullscreen"}
            className="p-1.5 text-[#94A3B8] hover:text-[#E2E8F0]"
          >
            {isFullscreen ? (
              <Minimize2 className="h-3.5 w-3.5" />
            ) : (
              <Maximize2 className="h-3.5 w-3.5" />
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
