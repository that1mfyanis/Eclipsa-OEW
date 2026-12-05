"use client";

import React, { useState } from "react";
import { CloudFog, HeartPulse, RefreshCw, Wind } from "lucide-react";
import {
  assessSmoke,
  type SmokeAssessment,
} from "@/services/intelligenceApi";

interface SmokeSensePanelProps {
  incidentId: string | null;
  smoke: SmokeAssessment | null;
  onSmokeChange: (s: SmokeAssessment) => void;
}

export function SmokeSensePanel({
  incidentId,
  smoke,
  onSmokeChange,
}: SmokeSensePanelProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [windSpeed, setWindSpeed] = useState(25);
  const [windFromDeg, setWindFromDeg] = useState(270);
  const [plumeIdx, setPlumeIdx] = useState(0);

  async function handleAssess() {
    if (!incidentId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await assessSmoke(incidentId, {
        wind_speed_kmh: windSpeed,
        wind_direction_from_deg: windFromDeg,
        horizons_minutes: [30, 60, 120, 180, 360],
      });
      onSmokeChange(res);
      setPlumeIdx(0);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  const activePlume = smoke?.plumes[plumeIdx] ?? null;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/10 bg-[#080d1b]/90 p-4">
        <div>
          <div className="flex items-center gap-2">
            <CloudFog className="h-4 w-4 text-purple-400" />
            <h2 className="text-sm font-semibold text-white">
              SmokeSense — Fire Age, Plume Transport & Health Exposure
            </h2>
          </div>
          <p className="mt-1 text-xs text-white/60">
            Time-dependent Gaussian puff transport. Produces relative smoke
            exposure indices (never fabricated AQI).
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleAssess()}
          disabled={loading || !incidentId}
          className="inline-flex items-center gap-2 rounded-lg border border-purple-400/40 bg-purple-500/15 px-3.5 py-2 font-mono text-xs font-medium text-purple-200 hover:bg-purple-500/25 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Simulate Smoke Plume
        </button>
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-white/10 bg-[#080d1b]/80 p-3.5 sm:grid-cols-2">
        <label className="block text-xs text-white/75">
          <span className="flex items-center gap-1.5">
            <Wind className="h-3.5 w-3.5 text-sky-300" />
            Wind Speed: {windSpeed} km/h
          </span>
          <input
            type="range"
            min={5}
            max={70}
            value={windSpeed}
            onChange={(e) => setWindSpeed(Number(e.target.value))}
            className="mt-1 w-full accent-purple-400"
          />
        </label>
        <label className="block text-xs text-white/75">
          Wind FROM Direction: {windFromDeg}°
          <input
            type="range"
            min={0}
            max={355}
            step={5}
            value={windFromDeg}
            onChange={(e) => setWindFromDeg(Number(e.target.value))}
            className="mt-1 w-full accent-purple-400"
          />
        </label>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-200">
          {error}
        </div>
      )}

      {smoke && (
        <>
          <div className="rounded-xl border border-purple-400/25 bg-purple-500/10 p-3.5 text-xs space-y-1">
            <div className="font-mono font-semibold text-purple-200">
              Observed Fire Age & Transport
            </div>
            <p className="text-white/85">{smoke.fire_age.statement}</p>
            <p className="text-[11px] text-white/65">
              {smoke.wind.convention} — Transport toward{" "}
              <strong>{smoke.wind.travel_direction}</strong> (
              {smoke.wind.travel_direction_deg.toFixed(0)}°).
            </p>
          </div>

          {smoke.plumes.length > 0 && (
            <div className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-4 space-y-2.5">
              <div className="flex items-center justify-between text-xs">
                <span className="font-mono uppercase tracking-wider text-white/60">
                  Plume Time Slider
                </span>
                {activePlume && (
                  <span className="font-mono text-purple-200">
                    +{activePlume.horizon_minutes} min · Extent{" "}
                    {activePlume.downwind_extent_km.toFixed(1)} km · Peak idx{" "}
                    {activePlume.relative_peak_index.toFixed(2)}
                  </span>
                )}
              </div>
              <input
                type="range"
                min={0}
                max={smoke.plumes.length - 1}
                value={plumeIdx}
                onChange={(e) => setPlumeIdx(Number(e.target.value))}
                className="w-full accent-purple-400"
              />
            </div>
          )}

          <div className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <HeartPulse className="h-4 w-4 text-rose-400" />
                <h3 className="text-xs font-semibold uppercase tracking-wider text-white">
                  Human Health & Sensitive Facility Exposure
                </h3>
              </div>
              <span className="font-mono text-[10px] text-white/50">
                AQI: {smoke.air_quality.aqi_status}
              </span>
            </div>
            <p className="text-[11px] text-white/75">
              {smoke.health_exposure_summary.statement}
            </p>

            {smoke.health_exposure.length > 0 && (
              <div className="max-h-48 space-y-1.5 overflow-y-auto pr-1">
                {smoke.health_exposure.map((z) => (
                  <div
                    key={z.zone_id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-white/8 bg-white/[0.02] px-3 py-2 text-xs"
                  >
                    <div>
                      <span className="font-medium text-white">{z.name}</span>
                      <span className="ml-2 font-mono text-[10px] text-white/50">
                        {z.category}
                        {z.sensitive_facility ? " · SENSITIVE" : ""}
                      </span>
                    </div>
                    <div className="font-mono text-[11px] text-purple-200">
                      {z.exposure_severity} ·{" "}
                      {z.smoke_arrival_horizon_minutes !== null
                        ? `Arrival +${z.smoke_arrival_horizon_minutes}m`
                        : "Outside plume"}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {smoke.protection_recommendations.length > 0 && (
              <ul className="list-disc space-y-0.5 pl-4 text-[11px] text-white/80">
                {smoke.protection_recommendations.map((rec) => (
                  <li key={rec}>{rec}</li>
                ))}
              </ul>
            )}
          </div>
        </>
      )}
    </div>
  );
}
