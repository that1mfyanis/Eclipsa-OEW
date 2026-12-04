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
      {/* Regional Comparison Bar Chart */}
      <section className="rounded-lg border border-[#253347] bg-[#101925] p-4 lg:col-span-6">
        <div className="mb-3">
          <h3 className="text-[13px] font-semibold text-[#F1F5F9]">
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
              <CartesianGrid stroke="#253347" strokeDasharray="3 3" vertical={false} />
              <XAxis
                dataKey="wilaya"
                tick={{ fill: "#94A3B8", fontSize: 10 }}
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
              <Bar
                dataKey="incidentsYtd"
                name="Total Incidents (Sim)"
                fill="#38BDF8"
                radius={[3, 3, 0, 0]}
              />
              <Bar
                dataKey="highSeverityCount"
                name="High/Critical Severity"
                fill="#EF4444"
                radius={[3, 3, 0, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      {/* Regional Comparison Table */}
      <section className="rounded-lg border border-[#253347] bg-[#101925] p-4 lg:col-span-6">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="text-[13px] font-semibold text-[#F1F5F9]">
              Wilaya Forest Vulnerability & Response Benchmark
            </h3>
            <p className="text-[11px] text-[#94A3B8]">
              Demonstration comparison across Northern Algeria forestry sectors
            </p>
          </div>
          <span className="rounded border border-[#253347] bg-[#0B111B] px-2 py-0.5 font-mono text-[10px] text-[#94A3B8]">
            SIMULATED
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-[12px]">
            <thead>
              <tr className="border-b border-[#253347] text-[10px] uppercase tracking-wider text-[#94A3B8]">
                <th className="py-2 pr-2">Wilaya</th>
                <th className="py-2 px-2">Incidents</th>
                <th className="py-2 px-2">High Risk</th>
                <th className="py-2 px-2">Ref. Burned</th>
                <th className="py-2 px-2">Forest Cover</th>
                <th className="py-2 pl-2">Avg Verify</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#253347]/60 font-mono tabular-nums">
              {data.map((row) => (
                <tr key={row.regionId} className="hover:bg-[#141F2D]/60">
                  <td className="py-2.5 pr-2 font-sans font-medium text-[#F1F5F9]">
                    {row.wilaya}
                  </td>
                  <td className="py-2.5 px-2 text-[#38BDF8]">
                    {row.incidentsYtd}
                  </td>
                  <td className="py-2.5 px-2 text-[#EF4444]">
                    {row.highSeverityCount}
                  </td>
                  <td className="py-2.5 px-2 text-[#F59E0B]">
                    {row.burnedAreaHa.toLocaleString()} ha
                  </td>
                  <td className="py-2.5 px-2 text-[#22C55E]">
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
