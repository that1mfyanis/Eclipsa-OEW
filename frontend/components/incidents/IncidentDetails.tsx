"use client";

import React from "react";
import {
  CheckCircle2,
  Compass,
  Flame,
  Gauge,
  MapPin,
  Mountain,
  ShieldAlert,
  Trees,
  Wind,
} from "lucide-react";
import {
  cn,
  compassDirection,
  formatCoord,
  formatDateTimeUtc,
  getStatusMeta,
  getThreatColor,
} from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";
import type { FireIncident } from "@/types/wildfire";

interface IncidentDetailsProps {
  incident: FireIncident;
  onJumpToPrediction?: () => void;
  onJumpToThreats?: () => void;
}

export function IncidentDetails({
  incident,
  onJumpToPrediction,
  onJumpToThreats,
}: IncidentDetailsProps) {
  const {
    weatherByLocation,
    assets,
    forecasts,
    updateIncidentStatus,
    requestConfirmation,
  } = useCommandStore();

  const weather = weatherByLocation[incident.id] ?? weatherByLocation.ALL_NORTH;
  const baselineForecast = forecasts[incident.id]?.BASELINE;
  const linkedAssets = assets.filter((a) => a.linkedIncidentId === incident.id);
  const threat = getThreatColor(incident.priority);
  const status = getStatusMeta(incident.status);

  return (
    <div className="space-y-4">
      {/* Header Metadata */}
      <div className="rounded-md border border-[#253347] bg-[#141F2D]/60 p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-mono text-[11px] font-semibold text-[#38BDF8]">
            {incident.id} • {incident.provenance}
          </span>
          <div className="flex items-center gap-1.5">
            <span
              className={cn(
                "rounded border px-2 py-0.5 font-mono text-[10px] font-semibold",
                threat.bg,
                threat.border,
                threat.text
              )}
            >
              {incident.priority} PRIORITY
            </span>
            <span
              className={cn(
                "rounded border px-2 py-0.5 text-[11px] font-medium",
                status.bg,
                status.border,
                status.text
              )}
            >
              {status.label}
            </span>
          </div>
        </div>

        <h3 className="mt-2 text-[16px] font-semibold text-[#F1F5F9]">
          {incident.title}
        </h3>
        <p className="mt-1 flex items-center gap-1.5 text-[12px] text-[#94A3B8]">
          <MapPin className="h-3.5 w-3.5 text-[#38BDF8]" />
          {incident.wilaya} — {incident.commune} (
          <span className="font-mono text-[#CBD5E1]">
            {formatCoord(incident.centroid[0], incident.centroid[1])}
          </span>
          )
        </p>

        <p className="mt-2.5 text-[12px] leading-relaxed text-[#CBD5E1]">
          {incident.notes}
        </p>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[#253347] pt-2.5 text-[11px] text-[#94A3B8]">
          <span>Source: {incident.source}</span>
          <span className="font-mono tabular-nums">
            Detected {formatDateTimeUtc(incident.detectedAt)}
          </span>
        </div>
      </div>

      {/* Observation Telemetry Grid */}
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        <div className="rounded-md border border-[#253347] bg-[#101925] p-2.5">
          <span className="flex items-center gap-1 text-[10px] uppercase text-[#94A3B8]">
            <Flame className="h-3 w-3 text-[#EF4444]" />
            FRP
          </span>
          <span className="mt-1 block font-mono text-[15px] font-semibold text-[#F1F5F9] tabular-nums">
            {incident.frpMw !== null ? `${incident.frpMw.toFixed(1)} MW` : "N/A"}
          </span>
        </div>
        <div className="rounded-md border border-[#253347] bg-[#101925] p-2.5">
          <span className="flex items-center gap-1 text-[10px] uppercase text-[#94A3B8]">
            <Gauge className="h-3 w-3 text-[#22C55E]" />
            Observed Area
          </span>
          <span className="mt-1 block font-mono text-[15px] font-semibold text-[#F1F5F9] tabular-nums">
            {incident.observedAreaHa} ha
          </span>
        </div>
        <div className="rounded-md border border-[#253347] bg-[#101925] p-2.5">
          <span className="flex items-center gap-1 text-[10px] uppercase text-[#94A3B8]">
            <Wind className="h-3 w-3 text-[#38BDF8]" />
            Spread Rate
          </span>
          <span className="mt-1 block font-mono text-[15px] font-semibold text-[#F1F5F9] tabular-nums">
            {incident.spreadRateMMin.toFixed(1)} m/min
          </span>
        </div>
        <div className="rounded-md border border-[#253347] bg-[#101925] p-2.5">
          <span className="flex items-center gap-1 text-[10px] uppercase text-[#94A3B8]">
            <CheckCircle2 className="h-3 w-3 text-[#22C55E]" />
            Confidence
          </span>
          <span className="mt-1 block font-mono text-[15px] font-semibold text-[#F1F5F9] tabular-nums">
            {incident.confidencePct}%
          </span>
        </div>
      </div>

      {/* Terrain & Fuel + Local Weather */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div className="rounded-md border border-[#253347] bg-[#101925] p-3">
          <h4 className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#94A3B8]">
            <Mountain className="h-3.5 w-3.5 text-[#38BDF8]" />
            Terrain & Fuel Matrix
          </h4>
          <dl className="mt-2.5 space-y-1.5 text-[12px]">
            <div className="flex justify-between">
              <dt className="text-[#94A3B8]">Elevation</dt>
              <dd className="font-mono text-[#F1F5F9] tabular-nums">
                {incident.elevationM} m ASL
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-[#94A3B8]">Slope / Aspect</dt>
              <dd className="font-mono text-[#F1F5F9] tabular-nums">
                {incident.slopeDeg}° / {incident.aspectDeg}° ({compassDirection(incident.aspectDeg)})
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-[#94A3B8]">Fuel Class</dt>
              <dd className="text-right font-medium text-[#F1F5F9]">
                {incident.fuelModel}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-[#94A3B8]">Fuel Dryness Index</dt>
              <dd className="font-mono text-[#F59E0B] tabular-nums">
                {(incident.drynessIndex * 100).toFixed(0)}%
              </dd>
            </div>
          </dl>
        </div>

        <div className="rounded-md border border-[#253347] bg-[#101925] p-3">
          <h4 className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#94A3B8]">
            <Compass className="h-3.5 w-3.5 text-[#22C55E]" />
            Site Meteorology
          </h4>
          <dl className="mt-2.5 space-y-1.5 text-[12px]">
            <div className="flex justify-between">
              <dt className="text-[#94A3B8]">Air Temp / RH</dt>
              <dd className="font-mono text-[#F1F5F9] tabular-nums">
                {weather.temperatureC.toFixed(1)}°C / {weather.relativeHumidityPct}%
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-[#94A3B8]">Wind Speed / Gusts</dt>
              <dd className="font-mono text-[#F59E0B] tabular-nums">
                {weather.windSpeedKmh} / {weather.windGustsKmh} km/h
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-[#94A3B8]">Wind Vector</dt>
              <dd className="font-mono text-[#F1F5F9] tabular-nums">
                From {weather.windDirectionFromDeg}° (
                {compassDirection(weather.windDirectionFromDeg)})
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-[#94A3B8]">Fire Weather Index</dt>
              <dd className="font-mono text-[#EF4444] tabular-nums">
                FWI {weather.fireWeatherIndex.toFixed(1)}
              </dd>
            </div>
          </dl>
        </div>
      </div>

      {/* Simulated Spread Horizon Summary */}
      {baselineForecast && (
        <div className="rounded-md border border-[#F59E0B]/35 bg-[#F59E0B]/5 p-3">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#F59E0B]">
              Simulated Spread Outlook (Baseline)
            </span>
            <span className="font-mono text-[10px] text-[#94A3B8]">
              {baselineForecast.modelVersion}
            </span>
          </div>
          <div className="mt-2 grid grid-cols-3 gap-2 text-center font-mono tabular-nums">
            {([1, 3, 6] as const).map((h) => (
              <div
                key={h}
                className="rounded border border-[#253347] bg-[#101925] p-2"
              >
                <span className="block text-[10px] text-[#94A3B8]">+{h}h Est.</span>
                <span className="text-[13px] font-semibold text-[#F1F5F9]">
                  {baselineForecast.horizons[h].predictedAreaHa} ha
                </span>
                <span className="block text-[10px] text-[#64748B]">
                  ±{baselineForecast.horizons[h].uncertaintyPlusMinusHa} ha
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Threatened Assets Snapshot */}
      <div className="rounded-md border border-[#253347] bg-[#101925] p-3">
        <div className="flex items-center justify-between">
          <h4 className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#94A3B8]">
            <ShieldAlert className="h-3.5 w-3.5 text-[#EF4444]" />
            Exposed Assets ({linkedAssets.length})
          </h4>
          {onJumpToThreats && (
            <button
              type="button"
              onClick={onJumpToThreats}
              className="text-[11px] font-medium text-[#38BDF8] hover:underline"
            >
              Full Assessment
            </button>
          )}
        </div>
        {linkedAssets.length === 0 ? (
          <p className="mt-2 text-[12px] text-[#64748B]">
            No settlements or critical facilities intersect current simulated
            spread horizons.
          </p>
        ) : (
          <ul className="mt-2 divide-y divide-[#253347]/60">
            {linkedAssets.slice(0, 4).map((asset) => {
              const sev = getThreatColor(asset.threatLevel);
              return (
                <li
                  key={asset.id}
                  className="flex items-center justify-between gap-2 py-2 text-[12px]"
                >
                  <div className="min-w-0">
                    <p className="truncate font-medium text-[#F1F5F9]">
                      {asset.name}
                    </p>
                    <p className="text-[11px] text-[#94A3B8]">
                      {asset.category.replace("_", " ")} •{" "}
                      {asset.distanceFromPredictedPerimeterM} m from +
                      {asset.forecastHorizon}h front
                    </p>
                  </div>
                  <span
                    className={cn(
                      "shrink-0 rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold",
                      sev.bg,
                      sev.border,
                      sev.text
                    )}
                  >
                    {asset.estimatedTimeToImpactMin !== null
                      ? `ETI ${asset.estimatedTimeToImpactMin}m`
                      : asset.threatLevel}
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {/* Operator Actions */}
      <div className="flex flex-wrap items-center gap-2 border-t border-[#253347] pt-3">
        {incident.status !== "CONFIRMED" && incident.status !== "CONTAINED" && (
          <button
            type="button"
            onClick={() =>
              requestConfirmation({
                title: `Confirm Fire Incident ${incident.id}`,
                description: `Mark ${incident.title} (${incident.wilaya}) as CONFIRMED based on satellite & ground verification? This logs an audit entry.`,
                confirmLabel: "Confirm Incident",
                severity: "warning",
                onConfirm: () => updateIncidentStatus(incident.id, "CONFIRMED"),
              })
            }
            className="inline-flex items-center gap-1.5 rounded-md bg-[#22C55E] px-3 py-1.5 text-[12px] font-semibold text-[#080D14] hover:bg-[#16A34A]"
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            Verify & Confirm
          </button>
        )}

        {incident.status !== "CONTAINED" && (
          <button
            type="button"
            onClick={() =>
              requestConfirmation({
                title: `Mark ${incident.id} as Contained`,
                description: `Confirm ground suppression units have contained ${incident.title}? Spread alerts will downgrade to monitoring.`,
                confirmLabel: "Mark Contained",
                severity: "critical",
                onConfirm: () => updateIncidentStatus(incident.id, "CONTAINED"),
              })
            }
            className="inline-flex items-center gap-1.5 rounded-md border border-[#253347] bg-[#141F2D] px-3 py-1.5 text-[12px] font-medium text-[#F1F5F9] hover:border-[#22C55E]/50"
          >
            <Trees className="h-3.5 w-3.5 text-[#22C55E]" />
            Mark Contained
          </button>
        )}

        {onJumpToPrediction && (
          <button
            type="button"
            onClick={onJumpToPrediction}
            className="ml-auto inline-flex items-center gap-1.5 rounded-md border border-[#38BDF8]/40 bg-[#38BDF8]/10 px-3 py-1.5 text-[12px] font-medium text-[#38BDF8] hover:bg-[#38BDF8]/20"
          >
            Open Spread Forecast
          </button>
        )}
      </div>
    </div>
  );
}
