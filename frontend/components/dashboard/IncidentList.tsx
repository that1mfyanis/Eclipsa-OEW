"use client";

import React, { useMemo, useState } from "react";
import { Flame, Search, SlidersHorizontal } from "lucide-react";
import { useCommandStore } from "@/store/useCommandStore";
import { IncidentCard } from "@/components/incidents/IncidentCard";
import type { IncidentStatus } from "@/types/wildfire";

const STATUS_FILTERS: Array<{ value: "ALL" | IncidentStatus; label: string }> = [
  { value: "ALL", label: "All" },
  { value: "CONFIRMED", label: "Confirmed" },
  { value: "UNDER_VERIFICATION", label: "Verifying" },
  { value: "DETECTED", label: "Detected" },
  { value: "MONITORING", label: "Monitoring" },
  { value: "CONTAINED", label: "Contained" },
];

export function IncidentList() {
  const {
    incidents,
    selectedIncidentId,
    selectedRegionId,
    focusIncidentOnMap,
  } = useCommandStore();

  const [statusFilter, setStatusFilter] = useState<"ALL" | IncidentStatus>(
    "ALL"
  );
  const [query, setQuery] = useState("");

  const filteredIncidents = useMemo(() => {
    return incidents.filter((inc) => {
      if (selectedRegionId !== "ALL_NORTH" && inc.regionId !== selectedRegionId) {
        return false;
      }
      if (statusFilter !== "ALL" && inc.status !== statusFilter) {
        return false;
      }
      if (query.trim()) {
        const q = query.toLowerCase();
        return (
          inc.id.toLowerCase().includes(q) ||
          inc.title.toLowerCase().includes(q) ||
          inc.wilaya.toLowerCase().includes(q) ||
          inc.commune.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [incidents, selectedRegionId, statusFilter, query]);

  return (
    <section className="flex h-full flex-col rounded-lg border border-[#253347] bg-[#101925]">
      <div className="border-b border-[#253347] px-3.5 py-3">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Flame className="h-4 w-4 text-[#EF4444]" />
            <h2 className="text-[13px] font-semibold text-[#F1F5F9]">
              Fire Incidents
            </h2>
          </div>
          <span className="rounded border border-[#253347] bg-[#141F2D] px-1.5 py-0.5 font-mono text-[10px] text-[#94A3B8] tabular-nums">
            {filteredIncidents.length} shown
          </span>
        </div>

        {/* Search & Status Filter */}
        <div className="mt-2.5 flex items-center gap-2">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#64748B]" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter ID, wilaya, sector..."
              className="w-full rounded-md border border-[#253347] bg-[#0B111B] py-1.5 pl-8 pr-2.5 text-[12px] text-[#F1F5F9] placeholder-[#64748B] focus:border-[#38BDF8] focus:outline-none"
            />
          </div>
          <div className="relative">
            <SlidersHorizontal className="pointer-events-none absolute left-2 top-2 h-3.5 w-3.5 text-[#64748B]" />
            <select
              aria-label="Filter incidents by status"
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(e.target.value as "ALL" | IncidentStatus)
              }
              className="rounded-md border border-[#253347] bg-[#0B111B] py-1.5 pl-7 pr-2 text-[11px] text-[#CBD5E1] focus:border-[#38BDF8] focus:outline-none"
            >
              {STATUS_FILTERS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      <div className="flex-1 space-y-2 overflow-y-auto p-3 max-h-[430px]">
        {filteredIncidents.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-[#253347] bg-[#0B111B]/60 px-4 py-8 text-center">
            <p className="text-[12px] font-medium text-[#CBD5E1]">
              No matching incidents in sector
            </p>
            <p className="mt-1 text-[11px] text-[#64748B]">
              Clear status filters or switch to Northern Algeria overview.
            </p>
          </div>
        ) : (
          filteredIncidents.map((inc) => (
            <IncidentCard
              key={inc.id}
              incident={inc}
              selected={inc.id === selectedIncidentId}
              onSelect={() => focusIncidentOnMap(inc.id, true)}
            />
          ))
        )}
      </div>
    </section>
  );
}
