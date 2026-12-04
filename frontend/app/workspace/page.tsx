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
    <CommandProvider>
      <DashboardLayout>
        <ActiveSectionRouter />
      </DashboardLayout>
    </CommandProvider>
  );
}
