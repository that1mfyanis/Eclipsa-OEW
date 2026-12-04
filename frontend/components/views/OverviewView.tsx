"use client";

import React, { useMemo } from "react";
import {
  AlertTriangle,
  Flame,
  Home,
  ShieldCheck,
  Trees,
} from "lucide-react";
import { StatCard } from "@/components/dashboard/StatCard";
import { IncidentList } from "@/components/dashboard/IncidentList";
import { WeatherPanel } from "@/components/dashboard/WeatherPanel";
import { ActivityFeed } from "@/components/dashboard/ActivityFeed";
import { FireMap } from "@/components/map/FireMap";
import { getRegionById } from "@/data/mockAlgeriaData";
import { cn } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";

export function OverviewView() {
  const {
    incidents,
    assets,
    forecasts,
    forecastScenario,
    selectedRegionId,
    layers,
    toggleLayer,
    setActiveSection,
    selectedIncident,
  } = useCommandStore();

  const regionIncidents = useMemo(() => {
    return selectedRegionId === "ALL_NORTH"
      ? incidents
      : incidents.filter((i) => i.regionId === selectedRegionId);
  }, [incidents, selectedRegionId]);

  const activeIncidents = regionIncidents.filter(
    (i) => i.status !== "CONTAINED"
  );
  const highRiskCount = activeIncidents.filter(
    (i) => i.priority === "HIGH" || i.priority === "CRITICAL"
  ).length;

  // Exposed forest area = observed active area + baseline +3h simulated delta
  const potentiallyExposedHa = useMemo(() => {
    return activeIncidents.reduce((sum, inc) => {
      const sim3h =
        forecasts[inc.id]?.[forecastScenario]?.horizons[3]?.predictedAreaHa ??
        inc.observedAreaHa;
      return sum + sim3h;
    }, 0);
  }, [activeIncidents, forecasts, forecastScenario]);

  const threatenedSettlementsCount = useMemo(() => {
    return assets.filter(
      (a) =>
        a.category === "SETTLEMENT" &&
        (selectedRegionId === "ALL_NORTH" || a.regionId === selectedRegionId) &&
        (a.threatLevel === "HIGH" ||
          a.threatLevel === "CRITICAL" ||
          a.threatLevel === "MODERATE")
    ).length;
  }, [assets, selectedRegionId]);

  const currentRegion = getRegionById(selectedRegionId);

  return (
    <div className="space-y-4">
      {/* 5 Compact Operational KPI Cards */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <StatCard
          label="Active Fire Incidents"
          value={activeIncidents.length}
          deltaText={`${regionIncidents.filter((i) => i.status === "CONFIRMED").length} confirmed`}
          sublabel={`${regionIncidents.filter((i) => i.status === "CONTAINED").length} contained in sector`}
          accent="red"
          icon={Flame}
          sparkline={[2, 3, 3, 4, 5, activeIncidents.length]}
        />
        <StatCard
          label="High-Risk Incidents"
          value={highRiskCount}
          deltaText="CRITICAL/HIGH"
          sublabel="Priority suppression & recon"
          accent="amber"
          icon={AlertTriangle}
          sparkline={[1, 1, 2, 2, 3, highRiskCount]}
        />
        <StatCard
          label="Forest Potentially Exposed"
          value={`${potentiallyExposedHa.toLocaleString()} ha`}
          deltaText="+3h model"
          sublabel="Simulated forecast envelope"
          accent="amber"
          icon={Trees}
          sparkline={[180, 290, 410, 560, 740, potentiallyExposedHa]}
        />
        <StatCard
          label="Threatened Settlements"
          value={threatenedSettlementsCount}
          deltaText="within 6h"
          sublabel="Advisories active (no auto-evac)"
          accent="blue"
          icon={Home}
          sparkline={[1, 2, 2, 3, 4, threatenedSettlementsCount]}
        />
        <StatCard
          label="Monitored Forest Coverage"
          value={`${(currentRegion.monitoredForestHa / 1000).toFixed(1)}k ha`}
          deltaText="VIIRS/MODIS"
          sublabel={currentRegion.wilaya}
          accent="green"
          icon={ShieldCheck}
          sparkline={[96, 97, 98, 98, 99, 100]}
        />
      </div>

      {/* Main Command Workspace: Large Map Centerpiece + Side Intelligence Panels */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        {/* Map Centerpiece (8 cols) */}
        <div className="space-y-3 xl:col-span-8">
          <div className="cosmic-glass flex flex-wrap items-center justify-between gap-2 rounded-xl px-3.5 py-2.5">
            <div className="flex flex-wrap items-center gap-2 text-[12px]">
              <span className="font-display font-medium text-[#E2E8F0]">
                Tactical Geospatial Situation Map
              </span>
              <span className="hidden sm:inline text-[#64748B]">•</span>
              <span className="font-mono text-[11px] text-[#94A3B8]">
                {selectedIncident
                  ? `Focused: ${selectedIncident.id} (${selectedIncident.wilaya})`
                  : currentRegion.name}
              </span>
            </div>

            {/* Quick Forecast Overlay Toggles */}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[11px] text-[#94A3B8]">
                Spread Overlays:
              </span>
              {(
                [
                  ["predicted1h", "+1h", "#F59E0B"],
                  ["predicted3h", "+3h", "#818CF8"],
                  ["predicted6h", "+6h", "#38BDF8"],
                ] as const
              ).map(([key, label, color]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => toggleLayer(key)}
                  className={cn(
                    "rounded-md border px-2 py-0.5 font-mono text-[11px] font-medium transition-colors",
                    layers[key]
                      ? "bg-[#1E2D4B]/60 text-[#E2E8F0]"
                      : "border-[#94A3B8]/13 bg-[#080D1B]/60 text-[#64748B]"
                  )}
                  style={
                    layers[key] ? { borderColor: color, color } : undefined
                  }
                >
                  {label}
                </button>
              ))}
              <button
                type="button"
                onClick={() => setActiveSection("spread-prediction")}
                className="ml-1 rounded-md border border-[#7DD3FC]/30 bg-[#38BDF8]/12 px-2.5 py-0.5 text-[11px] font-medium text-[#38BDF8] hover:bg-[#38BDF8]/20"
              >
                Spread Lab
              </button>
            </div>
          </div>

          <FireMap heightClass="h-[480px] lg:h-[580px]" />

          {/* Activity Feed below map on desktop */}
          <ActivityFeed />
        </div>

        {/* Right Side Intelligence Column (4 cols) */}
        <div className="flex flex-col gap-4 xl:col-span-4">
          <WeatherPanel />
          <div className="flex-1">
            <IncidentList />
          </div>
        </div>
      </div>
    </div>
  );
}
