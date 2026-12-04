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
        "cosmic-hover group w-full rounded-lg border p-3 text-left transition-colors",
        selected
          ? "border-[#7DD3FC]/40 bg-[#101A3A]/70"
          : "border-[#94A3B8]/13 bg-[#1E2D4B]/30 hover:bg-[#1E2D4B]/50"
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <span className="font-mono text-[11px] font-medium text-[#94A3B8]">
              {incident.id}
            </span>
            <span
              className={cn(
                "rounded border px-1.5 py-0.5 font-mono text-[9px] font-medium uppercase tracking-wide",
                threat.bg,
                threat.border,
                threat.text
              )}
            >
              {incident.priority}
            </span>
          </div>
          <h3 className="font-display mt-1 truncate text-[13px] font-medium text-[#E2E8F0] group-hover:text-[#38BDF8]">
            {incident.title}
          </h3>
        </div>

        <span
          className={cn(
            "shrink-0 rounded-md border px-1.5 py-0.5 text-[10px] font-medium",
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
        <div className="mt-2.5 grid grid-cols-3 gap-2 border-t border-[#94A3B8]/13 pt-2 font-mono text-[11px] tabular-nums">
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
              <ShieldCheck className="h-3 w-3 text-[#38BDF8]" />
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
