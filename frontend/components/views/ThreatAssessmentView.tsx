"use client";

import React, { useMemo, useState } from "react";
import {
  Building2,
  GraduationCap,
  Home,
  Info,
  Route,
  ShieldAlert,
  Trees,
  Zap,
} from "lucide-react";
import { FireMap } from "@/components/map/FireMap";
import { cn, getThreatColor } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";
import type { AssetCategory, ThreatLevel } from "@/types/wildfire";

const CATEGORY_OPTIONS: Array<{ value: "ALL" | AssetCategory; label: string }> = [
  { value: "ALL", label: "All Asset Categories" },
  { value: "SETTLEMENT", label: "Settlements" },
  { value: "PROTECTED_FOREST", label: "Protected Forests" },
  { value: "HOSPITAL", label: "Hospitals" },
  { value: "SCHOOL", label: "Schools" },
  { value: "ROAD", label: "Roads" },
  { value: "INFRASTRUCTURE", label: "Critical Infrastructure" },
];

const SEVERITY_OPTIONS: Array<"ALL" | ThreatLevel> = [
  "ALL",
  "CRITICAL",
  "HIGH",
  "MODERATE",
  "LOW",
];

function getCategoryIcon(cat: AssetCategory) {
  switch (cat) {
    case "SETTLEMENT":
      return Home;
    case "PROTECTED_FOREST":
      return Trees;
    case "HOSPITAL":
      return Building2;
    case "SCHOOL":
      return GraduationCap;
    case "ROAD":
      return Route;
    case "INFRASTRUCTURE":
      return Zap;
  }
}

