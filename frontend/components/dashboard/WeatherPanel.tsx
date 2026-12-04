"use client";

import React from "react";
import {
  CloudRain,
  Droplets,
  Navigation,
  Thermometer,
  Wind,
} from "lucide-react";
import { cn, compassDirection } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";

export function WeatherPanel() {
  const { activeWeather, selectedIncident } = useCommandStore();

  // Wind blows FROM windDirectionFromDeg -> arrow points TO (from + 180)
  const windToDeg = (activeWeather.windDirectionFromDeg + 180) % 360;

  return (
    <section className="rounded-lg border border-[#253347] bg-[#101925]">
      <div className="flex items-center justify-between border-b border-[#253347] px-3.5 py-2.5">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <Wind className="h-4 w-4 text-[#38BDF8]" />
            <h2 className="truncate text-[13px] font-semibold text-[#F1F5F9]">
              Weather Intelligence
            </h2>
          </div>
          <p className="mt-0.5 truncate text-[11px] text-[#94A3B8]">
            {selectedIncident
              ? `${selectedIncident.id} • ${activeWeather.locationName}`
              : activeWeather.locationName}
          </p>
        </div>

        <span
          className={cn(
            "shrink-0 rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold tabular-nums",
            activeWeather.fireWeatherIndex >= 40
              ? "border-[#EF4444]/40 bg-[#EF4444]/12 text-[#EF4444]"
              : "border-[#F59E0B]/40 bg-[#F59E0B]/12 text-[#F59E0B]"
          )}
        >
          FWI {activeWeather.fireWeatherIndex.toFixed(1)}
        </span>
      </div>

      <div className="p-3.5 space-y-3">
        {/* Primary Metrics + Directional Wind Compass */}
        <div className="grid grid-cols-12 gap-2.5">
          {/* Wind Compass Box */}
          <div className="col-span-5 flex flex-col items-center justify-center rounded-md border border-[#253347] bg-[#0B111B] p-2.5">
            <div className="relative flex h-14 w-14 items-center justify-center rounded-full border border-[#253347] bg-[#101925]">
              <span className="absolute top-0.5 font-mono text-[8px] text-[#64748B]">
                N
              </span>
              <span className="absolute right-1 font-mono text-[8px] text-[#64748B]">
                E
              </span>
              <span className="absolute bottom-0.5 font-mono text-[8px] text-[#64748B]">
                S
              </span>
              <span className="absolute left-1 font-mono text-[8px] text-[#64748B]">
                W
              </span>
              <Navigation
                className="h-5 w-5 text-[#38BDF8] transition-transform duration-300"
                style={{ transform: `rotate(${windToDeg}deg)` }}
              />
            </div>
            <span className="mt-1.5 font-mono text-[13px] font-semibold text-[#F1F5F9] tabular-nums">
              {activeWeather.windSpeedKmh} km/h
            </span>
            <span className="font-mono text-[10px] text-[#94A3B8] tabular-nums">
              From {activeWeather.windDirectionFromDeg}°{" "}
              {compassDirection(activeWeather.windDirectionFromDeg)} • Gust{" "}
              {activeWeather.windGustsKmh}
            </span>
          </div>

          {/* Temp / RH / Precip */}
          <div className="col-span-7 grid grid-cols-2 gap-2">
            <div className="rounded-md border border-[#253347] bg-[#0B111B] p-2.5">
              <span className="flex items-center gap-1 text-[10px] text-[#94A3B8]">
                <Thermometer className="h-3 w-3 text-[#F59E0B]" />
                Temp
              </span>
              <span className="mt-1 block font-mono text-[16px] font-semibold text-[#F1F5F9] tabular-nums">
                {activeWeather.temperatureC.toFixed(1)}°C
              </span>
            </div>

            <div className="rounded-md border border-[#253347] bg-[#0B111B] p-2.5">
              <span className="flex items-center gap-1 text-[10px] text-[#94A3B8]">
                <Droplets className="h-3 w-3 text-[#38BDF8]" />
                Humidity
              </span>
              <span
                className={cn(
                  "mt-1 block font-mono text-[16px] font-semibold tabular-nums",
                  activeWeather.relativeHumidityPct <= 25
                    ? "text-[#EF4444]"
                    : "text-[#F1F5F9]"
                )}
              >
                {activeWeather.relativeHumidityPct}%
              </span>
            </div>

            <div className="col-span-2 flex items-center justify-between rounded-md border border-[#253347] bg-[#0B111B] px-2.5 py-2">
              <span className="flex items-center gap-1.5 text-[11px] text-[#94A3B8]">
                <CloudRain className="h-3.5 w-3.5 text-[#38BDF8]" />
                Precipitation (1h)
              </span>
              <span className="font-mono text-[12px] font-semibold text-[#F1F5F9] tabular-nums">
                {activeWeather.precipitationMm.toFixed(1)} mm
              </span>
            </div>
          </div>
        </div>

        {/* Short-Term Forecast Strip */}
        <div className="rounded-md border border-[#253347] bg-[#0B111B] p-2.5">
          <div className="mb-2 flex items-center justify-between text-[10px] uppercase tracking-wider text-[#64748B]">
            <span>Next 12h Forecast Strip</span>
            <span>Temp / Wind / RH</span>
          </div>
          <div className="grid grid-cols-6 gap-1 text-center font-mono tabular-nums">
            {activeWeather.forecast.map((pt) => (
              <div
                key={pt.timeLabel}
                className="rounded border border-[#253347]/60 bg-[#101925] px-1 py-1.5"
              >
                <span className="block text-[9px] text-[#94A3B8]">
                  {pt.timeLabel}
                </span>
                <span className="mt-0.5 block text-[11px] font-semibold text-[#F1F5F9]">
                  {Math.round(pt.temperatureC)}°
                </span>
                <span className="block text-[10px] text-[#38BDF8]">
                  {pt.windSpeedKmh}k
                </span>
                <span className="block text-[9px] text-[#64748B]">
                  {pt.relativeHumidityPct}%
                </span>
              </div>
            ))}
          </div>
        </div>

        <p className="text-[10px] text-[#64748B] truncate">
          Source: {activeWeather.source}
        </p>
      </div>
    </section>
  );
}
