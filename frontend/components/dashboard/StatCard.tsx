"use client";

import React from "react";
import { cn } from "@/lib/utils";

interface StatCardProps {
  label: string;
  value: string | number;
  sublabel: string;
  deltaText?: string;
  accent?: "green" | "blue" | "amber" | "red";
  icon: React.ComponentType<{ className?: string }>;
  sparkline?: number[];
  isSimulated?: boolean;
}

const ACCENT_MAP = {
  green: {
    text: "text-[#22C55E]",
    bg: "bg-[#22C55E]/10",
    border: "border-[#22C55E]/30",
    stroke: "#22C55E",
  },
  blue: {
    text: "text-[#38BDF8]",
    bg: "bg-[#38BDF8]/10",
    border: "border-[#38BDF8]/30",
    stroke: "#38BDF8",
  },
  amber: {
    text: "text-[#F59E0B]",
    bg: "bg-[#F59E0B]/10",
    border: "border-[#F59E0B]/30",
    stroke: "#F59E0B",
  },
  red: {
    text: "text-[#EF4444]",
    bg: "bg-[#EF4444]/10",
    border: "border-[#EF4444]/30",
    stroke: "#EF4444",
  },
};

export function StatCard({
  label,
  value,
  sublabel,
  deltaText,
  accent = "blue",
  icon: Icon,
  sparkline,
  isSimulated = true,
}: StatCardProps) {
  const tone = ACCENT_MAP[accent];

  // Build compact inline SVG polyline for trend sparkline
  const sparkPoints = React.useMemo(() => {
    if (!sparkline || sparkline.length < 2) return "";
    const min = Math.min(...sparkline);
    const max = Math.max(...sparkline);
    const range = max - min || 1;
    const width = 64;
    const height = 22;
    return sparkline
      .map((val, idx) => {
        const x = (idx / (sparkline.length - 1)) * width;
        const y = height - ((val - min) / range) * (height - 4) - 2;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  }, [sparkline]);

  return (
    <div className="flex flex-col justify-between rounded-lg border border-[#253347] bg-[#101925] p-3.5 transition-colors hover:border-[#334661]">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5">
            <span className="truncate text-[11px] font-medium text-[#94A3B8]">
              {label}
            </span>
            {isSimulated && (
              <span
                title="Simulated demonstration value"
                className="rounded border border-[#253347] bg-[#141F2D] px-1 py-[1px] font-mono text-[9px] text-[#64748B]"
              >
                SIM
              </span>
            )}
          </div>
          <div className="mt-1.5 flex items-baseline gap-2">
            <span className="font-mono text-[22px] font-semibold tracking-tight text-[#F1F5F9] tabular-nums">
              {value}
            </span>
            {deltaText && (
              <span className={cn("font-mono text-[11px]", tone.text)}>
                {deltaText}
              </span>
            )}
          </div>
        </div>

        <div
          className={cn(
            "flex h-8 w-8 shrink-0 items-center justify-center rounded-md border",
            tone.bg,
            tone.border,
            tone.text
          )}
        >
          <Icon className="h-4 w-4" />
        </div>
      </div>

      <div className="mt-2.5 flex items-center justify-between gap-2 border-t border-[#253347]/60 pt-2">
        <span className="truncate text-[11px] text-[#64748B]">{sublabel}</span>
        {sparkPoints && (
          <svg
            width="64"
            height="22"
            viewBox="0 0 64 22"
            aria-hidden="true"
            className="shrink-0"
          >
            <polyline
              fill="none"
              stroke={tone.stroke}
              strokeWidth="1.6"
              strokeLinecap="round"
              strokeLinejoin="round"
              points={sparkPoints}
            />
          </svg>
        )}
      </div>
    </div>
  );
}
