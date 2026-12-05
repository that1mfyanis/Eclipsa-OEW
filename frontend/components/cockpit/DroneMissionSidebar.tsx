"use client";

import React from "react";
import Image from "next/image";
import {
  Battery,
  Clock,
  Crosshair,
  Gauge,
  LocateFixed,
  PanelRightClose,
  PanelRightOpen,
  Pause,
  Play,
  RotateCcw,
  Scan,
} from "lucide-react";
import type { CockpitCopy } from "@/lib/i18n";
import { cn, formatDateTimeUtc, formatFlightDuration } from "@/lib/utils";
import {
  P4_DECISION_LABELS,
  P4_STATUS_LABELS,
  p4ReasonLabel,
  p4WindLine,
  type DroneDecision,
  type DroneFeasibilityView,
  type DroneTelemetrySnapshot,
  type DroneWeatherSample,
} from "@/services/droneApi";
import type { LatLon } from "@/types/wildfire";
import { CameraStreamPanel } from "./CameraStreamPanel";


interface DroneMissionSidebarProps {
  copy: CockpitCopy;
  open: boolean;
  onToggleOpen: () => void;
  missionId: string | null;
  missionDecision: DroneDecision | null;
  missionPhase: string;
  isPlaying: boolean;
  onTogglePlay: () => void;
  onReturnToBase: () => void;
  onResetMission: () => void;
  onVerifyReplay: () => void;
  commandPending: boolean;
  displayCoveragePct: number | null;
  displayReturnBatteryPct: number | null;
  scannedAreaHa: number | null;
  telemetry: DroneTelemetrySnapshot | null;
  dronePosition: LatLon | null;
  batteryRemainingMin: number | null;
  /** True when the battery figures come from telemetry, false when from the P4 plan. */
  batteryInFlight: boolean;
  flightElapsedSec?: number;
  totalFlightSec?: number;
  feasibility: DroneFeasibilityView | null;
  planWind: DroneWeatherSample | null;
  /** Audit 4E: set when the decision comes from an M11 revision instead of the M0 weather. */
  planNote?: string | null;
  droneBackendOnline: boolean;
  droneModel: string | null;
  onOpenFeasibility: () => void;
}

/** Button and chip colours for a P4 decision; grey when there is none. */
function decisionTone(decision: DroneDecision | null): string {
  if (decision === "SIMULATED_GO") return "border border-[#22C55E]/45 bg-[#22C55E]/25 text-[#4ADE80]";
  if (decision === "SIMULATED_NO_GO") return "border border-[#EF4444]/45 bg-[#EF4444]/25 text-[#FCA5A5]";
  if (decision === "SIMULATED_UNDETERMINED") return "border border-[#F59E0B]/45 bg-[#F59E0B]/25 text-[#FCD34D]";
  return "border border-white/25 bg-white/10 text-white";
}

