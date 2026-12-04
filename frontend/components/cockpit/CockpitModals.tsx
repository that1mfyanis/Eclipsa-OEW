"use client";

import React, { useState } from "react";
import {
  BatteryCharging,
  Clock,
  Flame,
  History,
  Wind,
  X,
} from "lucide-react";
import { cn, formatFlightDuration } from "@/lib/utils";
import type {
  DroneCoveragePlanResult,
  DroneDepot,
  LaunchWindowsResponse,
} from "@/services/droneApi";

export type ActiveCockpitModal =
  | null
  | "hotspot"
  | "wind"
  | "depot"
  | "diff";

interface CockpitModalsProps {
  modal: ActiveCockpitModal;
  onClose: () => void;
  onInjectHotspot: (frpMw: number, latOffset: number, lonOffset: number) => void;
  windSpeedKmh: number;
  windFromDeg: number;
  onApplyWind: (speedKmh: number, fromDeg: number) => Promise<void>;
  depots: DroneDepot[];
  selectedDepotId: string;
  depotAvailable: boolean;
  batteryPct: number;
  maxGustKmh: number | null;
  coveragePlan: DroneCoveragePlanResult | null;
  launchWindows: LaunchWindowsResponse | null;
  onUpdateDepotPlan: (params: {
    depotId: string;
    available: boolean;
    batteryPct: number;
    maxGustKmh: number | null;
  }) => Promise<void>;
  onCheckLaunchWindows: () => Promise<void>;
  baselineSnapshot: {
    windSpeedKmh: number;
    windFromDeg: number;
    batteryPct: number;
    decision: string;
    coveragePct: number;
    returnBatteryPct: number | null;
    etiLabel: string;
  };
  currentSnapshot: {
    windSpeedKmh: number;
    windFromDeg: number;
    batteryPct: number;
    decision: string;
    coveragePct: number;
    returnBatteryPct: number | null;
    etiLabel: string;
    reasonCodes: string[];
  };
  scenarioDiffRaw: Record<string, unknown> | null;
}

