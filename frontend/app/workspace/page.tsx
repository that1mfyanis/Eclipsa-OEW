"use client";

import React from "react";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { FireIncidentsView } from "@/components/views/FireIncidentsView";
import { HistoricalAnalyticsView } from "@/components/views/HistoricalAnalyticsView";
import { LiveMonitoringView } from "@/components/views/LiveMonitoringView";
import { OverviewView } from "@/components/views/OverviewView";
import { ProtectedAreasView } from "@/components/views/ProtectedAreasView";
import { ReportsView } from "@/components/views/ReportsView";
import { SettingsView } from "@/components/views/SettingsView";
import { SpreadPredictionView } from "@/components/views/SpreadPredictionView";
import { ThreatAssessmentView } from "@/components/views/ThreatAssessmentView";
import { WeatherIntelligenceView } from "@/components/views/WeatherIntelligenceView";
import { CommandProvider, useCommandStore } from "@/store/useCommandStore";
import Silk from "@/components/cosmic/Silk";

function ActiveSectionRouter() {
  const { activeSection } = useCommandStore();

  switch (activeSection) {
    case "overview":
      return <OverviewView />;
    case "live-monitoring":
      return <LiveMonitoringView />;
    case "incidents":
      return <FireIncidentsView />;
    case "spread-prediction":
      return <SpreadPredictionView />;
    case "threat-assessment":
      return <ThreatAssessmentView />;
    case "protected-areas":
      return <ProtectedAreasView />;
    case "weather":
      return <WeatherIntelligenceView />;
    case "analytics":
      return <HistoricalAnalyticsView />;
    case "reports":
      return <ReportsView />;
    case "settings":
      return <SettingsView />;
  }
}

export default function WorkspacePage() {
  return (
    <div className="relative min-h-screen overflow-x-clip bg-[#04060E]">
      <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 bg-[#04060E]">
        <Silk
          color="#081426"
          sheenColor="#D8EEFF"
          speed={1.8}
          scale={1.2}
          rotation={-0.35}
          sheen={0.3}
          depth={0.38}
          glow={0.18}
          noiseIntensity={0.55}
          mouseInteraction
          clickRipple
          intro
          className="opacity-35"
        />
        <div
          className="absolute inset-0"
          style={{
            background:
              "radial-gradient(ellipse 78% 50% at 50% 0%, rgba(216, 238, 255, 0.035), transparent 66%), radial-gradient(circle at 18% 84%, rgba(56, 189, 248, 0.04), transparent 55%), linear-gradient(180deg, rgba(4, 6, 14, 0.42) 0%, rgba(4, 6, 14, 0.68) 100%)",
          }}
        />
      </div>
      <div className="relative z-10">
        <CommandProvider>
          <DashboardLayout>
            <ActiveSectionRouter />
          </DashboardLayout>
        </CommandProvider>
      </div>
    </div>
  );
}
