"use client";

import Image from "next/image";
import { useState } from "react";
import { cn, formatFlightDuration } from "@/lib/utils";
import type { LatLon } from "@/types/wildfire";

interface Props {
  isPlaying: boolean;
  missionPhase: string;
  altM: number;
  speedKmh: number;
  dronePosition: LatLon | null;
  flightElapsedSec?: number;
  totalFlightSec?: number;
}

export function CameraStreamPanel({
  isPlaying,
  missionPhase,
  altM,
  speedKmh,
  dronePosition,
  flightElapsedSec,
  totalFlightSec,
}: Props) {
  const [cameraMode, setCameraMode] = useState<"OPTICAL" | "IR">("OPTICAL");

  return (
    <div className="space-y-1.5">
      <div className="font-light flex items-center justify-between font-mono text-[10px] text-white">
        <span className="uppercase tracking-wider">Flux caméra drone</span>
        <div className="flex items-center gap-1 rounded-md border border-[#E5B84B]/20 bg-[#050814]/60 p-0.5 text-[9px]">
          {(["OPTICAL", "IR"] as const).map((mode) => (
            <button
              key={mode}
              type="button"
              onClick={() => setCameraMode(mode)}
              className={cn(
                "rounded px-1.5 py-0.5",
                cameraMode === mode
                  ? "bg-[#E5B84B]/25 text-[#F6D583]"
                  : "font-light text-white"
              )}
            >
              {mode}
            </button>
          ))}
        </div>
      </div>

      <div className="relative aspect-video w-full overflow-hidden rounded-xl border border-[#E5B84B]/25 bg-[#04060E]">
        <div
          className={cn(
            "relative h-full w-full transition-all",
            isPlaying && "drone-feed-live"
          )}
          style={
            cameraMode === "IR"
              ? {
                  filter:
                    "sepia(.85) hue-rotate(-28deg) contrast(1.38) saturate(2.1)",
                }
              : undefined
          }
        >
          <Image
            src="/images/drone-thermal-feed.jpg"
            alt="Vue aérienne caméra drone simulée"
            fill
            sizes="290px"
            className="object-cover"
          />
        </div>
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#04060E]/70 via-transparent to-[#04060E]/35" />
        <div className="font-medium pointer-events-none absolute left-2 top-2 flex items-center gap-1.5 rounded border border-[#EF4444]/85 bg-[#04060E]/80 px-2 py-0.5 font-mono text-[9px] text-white shadow-[0_0_8px_rgba(239,68,68,0.28)]">
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[#EF4444]" />
          {isPlaying ? "REC • SIMULÉ" : "DIRECT"}
        </div>
        <div className="font-normal pointer-events-none absolute bottom-1.5 left-2 right-2 flex justify-between font-mono text-[9px] text-white">
          <span>
            {dronePosition
              ? `${dronePosition[0].toFixed(3)}°, ${dronePosition[1].toFixed(3)}°`
              : "36.715°, 4.155°"}
            {flightElapsedSec !== undefined
              ? ` • T+${formatFlightDuration(flightElapsedSec)}${totalFlightSec ? `/${formatFlightDuration(totalFlightSec)}` : ""}`
              : ""}
          </span>
          <span className="text-[#4ADE80]">
            ALT {altM}m • {speedKmh} km/h • {missionPhase}
          </span>
        </div>
      </div>
    </div>
  );
}
