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
      <section className="cosmic-glass rounded-xl p-4">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="font-display text-[13px] font-medium text-[#E2E8F0]">
              Seasonal Wildfire Activity (Monthly Incidents)
            </h3>
            <p className="text-[11px] text-[#94A3B8]">
              2026 simulated operational baseline vs 2025 seasonal reference
            </p>
          </div>
          <span className="cosmic-well rounded-md px-2 py-0.5 font-mono text-[10px] text-[#94A3B8]">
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
                  <stop offset="5%" stopColor="#A78BFA" stopOpacity={0.38} />
                  <stop offset="95%" stopColor="#A78BFA" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="fg2025" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#38BDF8" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#38BDF8" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid
                stroke="rgba(148,163,184,0.12)"
                strokeDasharray="3 3"
                vertical={false}
              />
              <XAxis
                dataKey="month"
                tick={{ fill: "#94A3B8", fontSize: 11 }}
                axisLine={{ stroke: "rgba(148,163,184,0.15)" }}
                tickLine={false}
              />
              <YAxis
                tick={{ fill: "#94A3B8", fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "rgba(8, 13, 27, 0.92)",
                  borderColor: "rgba(125, 211, 252, 0.22)",
                  borderRadius: "8px",
                  fontSize: "11px",
                  color: "#E2E8F0",
                }}
              />
              <Area
                type="monotone"
                dataKey="incidents2026Sim"
                name="2026 (Simulated)"
                stroke="#A78BFA"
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

      <section className="cosmic-glass rounded-xl p-4">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="font-display text-[13px] font-medium text-[#E2E8F0]">
              Burned Area vs Peak Temperature & Humidity
            </h3>
            <p className="text-[11px] text-[#94A3B8]">
              Environmental correlation across Northern Algeria summer peaks
            </p>
          </div>
          <span className="cosmic-well rounded-md px-2 py-0.5 font-mono text-[10px] text-[#38BDF8]">
            HA / °C / %RH
          </span>
        </div>

        <div className="h-[260px]">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart
              data={data}
              margin={{ top: 10, right: 10, left: -10, bottom: 0 }}
            >
              <CartesianGrid
                stroke="rgba(148,163,184,0.12)"
                strokeDasharray="3 3"
                vertical={false}
              />
              <XAxis
                dataKey="month"
                tick={{ fill: "#94A3B8", fontSize: 11 }}
                axisLine={{ stroke: "rgba(148,163,184,0.15)" }}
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
                  backgroundColor: "rgba(8, 13, 27, 0.92)",
                  borderColor: "rgba(125, 211, 252, 0.22)",
                  borderRadius: "8px",
                  fontSize: "11px",
                  color: "#E2E8F0",
                }}
              />
              <Area
                yAxisId="left"
                type="monotone"
                dataKey="burnedAreaHa"
                name="Verified/Ref Burned (ha)"
                fill="#818CF8"
                fillOpacity={0.2}
                stroke="#818CF8"
                strokeWidth={1.8}
              />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="avgTempC"
                name="Mean Max Temp (°C)"
                stroke="#F59E0B"
                strokeWidth={2}
                dot={false}
              />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="avgHumidityPct"
                name="Mean Min RH (%)"
                stroke="#38BDF8"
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
