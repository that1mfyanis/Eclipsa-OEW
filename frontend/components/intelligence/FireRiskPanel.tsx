"use client";

import React, { useState } from "react";
import { Flame, PlayCircle, RefreshCw } from "lucide-react";
import {
  assessFireRisk,
  fetchRiskMap,
  prepareRiskScenario,
  type FireRiskAssessment,
  type PreparedScenario,
  type RiskMapResult,
} from "@/services/intelligenceApi";

interface FireRiskPanelProps {
  assessment: FireRiskAssessment | null;
  riskMap: RiskMapResult | null;
  onRiskChange: (a: FireRiskAssessment, m: RiskMapResult) => void;
}

export function FireRiskPanel({
  assessment,
  riskMap,
  onRiskChange,
}: FireRiskPanelProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cellSizeM, setCellSizeM] = useState(2000);
  const [scenario, setScenario] = useState<PreparedScenario | null>(null);

  async function handleAssess() {
    setLoading(true);
    setError(null);
    try {
      const a = await assessFireRisk({
        bbox: [4.05, 36.62, 4.35, 36.82],
        cell_size_m: cellSizeM,
        max_cells: 600,
      });
      const m = await fetchRiskMap(a.assessment_id);
      onRiskChange(a, m);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  async function handlePrepareScenario(cellId: string) {
    if (!assessment) return;
    setLoading(true);
    setError(null);
    try {
      const s = await prepareRiskScenario(cellId, {
        assessment_id: assessment.assessment_id,
        horizons_minutes: [60, 180, 360],
      });
      setScenario(s);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/10 bg-[#080d1b]/90 p-4">
        <div>
          <div className="flex items-center gap-2">
            <Flame className="h-4 w-4 text-orange-400" />
            <h2 className="text-sm font-semibold text-white">
              FireRisk — Ignition Susceptibility & Preventive Scenarios
            </h2>
          </div>
          <p className="mt-1 text-xs text-white/60">
            Relative susceptibility index (not calibrated ignition probability).
            Missing components are flagged, never treated as zero risk.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={cellSizeM}
            onChange={(e) => setCellSizeM(Number(e.target.value))}
            className="rounded-lg border border-white/15 bg-[#050814] px-2.5 py-1.5 font-mono text-xs text-white"
          >
            <option value={1000}>1 km grid</option>
            <option value={2000}>2 km grid</option>
            <option value={5000}>5 km grid</option>
          </select>
          <button
            type="button"
            onClick={() => void handleAssess()}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg border border-orange-400/40 bg-orange-500/15 px-3.5 py-2 font-mono text-xs font-medium text-orange-200 hover:bg-orange-500/25 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Generate Risk Map
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-200">
          {error}
        </div>
      )}

      {assessment && (
        <>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <Box label="Grid Cells" value={String(assessment.summary.cell_count)} />
            <Box
              label="Scored Cells"
              value={String(assessment.summary.scored_cell_count)}
            />
            <Box
              label="Max Index"
              value={
                assessment.summary.max_score !== null
                  ? assessment.summary.max_score.toFixed(2)
                  : "N/A"
              }
            />
            <Box
              label="High / Very High"
              value={String(assessment.high_risk_cells.length)}
            />
          </div>

          <div className="space-y-2">
            <h3 className="font-mono text-[11px] uppercase tracking-wider text-white/60">
              High-Risk Zone Ranking ({assessment.high_risk_cells.length})
            </h3>
            <div className="max-h-60 space-y-2 overflow-y-auto pr-1">
              {assessment.high_risk_cells.slice(0, 8).map((cell) => (
                <div
                  key={cell.cell_id}
                  className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-mono font-semibold text-white">
                        {cell.cell_id}
                      </span>
                      <span className="ml-2 rounded border border-orange-400/35 bg-orange-500/15 px-1.5 py-0.5 font-mono text-[10px] text-orange-200">
                        {cell.risk_category.replaceAll("_", " ")} ·{" "}
                        {cell.risk_score?.toFixed(2) ?? "N/A"}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => void handlePrepareScenario(cell.cell_id)}
                      disabled={loading}
                      className="inline-flex items-center gap-1 rounded border border-[#38BDF8]/35 bg-[#38BDF8]/15 px-2.5 py-1 font-mono text-[10px] text-[#7DD3FC] hover:bg-[#38BDF8]/25"
                    >
                      <PlayCircle className="h-3 w-3" />
                      Prepare Preventive Scenario
                    </button>
                  </div>
                  <div className="mt-1.5 text-[11px] text-white/70">
                    Main factors:{" "}
                    {cell.main_risk_factors.map((f) => f.label).join(", ") ||
                      "None"}
                  </div>
                  {cell.missing_components.length > 0 && (
                    <div className="mt-1 font-mono text-[10px] text-white/45">
                      Missing: {cell.missing_components.join(", ")}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>

          {scenario && (
            <div className="rounded-xl border border-sky-400/30 bg-sky-500/10 p-4 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono font-semibold text-sky-200">
                  Prepared Hypothetical Scenario: {scenario.scenario_id}
                </span>
                <span className="rounded border border-amber-400/30 bg-amber-400/10 px-2 py-0.5 font-mono text-[10px] text-amber-200">
                  HYPOTHETICAL — NOT AN ACTIVE FIRE
                </span>
              </div>
              <div className="text-[11px] text-white/80">
                Horizons simulated:{" "}
                {scenario.horizon_predictions
                  .map(
                    (h) =>
                      `+${h.horizon_minutes / 60}h (${
                        h.area_km2?.toFixed(2) ?? "?"
                      } km²)`
                  )
                  .join(" · ")}
              </div>
              {scenario.recommended_actions.length > 0 && (
                <ul className="list-disc space-y-0.5 pl-4 text-[11px] text-white/80">
                  {scenario.recommended_actions.map((act) => (
                    <li key={act}>{act}</li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {riskMap && (
            <p className="text-[11px] text-white/50">{riskMap.metadata.note}</p>
          )}
        </>
      )}
    </div>
  );
}

function Box({ label, value }: { label: string; value: string }) {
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
