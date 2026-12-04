"use client";

import React, { useState } from "react";
import Image from "next/image";
import {
  Crosshair,
  PanelRightClose,
  PanelRightOpen,
  Pause,
  Play,
  RotateCcw,
} from "lucide-react";
import type { CockpitCopy } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import type { DroneTelemetrySnapshot } from "@/services/droneApi";
import type { LatLon } from "@/types/wildfire";

type MissionPhase =
  | "PLANNED"
  | "OUTBOUND"
  | "SURVEY"
  | "RETURN"
  | "COMPLETED";

interface DroneMissionSidebarProps {
  copy: CockpitCopy;
  open: boolean;
  onToggleOpen: () => void;
  missionId: string | null;
  missionDecision: string;
  missionPhase: MissionPhase;
  isPlaying: boolean;
  onTogglePlay: () => void;
  onReturnToBase: () => void;
  onResetMission: () => void;
  displayCoveragePct: number;
  displayReturnBatteryPct: number;
  scannedAreaHa: number | null;
  telemetry: DroneTelemetrySnapshot | null;
  dronePosition: LatLon | null;
  batteryRemainingMin: number | null;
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
  displayCoveragePct,
  displayReturnBatteryPct,
  scannedAreaHa,
  telemetry,
  dronePosition,
  batteryRemainingMin,
}: DroneMissionSidebarProps) {
  const [cameraMode, setCameraMode] = useState<"OPTICAL" | "IR">("OPTICAL");

  const speedKmh = telemetry ? Math.round(telemetry.speed_ms * 3.6) : 65;
  const altM = telemetry?.altitude_amsl_m
    ? Math.round(telemetry.altitude_amsl_m)
    : 410;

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
            ATLAS-X1
          </span>
        </div>

        <span
          className={cn(
            "font-mono text-[10px] font-semibold tabular-nums",
            displayReturnBatteryPct >= 20 ? "text-[#F6D583]" : "text-[#FCA5A5]"
          )}
        >
          {displayReturnBatteryPct}%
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
          <h3 className="font-display text-[14px] font-medium text-[#F8FAFC]">
            {copy.rightPanel.droneMission}
          </h3>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={onReturnToBase}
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
        <div className="relative h-24 w-full overflow-hidden rounded-lg bg-[#050814]">
          <Image
            src="/images/atlas-recon-drone.jpg"
            alt="Atlas-Recon-X1 UAV"
            fill
            sizes="280px"
            className="object-cover object-center"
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
            ATLAS-RECON-X1
          </div>
          <button
            type="button"
            onClick={onTogglePlay}
            className={cn(
              "absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-lg px-2.5 py-1 font-mono text-[10px] font-semibold backdrop-blur-md transition-colors",
              missionDecision === "SIMULATED_GO"
                ? "border border-[#22C55E]/45 bg-[#22C55E]/25 text-[#4ADE80]"
                : "border border-[#EF4444]/45 bg-[#EF4444]/25 text-[#FCA5A5]"
            )}
          >
            {isPlaying ? (
              <Pause className="h-3 w-3" />
            ) : (
              <Play className="h-3 w-3" />
            )}
            <span>
              {missionDecision === "SIMULATED_GO" ? "GO (simulé)" : "NO GO"}
            </span>
          </button>
        </div>
      </div>

      {/* Full-Width Coverage Bar (below drone picture) */}
      <div className="astro-well rounded-xl p-2.5">
        <div className="flex items-center justify-between font-mono text-[10px]">
          <span className="uppercase tracking-wider text-[#94A3B8]">
            Couverture
          </span>
          <div className="flex items-baseline gap-1.5 tabular-nums">
            <span className="text-[15px] font-semibold text-[#38BDF8]">
              {displayCoveragePct} %
            </span>
            <span className="text-[9px] text-[#4ADE80]">Foyer</span>
          </div>
        </div>
        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[#1E293B]">
          <div
            className="h-full bg-[#38BDF8] transition-all"
            style={{ width: `${Math.min(100, Math.max(0, displayCoveragePct))}%` }}
          />
        </div>
      </div>

      {/* Battery / Speed / Position / Scanned Zone */}
      <div className="astro-well rounded-xl px-2.5 py-1 font-mono text-[10px] tabular-nums">
        <div className="flex items-center justify-between border-b border-[#94A3B8]/10 py-1.5">
          <span className="uppercase tracking-wider text-[#94A3B8]">
            Batterie
          </span>
          <span className="flex items-baseline gap-1.5">
            <span
              className={cn(
                "font-semibold",
                displayReturnBatteryPct >= 20
                  ? "text-[#F6D583]"
                  : "text-[#FCA5A5]"
              )}
            >
              {displayReturnBatteryPct} %
            </span>
            <span className="text-[9px] text-[#94A3B8]">
              {batteryRemainingMin !== null ? `${batteryRemainingMin}m` : "—"}
            </span>
          </span>
        </div>

        <div className="flex items-center justify-between border-b border-[#94A3B8]/10 py-1.5">
          <span className="uppercase tracking-wider text-[#94A3B8]">
            Vitesse
          </span>
          <span className="font-semibold text-[#E2E8F0]">{speedKmh} km/h</span>
        </div>

        <div className="flex items-center justify-between border-b border-[#94A3B8]/10 py-1.5">
          <span className="uppercase tracking-wider text-[#94A3B8]">
            Position
          </span>
          <span className="font-semibold text-[#E2E8F0]">
            {dronePosition
              ? `${dronePosition[0].toFixed(3)}°, ${dronePosition[1].toFixed(3)}°`
              : "—"}
          </span>
        </div>

        <div className="flex items-center justify-between py-1.5">
          <span className="uppercase tracking-wider text-[#94A3B8]">
            Zone scannée
          </span>
          <span className="font-semibold text-[#38BDF8]">
            {scannedAreaHa !== null ? `${Math.round(scannedAreaHa)} ha` : "—"}
          </span>
        </div>
      </div>

      {/* Live Aerial Video Camera Section */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between font-mono text-[10px] text-[#94A3B8]">
          <span className="uppercase tracking-wider">Flux caméra drone</span>
          <div className="flex items-center gap-1 rounded-md border border-[#E5B84B]/20 bg-[#050814]/60 p-0.5 text-[9px]">
            {(["OPTICAL", "IR"] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setCameraMode(m)}
                className={cn(
                  "rounded px-1.5 py-0.5 transition-colors",
                  cameraMode === m
                    ? "bg-[#E5B84B]/25 font-semibold text-[#F6D583]"
                    : "text-[#94A3B8] hover:text-[#E2E8F0]"
                )}
              >
                {m}
              </button>
            ))}
          </div>
        </div>

        <div className="relative aspect-video w-full overflow-hidden rounded-xl border border-[#E5B84B]/25 bg-[#04060E]">
          <div
            className={cn(
              "relative h-full w-full transition-all duration-300",
              isPlaying && "drone-feed-live"
            )}
            style={
              cameraMode === "IR"
                ? {
                    filter:
                      "sepia(0.85) hue-rotate(-28deg) contrast(1.38) saturate(2.1)",
                  }
                : undefined
            }
          >
            <Image
              src="/images/drone-thermal-feed.jpg"
              alt="Vue aérienne caméra drone"
              fill
              sizes="290px"
              className="object-cover"
            />
          </div>

          {/* Minimal HUD Reticle & Feed Metadata */}
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#04060E]/75 via-transparent to-[#04060E]/45" />

          {/* Center Gimbal Reticle */}
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
            <div className="relative h-9 w-9 rounded-full border border-[#F6D583]/45">
              <span className="absolute left-1/2 top-0 h-2 w-[1px] -translate-x-1/2 bg-[#F6D583]/70" />
              <span className="absolute bottom-0 left-1/2 h-2 w-[1px] -translate-x-1/2 bg-[#F6D583]/70" />
              <span className="absolute left-0 top-1/2 h-[1px] w-2 -translate-y-1/2 bg-[#F6D583]/70" />
              <span className="absolute right-0 top-1/2 h-[1px] w-2 -translate-y-1/2 bg-[#F6D583]/70" />
            </div>
          </div>

          {/* Top Feed Overlay */}
          <div className="pointer-events-none absolute left-2 right-2 top-2 flex items-center justify-between font-mono text-[9px]">
            <span className="flex items-center gap-1 rounded bg-[#04060E]/75 px-1.5 py-0.5 text-[#E2E8F0]">
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  isPlaying ? "animate-pulse bg-[#EF4444]" : "bg-[#94A3B8]"
                )}
              />
              {isPlaying ? "REC • LIVE" : "STANDBY"}
            </span>
            <span className="rounded bg-[#04060E]/75 px-1.5 py-0.5 text-[#F6D583] tabular-nums">
              ALT {altM}m • {missionPhase}
            </span>
          </div>

          {/* Bottom Feed Overlay */}
          <div className="pointer-events-none absolute bottom-1.5 left-2 right-2 flex items-center justify-between font-mono text-[9px] text-[#CBD5E1] tabular-nums">
            <span>
              {dronePosition
                ? `${dronePosition[0].toFixed(3)}°N, ${dronePosition[1].toFixed(3)}°E`
                : "36.715°N, 4.155°E"}
            </span>
            <span className="text-[#4ADE80]">{speedKmh} km/h</span>
          </div>
        </div>
      </div>

      {/* Reset + Compact Disclaimer */}
      <div className="mt-auto flex items-center justify-between border-t border-[#E5B84B]/15 pt-2 text-[10px] text-[#94A3B8]">
        <span className="truncate">{copy.rightPanel.disclaimer}</span>
        {missionId && (
          <button
            type="button"
            onClick={onResetMission}
            className="ml-2 shrink-0 font-mono text-[10px] text-[#F6D583] hover:underline"
          >
            Reset
          </button>
        )}
      </div>
    </aside>
  );
}
