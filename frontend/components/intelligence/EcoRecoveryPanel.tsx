"use client";

import React, { useState } from "react";
import { Compass, Leaf, RefreshCw, Search, ShieldCheck, Trees } from "lucide-react";
import {
  assessRecovery,
  fetchCauseInvestigation,
  fetchCoverage,
  fetchPreventionRecommendations,
  optimizeRecoveryAssets,
  type CauseInvestigationResult,
  type CoverageResult,
  type PreventionRecommendationsResult,
  type RecoveryAssessment,
  type RecoveryOptimization,
} from "@/services/intelligenceApi";

interface EcoRecoveryPanelProps {
  incidentId: string | null;
  recovery: RecoveryAssessment | null;
  coverage: CoverageResult | null;
  onRecoveryChange: (r: RecoveryAssessment) => void;
  onCoverageChange: (c: CoverageResult) => void;
}

export function EcoRecoveryPanel({
  incidentId,
  recovery,
  coverage,
  onRecoveryChange,
  onCoverageChange,
}: EcoRecoveryPanelProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [optimization, setOptimization] = useState<RecoveryOptimization | null>(
    null
  );
  const [cause, setCause] = useState<CauseInvestigationResult | null>(null);
  const [prevention, setPrevention] =
    useState<PreventionRecommendationsResult | null>(null);
  const [budget, setBudget] = useState(2);

  async function handleRunAll() {
    if (!incidentId) return;
    setLoading(true);
    setError(null);
    try {
      const [rec, cov, opt, cau, prev] = await Promise.all([
        assessRecovery(incidentId, {}),
        fetchCoverage({ incidentId, responseMinutes: [15, 30, 60] }),
        optimizeRecoveryAssets({ budget, target_minutes: 30 }),
        fetchCauseInvestigation(incidentId),
        fetchPreventionRecommendations({ limit: 6 }),
      ]);
      onRecoveryChange(rec);
      onCoverageChange(cov);
      setOptimization(opt);
      setCause(cau);
      setPrevention(prev);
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
            <Trees className="h-4 w-4 text-emerald-400" />
            <h2 className="text-sm font-semibold text-white">
              EcoRecovery — Post-Fire Rehabilitation & Prevention
            </h2>
          </div>
          <p className="mt-1 text-xs text-white/60">
            Burn severity (dNBR), rehabilitation priority (RPI), resource coverage
            optimization, and evidence-backed cause/recurrence analysis.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleRunAll()}
          disabled={loading || !incidentId}
          className="inline-flex items-center gap-2 rounded-lg border border-emerald-400/40 bg-emerald-500/15 px-3.5 py-2 font-mono text-xs font-medium text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Run Post-Fire Assessment
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-200">
          {error}
        </div>
      )}

      {recovery && (
        <>
          <div className="rounded-lg border border-amber-400/30 bg-amber-400/10 px-3 py-2 text-[11px] text-amber-100">
            <strong>Mode: {recovery.data_mode}</strong> —{" "}
            {recovery.burn_severity.statement}
          </div>

          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <MetricBox
              label="Assessed Sectors"
              value={String(recovery.burn_severity.sector_count)}
            />
            <MetricBox
              label="Est. Burned Area"
              value={`${recovery.burn_severity.estimated_burned_area_km2.toFixed(
                2
              )} km²`}
            />
            <MetricBox
              label="Mean dNBR"
              value={
                recovery.burn_severity.mean_dnbr !== null
                  ? recovery.burn_severity.mean_dnbr.toFixed(3)
                  : "N/A"
              }
            />
            <MetricBox
              label="Field Verification"
              value={`${recovery.burn_severity.areas_requiring_field_verification} sectors`}
            />
          </div>

          {/* Rehabilitation Priority Sectors */}
          <div className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-4 space-y-2.5">
            <div className="flex items-center gap-2">
              <Leaf className="h-4 w-4 text-emerald-400" />
              <h3 className="text-xs font-semibold uppercase tracking-wider text-white">
                Rehabilitation Priority Sectors
              </h3>
            </div>
            <div className="max-h-52 space-y-2 overflow-y-auto pr-1">
              {recovery.sectors.rehabilitation.slice(0, 8).map((sec) => (
                <div
                  key={sec.sector_id}
                  className="rounded-lg border border-white/8 bg-white/[0.02] p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold text-white">
                      {sec.sector_id}
                    </span>
                    <span className="font-mono text-[11px] text-emerald-300">
                      {sec.rehabilitation.priority.replaceAll("_", " ")} · RPI{" "}
                      {sec.rehabilitation.rpi.toFixed(2)}
                    </span>
                  </div>
                  <div className="mt-1 text-[11px] text-white/60">
                    Severity: {sec.severity.replaceAll("_", " ")} (dNBR{" "}
                    {sec.dnbr.toFixed(2)})
                  </div>
                  <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-[11px] text-white/75">
                    {sec.rehabilitation.recommendations.map((rec) => (
                      <li key={rec}>{rec}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
            <p className="text-[11px] text-white/50">
              All rehabilitation actions require validation by forestry specialists.
            </p>
          </div>
        </>
      )}

      {/* Resource Coverage & Distribution Optimizer */}
      {coverage && (
        <div className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Compass className="h-4 w-4 text-[#38BDF8]" />
              <h3 className="text-xs font-semibold uppercase tracking-wider text-white">
                Resource Coverage & Future Distribution
              </h3>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className="text-white/60">Staging Budget:</span>
              <input
                type="number"
                min={1}
                max={6}
                value={budget}
                onChange={(e) => setBudget(Number(e.target.value) || 1)}
                className="w-14 rounded border border-white/15 bg-[#050814] px-2 py-0.5 font-mono text-xs text-white"
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-2 font-mono text-xs">
            {coverage.coverage_summary.thresholds.map((t) => (
              <div
                key={t.minutes}
                className="rounded-lg border border-white/10 bg-white/[0.02] p-2 text-center"
              >
                <div className="text-[10px] text-white/50">{t.minutes} min</div>
                <div className="font-semibold text-sky-300">
                  {t.union_area_km2.toFixed(0)} km²
                </div>
              </div>
            ))}
          </div>

          {optimization && (
            <div className="rounded-lg border border-sky-400/25 bg-sky-500/10 p-3 text-xs space-y-1.5">
              <div className="font-mono font-semibold text-sky-200">
                Coverage Improvement: +
                {(optimization.coverage_improvement_fraction * 100).toFixed(1)}%
                ({optimization.baseline.covered_target_count} →{" "}
                {optimization.recommended.covered_target_count} targets)
              </div>
              {optimization.recommendations.map((rec) => (
                <div key={rec} className="text-[11px] text-white/80">
                  • {rec}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Cause Investigation & Prevention */}
      {cause && (
        <div className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-4 space-y-2.5">
          <div className="flex items-center gap-2">
            <Search className="h-4 w-4 text-amber-300" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-white">
              Cause Investigation Hypotheses
            </h3>
          </div>
          {cause.hypotheses.map((h) => (
            <div
              key={h.hypothesis}
              className="rounded-lg border border-white/8 bg-white/[0.02] p-2.5 text-xs"
            >
              <div className="flex items-center justify-between">
                <span className="font-semibold text-white">{h.label}</span>
                <span className="font-mono text-[10px] text-amber-300">
                  {h.evidence_level}
                </span>
              </div>
              <ul className="mt-1 list-disc pl-4 text-[11px] text-white/75">
                {h.supporting_evidence.map((ev) => (
                  <li key={ev}>{ev}</li>
                ))}
              </ul>
              <p className="mt-1 text-[10px] text-white/50">{h.caveat}</p>
            </div>
          ))}
          <p className="text-[11px] text-white/50">{cause.disclaimer}</p>
        </div>
      )}

      {prevention && prevention.recommendations.length > 0 && (
        <div className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-4 space-y-2">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-emerald-300" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-white">
              Recurrence Prevention Recommendations
            </h3>
          </div>
          <div className="space-y-1.5">
            {prevention.recommendations.slice(0, 5).map((p, i) => (
              <div
                key={`${p.zone_id ?? i}`}
                className="rounded-lg border border-white/8 bg-white/[0.02] p-2.5 text-xs"
              >
                <div className="font-medium text-white">
                  {p.suggested_intervention}
                </div>
                <div className="mt-1 font-mono text-[10px] text-white/55">
                  Authority: {p.responsible_authority} · Evidence:{" "}
                  {p.evidence_level}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function MetricBox({ label, value }: { label: string; value: string }) {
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
