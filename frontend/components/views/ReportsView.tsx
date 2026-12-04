"use client";

import React, { useState } from "react";
import { Check, Download, FileText, Printer } from "lucide-react";
import { formatDateTimeUtc } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";

export function ReportsView() {
  const { incidents, alerts, assets, lastSyncAt } = useCommandStore();
  const [exportedId, setExportedId] = useState<string | null>(null);

  const exportBriefingJson = () => {
    const payload = {
      platform: "FORESTGUARD — Northern Algeria Wildfire Intelligence",
      generatedAt: new Date().toISOString(),
      telemetrySyncAt: lastSyncAt,
      provenanceNotice:
        "Demonstration simulated telemetry. Predicted perimeters are planning hypotheses.",
      activeIncidents: incidents.filter((i) => i.status !== "CONTAINED"),
      threatenedLocations: assets.filter(
        (a) => a.threatLevel === "CRITICAL" || a.threatLevel === "HIGH"
      ),
      unacknowledgedAlerts: alerts.filter((a) => !a.acknowledged),
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "forestguard-operational-sitrep.json";
    a.click();
    URL.revokeObjectURL(url);
    setExportedId("sitrep");
  };

  return (
    <div className="space-y-4">
      <div className="cosmic-glass flex flex-wrap items-center justify-between gap-3 rounded-xl p-4">
        <div>
          <h2 className="font-display text-[15px] font-medium text-[#E2E8F0]">
            Operational Situation Reports (SITREP) & Handover Logs
          </h2>
          <p className="text-[11px] text-[#94A3B8]">
            Structured command briefings for DGF Forestry Directorate & Civil
            Protection coordination
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => window.print()}
            className="cosmic-well cosmic-hover inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[12px] font-medium text-[#CBD5E1]"
          >
            <Printer className="h-3.5 w-3.5" />
            Print SITREP
          </button>
          <button
            type="button"
            onClick={exportBriefingJson}
            className="cosmic-btn-primary inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-[12px] font-semibold"
          >
            {exportedId === "sitrep" ? (
              <Check className="h-3.5 w-3.5" />
            ) : (
              <Download className="h-3.5 w-3.5" />
            )}
            Export JSON SITREP
          </button>
        </div>
      </div>

      {/* Live SITREP Document Preview */}
      <div className="cosmic-glass space-y-4 rounded-xl p-5">
        <div className="flex flex-wrap items-center justify-between border-b border-[#94A3B8]/13 pb-3">
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-[#38BDF8]" />
            <h3 className="font-mono text-[13px] font-medium text-[#E2E8F0]">
              SITREP-DZ-NORTH-20261204 • SHIFT ALPHA
            </h3>
          </div>
          <span className="font-mono text-[11px] text-[#94A3B8]">
            Telemetry Ref: {formatDateTimeUtc(lastSyncAt)}
          </span>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 text-[12px]">
          <div className="cosmic-well rounded-lg p-3">
            <span className="text-[#94A3B8]">Active Fronts</span>
            <p className="mt-1 font-mono text-[18px] font-medium text-[#F87171]">
              {incidents.filter((i) => i.status !== "CONTAINED").length}
            </p>
          </div>
          <div className="cosmic-well rounded-lg p-3">
            <span className="text-[#94A3B8]">Critical/High Assets</span>
            <p className="mt-1 font-mono text-[18px] font-medium text-[#A78BFA]">
              {
                assets.filter(
                  (a) => a.threatLevel === "CRITICAL" || a.threatLevel === "HIGH"
                ).length
              }
            </p>
          </div>
          <div className="cosmic-well rounded-lg p-3">
            <span className="text-[#94A3B8]">Pending Operator Acks</span>
            <p className="mt-1 font-mono text-[18px] font-medium text-[#38BDF8]">
              {alerts.filter((a) => !a.acknowledged).length}
            </p>
          </div>
        </div>

        <div className="space-y-2">
          <h4 className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#94A3B8]">
            Priority Incident Summary
          </h4>
          {incidents.map((inc) => (
            <div
              key={inc.id}
              className="cosmic-well flex flex-wrap items-center justify-between gap-2 rounded-lg px-3 py-2 text-[12px]"
            >
              <div>
                <span className="font-mono font-medium text-[#38BDF8]">
                  {inc.id}
                </span>{" "}
                — <span className="font-medium text-[#E2E8F0]">{inc.title}</span>{" "}
                <span className="text-[#94A3B8]">({inc.wilaya})</span>
              </div>
              <div className="font-mono text-[11px] text-[#CBD5E1]">
                {inc.status} • {inc.observedAreaHa} ha • {inc.priority}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
