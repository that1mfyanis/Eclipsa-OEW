"use client";

import React from "react";
import { AlertCircle, RefreshCw } from "lucide-react";
import { cn } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
import { ConfirmationDialog } from "./ConfirmationDialog";
import { IncidentDrawer } from "@/components/incidents/IncidentDrawer";

export function DashboardLayout({ children }: { children: React.ReactNode }) {
  const {
    sidebarCollapsed,
    errorMsg,
    refreshTelemetry,
    dataSource,
    backendReachable,
    backendIncidentCount,
    seedBackendScenario,
    isLoading,
  } = useCommandStore();

  return (
    <div className="workspace-cockpit-theme min-h-screen text-[#E2E8F0]">
      <Sidebar />
      <div
        className={cn(
          "flex min-h-screen flex-col transition-[padding-left] duration-200 ease-out",
          sidebarCollapsed ? "pl-[68px]" : "pl-[244px]"
        )}
      >
        <Topbar />

        {/* Subtle Truthfulness & Backend Link Banner */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E5B84B]/15 bg-[#060A16]/60 px-4 py-1.5 text-[11px] text-[#94A3B8] backdrop-blur-xl lg:px-5">
          <div className="flex items-center gap-2">
            <span
              className={cn(
                "h-1.5 w-1.5 rounded-full",
                dataSource === "BACKEND_API" ? "bg-[#22C55E]" : "bg-[#38BDF8]"
              )}
            />
            <span>
              <strong className="font-medium text-[#E2E8F0]">
                {dataSource === "BACKEND_API"
                  ? "Live FastAPI Backend Connected:"
                  : "Demonstration Mode (Simulated Telemetry):"}
              </strong>{" "}
              Predicted spread envelopes are planning hypotheses, not verified
              burned perimeters. Evacuation decisions require Civil Protection
              authorization.
            </span>
          </div>

          <div className="flex items-center gap-2">
            {backendReachable && backendIncidentCount === 0 && (
              <button
                type="button"
                disabled={isLoading}
                onClick={() => void seedBackendScenario()}
                className="rounded-md border border-[#7DD3FC]/30 bg-[#38BDF8]/15 px-2.5 py-0.5 font-mono text-[10px] font-medium text-[#38BDF8] hover:bg-[#38BDF8]/25 disabled:opacity-50"
              >
                {isLoading ? "Seeding..." : "Seed Backend SQLite DB"}
              </button>
            )}
            <span className="font-mono text-[10px] text-[#64748B]">
              {dataSource === "BACKEND_API"
                ? `SQLITE: ${backendIncidentCount} INCIDENTS`
                : "MODEL: Eclipsa-Rothermel-ANIS v2.4"}
            </span>
          </div>
        </div>

        {errorMsg && (
          <div className="mx-4 mt-3 flex items-center justify-between rounded-lg border border-[#EF4444]/35 bg-[#EF4444]/12 px-3.5 py-2 text-[12px] text-[#FCA5A5] backdrop-blur-md lg:mx-5">
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0 text-[#EF4444]" />
              <span>{errorMsg}</span>
            </div>
            <button
              type="button"
              onClick={() => void refreshTelemetry()}
              className="cosmic-well inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-[#E2E8F0]"
            >
              <RefreshCw className="h-3 w-3" />
              Retry
            </button>
          </div>
        )}

        <main className="flex-1 p-4 lg:p-5">{children}</main>
      </div>

      <IncidentDrawer />
      <ConfirmationDialog />
    </div>
  );
}
