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
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#253347] bg-[#101925] p-4">
        <div>
          <h2 className="text-[15px] font-semibold text-[#F1F5F9]">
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
            className="inline-flex items-center gap-1.5 rounded-md border border-[#253347] bg-[#141F2D] px-3 py-1.5 text-[12px] font-medium text-[#CBD5E1] hover:text-[#F1F5F9]"
          >
            <Printer className="h-3.5 w-3.5" />
            Print SITREP
          </button>
          <button
            type="button"
            onClick={exportBriefingJson}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#22C55E] px-3 py-1.5 text-[12px] font-semibold text-[#080D14] hover:bg-[#16A34A]"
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
      <div className="rounded-lg border border-[#253347] bg-[#101925] p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between border-b border-[#253347] pb-3">
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-[#38BDF8]" />
            <h3 className="font-mono text-[13px] font-semibold text-[#F1F5F9]">
              SITREP-DZ-NORTH-20261204 • SHIFT ALPHA
            </h3>
          </div>
          <span className="font-mono text-[11px] text-[#94A3B8]">
            Telemetry Ref: {formatDateTimeUtc(lastSyncAt)}
          </span>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 text-[12px]">
          <div className="rounded border border-[#253347] bg-[#0B111B] p-3">
            <span className="text-[#94A3B8]">Active Fronts</span>
            <p className="mt-1 font-mono text-[18px] font-semibold text-[#EF4444]">
              {incidents.filter((i) => i.status !== "CONTAINED").length}
            </p>
          </div>
          <div className="rounded border border-[#253347] bg-[#0B111B] p-3">
            <span className="text-[#94A3B8]">Critical/High Assets</span>
            <p className="mt-1 font-mono text-[18px] font-semibold text-[#F59E0B]">
              {
                assets.filter(
                  (a) => a.threatLevel === "CRITICAL" || a.threatLevel === "HIGH"
                ).length
              }
            </p>
          </div>
          <div className="rounded border border-[#253347] bg-[#0B111B] p-3">
            <span className="text-[#94A3B8]">Pending Operator Acks</span>
            <p className="mt-1 font-mono text-[18px] font-semibold text-[#38BDF8]">
              {alerts.filter((a) => !a.acknowledged).length}
            </p>
          </div>
        </div>

        <div className="space-y-2">
          <h4 className="text-[12px] font-semibold uppercase tracking-wider text-[#94A3B8]">
            Priority Incident Summary
          </h4>
          {incidents.map((inc) => (
            <div
              key={inc.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#253347]/70 bg-[#0B111B] px-3 py-2 text-[12px]"
            >
              <div>
                <span className="font-mono font-semibold text-[#38BDF8]">
                  {inc.id}
                </span>{" "}
                — <span className="font-medium text-[#F1F5F9]">{inc.title}</span>{" "}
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
