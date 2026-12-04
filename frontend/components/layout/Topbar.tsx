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
          text: "text-[#22C55E]",
          border: "border-[#22C55E]/35",
          bg: "bg-[#22C55E]/10",
        }
      : connectionStatus === "DELAYED"
        ? {
            label: "DELAYED",
            dot: "bg-[#F59E0B]",
            text: "text-[#F59E0B]",
            border: "border-[#F59E0B]/35",
            bg: "bg-[#F59E0B]/10",
          }
        : {
            label: "OFFLINE",
            dot: "bg-[#EF4444]",
            text: "text-[#EF4444]",
            border: "border-[#EF4444]/35",
            bg: "bg-[#EF4444]/10",
          };

  return (
    <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-4 border-b border-[#253347] bg-[#0B111B]/95 px-4 backdrop-blur-sm lg:px-5">
      {/* Left: Page Title & Breadcrumb */}
      <div className="flex min-w-0 items-center gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 text-[11px] text-[#94A3B8]">
            <span>ForestGuard</span>
            <ChevronRight className="h-3 w-3 text-[#64748B]" />
            <span>Northern Algeria</span>
            <ChevronRight className="h-3 w-3 text-[#64748B]" />
            <span className="text-[#F1F5F9]">{currentNav.label}</span>
          </div>
          <div className="flex items-center gap-2">
            <h1 className="truncate text-[15px] font-semibold tracking-tight text-[#F1F5F9]">
              {currentNav.label}
            </h1>
            {dataSource === "BACKEND_API" ? (
              <span
                title="Connected to live Eclipsa P2/P3 FastAPI backend"
                className="hidden sm:inline-flex items-center rounded border border-[#22C55E]/35 bg-[#22C55E]/10 px-1.5 py-0.5 font-mono text-[10px] font-medium tracking-wide text-[#22C55E]"
              >
                BACKEND LINKED
              </span>
            ) : (
              <span
                title="Demonstration dataset active. Simulated fire boundaries are planning hypotheses, not verified burned areas."
                className="hidden sm:inline-flex items-center rounded border border-[#38BDF8]/35 bg-[#38BDF8]/10 px-1.5 py-0.5 font-mono text-[10px] font-medium tracking-wide text-[#38BDF8]"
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
        <div className="hidden md:flex items-center gap-1.5 rounded-md border border-[#253347] bg-[#101925] px-2.5 py-1.5">
          <Globe2 className="h-3.5 w-3.5 text-[#38BDF8]" />
          <label htmlFor="region-select" className="sr-only">
            Select Geographic Region
          </label>
          <select
            id="region-select"
            value={selectedRegionId}
            onChange={(e) => setSelectedRegionId(e.target.value as RegionId)}
            className="bg-transparent text-[12px] font-medium text-[#F1F5F9] focus:outline-none cursor-pointer"
          >
            {regions.map((reg) => (
              <option
                key={reg.id}
                value={reg.id}
                className="bg-[#101925] text-[#F1F5F9]"
              >
                {reg.name}
              </option>
            ))}
          </select>
        </div>

        {/* Live Status Pill */}
        <div
          className={cn(
            "flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 font-mono text-[11px] font-semibold",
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
          className="hidden xl:flex items-center gap-1.5 rounded-md border border-[#253347] bg-[#101925] px-2.5 py-1.5 font-mono text-[11px] text-[#94A3B8] transition-colors hover:border-[#38BDF8]/40 hover:text-[#F1F5F9]"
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
            className="relative flex h-8 w-8 items-center justify-center rounded-md border border-[#253347] bg-[#101925] text-[#94A3B8] transition-colors hover:border-[#38BDF8]/40 hover:text-[#F1F5F9]"
          >
            <Bell className="h-4 w-4" />
            {unreadAlertsCount > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded bg-[#EF4444] px-1 font-mono text-[10px] font-semibold text-white tabular-nums">
                {unreadAlertsCount}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="absolute right-0 mt-2 w-[360px] rounded-lg border border-[#253347] bg-[#101925] shadow-2xl z-50">
              <div className="flex items-center justify-between border-b border-[#253347] px-3.5 py-2.5">
                <div>
                  <h2 className="text-[12px] font-semibold text-[#F1F5F9]">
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
                    className="inline-flex items-center gap-1 rounded border border-[#253347] bg-[#141F2D] px-2 py-1 text-[11px] text-[#94A3B8] hover:text-[#F1F5F9]"
                  >
                    <CheckCheck className="h-3 w-3 text-[#22C55E]" />
                    Ack all
                  </button>
                )}
              </div>

              <div className="max-h-[320px] divide-y divide-[#253347]/70 overflow-y-auto">
                {alerts.slice(0, 6).map((alert) => {
                  const sev = getThreatColor(alert.severity);
                  return (
                    <div
                      key={alert.id}
                      className={cn(
                        "p-3 transition-colors hover:bg-[#141F2D]",
                        !alert.acknowledged && "bg-[#141F2D]/50"
                      )}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span
                          className={cn(
                            "inline-flex items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold",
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
                        className="mt-1.5 block text-left text-[12px] font-medium text-[#F1F5F9] hover:text-[#38BDF8]"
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
                            className="text-[11px] font-medium text-[#22C55E] hover:underline"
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
            className="flex items-center gap-2 rounded-md border border-[#253347] bg-[#101925] px-2.5 py-1 text-[12px] text-[#F1F5F9] transition-colors hover:border-[#38BDF8]/40"
          >
            <span className="flex h-6 w-6 items-center justify-center rounded bg-[#22C55E]/15 font-mono text-[10px] font-semibold text-[#22C55E]">
              KM
            </span>
            <span className="hidden sm:inline font-medium">Cmdr. Mansouri</span>
            <ChevronDown className="h-3.5 w-3.5 text-[#64748B]" />
          </button>

          {profileOpen && (
            <div className="absolute right-0 mt-2 w-60 rounded-lg border border-[#253347] bg-[#101925] p-2 shadow-2xl z-50">
              <div className="border-b border-[#253347] px-2.5 py-2">
                <p className="text-[12px] font-semibold text-[#F1F5F9]">
                  Cmdr. Karim Mansouri
                </p>
                <p className="text-[11px] text-[#94A3B8]">
                  National Wildfire Watch Officer
                </p>
                <p className="mt-1 font-mono text-[10px] text-[#22C55E]">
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
                  className="flex w-full items-center gap-2 rounded px-2.5 py-1.5 text-left text-[#94A3B8] hover:bg-[#141F2D] hover:text-[#F1F5F9]"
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
                  className="flex w-full items-center gap-2 rounded px-2.5 py-1.5 text-left text-[#94A3B8] hover:bg-[#141F2D] hover:text-[#F1F5F9]"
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
