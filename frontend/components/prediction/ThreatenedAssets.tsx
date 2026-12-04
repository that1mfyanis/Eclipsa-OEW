"use client";

import React from "react";
import { AlertTriangle, Clock, ShieldAlert } from "lucide-react";
import { cn, getThreatColor } from "@/lib/utils";
import type { ForecastHorizon, GeographicAsset } from "@/types/wildfire";

interface ThreatenedAssetsProps {
  assets: GeographicAsset[];
  horizon: ForecastHorizon;
}

export function ThreatenedAssets({ assets, horizon }: ThreatenedAssetsProps) {
  const withinHorizon = assets.filter((a) => a.forecastHorizon <= horizon);

  return (
    <section className="cosmic-glass rounded-xl p-3.5">
      <div className="mb-3 flex items-center justify-between border-b border-[#94A3B8]/13 pb-2">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-[#F87171]" />
          <h3 className="font-display text-[13px] font-medium text-[#E2E8F0]">
            Potentially Affected Locations
          </h3>
        </div>
        <span className="cosmic-well rounded-md px-1.5 py-0.5 font-mono text-[10px] text-[#94A3B8]">
          ≤ +{horizon}h
        </span>
      </div>

      {withinHorizon.length === 0 ? (
        <div className="cosmic-well rounded-lg border-dashed p-4 text-center">
          <p className="text-[12px] font-medium text-[#CBD5E1]">
            No settlements or infrastructure within +{horizon}h envelope
          </p>
          <p className="mt-1 text-[11px] text-[#64748B]">
            Switch to +3h or +6h horizon to evaluate extended exposure.
          </p>
        </div>
      ) : (
        <div className="space-y-2">
          {withinHorizon.map((asset) => {
            const sev = getThreatColor(asset.threatLevel);
            return (
              <div
                key={asset.id}
                className="cosmic-well rounded-lg p-2.5"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="truncate text-[12px] font-medium text-[#E2E8F0]">
                      {asset.name}
                    </p>
                    <p className="font-mono text-[10px] text-[#94A3B8]">
                      {asset.category.replace("_", " ")} •{" "}
                      {asset.distanceFromPredictedPerimeterM} m from predicted edge
                    </p>
                  </div>
                  <span
                    className={cn(
                      "shrink-0 rounded-md border px-1.5 py-0.5 font-mono text-[10px] font-medium",
                      sev.bg,
                      sev.border,
                      sev.text
                    )}
                  >
                    {asset.threatLevel}
                  </span>
                </div>

                <p className="mt-1.5 text-[11px] leading-snug text-[#94A3B8]">
                  {asset.classificationReason}
                </p>

                <div className="mt-2 flex items-center justify-between border-t border-[#94A3B8]/10 pt-1.5 font-mono text-[10px]">
                  <span className="flex items-center gap-1 text-[#F59E0B]">
                    <Clock className="h-3 w-3" />
                    {asset.estimatedTimeToImpactMin !== null
                      ? `Est. ETI ~${asset.estimatedTimeToImpactMin} min`
                      : "Buffer exposure only"}
                  </span>
                  {asset.populationEstimate && (
                    <span className="text-[#64748B]">
                      Est. pop. {asset.populationEstimate.toLocaleString()}
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      <div className="cosmic-well mt-3 flex items-start gap-1.5 rounded-lg px-2.5 py-2 text-[10px] text-[#94A3B8]">
        <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0 text-[#F59E0B]" />
        <span>
          ETI estimates carry model uncertainty. Operator verification & Civil
          Protection review required before issuing public advisories.
        </span>
      </div>
    </section>
  );
}
