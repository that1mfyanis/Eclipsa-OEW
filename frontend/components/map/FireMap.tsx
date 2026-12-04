"use client";

import dynamic from "next/dynamic";
import React from "react";
import type { FireMapProps } from "./FireMapCanvas";

const DynamicFireMap = dynamic(() => import("./FireMapCanvas"), {
  ssr: false,
  loading: () => (
    <div className="cosmic-glass flex h-[520px] lg:h-[580px] w-full flex-col items-center justify-center rounded-xl">
      <div className="h-6 w-6 animate-spin rounded-full border-2 border-[#94A3B8]/20 border-t-[#38BDF8]" />
      <p className="mt-2.5 font-mono text-[11px] uppercase tracking-wider text-[#94A3B8]">
        Initializing Northern Algeria Geospatial Canvas...
      </p>
    </div>
  ),
});

export function FireMap(props: FireMapProps) {
  return <DynamicFireMap {...props} />;
}
