"use client";

import React, { useMemo, useState } from "react";
import { Calendar, Download } from "lucide-react";
import { FireTrendChart } from "@/components/analytics/FireTrendChart";
import { RegionalAnalytics } from "@/components/analytics/RegionalAnalytics";
import { useCommandStore } from "@/store/useCommandStore";

export function HistoricalAnalyticsView() {
  const { historicalMonthly, regionalComparison } = useCommandStore();
  const [seasonRange, setSeasonRange] = useState<"FULL_YEAR" | "PEAK_SUMMER">(
    "FULL_YEAR"
  );

  const visibleMonthly = useMemo(() => {
    if (seasonRange === "PEAK_SUMMER") {
      return historicalMonthly.slice(4, 10); // May - Oct
    }
    return historicalMonthly;
  }, [historicalMonthly, seasonRange]);

  const totals = useMemo(() => {
    const inc = visibleMonthly.reduce((s, r) => s + r.incidents2026Sim, 0);
    const burned = visibleMonthly.reduce((s, r) => s + r.burnedAreaHa, 0);
    const peakWind = Math.max(...visibleMonthly.map((r) => r.avgWindKmh));
    return { inc, burned, peakWind };
  }, [visibleMonthly]);

  const handleExportCsv = () => {
    const header = "month,incidents_2026_sim,incidents_2025,burned_ha,avg_temp_c,avg_wind_kmh,avg_rh_pct\n";
    const rows = visibleMonthly
      .map(
        (r) =>
          `${r.month},${r.incidents2026Sim},${r.incidents2025},${r.burnedAreaHa},${r.avgTempC},${r.avgWindKmh},${r.avgHumidityPct}`
      )
      .join("\n");
    const blob = new Blob([header + rows], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `forestguard-algeria-analytics-${seasonRange.toLowerCase()}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4">
      {/* Header & Time Range Selector */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#253347] bg-[#101925] p-3.5">
        <div>
          <h2 className="text-[14px] font-semibold text-[#F1F5F9]">
            Historical Wildfire & Environmental Analytics — Northern Algeria
          </h2>
          <p className="text-[11px] text-[#94A3B8]">
            Simulated demonstration baseline combined with seasonal Tell Atlas
            climate benchmarks
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex items-center gap-1 rounded-md border border-[#253347] bg-[#0B111B] p-0.5">
            <Calendar className="ml-2 h-3.5 w-3.5 text-[#38BDF8]" />
            <button
              type="button"
              onClick={() => setSeasonRange("FULL_YEAR")}
              className={`rounded px-2.5 py-1 text-[11px] font-medium ${
                seasonRange === "FULL_YEAR"
                  ? "bg-[#141F2D] text-[#F1F5F9]"
                  : "text-[#94A3B8]"
              }`}
            >
              Full Year (12m)
            </button>
            <button
              type="button"
              onClick={() => setSeasonRange("PEAK_SUMMER")}
              className={`rounded px-2.5 py-1 text-[11px] font-medium ${
                seasonRange === "PEAK_SUMMER"
                  ? "bg-[#141F2D] text-[#F59E0B]"
                  : "text-[#94A3B8]"
              }`}
            >
              Peak Fire Season (May–Oct)
            </button>
          </div>

          <button
            type="button"
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#253347] bg-[#141F2D] px-3 py-1.5 text-[11px] font-medium text-[#F1F5F9] hover:border-[#38BDF8]/50"
          >
            <Download className="h-3.5 w-3.5 text-[#22C55E]" />
            Export CSV
          </button>
        </div>
      </div>

      {/* Summary Bar */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-lg border border-[#253347] bg-[#101925] p-3.5">
          <span className="text-[11px] text-[#94A3B8]">
            Period Incidents (Simulated)
          </span>
          <p className="mt-1 font-mono text-[20px] font-semibold text-[#F1F5F9] tabular-nums">
            {totals.inc}
          </p>
        </div>
        <div className="rounded-lg border border-[#253347] bg-[#101925] p-3.5">
          <span className="text-[11px] text-[#94A3B8]">
            Reference Burned Area
          </span>
          <p className="mt-1 font-mono text-[20px] font-semibold text-[#F59E0B] tabular-nums">
            {totals.burned.toLocaleString()} ha
          </p>
        </div>
        <div className="rounded-lg border border-[#253347] bg-[#101925] p-3.5">
          <span className="text-[11px] text-[#94A3B8]">
            Peak Mean Wind Speed
          </span>
          <p className="mt-1 font-mono text-[20px] font-semibold text-[#38BDF8] tabular-nums">
            {totals.peakWind} km/h
          </p>
        </div>
      </div>

      <FireTrendChart data={visibleMonthly} />
      <RegionalAnalytics data={regionalComparison} />
    </div>
  );
}
