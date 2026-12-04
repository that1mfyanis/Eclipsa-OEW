"use client";

import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { RegionalComparisonStat } from "@/types/wildfire";

interface RegionalAnalyticsProps {
  data: RegionalComparisonStat[];
}

export function RegionalAnalytics({ data }: RegionalAnalyticsProps) {
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
      <section className="cosmic-glass rounded-xl p-4 lg:col-span-6">
        <div className="mb-3">
          <h3 className="font-display text-[13px] font-medium text-[#E2E8F0]">
            Geographic Distribution Across Northern Wilayas
          </h3>
          <p className="text-[11px] text-[#94A3B8]">
            Simulated YTD incident counts and high-severity events by forest
            corridor
          </p>
        </div>

        <div className="h-[260px]">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={data}
              margin={{ top: 10, right: 10, left: -15, bottom: 0 }}
            >
              <CartesianGrid
                stroke="rgba(148,163,184,0.12)"
                strokeDasharray="3 3"
                vertical={false}
              />
              <XAxis
                dataKey="wilaya"
                tick={{ fill: "#94A3B8", fontSize: 10 }}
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
              <Bar
                dataKey="incidentsYtd"
                name="Total Incidents (Sim)"
                fill="#38BDF8"
                radius={[4, 4, 0, 0]}
              />
              <Bar
                dataKey="highSeverityCount"
                name="High/Critical Severity"
                fill="#A78BFA"
                radius={[4, 4, 0, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section className="cosmic-glass rounded-xl p-4 lg:col-span-6">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="font-display text-[13px] font-medium text-[#E2E8F0]">
              Wilaya Forest Vulnerability & Response Benchmark
            </h3>
            <p className="text-[11px] text-[#94A3B8]">
              Demonstration comparison across Northern Algeria forestry sectors
            </p>
          </div>
          <span className="cosmic-well rounded-md px-2 py-0.5 font-mono text-[10px] text-[#94A3B8]">
            SIMULATED
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-[12px]">
            <thead>
              <tr className="border-b border-[#94A3B8]/13 font-mono text-[10px] uppercase tracking-wider text-[#94A3B8]">
                <th className="py-2 pr-2">Wilaya</th>
                <th className="py-2 px-2">Incidents</th>
                <th className="py-2 px-2">High Risk</th>
                <th className="py-2 px-2">Ref. Burned</th>
                <th className="py-2 px-2">Forest Cover</th>
                <th className="py-2 pl-2">Avg Verify</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#94A3B8]/10 font-mono tabular-nums">
              {data.map((row) => (
                <tr key={row.regionId} className="hover:bg-[#1E2D4B]/30">
                  <td className="py-2.5 pr-2 font-sans font-medium text-[#E2E8F0]">
                    {row.wilaya}
                  </td>
                  <td className="py-2.5 px-2 text-[#38BDF8]">
                    {row.incidentsYtd}
                  </td>
                  <td className="py-2.5 px-2 text-[#F87171]">
                    {row.highSeverityCount}
                  </td>
                  <td className="py-2.5 px-2 text-[#F59E0B]">
                    {row.burnedAreaHa.toLocaleString()} ha
                  </td>
                  <td className="py-2.5 px-2 text-[#60A5FA]">
                    {(row.monitoredForestHa / 1000).toFixed(1)}k ha
                  </td>
                  <td className="py-2.5 pl-2 text-[#CBD5E1]">
                    {row.avgResponseMin} min
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
