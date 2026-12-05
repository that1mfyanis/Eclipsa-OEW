"use client";

import React, { useEffect, useState } from "react";
import { Activity, Pause, Play, RefreshCw } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  refreshTemporal,
  type TemporalPayload,
} from "@/services/intelligenceApi";

interface TemporalPanelProps {
  incidentId: string | null;
  temporal: TemporalPayload | null;
  temporalFrame: number | null;
  onTemporalChange: (t: TemporalPayload) => void;
  onFrameChange: (frame: number | null) => void;
}

export function TemporalPanel({
  incidentId,
  temporal,
  temporalFrame,
  onTemporalChange,
  onFrameChange,
}: TemporalPanelProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);

  const footprints = temporal?.temporal_history ?? [];

  useEffect(() => {
    if (!playing || footprints.length === 0) return;
    const id = setInterval(() => {
      onFrameChange(
        temporalFrame === null || temporalFrame >= footprints.length - 1
          ? 0
          : temporalFrame + 1
      );
    }, 900);
    return () => clearInterval(id);
  }, [playing, footprints.length, temporalFrame, onFrameChange]);

  async function handleRefresh() {
    if (!incidentId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await refreshTemporal({ incident_id: incidentId });
      const first = res.incidents[0];
      if (first) {
        onTemporalChange(first);
        onFrameChange(
          first.temporal_history.length > 0
            ? first.temporal_history.length - 1
            : null
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  const chartData = (temporal?.acquisition_series ?? []).map((pt) => ({
    time: pt.timestamp.slice(11, 16),
    meanFrp: pt.mean_frp ?? 0,
    detections: pt.detection_count,
  }));

  const areaData = footprints.map((fp, i) => ({
    step: `T${i + 1}`,
    areaKm2: fp.extent_area_km2 ?? 0,
    detections: fp.detection_count,
  }));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/10 bg-[#080d1b]/90 p-4">
        <div>
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-[#38BDF8]" />
            <h2 className="text-sm font-semibold text-white">
              ThermoSense Temporal Intelligence
            </h2>
          </div>
          <p className="mt-1 text-xs text-white/60">
            Persistent incident tracks, FRP velocity/acceleration, spatial
            expansion, and evolution classification.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleRefresh()}
          disabled={loading || !incidentId}
          className="inline-flex items-center gap-2 rounded-lg border border-[#38BDF8]/40 bg-[#38BDF8]/15 px-3.5 py-2 font-mono text-xs font-medium text-[#7DD3FC] hover:bg-[#38BDF8]/25 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Analyze Temporal Evolution
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-200">
          {error}
        </div>
      )}

      {temporal && (
        <>
          <div className="rounded-xl border border-sky-400/25 bg-sky-500/10 p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono text-xs font-semibold text-sky-200">
                State: {temporal.evolution_state}
              </span>
              <span className="font-mono text-[11px] text-white/70">
                Evidence: {temporal.evidence_quality ?? "N/A"}
              </span>
            </div>
            {temporal.explanation && (
              <p className="mt-1.5 text-xs text-white/85">
                {temporal.explanation}
              </p>
            )}
          </div>

          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <Stat
              label="Observed Age"
              value={
                temporal.observed_age_hours !== null
                  ? `${temporal.observed_age_hours.toFixed(1)} h`
                  : "N/A"
              }
            />
            <Stat
              label="Persistence (24h)"
              value={
                temporal.persistence_24h !== null
                  ? `${(temporal.persistence_24h * 100).toFixed(0)}%`
                  : "N/A"
              }
            />
            <Stat
              label="FRP Trend"
              value={temporal.frp_trend ?? "N/A"}
            />
            <Stat
              label="Expansion Rate"
              value={
                temporal.spatial_expansion_km2_per_hour !== null
                  ? `${temporal.spatial_expansion_km2_per_hour.toFixed(3)} km²/h`
                  : "N/A"
              }
            />
          </div>

          {chartData.length > 0 && (
            <div className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-4 space-y-2">
              <div className="font-mono text-[11px] uppercase tracking-wider text-white/60">
                FRP & Detection Evolution
              </div>
              <div className="h-44 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData}>
                    <XAxis dataKey="time" stroke="#64748b" fontSize={10} />
                    <YAxis stroke="#64748b" fontSize={10} />
                    <Tooltip
                      contentStyle={{
                        background: "#050814",
                        border: "1px solid rgba(255,255,255,0.12)",
                        fontSize: 11,
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="meanFrp"
                      name="Mean FRP (MW)"
                      stroke="#f97316"
                      fill="#f97316"
                      fillOpacity={0.2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {areaData.length > 0 && (
            <div className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[11px] uppercase tracking-wider text-white/60">
                  Thermal Footprint Animation ({footprints.length} snapshots)
                </span>
                <button
                  type="button"
                  onClick={() => setPlaying((p) => !p)}
                  className="inline-flex items-center gap-1 rounded border border-white/15 bg-white/5 px-2.5 py-1 font-mono text-[11px] text-white hover:bg-white/10"
                >
                  {playing ? (
                    <>
                      <Pause className="h-3 w-3" /> Pause
                    </>
                  ) : (
                    <>
                      <Play className="h-3 w-3" /> Play
                    </>
                  )}
                </button>
              </div>

              <input
                type="range"
                min={0}
                max={Math.max(0, footprints.length - 1)}
                value={temporalFrame ?? 0}
                onChange={(e) => {
                  setPlaying(false);
                  onFrameChange(Number(e.target.value));
                }}
                className="w-full accent-[#38BDF8]"
              />

              <div className="h-36 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={areaData}>
                    <XAxis dataKey="step" stroke="#64748b" fontSize={10} />
                    <YAxis stroke="#64748b" fontSize={10} />
                    <Tooltip
                      contentStyle={{
                        background: "#050814",
                        border: "1px solid rgba(255,255,255,0.12)",
                        fontSize: 11,
                      }}
                    />
                    <Bar
                      dataKey="areaKm2"
                      name="Thermal Extent (km²)"
                      fill="#38BDF8"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-3">
      <div className="font-mono text-[10px] uppercase tracking-wider text-white/50">
        {label}
      </div>
      <div className="mt-1 font-mono text-sm font-semibold text-white">
        {value}
      </div>
    </div>
  );
}
