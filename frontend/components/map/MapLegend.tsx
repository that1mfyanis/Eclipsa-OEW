"use client";

import React from "react";

export function MapLegend() {
  return (
    <div className="pointer-events-auto rounded-md border border-[#253347] bg-[#0B111B]/92 px-3 py-2 text-[10px] text-[#CBD5E1] shadow-lg backdrop-blur-xs">
      <div className="mb-1.5 font-mono text-[9px] font-semibold uppercase tracking-wider text-[#94A3B8]">
        Symbology (Observed vs Simulated)
      </div>
      <div className="grid grid-cols-2 gap-x-4 gap-y-1 sm:grid-cols-3">
        <div className="flex items-center gap-1.5">
          <span className="h-2.5 w-3.5 rounded-[2px] border border-[#EF4444] bg-[#EF4444]/35" />
          <span>Observed Perimeter</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="h-2.5 w-3.5 rounded-[2px] border border-dashed border-[#F59E0B] bg-[#F59E0B]/15" />
          <span>Sim +1h Spread</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="h-2.5 w-3.5 rounded-[2px] border border-dashed border-[#FB923C] bg-[#FB923C]/10" />
          <span>Sim +3h Spread</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="h-2.5 w-3.5 rounded-[2px] border border-dotted border-[#38BDF8] bg-[#38BDF8]/10" />
          <span>Sim +6h Spread</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-[#F59E0B]" />
          <span>Satellite Hotspot</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="h-2.5 w-3.5 rounded-[2px] border border-[#10B981] bg-[#10B981]/15" />
          <span>Protected Reserve</span>
        </div>
      </div>
    </div>
  );
}
