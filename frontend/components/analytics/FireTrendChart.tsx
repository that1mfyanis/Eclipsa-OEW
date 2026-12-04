"use client";

import React from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { HistoricalMonthlyStat } from "@/types/wildfire";

interface FireTrendChartProps {
  data: HistoricalMonthlyStat[];
}

export function FireTrendChart({ data }: FireTrendChartProps) {
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      {/* Monthly & Seasonal Fire Activity */}
      <section className="rounded-lg border border-[#253347] bg-[#101925] p-4">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="text-[13px] font-semibold text-[#F1F5F9]">
              Seasonal Wildfire Activity (Monthly Incidents)
            </h3>
            <p className="text-[11px] text-[#94A3B8]">
              2026 simulated operational baseline vs 2025 seasonal reference
            </p>
          </div>
          <span className="rounded border border-[#253347] bg-[#0B111B] px-2 py-0.5 font-mono text-[10px] text-[#94A3B8]">
            JAN–DEC
          </span>
        </div>

        <div className="h-[260px]">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={data}
              margin={{ top: 10, right: 10, left: -15, bottom: 0 }}
            >
              <defs>
                <linearGradient id="fg2026" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#EF4444" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#EF4444" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="fg2025" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#38BDF8" stopOpacity={0.25} />
                  <stop offset="95%" stopColor="#38BDF8" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#253347" strokeDasharray="3 3" vertical={false} />
              <XAxis
                dataKey="month"
                tick={{ fill: "#94A3B8", fontSize: 11 }}
                axisLine={{ stroke: "#253347" }}
                tickLine={false}
              />
              <YAxis
                tick={{ fill: "#94A3B8", fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0B111B",
                  borderColor: "#253347",
                  borderRadius: "6px",
                  fontSize: "11px",
                  color: "#F1F5F9",
                }}
              />
              <Area
                type="monotone"
                dataKey="incidents2026Sim"
                name="2026 (Simulated)"
                stroke="#EF4444"
                strokeWidth={2}
                fill="url(#fg2026)"
              />
              <Area
                type="monotone"
                dataKey="incidents2025"
                name="2025 Reference"
                stroke="#38BDF8"
                strokeWidth={1.8}
                fill="url(#fg2025)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </section>

      {/* Burned Area vs Environmental Conditions */}
      <section className="rounded-lg border border-[#253347] bg-[#101925] p-4">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="text-[13px] font-semibold text-[#F1F5F9]">
              Burned Area vs Peak Temperature & Humidity
            </h3>
            <p className="text-[11px] text-[#94A3B8]">
              Environmental correlation across Northern Algeria summer peaks
            </p>
          </div>
          <span className="rounded border border-[#253347] bg-[#0B111B] px-2 py-0.5 font-mono text-[10px] text-[#F59E0B]">
            HA / °C / %RH
          </span>
        </div>

        <div className="h-[260px]">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart
              data={data}
              margin={{ top: 10, right: 10, left: -10, bottom: 0 }}
            >
              <CartesianGrid stroke="#253347" strokeDasharray="3 3" vertical={false} />
              <XAxis
                dataKey="month"
                tick={{ fill: "#94A3B8", fontSize: 11 }}
                axisLine={{ stroke: "#253347" }}
                tickLine={false}
              />
              <YAxis
                yAxisId="left"
                tick={{ fill: "#94A3B8", fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                yAxisId="right"
                orientation="right"
                tick={{ fill: "#94A3B8", fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0B111B",
                  borderColor: "#253347",
                  borderRadius: "6px",
                  fontSize: "11px",
                  color: "#F1F5F9",
                }}
              />
              <Area
                yAxisId="left"
                type="monotone"
                dataKey="burnedAreaHa"
                name="Verified/Ref Burned (ha)"
                fill="#F59E0B"
                fillOpacity={0.18}
                stroke="#F59E0B"
                strokeWidth={1.8}
              />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="avgTempC"
                name="Mean Max Temp (°C)"
                stroke="#EF4444"
                strokeWidth={2}
                dot={false}
              />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="avgHumidityPct"
                name="Mean Min RH (%)"
                stroke="#22C55E"
                strokeWidth={1.8}
                dot={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </section>
    </div>
  );
}
