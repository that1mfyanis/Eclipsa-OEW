"use client";

import React, { useState } from "react";
import { Radar, Radio, Satellite } from "lucide-react";
import { FireMap } from "@/components/map/FireMap";
import { cn, formatCoord, formatUtcTime } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";

export function LiveMonitoringView() {
  const { detections, focusIncidentOnMap } = useCommandStore();
  const [satelliteFilter, setSatelliteFilter] = useState<string>("ALL");

  const filtered = detections.filter(
    (d) => satelliteFilter === "ALL" || d.satellite === satelliteFilter
  );

  return (
    <div className="space-y-4">
      <div className="cosmic-glass flex flex-wrap items-center justify-between gap-3 rounded-xl p-3.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#7DD3FC]/25 bg-[#38BDF8]/12 text-[#38BDF8]">
            <Radar className="h-4 w-4" />
          </div>
          <div>
            <h2 className="font-display text-[14px] font-medium text-[#E2E8F0]">
              Live Satellite Thermal Telemetry (VIIRS / MODIS)
            </h2>
            <p className="text-[11px] text-[#94A3B8]">
              Real-time overpass detection stream across Northern Algeria
              orbital swath
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-md border border-[#22C55E]/35 bg-[#22C55E]/12 px-2.5 py-1 font-mono text-[11px] text-[#4ADE80]">
            <Radio className="h-3 w-3" />
            SWATH ACTIVE
          </span>
          <select
            aria-label="Filter by satellite sensor"
            value={satelliteFilter}
            onChange={(e) => setSatelliteFilter(e.target.value)}
            className="cosmic-well rounded-lg bg-[#080D1B] px-2.5 py-1.5 text-[11px] text-[#E2E8F0] focus:border-[#38BDF8] focus:outline-none"
          >
            <option value="ALL">All Sensors ({detections.length})</option>
            <option value="VIIRS_NOAA20">VIIRS NOAA-20</option>
            <option value="VIIRS_SNPP">VIIRS S-NPP</option>
            <option value="MODIS_AQUA">MODIS Aqua</option>
            <option value="MODIS_TERRA">MODIS Terra</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="xl:col-span-7">
          <FireMap heightClass="h-[540px]" />
        </div>

        <div className="cosmic-glass flex flex-col rounded-xl xl:col-span-5">
          <div className="flex items-center justify-between border-b border-[#94A3B8]/13 px-3.5 py-2.5">
            <div className="flex items-center gap-2">
              <Satellite className="h-4 w-4 text-[#F59E0B]" />
              <h3 className="font-display text-[13px] font-medium text-[#E2E8F0]">
                Thermal Hotspot Queue
              </h3>
            </div>
            <span className="font-mono text-[10px] text-[#94A3B8]">
              {filtered.length} DETECTIONS
            </span>
          </div>

          <div className="flex-1 divide-y divide-[#94A3B8]/10 overflow-y-auto max-h-[490px]">
            {filtered.map((det) => (
              <div
                key={det.id}
                onClick={() => {
                  if (det.incidentId) focusIncidentOnMap(det.incidentId, false);
                }}
                className="cursor-pointer px-3.5 py-2.5 transition-colors hover:bg-[#1E2D4B]/35"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[11px] font-semibold text-[#38BDF8]">
                    {det.id}
                  </span>
                  <span className="font-mono text-[10px] text-[#94A3B8] tabular-nums">
                    {formatUtcTime(det.acquiredAt)}
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between text-[11px]">
                  <span className="text-[#CBD5E1]">{det.satellite}</span>
                  <span
                    className={cn(
                      "font-mono font-semibold tabular-nums",
                      det.frpMw >= 140
                        ? "text-[#EF4444]"
                        : det.frpMw >= 60
                          ? "text-[#F59E0B]"
                          : "text-[#22C55E]"
                    )}
                  >
                    FRP {det.frpMw.toFixed(1)} MW • {det.brightnessK.toFixed(1)} K
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between font-mono text-[10px] text-[#64748B]">
                  <span>{formatCoord(det.latitude, det.longitude)}</span>
                  <span>
                    {det.incidentId
                      ? `Linked: ${det.incidentId}`
                      : "Unassigned hotspot"}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
