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
  { key: "settlements", label: "Villages & Facilities", swatch: "#F1F5F9" },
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
            className="flex items-center gap-1.5 rounded-md border border-[#253347] bg-[#0B111B]/95 px-2.5 py-1.5 text-[11px] font-medium text-[#F1F5F9] shadow-lg backdrop-blur-xs hover:border-[#38BDF8]/50"
          >
            <Search className="h-3.5 w-3.5 text-[#38BDF8]" />
            <span>Search Algeria Sector</span>
          </button>

          {searchOpen && (
            <div className="absolute left-0 mt-1.5 w-72 rounded-md border border-[#253347] bg-[#101925] p-2 shadow-2xl">
              <input
                type="text"
                autoFocus
                value={locationQuery}
                onChange={(e) => setLocationQuery(e.target.value)}
                placeholder="Béjaïa, Yakouren, Jijel, INC-..."
                className="w-full rounded border border-[#253347] bg-[#0B111B] px-2.5 py-1.5 text-[12px] text-[#F1F5F9] placeholder-[#64748B] focus:border-[#38BDF8] focus:outline-none"
              />
              <div className="mt-2 max-h-52 space-y-1 overflow-y-auto text-[11px]">
                <p className="px-1 text-[10px] font-semibold uppercase tracking-wider text-[#64748B]">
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
                      "flex w-full items-center justify-between rounded px-2 py-1.5 text-left hover:bg-[#141F2D]",
                      selectedRegionId === reg.id
                        ? "text-[#22C55E]"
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
                    <p className="mt-1.5 px-1 text-[10px] font-semibold uppercase tracking-wider text-[#64748B]">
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
                        className="flex w-full items-center justify-between rounded px-2 py-1.5 text-left text-[#CBD5E1] hover:bg-[#141F2D]"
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
        <div className="hidden xl:flex items-center gap-1 rounded-md border border-[#253347] bg-[#0B111B]/90 p-1 backdrop-blur-xs">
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
                "rounded px-2 py-1 text-[11px] font-medium transition-colors",
                selectedRegionId === id
                  ? "bg-[#141F2D] text-[#22C55E] border border-[#22C55E]/35"
                  : "text-[#94A3B8] hover:text-[#F1F5F9]"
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
        <div className="flex items-center rounded-md border border-[#253347] bg-[#0B111B]/95 p-0.5 shadow-lg backdrop-blur-xs">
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
                  "flex items-center gap-1 rounded px-2 py-1 text-[11px] font-medium transition-colors",
                  baseMapMode === item.id
                    ? "bg-[#141F2D] text-[#38BDF8]"
                    : "text-[#94A3B8] hover:text-[#F1F5F9]"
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
              "flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[11px] font-medium shadow-lg backdrop-blur-xs",
              layersOpen
                ? "border-[#38BDF8] bg-[#141F2D] text-[#F1F5F9]"
                : "border-[#253347] bg-[#0B111B]/95 text-[#F1F5F9] hover:border-[#38BDF8]/50"
            )}
          >
            <Layers className="h-3.5 w-3.5 text-[#22C55E]" />
            <span>Layers</span>
          </button>

          {layersOpen && (
            <div className="absolute right-0 mt-1.5 w-64 rounded-md border border-[#253347] bg-[#101925] p-2.5 shadow-2xl">
              <div className="mb-2 flex items-center justify-between border-b border-[#253347] pb-1.5">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-[#94A3B8]">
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
                    className="flex cursor-pointer items-center justify-between rounded px-2 py-1 text-[11px] text-[#CBD5E1] hover:bg-[#141F2D]"
                  >
                    <span className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={layers[item.key]}
                        onChange={() => toggleLayer(item.key)}
                        className="h-3.5 w-3.5 rounded border-[#253347] bg-[#0B111B] accent-[#22C55E]"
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
                            ? "bg-[#EF4444]/15 text-[#EF4444]"
                            : "bg-[#F59E0B]/15 text-[#F59E0B]"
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
            "flex items-center gap-1 rounded-md border px-2 py-1.5 text-[11px] font-medium shadow-lg backdrop-blur-xs",
            measureMode
              ? "border-[#38BDF8] bg-[#38BDF8]/15 text-[#38BDF8]"
              : "border-[#253347] bg-[#0B111B]/95 text-[#94A3B8] hover:text-[#F1F5F9]"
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
        <div className="flex items-center rounded-md border border-[#253347] bg-[#0B111B]/95 shadow-lg backdrop-blur-xs">
          <button
            type="button"
            onClick={onZoomIn}
            aria-label="Zoom in"
            className="p-1.5 text-[#94A3B8] hover:text-[#F1F5F9]"
          >
            <Plus className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onZoomOut}
            aria-label="Zoom out"
            className="border-x border-[#253347] p-1.5 text-[#94A3B8] hover:text-[#F1F5F9]"
          >
            <Minus className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onResetView}
            aria-label="Reset map view"
            title="Reset map view"
            className="border-r border-[#253347] p-1.5 text-[#94A3B8] hover:text-[#F1F5F9]"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onToggleFullscreen}
            aria-label={isFullscreen ? "Exit fullscreen" : "Enter fullscreen"}
            title={isFullscreen ? "Exit fullscreen" : "Fullscreen"}
            className="p-1.5 text-[#94A3B8] hover:text-[#F1F5F9]"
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
