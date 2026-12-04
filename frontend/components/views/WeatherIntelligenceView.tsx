"use client";

import React from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CloudSun, Navigation } from "lucide-react";
import { WeatherPanel } from "@/components/dashboard/WeatherPanel";
import { compassDirection } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";

export function WeatherIntelligenceView() {
  const {
    weatherByLocation,
    incidents,
    selectedIncidentId,
    setSelectedIncidentId,
    activeWeather,
  } = useCommandStore();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#253347] bg-[#101925] p-3.5">
        <div className="flex items-center gap-2.5">
          <CloudSun className="h-5 w-5 text-[#38BDF8]" />
          <div>
            <h2 className="text-[14px] font-semibold text-[#F1F5F9]">
              Spatial Fire Weather Intelligence
            </h2>
            <p className="text-[11px] text-[#94A3B8]">
              Incident-coupled meteorological conditions, wind vectors, and
              hourly Fire Weather Index profiles
            </p>
          </div>
        </div>

        <select
          aria-label="Select incident weather station"
          value={selectedIncidentId ?? "ALL_NORTH"}
          onChange={(e) => setSelectedIncidentId(e.target.value)}
          className="rounded-md border border-[#253347] bg-[#0B111B] px-3 py-1.5 text-[12px] text-[#F1F5F9] focus:border-[#38BDF8] focus:outline-none"
        >
          {incidents.map((inc) => (
            <option key={inc.id} value={inc.id}>
              {inc.id} — {inc.wilaya} ({inc.title})
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="xl:col-span-4">
          <WeatherPanel />
        </div>

        <div className="rounded-lg border border-[#253347] bg-[#101925] p-4 xl:col-span-8">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h3 className="text-[13px] font-semibold text-[#F1F5F9]">
                12-Hour Wind & Humidity Forecast Trajectory —{" "}
                {activeWeather.locationName}
              </h3>
              <p className="text-[11px] text-[#94A3B8]">
                Critical threshold watch: Wind &gt; 35 km/h or RH &lt; 25%
              </p>
            </div>
            <span className="font-mono text-[10px] text-[#38BDF8]">
              {activeWeather.classification}
            </span>
          </div>

          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={activeWeather.forecast}
                margin={{ top: 10, right: 10, left: -10, bottom: 0 }}
              >
                <CartesianGrid stroke="#253347" strokeDasharray="3 3" vertical={false} />
                <XAxis
                  dataKey="timeLabel"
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
                <Line
                  type="monotone"
                  dataKey="windSpeedKmh"
                  name="Wind (km/h)"
                  stroke="#38BDF8"
                  strokeWidth={2}
                />
                <Line
                  type="monotone"
                  dataKey="windGustsKmh"
                  name="Gusts (km/h)"
                  stroke="#F59E0B"
                  strokeWidth={1.8}
                  strokeDasharray="4 4"
                />
                <Line
                  type="monotone"
                  dataKey="relativeHumidityPct"
                  name="Humidity (%)"
                  stroke="#22C55E"
                  strokeWidth={2}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* All Regional Stations Grid */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {incidents.map((inc) => {
          const w = weatherByLocation[inc.id];
          if (!w) return null;
          return (
            <button
              key={inc.id}
              type="button"
              onClick={() => setSelectedIncidentId(inc.id)}
              className="rounded-lg border border-[#253347] bg-[#101925] p-3.5 text-left transition-colors hover:border-[#38BDF8]/50"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-[11px] font-semibold text-[#38BDF8]">
                  {inc.id} • {inc.wilaya}
                </span>
                <span className="font-mono text-[11px] font-semibold text-[#F59E0B]">
                  FWI {w.fireWeatherIndex.toFixed(1)}
                </span>
              </div>
              <p className="mt-1 text-[13px] font-medium text-[#F1F5F9]">
                {w.locationName}
              </p>
              <div className="mt-2.5 flex items-center justify-between font-mono text-[11px] text-[#CBD5E1] tabular-nums">
                <span>{w.temperatureC.toFixed(1)}°C</span>
                <span className="inline-flex items-center gap-1 text-[#38BDF8]">
                  <Navigation
                    className="h-3 w-3"
                    style={{
                      transform: `rotate(${(w.windDirectionFromDeg + 180) % 360}deg)`,
                    }}
                  />
                  {w.windSpeedKmh} km/h {compassDirection(w.windDirectionFromDeg)}
                </span>
                <span>RH {w.relativeHumidityPct}%</span>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