export function CockpitModals({
  modal,
  onClose,
  onInjectHotspot,
  windSpeedKmh,
  windFromDeg,
  onApplyWind,
  depots,
  selectedDepotId,
  depotAvailable,
  batteryPct,
  maxGustKmh,
  coveragePlan,
  launchWindows,
  onUpdateDepotPlan,
  onCheckLaunchWindows,
  baselineSnapshot,
  currentSnapshot,
  scenarioDiffRaw,
}: CockpitModalsProps) {
  const [frp, setFrp] = useState(118);
  const [latOff, setLatOff] = useState(0.008);
  const [lonOff, setLonOff] = useState(0.012);

  const [windSpd, setWindSpd] = useState(windSpeedKmh);
  const [windDir, setWindDir] = useState(windFromDeg);

  const [depotId, setDepotId] = useState(selectedDepotId);
  const [avail, setAvail] = useState(depotAvailable);
  const [batt, setBatt] = useState(batteryPct);
  const [gustLimit, setGustLimit] = useState<string>(
    maxGustKmh !== null ? String(maxGustKmh) : ""
  );
  const [busy, setBusy] = useState(false);

  if (!modal) return null;

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-[#04060E]/72 p-4 backdrop-blur-md">
      <div className="astro-glass-elevated w-full max-w-xl rounded-2xl">
        {/* Modal Header */}
        <div className="flex items-center justify-between border-b border-[#E5B84B]/20 px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            {modal === "hotspot" && <Flame className="h-4 w-4 text-[#F6D583]" />}
            {modal === "wind" && <Wind className="h-4 w-4 text-[#E5B84B]" />}
            {modal === "depot" && (
              <BatteryCharging className="h-4 w-4 text-[#F6D583]" />
            )}
            {modal === "diff" && <History className="h-4 w-4 text-[#E5B84B]" />}
            <h3 className="font-display text-[15px] font-medium text-white">
              {modal === "hotspot" && "Injecter un point chaud synthétique"}
              {modal === "wind" && "Modifier les conditions de vent (Scénario M11)"}
              {modal === "depot" && "État du dépôt, batterie UAV & fenêtres de lancement"}
              {modal === "diff" && "Comparaison Avant / Après (Scénario & Révision)"}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="font-light rounded-lg p-1 text-white transition-colors hover:bg-[#1E2D4B]/50 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="max-h-[75vh] overflow-y-auto p-5 text-[12px]">
          {modal === "hotspot" && (
            <div className="space-y-3.5">
              <p className="font-light text-white">
                Ajoute une détection thermique synthétique (FIRMS/VIIRS) et
                réévalue l&apos;intensité FRP ainsi que les alertes d&apos;escalade.
              </p>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    FRP (MW)
                  </label>
                  <input
                    type="number"
                    value={frp}
                    onChange={(e) => setFrp(Number(e.target.value))}
                    className="font-medium astro-well mt-1 w-full rounded-lg px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  />
                </div>
                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Δ Lat (°)
                  </label>
                  <input
                    type="number"
                    step="0.002"
                    value={latOff}
                    onChange={(e) => setLatOff(Number(e.target.value))}
                    className="font-medium astro-well mt-1 w-full rounded-lg px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  />
                </div>
                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Δ Lon (°)
                  </label>
                  <input
                    type="number"
                    step="0.002"
                    value={lonOff}
                    onChange={(e) => setLonOff(Number(e.target.value))}
                    className="font-medium astro-well mt-1 w-full rounded-lg px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="font-normal astro-well astro-hover rounded-lg px-3.5 py-1.5 text-white hover:text-white"
                >
                  Annuler
                </button>
                <button
                  type="button"
                  onClick={() => {
                    onInjectHotspot(frp, latOff, lonOff);
                    onClose();
                  }}
                  className="astro-btn-gold rounded-lg px-4 py-1.5 font-semibold"
                >
                  Injecter le point chaud
                </button>
              </div>
            </div>
          )}

          {modal === "wind" && (
            <div className="space-y-3.5">
              <p className="font-light text-white">
                Injecte un événement météo synthétique (`wind_override`) dans le
                moteur M8/M11, recalcule la faisabilité UAV et l&apos;axe de
                propagation.
              </p>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Vitesse du vent (km/h)
                  </label>
                  <input
                    type="number"
                    min="0"
                    max="95"
                    value={windSpd}
                    onChange={(e) => setWindSpd(Number(e.target.value))}
                    className="font-medium astro-well mt-1 w-full rounded-lg px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  />
                  <span className="font-light mt-1 block font-mono text-[10px] text-white">
                    Limite Atlas-Recon-X1: 42 km/h (11.67 m/s)
                  </span>
                </div>
                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Direction FROM (°)
                  </label>
                  <input
                    type="number"
                    min="0"
                    max="359"
                    value={windDir}
                    onChange={(e) => setWindDir(Number(e.target.value))}
                    className="font-medium astro-well mt-1 w-full rounded-lg px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  />
                  <span className="font-light mt-1 block font-mono text-[10px] text-white">
                    315° = NO • 270° = O • 90° = E
                  </span>
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="font-normal astro-well astro-hover rounded-lg px-3.5 py-1.5 text-white"
                >
                  Annuler
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    try {
                      await onApplyWind(windSpd, windDir);
                      onClose();
                    } finally {
                      setBusy(false);
                    }
                  }}
                  className="astro-btn-gold rounded-lg px-4 py-1.5 font-semibold"
                >
                  {busy ? "Recalcul M8/M9..." : "Appliquer & Replanifier"}
                </button>
              </div>
            </div>
          )}

          {modal === "depot" && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Dépôt UAV (Atlas-Recon-X1)
                  </label>
                  <select
                    value={depotId}
                    onChange={(e) => setDepotId(e.target.value)}
                    className="font-medium astro-well mt-1 w-full rounded-lg bg-[#080D1B] px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  >
                    {depots.map((d) => (
                      <option key={d.depot_id} value={d.depot_id}>
                        {d.depot_id} — {d.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex items-end">
                  <label className="astro-well flex w-full cursor-pointer items-center justify-between rounded-lg px-3 py-2">
                    <span className="font-normal text-white">
                      Dépôt disponible (Override synthétique)
                    </span>
                    <input
                      type="checkbox"
                      checked={avail}
                      onChange={(e) => setAvail(e.target.checked)}
                      className="h-4 w-4 accent-[#E5B84B]"
                    />
                  </label>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <div className="flex justify-between text-[11px]">
                    <span className="font-light font-mono uppercase tracking-wider text-white">
                      Batterie initiale (%)
                    </span>
                    <span className="font-mono font-medium text-[#F6D583]">
                      {batt}%
                    </span>
                  </div>
                  <input
                    type="range"
                    min="10"
                    max="100"
                    value={batt}
                    onChange={(e) => setBatt(Number(e.target.value))}
                    className="mt-2 w-full accent-[#E5B84B]"
                  />
                  <span className="font-light block font-mono text-[10px] text-white">
                    Réserve RTB obligatoire: 20%
                  </span>
                </div>

                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Limite rafale optionnelle (km/h)
                  </label>
                  <input
                    type="number"
                    placeholder="Non configurée"
                    value={gustLimit}
                    onChange={(e) => setGustLimit(e.target.value)}
                    className="font-medium astro-well mt-1 w-full rounded-lg px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  />
                </div>
              </div>

              {coveragePlan && (
                <div className="astro-well rounded-xl p-3 font-mono text-[11px]">
                  <div className="flex items-center justify-between">
                    <span className="font-light text-white">Résultat M8/M9:</span>
                    <span
                      className={cn(
                        "rounded-md px-2 py-0.5 font-medium",
                        coveragePlan.feasibility.decision === "SIMULATED_GO"
                          ? "bg-[#22C55E]/15 text-[#4ADE80]"
                          : coveragePlan.feasibility.decision === "SIMULATED_NO_GO"
                            ? "bg-[#EF4444]/15 text-[#FCA5A5]"
                            : "bg-[#F59E0B]/15 text-[#FCD34D]"
                      )}
                    >
                      {coveragePlan.feasibility.decision}
                    </span>
                  </div>
                  <div className="font-normal mt-1.5 text-white tabular-nums">
                    Couverture: {Math.round(coveragePlan.coverage_fraction * 100)}% •
                    Marge batterie:{" "}
                    {coveragePlan.feasibility.battery_margin_pct !== undefined &&
                    coveragePlan.feasibility.battery_margin_pct !== null
                      ? `${coveragePlan.feasibility.battery_margin_pct.toFixed(1)}%`
                      : "N/A"}
                    {coveragePlan.feasibility.durations?.total_s
                      ? ` • Temps de vol: ${formatFlightDuration(coveragePlan.feasibility.durations.total_s)}`
                      : ""}
                  </div>
                  {coveragePlan.feasibility.reason_codes.length > 0 && (
                    <div className="font-light mt-1 text-[10px] text-white">
                      Codes: {coveragePlan.feasibility.reason_codes.join(", ")}
                    </div>
                  )}
                </div>
              )}

              {launchWindows && (
                <div className="astro-well rounded-xl p-3">
                  <div className="mb-2 flex items-center justify-between text-[11px]">
                    <span className="flex items-center gap-1.5 font-medium text-white">
                      <Clock className="h-3.5 w-3.5 text-[#E5B84B]" />
                      Fenêtres de lancement (6h)
                    </span>
                    <span className="font-mono text-[10px] text-[#F6D583]">
                      {launchWindows.outcome}
                    </span>
                  </div>
                  <div className="grid grid-cols-4 gap-1.5 sm:grid-cols-7 font-mono text-[10px]">
                    {launchWindows.windows.map((w) => (
                      <div
                        key={w.launch_at}
                        className={cn(
                          "rounded-lg border p-1.5 text-center",
                          w.decision === "SIMULATED_GO"
                            ? "border-[#22C55E]/35 bg-[#22C55E]/12 text-[#4ADE80]"
                            : w.decision === "SIMULATED_NO_GO"
                              ? "border-[#EF4444]/35 bg-[#EF4444]/12 text-[#FCA5A5]"
                              : "border-[#F59E0B]/35 bg-[#F59E0B]/12 text-[#FCD34D]"
                        )}
                      >
                        <div className="font-semibold">
                          {w.launch_at.slice(11, 16)}Z
                        </div>
                        <div className="text-[9px]">
                          {w.decision === "SIMULATED_GO"
                            ? "GO"
                            : w.decision === "SIMULATED_NO_GO"
                              ? "NO GO"
                              : "UNK"}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex flex-wrap justify-between gap-2 pt-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    try {
                      await onCheckLaunchWindows();
                    } finally {
                      setBusy(false);
                    }
                  }}
                  className="rounded-lg border border-[#E5B84B]/40 bg-[#E5B84B]/12 px-3 py-1.5 font-medium text-[#F6D583] hover:bg-[#E5B84B]/22"
                >
                  Scanner fenêtres (+6h)
                </button>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={onClose}
                    className="font-normal astro-well astro-hover rounded-lg px-3.5 py-1.5 text-white"
                  >
                    Fermer
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        await onUpdateDepotPlan({
                          depotId,
                          available: avail,
                          batteryPct: batt,
                          maxGustKmh: gustLimit ? Number(gustLimit) : null,
                        });
                        onClose();
                      } finally {
                        setBusy(false);
                      }
                    }}
                    className="astro-btn-gold rounded-lg px-4 py-1.5 font-semibold"
                  >
                    {busy ? "Planification..." : "Calculer Route & Batterie"}
                  </button>
                </div>
              </div>
            </div>
          )}

          {modal === "diff" && (
            <div className="space-y-3.5">
              <div className="grid grid-cols-2 gap-3 font-mono text-[11px] tabular-nums">
                <div className="astro-well rounded-xl p-3 space-y-1.5">
                  <div className="text-[10px] font-medium uppercase tracking-wider text-white">
                    Avant (Baseline rev 0)
                  </div>
                  <div>
                    Vent: {baselineSnapshot.windSpeedKmh} km/h (
                    {baselineSnapshot.windFromDeg}°)
                  </div>
                  <div>Batterie init: {baselineSnapshot.batteryPct}%</div>
                  <div>Décision: {baselineSnapshot.decision}</div>
                  <div>Couverture: {baselineSnapshot.coveragePct}%</div>
                  <div>
                    Batterie retour: {baselineSnapshot.returnBatteryPct ?? "N/A"}%
                  </div>
                  <div>ETI Hôpital Azazga: {baselineSnapshot.etiLabel}</div>
                </div>

                <div className="rounded-xl border border-[#E5B84B]/35 bg-[#121933]/60 p-3 space-y-1.5">
                  <div className="text-[10px] font-medium uppercase tracking-wider text-[#F6D583]">
                    Après (État courant)
                  </div>
                  <div>
                    Vent: {currentSnapshot.windSpeedKmh} km/h (
                    {currentSnapshot.windFromDeg}°)
                  </div>
                  <div>Batterie init: {currentSnapshot.batteryPct}%</div>
                  <div
                    className={cn(
                      "font-semibold",
                      currentSnapshot.decision === "SIMULATED_GO"
                        ? "text-[#4ADE80]"
                        : "text-[#FCA5A5]"
                    )}
                  >
                    Décision: {currentSnapshot.decision}
                  </div>
                  <div>Couverture: {currentSnapshot.coveragePct}%</div>
                  <div>
                    Batterie retour: {currentSnapshot.returnBatteryPct ?? "N/A"}%
                  </div>
                  <div>ETI Hôpital Azazga: {currentSnapshot.etiLabel}</div>
                </div>
              </div>

              {currentSnapshot.reasonCodes.length > 0 && (
                <div className="font-normal astro-well rounded-lg p-2.5 font-mono text-[10px] text-white">
                  Motifs M8: {currentSnapshot.reasonCodes.join(" • ")}
                </div>
              )}

              {scenarioDiffRaw && (
                <pre className="font-light astro-well max-h-40 overflow-auto rounded-lg p-2.5 font-mono text-[10px] text-white">
                  {JSON.stringify(scenarioDiffRaw, null, 2)}
                </pre>
              )}

              <div className="flex justify-end pt-1">
                <button
                  type="button"
                  onClick={onClose}
                  className="font-medium astro-well astro-hover rounded-lg px-4 py-1.5 text-white"
                >
                  Fermer
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
