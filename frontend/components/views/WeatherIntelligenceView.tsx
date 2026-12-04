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
      <div className="cosmic-glass flex flex-wrap items-center justify-between gap-3 rounded-xl p-4">
        <div className="flex items-center gap-2.5">
          <CloudSun className="h-5 w-5 text-[#38BDF8]" />
          <div>
            <h2 className="font-display text-[14px] font-medium text-[#E2E8F0]">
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
          className="cosmic-well rounded-lg bg-[#080D1B] px-3 py-1.5 text-[12px] text-[#E2E8F0] focus:border-[#38BDF8] focus:outline-none"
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

        <div className="cosmic-glass rounded-xl p-4 xl:col-span-8">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h3 className="font-display text-[13px] font-medium text-[#E2E8F0]">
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
                <CartesianGrid
                  stroke="rgba(148,163,184,0.12)"
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis
                  dataKey="timeLabel"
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
                  stroke="#A78BFA"
                  strokeWidth={1.8}
                  strokeDasharray="4 4"
                />
                <Line
                  type="monotone"
                  dataKey="relativeHumidityPct"
                  name="Humidity (%)"
                  stroke="#60A5FA"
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
              className="cosmic-glass cosmic-hover rounded-xl p-3.5 text-left"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-[11px] font-medium text-[#38BDF8]">
                  {inc.id} • {inc.wilaya}
                </span>
                <span className="font-mono text-[11px] font-medium text-[#A78BFA]">
                  FWI {w.fireWeatherIndex.toFixed(1)}
                </span>
              </div>
              <p className="font-display mt-1 text-[13px] font-medium text-[#E2E8F0]">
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
