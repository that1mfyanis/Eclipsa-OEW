"use client";

import React, { useState } from "react";
import {
  Bell,
  CheckCheck,
  ChevronDown,
  ChevronRight,
  Clock,
  Globe2,
  Radio,
  RefreshCw,
  Shield,
  UserCheck,
} from "lucide-react";
import { cn, formatUtcTime, getThreatColor } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";
import { NAV_ITEMS } from "./Sidebar";
import type { RegionId } from "@/types/wildfire";

export function Topbar() {
  const {
    activeSection,
    setActiveSection,
    selectedRegionId,
    setSelectedRegionId,
    regions,
    connectionStatus,
    dataSource,
    lastSyncAt,
    isLoading,
    refreshTelemetry,
    alerts,
    unreadAlertsCount,
    acknowledgeAlert,
    acknowledgeAllAlerts,
    focusIncidentOnMap,
  } = useCommandStore();

  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);

  const currentNav =
    NAV_ITEMS.find((item) => item.id === activeSection) ?? NAV_ITEMS[0];
  const currentRegion =
    regions.find((r) => r.id === selectedRegionId) ?? regions[0];

  const statusBadge =
    connectionStatus === "LIVE"
      ? {
          label: "LIVE",
          dot: "bg-[#22C55E]",
          text: "text-[#4ADE80]",
          border: "border-[#22C55E]/30",
          bg: "bg-[#22C55E]/10",
        }
      : connectionStatus === "DELAYED"
        ? {
            label: "DELAYED",
            dot: "bg-[#F59E0B]",
            text: "text-[#FCD34D]",
            border: "border-[#F59E0B]/30",
            bg: "bg-[#F59E0B]/10",
          }
        : {
            label: "OFFLINE",
            dot: "bg-[#EF4444]",
            text: "text-[#FCA5A5]",
            border: "border-[#EF4444]/30",
            bg: "bg-[#EF4444]/10",
          };

  return (
    <header className="cosmic-nav sticky top-0 z-20 flex h-14 items-center justify-between gap-4 border-b px-4 lg:px-5">
      {/* Left: Page Title & Breadcrumb */}
      <div className="flex min-w-0 items-center gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wider text-[#64748B]">
            <span>ForestGuard</span>
            <ChevronRight className="h-3 w-3" />
            <span>Northern Algeria</span>
            <ChevronRight className="h-3 w-3" />
            <span className="text-[#94A3B8]">{currentNav.label}</span>
          </div>
          <div className="flex items-center gap-2">
            <h1 className="font-display truncate text-[15px] font-medium text-[#E2E8F0]">
              {currentNav.label}
            </h1>
            {dataSource === "BACKEND_API" ? (
              <span
                title="Connected to live Eclipsa P2/P3 FastAPI backend"
                className="hidden sm:inline-flex items-center rounded-md border border-[#22C55E]/35 bg-[#22C55E]/12 px-1.5 py-0.5 font-mono text-[10px] font-medium tracking-wide text-[#4ADE80]"
              >
                BACKEND LINKED
              </span>
            ) : (
              <span
                title="Demonstration dataset active. Simulated fire boundaries are planning hypotheses, not verified burned areas."
                className="hidden sm:inline-flex items-center rounded-md border border-[#7DD3FC]/25 bg-[#38BDF8]/10 px-1.5 py-0.5 font-mono text-[10px] font-medium tracking-wide text-[#38BDF8]"
              >
                SIMULATED FEED
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Right: Region Selector, Telemetry Status, Sync Time, Notifications, Profile */}
      <div className="flex items-center gap-2.5">
        {/* Geographic Region Selector */}
        <div className="cosmic-well hidden md:flex items-center gap-1.5 rounded-lg px-2.5 py-1.5">
          <Globe2 className="h-3.5 w-3.5 text-[#38BDF8]" />
          <label htmlFor="region-select" className="sr-only">
            Select Geographic Region
          </label>
          <select
            id="region-select"
            value={selectedRegionId}
            onChange={(e) => setSelectedRegionId(e.target.value as RegionId)}
            className="cursor-pointer bg-transparent text-[12px] font-medium text-[#E2E8F0] focus:outline-none"
          >
            {regions.map((reg) => (
              <option
                key={reg.id}
                value={reg.id}
                className="bg-[#080D1B] text-[#E2E8F0]"
              >
                {reg.name}
              </option>
            ))}
          </select>
        </div>

        {/* Live Status Pill */}
        <div
          className={cn(
            "flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 font-mono text-[11px] font-medium",
            statusBadge.border,
            statusBadge.bg,
            statusBadge.text
          )}
          title={`Operational Region: ${currentRegion.name}`}
        >
          <Radio className="h-3 w-3" />
          <span className={cn("h-1.5 w-1.5 rounded-full", statusBadge.dot)} />
          <span>{statusBadge.label}</span>
        </div>

        {/* Last Synchronization Timestamp */}
        <button
          type="button"
          onClick={() => void refreshTelemetry()}
          title="Synchronize telemetry feeds"
          className="cosmic-well cosmic-hover hidden xl:flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-mono text-[11px] text-[#94A3B8] hover:text-[#E2E8F0]"
        >
          <Clock className="h-3 w-3 text-[#64748B]" />
          <span className="tabular-nums">Sync {formatUtcTime(lastSyncAt)}</span>
          <RefreshCw
            className={cn(
              "h-3 w-3 text-[#64748B]",
              isLoading && "animate-spin text-[#38BDF8]"
            )}
          />
        </button>

        {/* Notifications Dropdown */}
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setNotifOpen((o) => !o);
              setProfileOpen(false);
            }}
            aria-label="Open notifications"
            className="cosmic-well cosmic-hover relative flex h-8 w-8 items-center justify-center rounded-lg text-[#94A3B8] hover:text-[#E2E8F0]"
          >
            <Bell className="h-4 w-4" />
            {unreadAlertsCount > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded bg-[#EF4444] px-1 font-mono text-[10px] font-semibold text-white tabular-nums">
                {unreadAlertsCount}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="cosmic-glass-elevated absolute right-0 z-50 mt-2 w-[360px] rounded-xl">
              <div className="flex items-center justify-between border-b border-[#94A3B8]/13 px-3.5 py-2.5">
                <div>
                  <h2 className="font-display text-[12px] font-medium text-[#E2E8F0]">
                    Command Notifications
                  </h2>
                  <p className="text-[11px] text-[#94A3B8]">
                    {unreadAlertsCount} unacknowledged operational alerts
                  </p>
                </div>
                {unreadAlertsCount > 0 && (
                  <button
                    type="button"
                    onClick={acknowledgeAllAlerts}
                    className="cosmic-well inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] text-[#94A3B8] hover:text-[#E2E8F0]"
                  >
                    <CheckCheck className="h-3 w-3 text-[#38BDF8]" />
                    Ack all
                  </button>
                )}
              </div>

              <div className="max-h-[320px] divide-y divide-[#94A3B8]/10 overflow-y-auto">
                {alerts.slice(0, 6).map((alert) => {
                  const sev = getThreatColor(alert.severity);
                  return (
                    <div
                      key={alert.id}
                      className={cn(
                        "p-3 transition-colors hover:bg-[#1E2D4B]/35",
                        !alert.acknowledged && "bg-[#1E2D4B]/20"
                      )}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span
                          className={cn(
                            "inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 font-mono text-[10px] font-medium",
                            sev.bg,
                            sev.border,
                            sev.text
                          )}
                        >
                          {alert.severity}
                        </span>
                        <span className="font-mono text-[10px] text-[#64748B] tabular-nums">
                          {formatUtcTime(alert.timestamp)}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setActiveSection("overview");
                          focusIncidentOnMap(alert.incidentId, true);
                          setNotifOpen(false);
                        }}
                        className="mt-1.5 block text-left text-[12px] font-medium text-[#E2E8F0] hover:text-[#38BDF8]"
                      >
                        {alert.title}
                      </button>
                      <p className="mt-0.5 text-[11px] leading-relaxed text-[#94A3B8]">
                        {alert.description}
                      </p>
                      <div className="mt-2 flex items-center justify-between">
                        <span className="font-mono text-[10px] text-[#64748B]">
                          {alert.incidentId}
                        </span>
                        {!alert.acknowledged ? (
                          <button
                            type="button"
                            onClick={() => acknowledgeAlert(alert.id)}
                            className="text-[11px] font-medium text-[#38BDF8] hover:underline"
                          >
                            Acknowledge
                          </button>
                        ) : (
                          <span className="text-[10px] text-[#64748B]">
                            Ack by {alert.acknowledgedBy ?? "Operator"}
                          </span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Operator Profile Menu */}
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setProfileOpen((o) => !o);
              setNotifOpen(false);
            }}
            className="cosmic-well cosmic-hover flex items-center gap-2 rounded-lg px-2.5 py-1 text-[12px] text-[#E2E8F0]"
          >
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#38BDF8]/15 font-mono text-[10px] font-medium text-[#38BDF8]">
              KM
            </span>
            <span className="hidden sm:inline font-medium">Cmdr. Mansouri</span>
            <ChevronDown className="h-3.5 w-3.5 text-[#64748B]" />
          </button>

          {profileOpen && (
            <div className="cosmic-glass-elevated absolute right-0 z-50 mt-2 w-60 rounded-xl p-2">
              <div className="border-b border-[#94A3B8]/13 px-2.5 py-2">
                <p className="font-display text-[12px] font-medium text-[#E2E8F0]">
                  Cmdr. Karim Mansouri
                </p>
                <p className="text-[11px] text-[#94A3B8]">
                  National Wildfire Watch Officer
                </p>
                <p className="mt-1 font-mono text-[10px] text-[#38BDF8]">
                  CLEARANCE: DGF-OP-ALPHA
                </p>
              </div>
              <div className="mt-1.5 space-y-0.5 text-[12px]">
                <button
                  type="button"
                  onClick={() => {
                    setActiveSection("settings");
                    setProfileOpen(false);
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-[#94A3B8] hover:bg-[#1E2D4B]/45 hover:text-[#E2E8F0]"
                >
                  <Shield className="h-3.5 w-3.5" />
                  Thresholds & System Config
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setActiveSection("reports");
                    setProfileOpen(false);
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-[#94A3B8] hover:bg-[#1E2D4B]/45 hover:text-[#E2E8F0]"
                >
                  <UserCheck className="h-3.5 w-3.5" />
                  Shift Handover Log
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
