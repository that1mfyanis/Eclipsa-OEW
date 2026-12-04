"use client";

import React from "react";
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
        "fixed inset-y-0 left-0 z-30 flex flex-col border-r border-[#253347] bg-[#0B111B] transition-[width] duration-200 ease-out",
        sidebarCollapsed ? "w-[68px]" : "w-[244px]"
      )}
    >
      {/* Brand Header */}
      <div className="flex h-14 items-center justify-between border-b border-[#253347] px-3.5">
        <button
          type="button"
          onClick={() => setActiveSection("overview")}
          className="flex items-center gap-2.5 text-left focus:outline-none"
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-[#22C55E]/40 bg-[#22C55E]/10 text-[#22C55E]">
            <MapPin className="h-4 w-4" />
          </div>
          {!sidebarCollapsed && (
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <span className="text-[13px] font-semibold tracking-[0.12em] text-[#F1F5F9]">
                  FORESTGUARD
                </span>
              </div>
              <p className="truncate text-[10px] font-medium tracking-wider text-[#94A3B8]">
                ALGERIA WILDFIRE EOC
              </p>
            </div>
          )}
        </button>
      </div>

      {/* Navigation List */}
      <nav className="flex-1 space-y-0.5 overflow-y-auto px-2.5 py-3">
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
                "group relative flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-[13px] font-medium transition-colors",
                isActive
                  ? "bg-[#141F2D] text-[#F1F5F9] border border-[#253347]"
                  : "border border-transparent text-[#94A3B8] hover:bg-[#101925] hover:text-[#F1F5F9]"
              )}
            >
              {isActive && (
                <span className="absolute left-0 top-1.5 bottom-1.5 w-[2px] rounded-r bg-[#22C55E]" />
              )}
              <Icon
                className={cn(
                  "h-4 w-4 shrink-0",
                  isActive
                    ? "text-[#22C55E]"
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
                        "rounded px-1.5 py-0.5 font-mono text-[10px] tabular-nums",
                        item.id === "incidents"
                          ? "bg-[#EF4444]/15 text-[#EF4444] border border-[#EF4444]/30"
                          : "bg-[#F59E0B]/15 text-[#F59E0B] border border-[#F59E0B]/30"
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
      <div className="border-t border-[#253347] p-2.5 space-y-2">
        {!sidebarCollapsed ? (
          <div className="rounded-md border border-[#253347] bg-[#101925] p-2.5">
            <div className="flex items-center justify-between text-[11px]">
              <span className="text-[#94A3B8]">Watch Status</span>
              <span className="inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold text-[#22C55E]">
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
              <Activity className="h-3.5 w-3.5 text-[#38BDF8]" />
              <span className="truncate">Tell Atlas Sector Armed</span>
            </div>
          </div>
        ) : (
          <div
            className="flex justify-center py-1"
            title="Watch Status: Shift Alpha Active"
          >
            <span className="h-2 w-2 rounded-full bg-[#22C55E]" />
          </div>
        )}

        <div className="flex items-center justify-between gap-2 rounded-md border border-[#253347]/70 bg-[#101925]/60 px-2.5 py-2">
          <div className="flex min-w-0 items-center gap-2">
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-[#38BDF8]/35 bg-[#38BDF8]/10 font-mono text-[11px] font-semibold text-[#38BDF8]">
              KM
            </div>
            {!sidebarCollapsed && (
              <div className="min-w-0">
                <p className="truncate text-[12px] font-medium text-[#F1F5F9]">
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
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded border border-[#253347] bg-[#141F2D] text-[#94A3B8] transition-colors hover:border-[#38BDF8]/40 hover:text-[#F1F5F9]"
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
