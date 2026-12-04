"use client";

import React from "react";
import { Trees } from "lucide-react";
import { FireMap } from "@/components/map/FireMap";
import { cn, getThreatColor } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";

export function ProtectedAreasView() {
  const { protectedAreas, setSelectedRegionId, focusIncidentOnMap } =
    useCommandStore();

  return (
    <div className="space-y-4">
      <div className="cosmic-glass rounded-xl p-4">
        <div className="flex items-center gap-2">
          <Trees className="h-4 w-4 text-[#38BDF8]" />
          <h2 className="font-display text-[14px] font-medium text-[#E2E8F0]">
            Protected Forests & Ecological Sanctuaries
          </h2>
        </div>
        <p className="mt-1 text-[11px] text-[#94A3B8]">
          Monitored UNESCO biospheres, national parks, and cedar/cork reserves
          across Northern Algeria
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="xl:col-span-6">
          <FireMap heightClass="h-[520px]" />
        </div>

        <div className="space-y-2.5 xl:col-span-6">
          {protectedAreas.map((pa) => {
            const sev = getThreatColor(pa.priority);
            return (
              <div
                key={pa.id}
                className="cosmic-glass cosmic-hover rounded-xl p-3.5"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[10px] text-[#38BDF8]">
                        {pa.id}
                      </span>
                      <span className="text-[11px] text-[#94A3B8]">
                        {pa.wilaya} • {pa.designation}
                      </span>
                    </div>
                    <h3 className="font-display mt-0.5 text-[14px] font-medium text-[#E2E8F0]">
                      {pa.name}
                    </h3>
                  </div>
                  <span
                    className={cn(
                      "rounded-md border px-2 py-0.5 font-mono text-[10px] font-medium",
                      sev.bg,
                      sev.border,
                      sev.text
                    )}
                  >
                    {pa.priority}
                  </span>
                </div>

                <p className="mt-1.5 text-[12px] text-[#CBD5E1]">
                  {pa.ecosystems}
                </p>

                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-[#94A3B8]/13 pt-2 text-[11px]">
                  <span className="font-mono text-[#94A3B8] tabular-nums">
                    Protected Area: {pa.areaHa.toLocaleString()} ha
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setSelectedRegionId(pa.regionId)}
                      className="cosmic-well rounded-md px-2.5 py-1 text-[11px] text-[#CBD5E1] hover:border-[#38BDF8]"
                    >
                      Focus Region
                    </button>
                    {pa.activeThreatIncidentId && (
                      <button
                        type="button"
                        onClick={() =>
                          focusIncidentOnMap(pa.activeThreatIncidentId!, true)
                        }
                        className="rounded-md border border-[#EF4444]/35 bg-[#EF4444]/12 px-2.5 py-1 font-mono text-[10px] text-[#FCA5A5] hover:bg-[#EF4444]/20"
                      >
                        Inspect {pa.activeThreatIncidentId}
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