export function DroneMissionSidebar({
  copy,
  open,
  onToggleOpen,
  missionId,
  missionDecision,
  missionPhase,
  isPlaying,
  onTogglePlay,
  onReturnToBase,
  onResetMission,
  onVerifyReplay,
  commandPending,
  displayCoveragePct,
  displayReturnBatteryPct,
  scannedAreaHa,
  telemetry,
  dronePosition,
  batteryRemainingMin,
  batteryInFlight,
  flightElapsedSec,
  totalFlightSec,
  feasibility,
  planWind,
  planNote,
  droneBackendOnline,
  droneModel,
  onOpenFeasibility,
}: DroneMissionSidebarProps) {
  const modelLabel = (droneModel ?? "UAV").toUpperCase();
  const decisionLabel = missionDecision ? P4_DECISION_LABELS[missionDecision] : "Décision indisponible";
  const batteryLow = displayReturnBatteryPct !== null && displayReturnBatteryPct < 20;
  const windLine = p4WindLine(feasibility, planWind);
  const speedKmh = telemetry ? Math.round(telemetry.speed_ms * 3.6) : null;
  const altM = telemetry?.altitude_amsl_m != null
    ? Math.round(telemetry.altitude_amsl_m)
    : null;
  const flightRemainingSec = totalFlightSec != null && flightElapsedSec != null ? Math.max(0, totalFlightSec - flightElapsedSec) : null;

  if (!open) {
    return (
      <div className="astro-glass flex shrink-0 items-center justify-between rounded-xl p-2 lg:w-11 lg:flex-col lg:py-3">
        <button
          type="button"
          onClick={onToggleOpen}
          title="Afficher le panneau drone"
          aria-label="Afficher le panneau drone"
          className="astro-well astro-hover flex h-8 w-8 items-center justify-center rounded-lg text-[#F6D583]"
        >
          <PanelRightOpen className="h-4 w-4" />
        </button>

        <div className="flex items-center gap-2 lg:flex-col lg:gap-3">
          <span
            className={cn(
              "h-2.5 w-2.5 rounded-full",
              isPlaying
                ? "bg-[#22C55E] shadow-[0_0_8px_rgba(34,197,94,0.8)]"
                : "bg-[#E5B84B]"
            )}
          />
          <span className="font-mono text-[10px] font-semibold tracking-wider text-[#F6D583] lg:rotate-180 lg:[writing-mode:vertical-rl]">
            {modelLabel}
          </span>
        </div>

        <span
          title={decisionLabel}
          className={cn(
            "font-mono text-[10px] font-semibold tabular-nums",
            batteryLow ? "text-[#FCA5A5]" : "text-[#F6D583]"
          )}
        >
          {displayReturnBatteryPct !== null ? `${displayReturnBatteryPct}%` : "—"}
        </span>
      </div>
    );
  }

  return (
    <aside className="astro-glass flex w-full shrink-0 flex-col gap-3 rounded-xl p-3.5 lg:w-[308px]">
      {/* Header: Drone Mission + RTB + Hide Right */}
      <div className="flex items-center justify-between border-b border-[#E5B84B]/18 pb-2.5">
        <div className="flex items-center gap-2">
          <Crosshair className="h-4 w-4 text-[#E5B84B]" />
          <h3 className="font-display text-[14px] font-medium text-white">
            {copy.rightPanel.droneMission}
          </h3>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={onReturnToBase}
            disabled={commandPending || !missionId}
            title="Return-to-Base (RTB)"
            className="astro-well astro-hover inline-flex items-center gap-1 rounded-md px-2 py-1 font-mono text-[10px] text-[#F6D583]"
          >
            <RotateCcw className="h-2.5 w-2.5 text-[#E5B84B]" />
            RTB
          </button>
          <button
            type="button"
            onClick={onToggleOpen}
            title="Masquer à droite"
            aria-label="Masquer le panneau drone"
            className="astro-well astro-hover flex h-7 w-7 items-center justify-center rounded-lg text-[#F6D583]"
          >
            <PanelRightClose className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Drone Showcase Picture */}
      <div className="astro-well relative overflow-hidden rounded-xl p-2">
        <div className="relative h-28 w-full overflow-hidden rounded-lg bg-[radial-gradient(ellipse_at_center,rgba(229,184,75,0.16)_0%,rgba(8,13,27,0.85)_65%,rgba(5,8,20,0.95)_100%)]">
          <Image
            src="/images/drone.png"
            alt={`${droneModel ?? "UAV"} (illustration)`}
            fill
            sizes="280px"
            className="object-contain object-center p-2 drop-shadow-[0_8px_16px_rgba(0,0,0,0.75)]"
            priority
          />
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#050814]/85 via-transparent to-transparent" />
          <div className="absolute left-2 top-2 flex items-center gap-1.5 rounded bg-[#050814]/75 px-1.5 py-0.5 font-mono text-[9px] text-[#F6D583] backdrop-blur-sm">
            <span
              className={cn(
                "h-1.5 w-1.5 rounded-full",
                isPlaying ? "bg-[#22C55E]" : "bg-[#E5B84B]"
              )}
            />
            {modelLabel}
          </div>
          <button
            type="button"
            onClick={onTogglePlay}
            disabled={commandPending || (missionId !== null && !isPlaying &&
              missionPhase !== "PLANNED" && missionPhase !== "PAUSED")}
            aria-label={isPlaying ? "Mettre la mission en pause" : missionPhase === "PAUSED" ? "Reprendre la mission" : "Démarrer la mission"}
            title={`Décision P4 : ${decisionLabel}`}
            className={cn(
              "absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-lg px-2.5 py-1 font-mono text-[10px] font-semibold backdrop-blur-md transition-colors",
              decisionTone(missionDecision)
            )}
          >
            {isPlaying ? (
              <Pause className="h-3 w-3" />
            ) : (
              <Play className="h-3 w-3" />
            )}
            <span>{decisionLabel}</span>
          </button>
        </div>
      </div>

      {/* Audit 4C: the P4 (M8) result behind the button: status, reasons, the wind and time it used */}
      <div className="astro-well rounded-xl p-2.5 text-[11px] leading-snug">
        <div className="flex items-center justify-between">
          <span className="font-mono text-[10px] font-light uppercase tracking-wider text-white">
            Faisabilité P4
          </span>
          <button
            type="button"
            onClick={onOpenFeasibility}
            className="font-mono text-[10px] text-[#F6D583] hover:underline"
          >
            Détails et entrées
          </button>
        </div>
        {feasibility ? (
          <div className="mt-1 space-y-0.5 text-white">
            <div className="font-medium">
              {P4_STATUS_LABELS[feasibility.status]}
              {feasibility.stage === "preliminary" ? " (pré-sélection seulement)" : ""}
            </div>
            {feasibility.reason_codes.length > 0 && (
              <div className="font-light">
                {feasibility.reason_codes.map(p4ReasonLabel).join(" • ")}
              </div>
            )}
            {windLine && <div className="font-light">Vent utilisé : {windLine}</div>}
            {feasibility.generated_at && (
              <div className="font-light text-white/80">
                Calculée pour {formatDateTimeUtc(feasibility.generated_at)} ({planNote ?? "heure des données M0"})
              </div>
            )}
          </div>
        ) : (
          <div className="mt-1 font-light text-white">
            {droneBackendOnline ? "Calcul en cours…" : "API drone hors ligne : pas de décision P4"}
          </div>
        )}
      </div>

      {/* Full-Width Coverage Bar (below drone picture) */}
      <div className="astro-well rounded-xl p-2.5">
        <div className="flex items-center justify-between font-mono text-[10px]">
          <span className="font-light uppercase tracking-wider text-white">
            {missionId ? "Couverture simulée" : "Couverture prévue"}
          </span>
          <div className="flex items-baseline gap-1.5 tabular-nums">
            <span className="text-[15px] font-semibold text-[#38BDF8]">
              {displayCoveragePct == null ? "—" : displayCoveragePct + " %"}
            </span>
            <span className="text-[9px] text-[#4ADE80]">Foyer</span>
          </div>
        </div>
        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[#1E293B]">
          <div
            className="h-full bg-[#38BDF8] transition-all"
            style={{ width: `${Math.min(100, Math.max(0, displayCoveragePct ?? 0))}%` }}
          />
        </div>
      </div>

      {/* Icon-Only Telemetry Grid: Battery / Speed / Position / Scanned Area */}
      <div className="grid grid-cols-2 gap-1.5 font-mono tabular-nums">
        <div
          title={
            batteryInFlight
              ? "Batterie (télémétrie) • autonomie restante"
              : "Batterie prévue à l'atterrissage (plan P4) • marge au-delà de la réserve de retour"
          }
          aria-label="Batterie"
          className="astro-well flex items-center gap-2 rounded-xl px-2.5 py-2"
        >
          <div
            className={cn(
              "flex h-7 w-7 shrink-0 items-center justify-center rounded-lg",
              batteryLow ? "bg-[#EF4444]/16 text-[#FCA5A5]" : "bg-[#E5B84B]/14 text-[#F6D583]"
            )}
          >
            <Battery className="h-4 w-4" />
          </div>
          <div className="flex min-w-0 flex-col gap-0.5">
            <div className="flex items-baseline gap-1.5">
              <span
                className={cn(
                  "text-[14px] font-semibold leading-none",
                  batteryLow ? "text-[#FCA5A5]" : "text-[#F6D583]"
                )}
              >
                {displayReturnBatteryPct !== null ? `${displayReturnBatteryPct}%` : "—"}
              </span>
              {batteryRemainingMin !== null && (
                <span className="text-[11px] font-light leading-none text-white">
                  {batteryRemainingMin}m
                </span>
              )}
            </div>
            <span className="text-[8px] font-light leading-none text-white/80">
              {batteryInFlight ? "en vol" : displayReturnBatteryPct !== null ? "à l'arrivée • marge" : "inconnue"}
            </span>
          </div>
        </div>

        <div
          title="Vitesse"
          aria-label="Vitesse"
          className="astro-well flex items-center gap-2 rounded-xl px-2.5 py-2"
        >
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-white/10 text-white">
            <Gauge className="h-4 w-4" />
          </div>
          <div className="flex min-w-0 items-baseline gap-1">
            <span className="text-[14px] font-semibold leading-none text-white">
              {speedKmh ?? "—"}
            </span>
            <span className="text-[10px] font-light leading-none text-white">
              km/h
            </span>
          </div>
        </div>

        <div
          title="Position"
          aria-label="Position"
          className="astro-well flex items-center gap-2 rounded-xl px-2.5 py-2"
        >
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-white/10 text-white">
            <LocateFixed className="h-4 w-4" />
          </div>
          <div className="min-w-0 leading-tight">
            {dronePosition ? (
              <div className="flex flex-col text-[11px] leading-[1.2] text-white">
                <span className="font-semibold">
                  {dronePosition[0].toFixed(3)}°
                </span>
                <span className="font-light">
                  {dronePosition[1].toFixed(3)}°
                </span>
              </div>
            ) : (
              <span className="text-[13px] font-semibold text-white">—</span>
            )}
          </div>
        </div>

        <div
          title="Zone scannée"
          aria-label="Zone scannée"
          className="astro-well flex items-center gap-2 rounded-xl px-2.5 py-2"
        >
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[#38BDF8]/14 text-[#38BDF8]">
            <Scan className="h-4 w-4" />
          </div>
          <div className="flex min-w-0 items-baseline gap-1">
            <span className="text-[14px] font-semibold leading-none text-[#38BDF8]">
              {scannedAreaHa !== null ? Math.round(scannedAreaHa) : "—"}
            </span>
            {scannedAreaHa !== null && (
              <span className="text-[10px] font-light leading-none text-white">
                ha
              </span>
            )}
          </div>
        </div>

        <div
          title={copy.rightPanel.flightTimeLabel}
          aria-label={copy.rightPanel.flightTimeLabel}
          className="astro-well col-span-2 flex items-center justify-between gap-2 rounded-xl px-2.5 py-2"
        >
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[#E5B84B]/14 text-[#F6D583]">
              <Clock className="h-4 w-4" />
            </div>
            <div className="flex flex-col leading-tight">
              <span className="text-[9px] font-light uppercase tracking-wider text-white">
                {copy.rightPanel.flightTimeLabel}
              </span>
              <div className="flex items-baseline gap-1.5">
                <span className="text-[14px] font-semibold leading-none text-[#F6D583]">
                  {formatFlightDuration(flightElapsedSec)}
                </span>
                <span className="text-[10px] font-light leading-none text-white">
                  / {formatFlightDuration(totalFlightSec)}
                </span>
              </div>
            </div>
          </div>
          <span className="rounded-md border border-[#38BDF8]/25 bg-[#38BDF8]/10 px-2 py-0.5 text-[10px] font-medium text-[#7DD3FC]">
            {flightRemainingSec == null ? "—" : "-" + formatFlightDuration(flightRemainingSec)}
          </span>
        </div>
      </div>

      {/* Live Aerial Video Camera Section */}
      {telemetry && (
        <div className="astro-well rounded-xl p-2.5 text-xs text-white">
          <div>{telemetry.state} · {formatDateTimeUtc(telemetry.sim_time)}</div>
          <div>Segment {telemetry.segment_index ?? "—"} · {telemetry.segment_kind ?? "—"}</div>
          <div>Surface restante : {(telemetry.remaining_survey_area_m2 / 10000).toFixed(2)} ha</div>
          <div>Révision : {telemetry.revision_id}</div>
        </div>
      )}

      <CameraStreamPanel
        isPlaying={isPlaying}
        missionPhase={missionPhase}
        altM={altM}
        speedKmh={speedKmh}
        dronePosition={dronePosition}
        flightElapsedSec={flightElapsedSec}
        totalFlightSec={totalFlightSec}
      />

      {/* Reset + Compact Disclaimer */}
      <div className="font-light mt-auto flex items-center justify-between border-t border-[#E5B84B]/15 pt-2 text-[10px] text-white">
        <span className="truncate">{copy.rightPanel.disclaimer}</span>
        {missionId && (
          <div className="ml-2 flex shrink-0 gap-2 font-mono text-[10px] text-[#F6D583]">
            <button type="button" disabled={commandPending || isPlaying} onClick={onVerifyReplay}>
              Vérifier le rejeu
            </button>
            <button type="button" disabled={commandPending} onClick={onResetMission}>Reset</button>
          </div>
        )}
      </div>
    </aside>
  );
}
