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
    <div className="flex h-[420px] w-full items-center justify-center rounded-lg border border-[#253347] bg-[#0B111B] font-mono text-[11px] text-[#94A3B8]">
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
      {/* Forecast Map + Key Numerical Outputs */}
      <div className="rounded-lg border border-[#253347] bg-[#101925] p-3.5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-[14px] font-semibold text-[#F1F5F9]">
                Simulated Fire Spread Projection — +{horizon}h ({forecast.scenario})
              </h2>
              <span className="rounded border border-[#F59E0B]/40 bg-[#F59E0B]/12 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#F59E0B]">
                MODEL HYPOTHESIS
              </span>
            </div>
            <p className="mt-0.5 text-[11px] text-[#94A3B8]">
              Run ID: <span className="font-mono">{forecast.runId}</span> •
              Generated {formatDateTimeUtc(forecast.generatedAt)}
            </p>
          </div>
          <div className="flex items-center gap-1.5 rounded border border-[#253347] bg-[#0B111B] px-2.5 py-1 font-mono text-[11px] text-[#CBD5E1]">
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
          <div className="rounded-md border border-[#253347] bg-[#0B111B] p-2.5">
            <span className="text-[10px] uppercase text-[#94A3B8]">
              Observed Perimeter
            </span>
            <p className="mt-1 font-mono text-[16px] font-semibold text-[#EF4444] tabular-nums">
              {incident.observedAreaHa} ha
            </p>
            <span className="text-[10px] text-[#64748B]">Actual satellite/field</span>
          </div>

          <div className="rounded-md border border-[#F59E0B]/35 bg-[#0B111B] p-2.5">
            <span className="text-[10px] uppercase text-[#94A3B8]">
              Predicted +{horizon}h Area
            </span>
            <p className="mt-1 font-mono text-[16px] font-semibold text-[#F59E0B] tabular-nums">
              {activeHorizon.predictedAreaHa} ha
            </p>
            <span className="font-mono text-[10px] text-[#94A3B8]">
              ±{activeHorizon.uncertaintyPlusMinusHa} ha uncertainty
            </span>
          </div>

          <div className="rounded-md border border-[#253347] bg-[#0B111B] p-2.5">
            <span className="text-[10px] uppercase text-[#94A3B8]">
              Head-Fire Advance
            </span>
            <p className="mt-1 font-mono text-[16px] font-semibold text-[#F1F5F9] tabular-nums">
              {(activeHorizon.headFireDistanceM / 1000).toFixed(2)} km
            </p>
            <span className="font-mono text-[10px] text-[#64748B]">
              ROS {activeHorizon.estimatedRateOfSpreadMMin} m/min
            </span>
          </div>

          <div className="rounded-md border border-[#253347] bg-[#0B111B] p-2.5">
            <span className="text-[10px] uppercase text-[#94A3B8]">
              Model Confidence
            </span>
            <p className="mt-1 font-mono text-[16px] font-semibold text-[#38BDF8] tabular-nums">
              {activeHorizon.confidencePct}%
            </p>
            <span className="text-[10px] text-[#64748B]">
              {activeHorizon.confidencePct >= 75
                ? "Moderate-High"
                : "Wide uncertainty"}
            </span>
          </div>
        </div>

        {/* Uncertainty Disclaimer */}
        <div className="mt-3 flex items-start gap-2 rounded-md border border-[#38BDF8]/30 bg-[#38BDF8]/8 px-3 py-2 text-[11px] text-[#CBD5E1]">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#38BDF8]" />
          <span>{forecast.uncertaintySummary}</span>
        </div>
      </div>

      {/* Forecast Comparison (+1h vs +3h vs +6h across Scenarios) */}
      <div className="rounded-lg border border-[#253347] bg-[#101925] p-3.5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-[13px] font-semibold text-[#F1F5F9]">
              Multi-Horizon Forecast Comparison (+1h / +3h / +6h)
            </h3>
            <p className="text-[11px] text-[#94A3B8]">
              Compare simulated burned area projections across Optimistic,
              Baseline, and Pessimistic scenarios
            </p>
          </div>
          <span className="inline-flex items-center gap-1 font-mono text-[10px] text-[#94A3B8]">
            <AlertCircle className="h-3 w-3 text-[#F59E0B]" />
            SIMULATED PROJECTIONS ONLY
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Comparison Table */}
          <div className="overflow-x-auto lg:col-span-6">
            <table className="w-full text-left text-[12px]">
              <thead>
                <tr className="border-b border-[#253347] text-[10px] uppercase tracking-wider text-[#94A3B8]">
                  <th className="py-2 pr-2">Horizon</th>
                  <th className="py-2 px-2">Optimistic</th>
                  <th className="py-2 px-2">Baseline</th>
                  <th className="py-2 px-2">Pessimistic</th>
                  <th className="py-2 pl-2">Uncertainty</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#253347]/60 font-mono tabular-nums">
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
                        "cursor-pointer transition-colors hover:bg-[#141F2D]",
                        active && "bg-[#141F2D]"
                      )}
                    >
                      <td className="py-2.5 pr-2 font-semibold text-[#38BDF8]">
                        +{h} Hour{h > 1 ? "s" : ""}
                      </td>
                      <td className="py-2.5 px-2 text-[#22C55E]">
                        {opt.predictedAreaHa} ha
                      </td>
                      <td className="py-2.5 px-2 text-[#F59E0B]">
                        {base.predictedAreaHa} ha
                      </td>
                      <td className="py-2.5 px-2 text-[#EF4444]">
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

          {/* Comparison Bar Chart */}
          <div className="h-[180px] lg:col-span-6">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={comparisonData}
                margin={{ top: 8, right: 8, left: -12, bottom: 0 }}
              >
                <CartesianGrid stroke="#253347" strokeDasharray="3 3" vertical={false} />
                <XAxis
                  dataKey="horizon"
                  tick={{ fill: "#94A3B8", fontSize: 11 }}
                  axisLine={{ stroke: "#253347" }}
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
                    backgroundColor: "#0B111B",
                    borderColor: "#253347",
                    borderRadius: "6px",
                    fontSize: "11px",
                    color: "#F1F5F9",
                  }}
                />
                <Bar dataKey="Optimistic" fill="#22C55E" radius={[3, 3, 0, 0]} />
                <Bar dataKey="Baseline" fill="#F59E0B" radius={[3, 3, 0, 0]} />
                <Bar dataKey="Pessimistic" fill="#EF4444" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
