"use client";

import React from "react";
import {
  Activity,
  Check,
  Flame,
  Radar,
  ShieldAlert,
  TrendingUp,
  UserCheck,
} from "lucide-react";
import { cn, formatUtcTime, getThreatColor } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";
import type { AlertCategory } from "@/types/wildfire";

function getCategoryIcon(category: AlertCategory) {
  switch (category) {
    case "SATELLITE_DETECTION":
      return Radar;
    case "INCIDENT_CREATED":
      return Flame;
    case "FORECAST_UPDATED":
      return TrendingUp;
    case "THREAT_CHANGED":
    case "SETTLEMENT_EXPOSED":
      return ShieldAlert;
    case "OPERATOR_VERIFIED":
      return UserCheck;
  }
}

export function ActivityFeed() {
  const { alerts, acknowledgeAlert, focusIncidentOnMap } = useCommandStore();

  return (
    <section className="cosmic-glass rounded-xl">
      <div className="flex items-center justify-between border-b border-[#94A3B8]/13 px-3.5 py-2.5">
        <div className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-[#38BDF8]" />
          <h2 className="font-display text-[13px] font-medium text-[#E2E8F0]">
            Alerts & Activity Stream
          </h2>
        </div>
        <span className="font-mono text-[10px] uppercase tracking-wider text-[#64748B]">
          CHRONOLOGICAL
        </span>
      </div>

      <div className="max-h-[300px] divide-y divide-[#94A3B8]/10 overflow-y-auto">
        {alerts.map((alert) => {
          const sev = getThreatColor(alert.severity);
          const Icon = getCategoryIcon(alert.category);
          return (
            <div
              key={alert.id}
              className="flex items-start gap-2.5 px-3.5 py-2.5 transition-colors hover:bg-[#1E2D4B]/35"
            >
              <div
                className={cn(
                  "mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md border",
                  sev.bg,
                  sev.border,
                  sev.text
                )}
              >
                <Icon className="h-3.5 w-3.5" />
              </div>

              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => focusIncidentOnMap(alert.incidentId, true)}
                    className="truncate text-left text-[12px] font-medium text-[#E2E8F0] hover:text-[#38BDF8]"
                  >
                    {alert.title}
                  </button>
                  <span className="shrink-0 font-mono text-[10px] text-[#64748B] tabular-nums">
                    {formatUtcTime(alert.timestamp)}
                  </span>
                </div>
                <p className="mt-0.5 text-[11px] leading-snug text-[#94A3B8]">
                  {alert.description}
                </p>
                <div className="mt-1.5 flex items-center justify-between">
                  <span className="font-mono text-[10px] text-[#64748B]">
                    {alert.incidentId} • {alert.severity}
                  </span>
                  {!alert.acknowledged ? (
                    <button
                      type="button"
                      onClick={() => acknowledgeAlert(alert.id)}
                      className="inline-flex items-center gap-1 rounded-md border border-[#38BDF8]/30 bg-[#38BDF8]/10 px-1.5 py-0.5 text-[10px] font-medium text-[#38BDF8] hover:bg-[#38BDF8]/20"
                    >
                      <Check className="h-2.5 w-2.5" />
                      Acknowledge
                    </button>
                  ) : (
                    <span className="text-[10px] text-[#64748B]">
                      Verified ({alert.acknowledgedBy ?? "Operator"})
                    </span>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
