"use client";

import dynamic from "next/dynamic";
import React from "react";
import type { CockpitMapProps } from "./CockpitMapCanvas";

const DynamicCockpitMap = dynamic(() => import("./CockpitMapCanvas"), {
  ssr: false,
  loading: () => (
    <div className="cosmic-glass flex h-full min-h-[430px] w-full flex-col items-center justify-center rounded-xl">
      <div className="h-6 w-6 animate-spin rounded-full border-2 border-[#94A3B8]/20 border-t-[#38BDF8]" />
      <p className="font-light mt-2.5 font-mono text-[11px] uppercase tracking-wider text-white">
        Initialisation de l&apos;observatoire orbital...
      </p>
    </div>
  ),
});

export function CockpitMap(props: CockpitMapProps) {
  return <DynamicCockpitMap {...props} />;
}
