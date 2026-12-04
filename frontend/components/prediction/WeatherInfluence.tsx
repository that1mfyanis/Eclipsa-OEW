"use client";

import React from "react";
import {
  CloudRain,
  Droplets,
  Flame,
  Mountain,
  Navigation,
  Thermometer,
  Wind,
} from "lucide-react";
import { compassDirection } from "@/lib/utils";
import type { FireForecast, FireIncident } from "@/types/wildfire";

interface WeatherInfluenceProps {
  incident: FireIncident;
  forecast: FireForecast;
}

export function WeatherInfluence({
  incident,
  forecast,
}: WeatherInfluenceProps) {
  const env = forecast.environmentalInputs;
  const windToDeg = (env.windDirectionFromDeg + 180) % 360;

  return (
    <section className="rounded-lg border border-[#253347] bg-[#101925] p-3.5">
      <div className="mb-3 flex items-center justify-between border-b border-[#253347] pb-2">
        <div className="flex items-center gap-2">
          <Wind className="h-4 w-4 text-[#38BDF8]" />
          <h3 className="text-[13px] font-semibold text-[#F1F5F9]">
            Environmental & Terrain Drivers
          </h3>
        </div>
        <span className="font-mono text-[10px] text-[#94A3B8]">MODEL INPUTS</span>
      </div>

      <div className="space-y-2.5 text-[12px]">
        <div className="flex items-center justify-between rounded-md border border-[#253347] bg-[#0B111B] p-2.5">
          <div className="flex items-center gap-2">
            <Navigation
              className="h-4 w-4 text-[#38BDF8]"
              style={{ transform: `rotate(${windToDeg}deg)` }}
            />
            <div>
              <p className="font-medium text-[#F1F5F9]">Wind Direction & Speed</p>
              <p className="text-[11px] text-[#94A3B8]">
                Blowing toward {windToDeg}° ({compassDirection(windToDeg)})
              </p>
            </div>
          </div>
          <span className="font-mono text-[14px] font-semibold text-[#F59E0B] tabular-nums">
            {env.windSpeedKmh} km/h
          </span>
        </div>

        <div className="grid grid-cols-3 gap-2">
          <div className="rounded-md border border-[#253347] bg-[#0B111B] p-2">
            <span className="flex items-center gap-1 text-[10px] text-[#94A3B8]">
              <Thermometer className="h-3 w-3 text-[#F59E0B]" />
              Temp
            </span>
            <span className="mt-1 block font-mono text-[14px] font-semibold text-[#F1F5F9] tabular-nums">
              {env.temperatureC}°C
            </span>
          </div>
          <div className="rounded-md border border-[#253347] bg-[#0B111B] p-2">
            <span className="flex items-center gap-1 text-[10px] text-[#94A3B8]">
              <Droplets className="h-3 w-3 text-[#38BDF8]" />
              Humidity
            </span>
            <span className="mt-1 block font-mono text-[14px] font-semibold text-[#EF4444] tabular-nums">
              {env.relativeHumidityPct}%
            </span>
          </div>
          <div className="rounded-md border border-[#253347] bg-[#0B111B] p-2">
            <span className="flex items-center gap-1 text-[10px] text-[#94A3B8]">
              <CloudRain className="h-3 w-3 text-[#38BDF8]" />
              Precip
            </span>
            <span className="mt-1 block font-mono text-[14px] font-semibold text-[#F1F5F9] tabular-nums">
              {env.precipitationMm.toFixed(1)} mm
            </span>
          </div>
        </div>

        <div className="rounded-md border border-[#253347] bg-[#0B111B] p-2.5 space-y-1.5">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[#94A3B8]">
            <Mountain className="h-3.5 w-3.5 text-[#22C55E]" />
            Terrain Slope & Aspect Influence
          </div>
          <div className="flex justify-between text-[11px]">
            <span className="text-[#94A3B8]">Elevation / Slope</span>
            <span className="font-mono text-[#F1F5F9] tabular-nums">
              {incident.elevationM} m • {env.slopeDeg}°
            </span>
          </div>
          <div className="flex justify-between text-[11px]">
            <span className="text-[#94A3B8]">Terrain Aspect</span>
            <span className="font-mono text-[#F1F5F9] tabular-nums">
              {env.aspectDeg}° ({compassDirection(env.aspectDeg)})
            </span>
          </div>
        </div>

        <div className="rounded-md border border-[#253347] bg-[#0B111B] p-2.5 space-y-1.5">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[#94A3B8]">
            <Flame className="h-3.5 w-3.5 text-[#F59E0B]" />
            Vegetation & Fuel Condition
          </div>
          <div className="flex justify-between text-[11px]">
            <span className="text-[#94A3B8]">Dominant Fuel</span>
            <span className="text-right font-medium text-[#F1F5F9]">
              {env.fuelType}
            </span>
          </div>
          <div className="flex justify-between text-[11px]">
            <span className="text-[#94A3B8]">Fuel Dryness Index</span>
            <span className="font-mono text-[#F59E0B] tabular-nums">
              {(env.drynessIndex * 100).toFixed(0)}% (High Ignition)
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}
