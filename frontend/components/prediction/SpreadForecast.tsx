"use client";

import dynamic from "next/dynamic";
import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle, Cpu, Info } from "lucide-react";
import { cn, formatDateTimeUtc } from "@/lib/utils";
import type {
  FireForecast,
  FireIncident,
  ForecastHorizon,
  GeographicAsset,
} from "@/types/wildfire";

const PredictionMap = dynamic(() => import("./PredictionMapCanvas"), {
  ssr: false,
  loading: () => (
    <div className="cosmic-glass flex h-[420px] w-full items-center justify-center rounded-xl font-mono text-[11px] text-[#94A3B8]">
      Loading Forecast Envelope Map...
    </div>
  ),
});

interface SpreadForecastProps {
  incident: FireIncident;
  forecast: FireForecast;
  allScenarioForecasts: {
    OPTIMISTIC: FireForecast;
    BASELINE: FireForecast;
    PESSIMISTIC: FireForecast;
  };
  horizon: ForecastHorizon;
  onSelectHorizon: (h: ForecastHorizon) => void;
  assets: GeographicAsset[];
}

export function SpreadForecast({
  incident,
  forecast,
  allScenarioForecasts,
  horizon,
  onSelectHorizon,
  assets,
}: SpreadForecastProps) {
  const activeHorizon = forecast.horizons[horizon];

  const comparisonData = ([1, 3, 6] as const).map((h) => ({
    horizon: `+${h}h`,
    Observed: incident.observedAreaHa,
    Optimistic: allScenarioForecasts.OPTIMISTIC.horizons[h].predictedAreaHa,
    Baseline: allScenarioForecasts.BASELINE.horizons[h].predictedAreaHa,
    Pessimistic: allScenarioForecasts.PESSIMISTIC.horizons[h].predictedAreaHa,
  }));

  return (
    <div className="space-y-4">
      <div className="cosmic-glass rounded-xl p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="font-display text-[15px] font-medium text-[#E2E8F0]">
                Simulated Fire Spread Projection — +{horizon}h ({forecast.scenario})
              </h2>
              <span className="rounded-md border border-[#A78BFA]/35 bg-[#A78BFA]/12 px-1.5 py-0.5 font-mono text-[10px] font-medium text-[#C4B5FD]">
                MODEL HYPOTHESIS
              </span>
            </div>
            <p className="mt-0.5 text-[11px] text-[#94A3B8]">
              Run ID: <span className="font-mono">{forecast.runId}</span> •
              Generated {formatDateTimeUtc(forecast.generatedAt)}
            </p>
          </div>
          <div className="cosmic-well flex items-center gap-1.5 rounded-lg px-2.5 py-1 font-mono text-[11px] text-[#CBD5E1]">
            <Cpu className="h-3.5 w-3.5 text-[#38BDF8]" />
            <span>{forecast.modelVersion}</span>
          </div>
        </div>

        <PredictionMap
          incident={incident}
          forecast={forecast}
          horizon={horizon}
          assets={assets}
        />

        {/* Selected Horizon Metrics */}
        <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
          <div className="cosmic-well rounded-lg p-2.5">
            <span className="font-mono text-[10px] uppercase text-[#94A3B8]">
              Observed Perimeter
            </span>
            <p className="mt-1 font-mono text-[16px] font-medium text-[#F87171] tabular-nums">
              {incident.observedAreaHa} ha
            </p>
            <span className="text-[10px] text-[#64748B]">Actual satellite/field</span>
          </div>

          <div className="rounded-lg border border-[#F59E0B]/30 bg-[#1E2D4B]/40 p-2.5">
            <span className="font-mono text-[10px] uppercase text-[#94A3B8]">
              Predicted +{horizon}h Area
            </span>
            <p className="mt-1 font-mono text-[16px] font-medium text-[#FCD34D] tabular-nums">
              {activeHorizon.predictedAreaHa} ha
            </p>
            <span className="font-mono text-[10px] text-[#94A3B8]">
              ±{activeHorizon.uncertaintyPlusMinusHa} ha uncertainty
            </span>
          </div>

          <div className="cosmic-well rounded-lg p-2.5">
            <span className="font-mono text-[10px] uppercase text-[#94A3B8]">
              Head-Fire Advance
            </span>
            <p className="mt-1 font-mono text-[16px] font-medium text-[#E2E8F0] tabular-nums">
              {(activeHorizon.headFireDistanceM / 1000).toFixed(2)} km
            </p>
            <span className="font-mono text-[10px] text-[#64748B]">
              ROS {activeHorizon.estimatedRateOfSpreadMMin} m/min
            </span>
          </div>

          <div className="cosmic-well rounded-lg p-2.5">
            <span className="font-mono text-[10px] uppercase text-[#94A3B8]">
              Model Confidence
            </span>
            <p className="mt-1 font-mono text-[16px] font-medium text-[#38BDF8] tabular-nums">
              {activeHorizon.confidencePct}%
            </p>
            <span className="text-[10px] text-[#64748B]">
              {activeHorizon.confidencePct >= 75
                ? "Moderate-High"
                : "Wide uncertainty"}
            </span>
          </div>
        </div>

        <div className="mt-3 flex items-start gap-2 rounded-lg border border-[#7DD3FC]/25 bg-[#38BDF8]/8 px-3 py-2 text-[11px] text-[#CBD5E1]">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#38BDF8]" />
          <span>{forecast.uncertaintySummary}</span>
        </div>
      </div>

      {/* Forecast Comparison */}
      <div className="cosmic-glass rounded-xl p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="font-display text-[13px] font-medium text-[#E2E8F0]">
              Multi-Horizon Forecast Comparison (+1h / +3h / +6h)
            </h3>
            <p className="text-[11px] text-[#94A3B8]">
              Compare simulated burned area projections across Optimistic,
              Baseline, and Pessimistic scenarios
            </p>
          </div>
          <span className="inline-flex items-center gap-1 font-mono text-[10px] text-[#94A3B8]">
            <AlertCircle className="h-3 w-3 text-[#38BDF8]" />
            SIMULATED PROJECTIONS ONLY
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="overflow-x-auto lg:col-span-6">
            <table className="w-full text-left text-[12px]">
              <thead>
                <tr className="border-b border-[#94A3B8]/13 font-mono text-[10px] uppercase tracking-wider text-[#94A3B8]">
                  <th className="py-2 pr-2">Horizon</th>
                  <th className="py-2 px-2">Optimistic</th>
                  <th className="py-2 px-2">Baseline</th>
                  <th className="py-2 px-2">Pessimistic</th>
                  <th className="py-2 pl-2">Uncertainty</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#94A3B8]/10 font-mono tabular-nums">
                {([1, 3, 6] as const).map((h) => {
                  const opt = allScenarioForecasts.OPTIMISTIC.horizons[h];
                  const base = allScenarioForecasts.BASELINE.horizons[h];
                  const pess = allScenarioForecasts.PESSIMISTIC.horizons[h];
                  const active = horizon === h;
                  return (
                    <tr
                      key={h}
                      onClick={() => onSelectHorizon(h)}
                      className={cn(
                        "cursor-pointer transition-colors hover:bg-[#1E2D4B]/35",
                        active && "bg-[#1E2D4B]/50"
                      )}
                    >
                      <td className="py-2.5 pr-2 font-medium text-[#38BDF8]">
                        +{h} Hour{h > 1 ? "s" : ""}
                      </td>
                      <td className="py-2.5 px-2 text-[#4ADE80]">
                        {opt.predictedAreaHa} ha
                      </td>
                      <td className="py-2.5 px-2 text-[#FCD34D]">
                        {base.predictedAreaHa} ha
                      </td>
                      <td className="py-2.5 px-2 text-[#FCA5A5]">
                        {pess.predictedAreaHa} ha
                      </td>
                      <td className="py-2.5 pl-2 text-[#94A3B8]">
                        ±{forecast.horizons[h].uncertaintyPlusMinusHa} ha
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="h-[180px] lg:col-span-6">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={comparisonData}
                margin={{ top: 8, right: 8, left: -12, bottom: 0 }}
              >
                <CartesianGrid
                  stroke="rgba(148,163,184,0.12)"
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis
                  dataKey="horizon"
                  tick={{ fill: "#94A3B8", fontSize: 11 }}
                  axisLine={{ stroke: "rgba(148,163,184,0.15)" }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fill: "#94A3B8", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                  unit=" ha"
                />
                <RechartsTooltip
                  contentStyle={{
                    backgroundColor: "rgba(8, 13, 27, 0.92)",
                    borderColor: "rgba(125, 211, 252, 0.22)",
                    borderRadius: "8px",
                    fontSize: "11px",
                    color: "#E2E8F0",
                  }}
                />
                <Bar dataKey="Optimistic" fill="#38BDF8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Baseline" fill="#818CF8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Pessimistic" fill="#A78BFA" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