export function ThreatAssessmentView() {
  const {
    assets,
    selectedRegionId,
    focusIncidentOnMap,
    requestConfirmation,
  } = useCommandStore();

  const [categoryFilter, setCategoryFilter] = useState<"ALL" | AssetCategory>(
    "ALL"
  );
  const [severityFilter, setSeverityFilter] = useState<"ALL" | ThreatLevel>(
    "ALL"
  );
  const [flaggedForReview, setFlaggedForReview] = useState<string[]>([]);

  const filteredAssets = useMemo(() => {
    return assets
      .filter((a) => {
        if (
          selectedRegionId !== "ALL_NORTH" &&
          a.regionId !== selectedRegionId
        ) {
          return false;
        }
        if (categoryFilter !== "ALL" && a.category !== categoryFilter) {
          return false;
        }
        if (severityFilter !== "ALL" && a.threatLevel !== severityFilter) {
          return false;
        }
        return true;
      })
      .sort((a, b) => {
        const order: Record<ThreatLevel, number> = {
          CRITICAL: 0,
          HIGH: 1,
          MODERATE: 2,
          LOW: 3,
        };
        return order[a.threatLevel] - order[b.threatLevel];
      });
  }, [assets, selectedRegionId, categoryFilter, severityFilter]);

  const counts = useMemo(() => {
    const base = { CRITICAL: 0, HIGH: 0, MODERATE: 0, LOW: 0 };
    for (const a of filteredAssets) base[a.threatLevel]++;
    return base;
  }, [filteredAssets]);

  return (
    <div className="space-y-4">
      {/* Advisory Policy Banner (No Automatic Evacuations) */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#F59E0B]/35 bg-[#F59E0B]/8 px-3.5 py-2.5 text-[12px] text-[#F1F5F9]">
        <div className="flex items-center gap-2">
          <Info className="h-4 w-4 shrink-0 text-[#F59E0B]" />
          <span>
            Threat classifications identify exposure against simulated +1h/+3h/+6h
            fire fronts.{" "}
            <strong className="font-semibold">
              ForestGuard never issues automatic evacuation orders
            </strong>{" "}
            — civil authorities must review and authorize protective action.
          </span>
        </div>
        <span className="font-mono text-[10px] text-[#F59E0B]">
          HUMAN-IN-THE-LOOP REQUIRED
        </span>
      </div>

      {/* Severity Breakdown Bar */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {(["CRITICAL", "HIGH", "MODERATE", "LOW"] as const).map((lvl) => {
          const tone = getThreatColor(lvl);
          return (
            <button
              key={lvl}
              type="button"
              onClick={() =>
                setSeverityFilter((cur) => (cur === lvl ? "ALL" : lvl))
              }
              className={cn(
                "flex items-center justify-between rounded-lg border p-3 text-left transition-colors",
                severityFilter === lvl
                  ? `${tone.border} ${tone.bg}`
                  : "border-[#253347] bg-[#101925] hover:border-[#334661]"
              )}
            >
              <div>
                <span className="font-mono text-[10px] font-semibold text-[#94A3B8]">
                  {lvl} THREAT
                </span>
                <p
                  className={cn(
                    "mt-0.5 font-mono text-[20px] font-semibold tabular-nums",
                    tone.text
                  )}
                >
                  {counts[lvl]}
                </p>
              </div>
              <ShieldAlert className={cn("h-5 w-5", tone.text)} />
            </button>
          );
        })}
      </div>

      {/* Map + Filterable Threat Table */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="xl:col-span-5">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-[13px] font-semibold text-[#F1F5F9]">
              Geographic Threat Exposure Map
            </h2>
            <span className="font-mono text-[10px] text-[#94A3B8]">
              Click marker or row to inspect
            </span>
          </div>
          <FireMap heightClass="h-[520px]" />
        </div>

        <div className="flex flex-col rounded-lg border border-[#253347] bg-[#101925] xl:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#253347] px-3.5 py-3">
            <div>
              <h2 className="text-[13px] font-semibold text-[#F1F5F9]">
                Threatened Places & Critical Assets
              </h2>
              <p className="text-[11px] text-[#94A3B8]">
                {filteredAssets.length} locations intersecting or bordering
                predicted fire horizons
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Filter by asset category"
                value={categoryFilter}
                onChange={(e) =>
                  setCategoryFilter(e.target.value as "ALL" | AssetCategory)
                }
                className="rounded-md border border-[#253347] bg-[#0B111B] px-2.5 py-1.5 text-[11px] text-[#CBD5E1] focus:border-[#38BDF8] focus:outline-none"
              >
                {CATEGORY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by threat severity"
                value={severityFilter}
                onChange={(e) =>
                  setSeverityFilter(e.target.value as "ALL" | ThreatLevel)
                }
                className="rounded-md border border-[#253347] bg-[#0B111B] px-2.5 py-1.5 text-[11px] text-[#CBD5E1] focus:border-[#38BDF8] focus:outline-none"
              >
                {SEVERITY_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt === "ALL" ? "All Severities" : opt}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex-1 divide-y divide-[#253347]/70 overflow-y-auto max-h-[500px]">
            {filteredAssets.length === 0 ? (
              <div className="p-8 text-center text-[12px] text-[#94A3B8]">
                No threatened locations match current category and severity
                filters.
              </div>
            ) : (
              filteredAssets.map((asset) => {
                const Icon = getCategoryIcon(asset.category);
                const sev = getThreatColor(asset.threatLevel);
                const isFlagged = flaggedForReview.includes(asset.id);
                return (
                  <div
                    key={asset.id}
                    className="p-3.5 transition-colors hover:bg-[#141F2D]/60"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="flex items-start gap-2.5">
                        <div
                          className={cn(
                            "mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded border",
                            sev.bg,
                            sev.border,
                            sev.text
                          )}
                        >
                          <Icon className="h-3.5 w-3.5" />
                        </div>
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <button
                              type="button"
                              onClick={() =>
                                focusIncidentOnMap(asset.linkedIncidentId, false)
                              }
                              className="text-[13px] font-semibold text-[#F1F5F9] hover:text-[#38BDF8]"
                            >
                              {asset.name}
                            </button>
                            <span className="rounded border border-[#253347] bg-[#0B111B] px-1.5 py-0.5 font-mono text-[9px] text-[#94A3B8]">
                              {asset.category.replace("_", " ")}
                            </span>
                            <span className="font-mono text-[10px] text-[#64748B]">
                              {asset.wilaya}
                            </span>
                          </div>
                          <p className="mt-1 text-[11px] leading-relaxed text-[#CBD5E1]">
                            {asset.classificationReason}
                          </p>
                        </div>
                      </div>

                      <span
                        className={cn(
                          "shrink-0 rounded border px-2 py-0.5 font-mono text-[10px] font-semibold",
                          sev.bg,
                          sev.border,
                          sev.text
                        )}
                      >
                        {asset.threatLevel}
                      </span>
                    </div>

                    <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-[#253347]/50 pt-2 font-mono text-[11px] tabular-nums">
                      <div className="flex flex-wrap items-center gap-3 text-[#94A3B8]">
                        <span>
                          Dist:{" "}
                          <strong className="text-[#F1F5F9]">
                            {asset.distanceFromPredictedPerimeterM} m
                          </strong>
                        </span>
                        <span>
                          Horizon:{" "}
                          <strong className="text-[#38BDF8]">
                            +{asset.forecastHorizon}h
                          </strong>
                        </span>
                        <span>
                          ETI:{" "}
                          <strong className="text-[#F59E0B]">
                            {asset.estimatedTimeToImpactMin !== null
                              ? `${asset.estimatedTimeToImpactMin} min`
                              : "Buffer / Outside impact"}
                          </strong>
                        </span>
                        {asset.populationEstimate && (
                          <span>
                            Pop: ~{asset.populationEstimate.toLocaleString()}
                          </span>
                        )}
                      </div>

                      {isFlagged ? (
                        <span className="rounded border border-[#22C55E]/35 bg-[#22C55E]/10 px-2 py-0.5 text-[10px] text-[#22C55E]">
                          Advisory Drafted for Civil Protection
                        </span>
                      ) : (
                        <button
                          type="button"
                          onClick={() =>
                            requestConfirmation({
                              title: `Flag ${asset.name} for Civil Protection Review`,
                              description: `Prepare an operator-verified advisory briefing for ${asset.name} (${asset.wilaya})? No automated evacuation order is sent.`,
                              confirmLabel: "Log Advisory Briefing",
                              severity: "warning",
                              onConfirm: () =>
                                setFlaggedForReview((prev) => [
                                  ...prev,
                                  asset.id,
                                ]),
                            })
                          }
                          className="rounded border border-[#253347] bg-[#0B111B] px-2 py-0.5 text-[10px] font-medium text-[#CBD5E1] hover:border-[#38BDF8]/50 hover:text-[#38BDF8]"
                        >
                          Flag for Review
                        </button>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
