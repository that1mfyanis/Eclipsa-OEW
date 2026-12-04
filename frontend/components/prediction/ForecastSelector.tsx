"use client";

import React from "react";
import { Clock, Flame, Layers } from "lucide-react";
import { cn } from "@/lib/utils";
import type {
  FireIncident,
  ForecastHorizon,
  ForecastScenario,
} from "@/types/wildfire";

interface ForecastSelectorProps {
  incidents: FireIncident[];
  selectedIncidentId: string;
  onSelectIncident: (id: string) => void;
  horizon: ForecastHorizon;
  onSelectHorizon: (h: ForecastHorizon) => void;
  scenario: ForecastScenario;
  onSelectScenario: (s: ForecastScenario) => void;
  onRerunSimulation: () => void;
  simulating?: boolean;
}

export function ForecastSelector({
  incidents,
  selectedIncidentId,
  onSelectIncident,
  horizon,
  onSelectHorizon,
  scenario,
  onSelectScenario,
  onRerunSimulation,
  simulating = false,
}: ForecastSelectorProps) {
  return (
    <div className="cosmic-glass flex flex-wrap items-center justify-between gap-3 rounded-xl p-3.5">
      {/* Incident Selection */}
      <div className="flex min-w-[260px] flex-1 items-center gap-2.5">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#EF4444]/35 bg-[#EF4444]/12 text-[#F87171]">
          <Flame className="h-4 w-4" />
        </div>
        <div className="min-w-0 flex-1">
          <label
            htmlFor="spread-incident-select"
            className="block font-mono text-[10px] font-medium uppercase tracking-wider text-[#94A3B8]"
          >
            Target Fire Incident
          </label>
          <select
            id="spread-incident-select"
            value={selectedIncidentId}
            onChange={(e) => onSelectIncident(e.target.value)}
            className="cosmic-well mt-0.5 w-full rounded-lg bg-[#080D1B] px-2.5 py-1 text-[12px] font-medium text-[#E2E8F0] focus:border-[#38BDF8] focus:outline-none"
          >
            {incidents.map((inc) => (
              <option key={inc.id} value={inc.id}>
                {inc.id} — {inc.title} ({inc.wilaya} • {inc.status})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Forecast Horizon Selector (+1h / +3h / +6h) */}
      <div>
        <span className="mb-1 flex items-center gap-1 font-mono text-[10px] font-medium uppercase tracking-wider text-[#94A3B8]">
          <Clock className="h-3 w-3 text-[#38BDF8]" />
          Forecast Horizon
        </span>
        <div className="cosmic-well inline-flex rounded-lg p-0.5">
          {([1, 3, 6] as const).map((h) => (
            <button
              key={h}
              type="button"
              onClick={() => onSelectHorizon(h)}
              className={cn(
                "rounded-md px-3 py-1 font-mono text-[12px] font-medium transition-colors",
                horizon === h
                  ? "bg-[#38BDF8]/20 text-[#38BDF8]"
                  : "text-[#94A3B8] hover:text-[#E2E8F0]"
              )}
            >
              +{h} {h === 1 ? "Hour" : "Hours"}
            </button>
          ))}
        </div>
      </div>

      {/* Scenario Selector */}
      <div>
        <span className="mb-1 flex items-center gap-1 font-mono text-[10px] font-medium uppercase tracking-wider text-[#94A3B8]">
          <Layers className="h-3 w-3 text-[#818CF8]" />
          Propagation Scenario
        </span>
        <div className="cosmic-well inline-flex rounded-lg p-0.5">
          {(["OPTIMISTIC", "BASELINE", "PESSIMISTIC"] as const).map((sc) => (
            <button
              key={sc}
              type="button"
              onClick={() => onSelectScenario(sc)}
              className={cn(
                "rounded-md px-2.5 py-1 font-mono text-[11px] font-medium transition-colors",
                scenario === sc
                  ? sc === "PESSIMISTIC"
                    ? "border border-[#EF4444]/40 bg-[#EF4444]/18 text-[#FCA5A5]"
                    : sc === "OPTIMISTIC"
                      ? "border border-[#22C55E]/40 bg-[#22C55E]/18 text-[#4ADE80]"
                      : "border border-[#7DD3FC]/35 bg-[#38BDF8]/18 text-[#38BDF8]"
                  : "border border-transparent text-[#94A3B8] hover:text-[#E2E8F0]"
              )}
            >
              {sc}
            </button>
          ))}
        </div>
      </div>

      <button
        type="button"
        onClick={onRerunSimulation}
        disabled={simulating}
        className="cosmic-btn-primary self-end rounded-lg px-3.5 py-1.5 text-[12px] font-semibold disabled:opacity-50"
      >
        {simulating ? "Computing..." : "Recompute Run"}
      </button>
    </div>
  );
}
