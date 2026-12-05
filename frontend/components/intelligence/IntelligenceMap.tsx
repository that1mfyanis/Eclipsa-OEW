"use client";

import dynamic from "next/dynamic";
import type { IntelligenceMapProps } from "./IntelligenceMapCanvas";

const DynamicIntelligenceMap = dynamic(() => import("./IntelligenceMapCanvas"), {
  ssr: false,
  loading: () => (
    <div className="flex h-full min-h-[420px] w-full flex-col items-center justify-center rounded-xl border border-white/10 bg-[#080d1b]">
      <div className="h-6 w-6 animate-spin rounded-full border-2 border-[#38BDF8]/20 border-t-[#38BDF8]" />
      <p className="mt-3 font-mono text-[11px] uppercase tracking-wider text-white/60">
        Initialising intelligence map...
      </p>
    </div>
  ),
});

export function IntelligenceMap(props: IntelligenceMapProps) {
  return <DynamicIntelligenceMap {...props} />;
}
