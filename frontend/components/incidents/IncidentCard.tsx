"use client";

import React from "react";
import { Flame, MapPin, ShieldCheck } from "lucide-react";
import {
  cn,
  formatUtcTime,
  getStatusMeta,
  getThreatColor,
} from "@/lib/utils";
import type { FireIncident } from "@/types/wildfire";

interface IncidentCardProps {
  incident: FireIncident;
  selected?: boolean;
  onSelect: () => void;
  compact?: boolean;
}

export function IncidentCard({
  incident,
  selected = false,
  onSelect,
  compact = false,
}: IncidentCardProps) {
  const threat = getThreatColor(incident.priority);
  const status = getStatusMeta(incident.status);

  return (
    <button
      type="button"
      onClick={onSelect}
      className={cn(
        "group w-full rounded-md border p-3 text-left transition-colors",
        selected
          ? "border-[#38BDF8]/60 bg-[#141F2D]"
          : "border-[#253347] bg-[#101925] hover:border-[#334661] hover:bg-[#141F2D]/70"
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <span className="font-mono text-[11px] font-semibold text-[#94A3B8]">
              {incident.id}
            </span>
            <span
              className={cn(
                "rounded border px-1.5 py-0.5 font-mono text-[9px] font-semibold uppercase tracking-wide",
                threat.bg,
                threat.border,
                threat.text
              )}
            >
              {incident.priority}
            </span>
          </div>
          <h3 className="mt-1 truncate text-[13px] font-semibold text-[#F1F5F9] group-hover:text-[#38BDF8]">
            {incident.title}
          </h3>
        </div>

        <span
          className={cn(
            "shrink-0 rounded border px-1.5 py-0.5 text-[10px] font-medium",
            status.bg,
            status.border,
            status.text
          )}
        >
          {status.label}
        </span>
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-[#94A3B8]">
        <span className="inline-flex items-center gap-1">
          <MapPin className="h-3 w-3 text-[#64748B]" />
          {incident.wilaya} — {incident.commune}
        </span>
      </div>

      {!compact && (
        <div className="mt-2.5 grid grid-cols-3 gap-2 border-t border-[#253347]/70 pt-2 font-mono text-[11px] tabular-nums">
          <div>
            <span className="block text-[9px] uppercase text-[#64748B]">
              Detected
            </span>
            <span className="text-[#CBD5E1]">
              {formatUtcTime(incident.detectedAt)}
            </span>
          </div>
          <div>
            <span className="block text-[9px] uppercase text-[#64748B]">
              Confidence
            </span>
            <span className="inline-flex items-center gap-1 text-[#CBD5E1]">
              <ShieldCheck className="h-3 w-3 text-[#22C55E]" />
              {incident.confidencePct}%
            </span>
          </div>
          <div>
            <span className="block text-[9px] uppercase text-[#64748B]">
              FRP
            </span>
            <span className="inline-flex items-center gap-1 text-[#F59E0B]">
              <Flame className="h-3 w-3" />
              {incident.frpMw !== null ? `${incident.frpMw.toFixed(1)} MW` : "N/A"}
            </span>
          </div>
        </div>
      )}
    </button>
  );
}
