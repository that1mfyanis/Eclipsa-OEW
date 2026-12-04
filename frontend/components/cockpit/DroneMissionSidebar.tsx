"use client";

import React from "react";
import Image from "next/image";
import {
  Battery,
  Clock,
  Crosshair,
  FileDown,
  Gauge,
  LocateFixed,
  PanelRightClose,
  PanelRightOpen,
  Pause,
  Play,
  RotateCcw,
  Scan,
} from "lucide-react";
import type { CockpitCopy, UILang } from "@/lib/i18n";
import { cn, formatFlightDuration } from "@/lib/utils";
import type { DroneTelemetrySnapshot } from "@/services/droneApi";
import type { LatLon } from "@/types/wildfire";
import { CameraStreamPanel } from "./CameraStreamPanel";

type MissionPhase =
  | "PLANNED"
  | "OUTBOUND"
  | "SURVEY"
  | "RETURN"
  | "COMPLETED";

interface DroneMissionSidebarProps {
  lang: UILang;
  copy: CockpitCopy;
  onExport: () => void;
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
  flightElapsedSec: number;
  totalFlightSec: number;
}

export function DroneMissionSidebar({
  lang,
  copy,
  onExport,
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
  flightElapsedSec,
  totalFlightSec,
}: DroneMissionSidebarProps) {
  const dt = (fr: string, en: string, ar: string) =>
    lang === "en" ? en : lang === "ar" ? ar : fr;
  const speedKmh = telemetry ? Math.round(telemetry.speed_ms * 3.6) : 65;
  const altM = telemetry?.altitude_amsl_m
    ? Math.round(telemetry.altitude_amsl_m)
    : 410;
  const flightRemainingSec = Math.max(0, totalFlightSec - flightElapsedSec);

  if (!open) {
    return (
      <div className="astro-glass flex shrink-0 items-center justify-between rounded-xl p-2 lg:w-11 lg:flex-col lg:py-3">
        <button
          type="button"
          onClick={onToggleOpen}
          title={dt("Afficher le panneau drone", "Show drone panel", "إظهار لوحة الطائرة المسيرة")}
          aria-label={dt("Afficher le panneau drone", "Show drone panel", "إظهار لوحة الطائرة المسيرة")}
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
          <h3 className="font-display text-[14px] font-medium text-white">
            {copy.rightPanel.droneMission}
          </h3>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={onExport}
            title={copy.exportPdf}
            aria-label={copy.exportPdf}
            className="astro-well astro-hover inline-flex items-center gap-1 rounded-md px-2 py-1 font-mono text-[10px] font-medium text-[#7DD3FC]"
          >
            <FileDown className="h-3.5 w-3.5" />
            PDF
          </button>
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
            title={dt("Masquer le panneau drone", "Hide drone panel", "إخفاء لوحة الطائرة المسيرة")}
            aria-label={dt("Masquer le panneau drone", "Hide drone panel", "إخفاء لوحة الطائرة المسيرة")}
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
            alt="Atlas-Recon-X1 UAV"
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
              {missionDecision === "SIMULATED_GO"
                ? dt("GO (simulé)", "GO (simulated)", "انطلاق (محاكاة)")
                : dt("PAS DE DÉPART", "NO GO", "لا انطلاق")}
            </span>
          </button>
        </div>
      </div>

      {/* Full-Width Coverage Bar (below drone picture) */}
      <div className="astro-well rounded-xl p-2.5">
        <div className="flex items-center justify-between font-mono text-[10px]">
          <span className="font-light uppercase tracking-wider text-white">
            {dt("Couverture", "Coverage", "التغطية")}
          </span>
          <div className="flex items-baseline gap-1.5 tabular-nums">
            <span className="text-[15px] font-semibold text-[#38BDF8]">
              {displayCoveragePct} %
            </span>
            <span className="text-[9px] text-[#4ADE80]">{dt("Foyer", "Fire area", "منطقة الحريق")}</span>
          </div>
        </div>
        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[#1E293B]">
          <div
            className="h-full bg-[#38BDF8] transition-all"
            style={{ width: `${Math.min(100, Math.max(0, displayCoveragePct))}%` }}
          />
        </div>
      </div>

      {/* Icon-Only Telemetry Grid: Battery / Speed / Position / Scanned Area */}
      <div className="grid grid-cols-2 gap-1.5 font-mono tabular-nums">
        <div
          title={dt("Batterie", "Battery", "البطارية")}
          aria-label={dt("Batterie", "Battery", "البطارية")}
          className="astro-well flex items-center gap-2 rounded-xl px-2.5 py-2"
        >
          <div
            className={cn(
              "flex h-7 w-7 shrink-0 items-center justify-center rounded-lg",
              displayReturnBatteryPct >= 20
                ? "bg-[#E5B84B]/14 text-[#F6D583]"
                : "bg-[#EF4444]/16 text-[#FCA5A5]"
            )}
          >
            <Battery className="h-4 w-4" />
          </div>
          <div className="flex min-w-0 items-baseline gap-1.5">
            <span
              className={cn(
                "text-[14px] font-semibold leading-none",
                displayReturnBatteryPct >= 20
                  ? "text-[#F6D583]"
                  : "text-[#FCA5A5]"
              )}
            >
              {displayReturnBatteryPct}%
            </span>
            {batteryRemainingMin !== null && (
              <span className="text-[11px] font-light leading-none text-white">
                {batteryRemainingMin}m
              </span>
            )}
          </div>
        </div>

        <div
          title={dt("Vitesse", "Speed", "السرعة")}
          aria-label={dt("Vitesse", "Speed", "السرعة")}
          className="astro-well flex items-center gap-2 rounded-xl px-2.5 py-2"
        >
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-white/10 text-white">
            <Gauge className="h-4 w-4" />
          </div>
          <div className="flex min-w-0 items-baseline gap-1">
            <span className="text-[14px] font-semibold leading-none text-white">
              {speedKmh}
            </span>
            <span className="text-[10px] font-light leading-none text-white">
              km/h
            </span>
          </div>
        </div>

        <div
          title={dt("Position", "Position", "الموقع")}
          aria-label={dt("Position", "Position", "الموقع")}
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
          title={dt("Zone analysée", "Scanned area", "المساحة الممسوحة")}
          aria-label={dt("Zone analysée", "Scanned area", "المساحة الممسوحة")}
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
            -{formatFlightDuration(flightRemainingSec)}
          </span>
        </div>
      </div>

      {/* Live Aerial Video Camera Section */}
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
        {(missionId || flightElapsedSec > 0) && (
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
