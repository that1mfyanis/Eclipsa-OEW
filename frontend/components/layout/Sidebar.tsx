"use client";

import React from "react";
import Link from "next/link";
import {
  Activity,
  BarChart3,
  ChevronLeft,
  ChevronRight,
  CloudSun,
  FileText,
  Flame,
  LayoutDashboard,
  MapPin,
  Radar,
  Settings,
  ShieldAlert,
  Trees,
  Wind,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";
import type { NavSection } from "@/types/wildfire";

interface NavItem {
  id: NavSection;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
}

export const NAV_ITEMS: NavItem[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "live-monitoring", label: "Live Monitoring", icon: Radar },
  { id: "incidents", label: "Fire Incidents", icon: Flame },
  { id: "spread-prediction", label: "Spread Prediction", icon: Wind },
  { id: "threat-assessment", label: "Threat Assessment", icon: ShieldAlert },
  { id: "protected-areas", label: "Protected Areas", icon: Trees },
  { id: "weather", label: "Weather Intelligence", icon: CloudSun },
  { id: "analytics", label: "Historical Analytics", icon: BarChart3 },
  { id: "reports", label: "Reports", icon: FileText },
  { id: "settings", label: "Settings", icon: Settings },
];

export function Sidebar() {
  const {
    activeSection,
    setActiveSection,
    sidebarCollapsed,
    setSidebarCollapsed,
    incidents,
    unreadAlertsCount,
    connectionStatus,
  } = useCommandStore();

  const activeFireCount = incidents.filter(
    (i) => i.status !== "CONTAINED"
  ).length;

  return (
    <aside
      aria-label="Primary Navigation"
      className={cn(
        "cosmic-nav fixed inset-y-0 left-0 z-30 flex flex-col border-r transition-[width] duration-200 ease-out",
        sidebarCollapsed ? "w-[68px]" : "w-[244px]"
      )}
    >
      {/* Brand Header */}
      <div className="flex h-14 items-center justify-between border-b border-[#94A3B8]/13 px-3.5">
        <Link
          href="/"
          className="flex items-center gap-2.5 text-left focus:outline-none"
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#E5B84B]/40 bg-[#0D1426]/65 text-[#F6D583] shadow-[inset_0_1px_0_rgba(246,213,131,0.18),0_0_14px_rgba(229,184,75,0.12)]">
            <MapPin className="h-4 w-4" />
          </div>
          {!sidebarCollapsed && (
            <div className="min-w-0">
              <span className="font-display block text-[13px] font-semibold tracking-[0.12em] text-[#E2E8F0]">
                M7ARI9
              </span>
              <p className="truncate font-mono text-[9px] uppercase tracking-[0.14em] text-[#64748B]">
                ORBITAL EARLY WARNING
              </p>
            </div>
          )}
        </Link>
      </div>

      {/* Navigation List */}
      <nav className="flex-1 space-y-0.5 overflow-y-auto px-2.5 py-3">
        <Link
          href="/cockpit"
          className="mb-2.5 flex items-center justify-between rounded-lg border border-[#E5B84B]/25 bg-[#E5B84B]/10 px-2.5 py-2 text-[12px] font-medium text-[#F6D583] transition-colors hover:border-[#F6D583]/45 hover:bg-[#E5B84B]/15"
        >
          <span className="flex items-center gap-2">
            <Radar className="h-4 w-4 shrink-0" />
            {!sidebarCollapsed && <span>Cockpit M7ARI9</span>}
          </span>
          {!sidebarCollapsed && (
            <span className="font-mono text-[10px] text-[#F6D583]">LIVE</span>
          )}
        </Link>

        <Link
          href="/intelligence"
          className="mb-2.5 flex items-center justify-between rounded-lg border border-[#38BDF8]/25 bg-[#38BDF8]/10 px-2.5 py-2 text-[12px] font-medium text-[#7DD3FC] transition-colors hover:border-[#7DD3FC]/45 hover:bg-[#38BDF8]/15"
        >
          <span className="flex items-center gap-2">
            <Activity className="h-4 w-4 shrink-0" />
            {!sidebarCollapsed && <span>Lifecycle Intelligence</span>}
          </span>
          {!sidebarCollapsed && (
            <span className="font-mono text-[10px] text-[#7DD3FC]">5 AI</span>
          )}
        </Link>

        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeSection === item.id;
          const count =
            item.id === "incidents"
              ? activeFireCount
              : item.id === "threat-assessment" && unreadAlertsCount > 0
                ? unreadAlertsCount
                : null;

          return (
            <button
              key={item.id}
              type="button"
              title={sidebarCollapsed ? item.label : undefined}
              onClick={() => setActiveSection(item.id)}
              className={cn(
                "group relative flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors",
                isActive
                  ? "border border-[#E5B84B]/20 bg-[#E5B84B]/10 text-[#F8FAFC]"
                  : "border border-transparent text-[#94A3B8] hover:bg-[#1E2D4B]/35 hover:text-[#E2E8F0]"
              )}
            >
              {isActive && (
                <span className="absolute left-0 top-1.5 bottom-1.5 w-[2px] rounded-r bg-[#E5B84B]" />
              )}
              <Icon
                className={cn(
                  "h-4 w-4 shrink-0",
                  isActive
                    ? "text-[#F6D583]"
                    : "text-[#64748B] group-hover:text-[#94A3B8]"
                )}
              />
              {!sidebarCollapsed && (
                <>
                  <span className="flex-1 truncate text-left">
                    {item.label}
                  </span>
                  {count !== null && (
                    <span
                      className={cn(
                        "rounded-md border px-1.5 py-0.5 font-mono text-[10px] tabular-nums",
                        item.id === "incidents"
                          ? "border-[#EF4444]/35 bg-[#EF4444]/15 text-[#FCA5A5]"
                          : "border-[#F59E0B]/35 bg-[#F59E0B]/15 text-[#FCD34D]"
                      )}
                    >
                      {count}
                    </span>
                  )}
                </>
              )}
            </button>
          );
        })}
      </nav>

      {/* Operational Status + Operator Profile + Collapse */}
      <div className="space-y-2 border-t border-[#94A3B8]/13 p-2.5">
        {!sidebarCollapsed ? (
          <div className="cosmic-well rounded-lg p-2.5">
            <div className="flex items-center justify-between text-[11px]">
              <span className="text-[#94A3B8]">Watch Status</span>
              <span className="inline-flex items-center gap-1.5 font-mono text-[10px] font-medium text-[#38BDF8]">
                <span
                  className={cn(
                    "h-1.5 w-1.5 rounded-full",
                    connectionStatus === "LIVE"
                      ? "bg-[#22C55E]"
                      : connectionStatus === "DELAYED"
                        ? "bg-[#F59E0B]"
                        : "bg-[#EF4444]"
                  )}
                />
                SHIFT ALPHA
              </span>
            </div>
            <div className="mt-1.5 flex items-center gap-1.5 text-[11px] text-[#94A3B8]">
              <Activity className="h-3.5 w-3.5 text-[#818CF8]" />
              <span className="truncate">Tell Atlas Sector Armed</span>
            </div>
          </div>
        ) : (
          <div
            className="flex justify-center py-1"
            title="Watch Status: Shift Alpha Active"
          >
            <span className="h-2 w-2 rounded-full bg-[#38BDF8]" />
          </div>
        )}

        <div className="cosmic-well flex items-center justify-between gap-2 rounded-lg px-2.5 py-2">
          <div className="flex min-w-0 items-center gap-2">
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-[#7DD3FC]/25 bg-[#38BDF8]/12 font-mono text-[11px] font-medium text-[#38BDF8]">
              KM
            </div>
            {!sidebarCollapsed && (
              <div className="min-w-0">
                <p className="truncate text-[12px] font-medium text-[#E2E8F0]">
                  Cmdr. K. Mansouri
                </p>
                <p className="truncate text-[10px] text-[#94A3B8]">
                  DGF Duty Officer • Algiers
                </p>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
            aria-label={
              sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"
            }
            title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-[#94A3B8]/15 bg-[#080D1B]/70 text-[#94A3B8] transition-colors hover:border-[#7DD3FC]/35 hover:text-[#E2E8F0]"
          >
            {sidebarCollapsed ? (
              <ChevronRight className="h-3.5 w-3.5" />
            ) : (
              <ChevronLeft className="h-3.5 w-3.5" />
            )}
          </button>
        </div>
      </div>
    </aside>
  );
}
