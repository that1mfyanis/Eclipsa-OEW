"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  RefreshCw,
  ShieldAlert,
  Sliders,
  Users,
} from "lucide-react";
import {
  evaluatePriorities,
  fetchCommandHistory,
  optimizeRescueResources,
  simulateRescueResources,
  submitOperatorReview,
  type CommandEvaluation,
  type OperatorReview,
  type RescuePlan,
  type RescueSimulation,
} from "@/services/intelligenceApi";

interface RescuePriorityPanelProps {
  incidentIds: string[];
  evaluation: CommandEvaluation | null;
  onEvaluationChange: (ev: CommandEvaluation) => void;
}

function tierBadgeClass(tier: string): string {
  switch (tier) {
    case "P0":
      return "border-red-500/50 bg-red-500/20 text-red-200";
    case "P1":
      return "border-orange-500/50 bg-orange-500/20 text-orange-200";
    case "P2":
      return "border-amber-500/50 bg-amber-500/20 text-amber-200";
    default:
      return "border-sky-500/40 bg-sky-500/15 text-sky-200";
  }
}

export function RescuePriorityPanel({
  incidentIds,
  evaluation,
  onEvaluationChange,
}: RescuePriorityPanelProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [plan, setPlan] = useState<RescuePlan | null>(null);
  const [simulation, setSimulation] = useState<RescueSimulation | null>(null);
  const [reserveFraction, setReserveFraction] = useState(0.2);
  const [targetMinutes, setTargetMinutes] = useState(30);
  const unavailableIds = ["SYN-FIRE_TRUCK-01"];
  const [decision, setDecision] = useState<"ACCEPT" | "MODIFY" | "REJECT">(
    "ACCEPT"
  );
  const [operatorName, setOperatorName] = useState("duty-commander");
  const [justification, setJustification] = useState(
    "Reviewed priority tiers, response slack, and synthetic resource allocation."
  );
  const [reviews, setReviews] = useState<OperatorReview[]>([]);
  const [reviewSaved, setReviewSaved] = useState<string | null>(null);

  async function handleEvaluate() {
    setLoading(true);
    setError(null);
    try {
      const res = await evaluatePriorities({
        incident_ids: incidentIds.length ? incidentIds : undefined,
        include_smoke: true,
        include_temporal_refresh: false,
      });
      onEvaluationChange(res);
      const opt = await optimizeRescueResources({
        evaluate_id: res.evaluate_id,
        reserve_fraction: reserveFraction,
        target_minutes: targetMinutes,
      });
      setPlan(opt);
      setSimulation(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  async function handleOptimize() {
    if (!evaluation) return;
    setLoading(true);
    setError(null);
    try {
      const opt = await optimizeRescueResources({
        evaluate_id: evaluation.evaluate_id,
        reserve_fraction: reserveFraction,
        target_minutes: targetMinutes,
      });
      setPlan(opt);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  async function handleSimulate() {
    if (!evaluation) return;
    setLoading(true);
    setError(null);
    try {
      const sim = await simulateRescueResources({
        evaluate_id: evaluation.evaluate_id,
        unavailable_resource_ids: unavailableIds,
        reserve_fraction: reserveFraction,
        target_minutes: targetMinutes,
      });
      setSimulation(sim);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  async function handleReview(e: React.FormEvent) {
    e.preventDefault();
    if (!evaluation) return;
    setLoading(true);
    setError(null);
    setReviewSaved(null);
    try {
      const rev = await submitOperatorReview({
        evaluate_id: evaluation.evaluate_id,
        decision,
        operator: operatorName.trim() || "operator",
        justification: justification.trim() || "Advisory review recorded.",
      });
      setReviewSaved(`Recorded ${rev.decision} (${rev.review_id})`);
      const hist = await fetchCommandHistory(10);
      setReviews(hist.operator_reviews);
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
            <ShieldAlert className="h-4 w-4 text-[#EF4444]" />
            <h2 className="text-sm font-semibold text-white">
              Multi-Incident RescuePriority Command Center
            </h2>
          </div>
          <p className="mt-1 text-xs text-white/60">
            Life-safety tiers (P0–P3), response slack, and synthetic resource
            allocation. All dispatch decisions require human approval.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleEvaluate()}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg border border-[#38BDF8]/40 bg-[#38BDF8]/15 px-3.5 py-2 font-mono text-xs font-medium text-[#7DD3FC] hover:bg-[#38BDF8]/25 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          {evaluation ? "Re-evaluate Priorities" : "Evaluate Active Priorities"}
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-200">
          {error}
        </div>
      )}

      {evaluation && (
        <>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <StatCard
              label="Active Incidents"
              value={String(evaluation.summary.incident_count)}
            />
            <StatCard
              label="P0 Immediate"
              value={String(evaluation.summary.p0_incident_count)}
              accent="text-red-300"
            />
            <StatCard
              label="Known Pop. at Risk"
              value={
                evaluation.summary.known_population_at_risk_estimate !== null
                  ? evaluation.summary.known_population_at_risk_estimate.toLocaleString()
                  : "Unknown"
              }
            />
            <StatCard
              label="Min Response Slack"
              value={
                evaluation.summary.minimum_response_slack_minutes !== null
                  ? `${evaluation.summary.minimum_response_slack_minutes.toFixed(0)} min`
                  : "N/A"
              }
              accent={
                (evaluation.summary.minimum_response_slack_minutes ?? 99) <= 5
                  ? "text-red-300"
                  : "text-emerald-300"
              }
            />
          </div>

          <div className="space-y-2.5">
            <h3 className="font-mono text-[11px] uppercase tracking-wider text-white/60">
              Ranked Active Incidents
            </h3>
            {evaluation.incidents.map((inc, idx) => (
              <div
                key={inc.incident_id}
                className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-white/50">
                      #{idx + 1}
                    </span>
                    <span className="font-mono text-sm font-semibold text-white">
                      {inc.incident_id}
                    </span>
                    <span
                      className={`rounded border px-2 py-0.5 font-mono text-[10px] font-semibold ${tierBadgeClass(
                        inc.priority_tier
                      )}`}
                    >
                      {inc.priority_tier} · {inc.explanation.tier_label}
                    </span>
                  </div>
                  <span className="font-mono text-xs font-semibold text-[#F6D583]">
                    Score: {inc.priority_score.toFixed(1)}/100
                  </span>
                </div>

                <div className="mt-2.5 grid grid-cols-2 gap-2 text-xs text-white/75 sm:grid-cols-4">
                  <div className="flex items-center gap-1.5">
                    <Users className="h-3.5 w-3.5 text-white/40" />
                    <span>
                      Pop:{" "}
                      {inc.population.known_total_estimate !== null
                        ? inc.population.known_total_estimate.toLocaleString()
                        : "Unknown (not zero)"}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Clock className="h-3.5 w-3.5 text-white/40" />
                    <span>
                      ETI:{" "}
                      {inc.time.eti_minutes !== null
                        ? `${inc.time.eti_minutes.toFixed(0)}m`
                        : "N/A"}
                    </span>
                  </div>
                  <div>
                    Slack:{" "}
                    <span
                      className={
                        (inc.time.response_slack_minutes ?? 99) < 0
                          ? "font-semibold text-red-300"
                          : "text-white"
                      }
                    >
                      {inc.time.response_slack_minutes !== null
                        ? `${inc.time.response_slack_minutes.toFixed(0)}m`
                        : "N/A"}
                    </span>
                  </div>
                  <div>
                    Evolution:{" "}
                    <span className="font-mono text-[11px] text-sky-300">
                      {inc.evolution.state ?? "N/A"}
                    </span>
                  </div>
                </div>

                {inc.explanation.reasons.length > 0 && (
                  <ul className="mt-2 list-disc space-y-0.5 pl-4 text-[11px] text-white/70">
                    {inc.explanation.reasons.slice(0, 4).map((r) => (
                      <li key={r}>{r}</li>
                    ))}
                  </ul>
                )}

                <div className="mt-2.5 rounded-lg border border-amber-400/20 bg-amber-400/5 px-2.5 py-1.5 text-[11px] text-amber-200/90">
                  <strong>Advisory:</strong> {inc.explanation.recommended_action}
                </div>
              </div>
            ))}
          </div>

          {evaluation.sectors.length > 0 && (
            <div className="space-y-2">
              <h3 className="font-mono text-[11px] uppercase tracking-wider text-white/60">
                Top Ranked Rescue Sectors ({evaluation.sectors.length})
              </h3>
              <div className="max-h-56 space-y-1.5 overflow-y-auto pr-1">
                {evaluation.sectors.slice(0, 12).map((sec) => (
                  <div
                    key={sec.sector_id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-white/8 bg-white/[0.02] px-3 py-2 text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[10px] text-white/40">
                        #{sec.sector_rank}
                      </span>
                      <span
                        className={`rounded border px-1.5 py-0.5 font-mono text-[10px] ${tierBadgeClass(
                          sec.sector_priority_tier
                        )}`}
                      >
                        {sec.sector_priority_tier}
                      </span>
                      <span className="font-medium text-white">{sec.name}</span>
                      <span className="font-mono text-[10px] text-white/45">
                        ({sec.category})
                      </span>
                    </div>
                    <div className="flex items-center gap-3 font-mono text-[11px] text-white/70">
                      <span>
                        Pop:{" "}
                        {sec.population_estimate !== null
                          ? sec.population_estimate.toLocaleString()
                          : "Unknown"}
                      </span>
                      <span>Score: {sec.sector_priority_score.toFixed(1)}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Resource Optimization & What-If */}
          <div className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Sliders className="h-4 w-4 text-[#38BDF8]" />
                <h3 className="text-xs font-semibold uppercase tracking-wider text-white">
                  Resource Allocation & What-If Simulator
                </h3>
              </div>
              <span className="rounded border border-amber-400/30 bg-amber-400/10 px-2 py-0.5 font-mono text-[10px] text-amber-200">
                SYNTHETIC INVENTORY
              </span>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <label className="block text-xs text-white/70">
                Regional Reserve Fraction: {(reserveFraction * 100).toFixed(0)}%
                <input
                  type="range"
                  min={0}
                  max={0.5}
                  step={0.05}
                  value={reserveFraction}
                  onChange={(e) => setReserveFraction(Number(e.target.value))}
                  className="mt-1 w-full accent-[#38BDF8]"
                />
              </label>
              <label className="block text-xs text-white/70">
                Target Response Window: {targetMinutes} min
                <input
                  type="range"
                  min={15}
                  max={90}
                  step={5}
                  value={targetMinutes}
                  onChange={(e) => setTargetMinutes(Number(e.target.value))}
                  className="mt-1 w-full accent-[#38BDF8]"
                />
              </label>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => void handleOptimize()}
                disabled={loading}
                className="rounded-lg border border-[#38BDF8]/40 bg-[#38BDF8]/15 px-3 py-1.5 font-mono text-xs text-[#7DD3FC] hover:bg-[#38BDF8]/25 disabled:opacity-50"
              >
                Re-run Optimizer
              </button>
              <button
                type="button"
                onClick={() => void handleSimulate()}
                disabled={loading}
                className="rounded-lg border border-purple-400/40 bg-purple-500/15 px-3 py-1.5 font-mono text-xs text-purple-200 hover:bg-purple-500/25 disabled:opacity-50"
              >
                Simulate Loss of {unavailableIds.join(", ")}
              </button>
            </div>

            {plan && (
              <div className="space-y-2 pt-1">
                <div className="grid grid-cols-3 gap-2 text-center font-mono text-xs">
                  <div className="rounded-lg border border-white/10 bg-white/[0.02] p-2">
                    <div className="text-[10px] text-white/50">Assigned</div>
                    <div className="text-sm font-semibold text-emerald-300">
                      {plan.summary.assigned_count}
                    </div>
                  </div>
                  <div className="rounded-lg border border-white/10 bg-white/[0.02] p-2">
                    <div className="text-[10px] text-white/50">Unmet Needs</div>
                    <div className="text-sm font-semibold text-amber-300">
                      {plan.summary.unmet_count}
                    </div>
                  </div>
                  <div className="rounded-lg border border-white/10 bg-white/[0.02] p-2">
                    <div className="text-[10px] text-white/50">P0 Covered</div>
                    <div className="text-sm font-semibold text-sky-300">
                      {plan.summary.p0_covered_sector_count}/
                      {plan.summary.p0_sector_count}
                    </div>
                  </div>
                </div>

                {plan.assignments.length > 0 && (
                  <div className="max-h-40 space-y-1 overflow-y-auto pr-1">
                    {plan.assignments.map((a) => (
                      <div
                        key={a.assignment_id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded border border-white/8 bg-white/[0.02] px-2.5 py-1.5 text-[11px]"
                      >
                        <span className="font-mono text-sky-300">
                          {a.resource_id} ({a.resource_type})
                        </span>
                        <span className="text-white/80">→ {a.sector_name}</span>
                        <span className="font-mono text-white/60">
                          ETA {a.travel_time_minutes.toFixed(0)}m
                        </span>
                      </div>
                    ))}
                  </div>
                )}

                <p className="text-[11px] text-white/50">{plan.summary.statement}</p>
              </div>
            )}

            {simulation && (
              <div className="rounded-lg border border-purple-400/30 bg-purple-500/10 p-3 text-xs text-purple-100">
                <div className="flex items-center gap-1.5 font-semibold">
                  <AlertTriangle className="h-3.5 w-3.5" />
                  What-If Comparison
                </div>
                <p className="mt-1 text-[11px] text-purple-100/80">
                  {simulation.comparison.statement}
                </p>
                <div className="mt-2 flex gap-4 font-mono text-[11px]">
                  <span>
                    Baseline assigned: {simulation.baseline.summary.assigned_count}
                  </span>
                  <span>
                    Scenario assigned: {simulation.scenario.summary.assigned_count}
                  </span>
                  <span>
                    Scenario unmet: {simulation.scenario.summary.unmet_count}
                  </span>
                </div>
              </div>
            )}
          </div>

          {/* Human Operator Review */}
          <form
            onSubmit={(e) => void handleReview(e)}
            className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-4 space-y-3"
          >
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              <h3 className="text-xs font-semibold uppercase tracking-wider text-white">
                Human Operator Decision & Audit Log
              </h3>
            </div>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              <select
                value={decision}
                onChange={(e) =>
                  setDecision(e.target.value as "ACCEPT" | "MODIFY" | "REJECT")
                }
                className="rounded-lg border border-white/15 bg-[#050814] px-2.5 py-1.5 text-xs text-white"
              >
                <option value="ACCEPT">ACCEPT Advisory Plan</option>
                <option value="MODIFY">MODIFY Allocation</option>
                <option value="REJECT">REJECT / Override</option>
              </select>
              <input
                type="text"
                value={operatorName}
                onChange={(e) => setOperatorName(e.target.value)}
                placeholder="Operator ID"
                className="rounded-lg border border-white/15 bg-[#050814] px-2.5 py-1.5 text-xs text-white"
              />
            </div>
            <textarea
              rows={2}
              value={justification}
              onChange={(e) => setJustification(e.target.value)}
              placeholder="Required justification for audit trail..."
              className="w-full rounded-lg border border-white/15 bg-[#050814] px-2.5 py-1.5 text-xs text-white"
            />
            <div className="flex items-center justify-between gap-2">
              <button
                type="submit"
                disabled={loading}
                className="rounded-lg border border-emerald-400/40 bg-emerald-500/15 px-3 py-1.5 font-mono text-xs text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-50"
              >
                Record Operator Decision
              </button>
              {reviewSaved && (
                <span className="font-mono text-[11px] text-emerald-300">
                  {reviewSaved}
                </span>
              )}
            </div>
            {reviews.length > 0 && (
              <div className="space-y-1 border-t border-white/10 pt-2">
                {reviews.slice(0, 3).map((r) => (
                  <div
                    key={r.review_id}
                    className="font-mono text-[10px] text-white/60"
                  >
                    [{r.decision}] by {r.operator} — {r.justification}
                  </div>
                ))}
              </div>
            )}
          </form>
        </>
      )}
    </div>
  );
}

function StatCard({
  label,
  value,
  accent = "text-white",
}: {
  label: string;
  value: string;
  accent?: string;
}) {
  return (
    <div className="rounded-xl border border-white/10 bg-[#080d1b]/80 p-3">
      <div className="font-mono text-[10px] uppercase tracking-wider text-white/50">
        {label}
      </div>
      <div className={`mt-1 font-mono text-lg font-semibold ${accent}`}>
        {value}
      </div>
    </div>
  );
}
