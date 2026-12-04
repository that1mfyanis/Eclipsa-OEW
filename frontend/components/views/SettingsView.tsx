"use client";

import React, { useState } from "react";
import { Database, RefreshCw, Settings, Sliders, UploadCloud } from "lucide-react";
import { ForestGuardIntegrations } from "@/services/api";
import { useCommandStore } from "@/store/useCommandStore";

export function SettingsView() {
  const {
    dataSource,
    backendReachable,
    backendIncidentCount,
    backendZoneCount,
    backendConfig,
    alertMetrics,
    backendHealthNote,
    connectionStatus,
    refreshTelemetry,
    seedBackendScenario,
    updateBackendConfig,
    requestConfirmation,
    isLoading,
  } = useCommandStore();

  const [windThreshold, setWindThreshold] = useState(
    backendConfig?.alerts.dangerous_wind_kmh ?? 40
  );
  const [cooldownSec, setCooldownSec] = useState(
    backendConfig?.alerts.cooldown_seconds ?? 1800
  );
  const [criticalScore, setCriticalScore] = useState(
    backendConfig?.alerts.critical_score ?? 75
  );
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  return (
    <div className="max-w-4xl space-y-4">
      <div className="rounded-lg border border-[#253347] bg-[#101925] p-4">
        <div className="flex items-center gap-2">
          <Settings className="h-4 w-4 text-[#38BDF8]" />
          <h2 className="text-[14px] font-semibold text-[#F1F5F9]">
            Command Center & Backend Integration Settings
          </h2>
        </div>
        <p className="mt-1 text-[11px] text-[#94A3B8]">
          Live FastAPI P2/P3 connection status, SQLite dataset seeding, and
          persisted alert/spread thresholds
        </p>
      </div>

      {/* Backend & Data Pipeline Status */}
      <div className="rounded-lg border border-[#253347] bg-[#101925] p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#253347] pb-2.5">
          <div className="flex items-center gap-2">
            <Database className="h-4 w-4 text-[#22C55E]" />
            <h3 className="text-[13px] font-semibold text-[#F1F5F9]">
              FastAPI & SQLite Integration Status
            </h3>
          </div>
          <div className="flex items-center gap-2">
            {backendReachable && (
              <button
                type="button"
                disabled={isLoading}
                onClick={() => void seedBackendScenario()}
                className="inline-flex items-center gap-1.5 rounded border border-[#22C55E]/40 bg-[#22C55E]/12 px-2.5 py-1 text-[11px] font-semibold text-[#22C55E] hover:bg-[#22C55E]/20 disabled:opacity-50"
              >
                <UploadCloud className="h-3.5 w-3.5" />
                Seed Northern Algeria Scenario
              </button>
            )}
            <button
              type="button"
              onClick={() => void refreshTelemetry()}
              className="inline-flex items-center gap-1.5 rounded border border-[#253347] bg-[#141F2D] px-2.5 py-1 text-[11px] text-[#F1F5F9] hover:border-[#38BDF8]"
            >
              <RefreshCw className="h-3 w-3" />
              Sync Backend
            </button>
          </div>
        </div>

        <dl className="grid grid-cols-1 gap-2.5 text-[12px] sm:grid-cols-3">
          <div className="rounded border border-[#253347] bg-[#0B111B] p-2.5">
            <dt className="text-[10px] uppercase text-[#94A3B8]">
              Proxy Route
            </dt>
            <dd className="mt-1 font-mono text-[#F1F5F9]">
              {ForestGuardIntegrations.apiBaseUrl} → 127.0.0.1:8000
            </dd>
          </div>
          <div className="rounded border border-[#253347] bg-[#0B111B] p-2.5">
            <dt className="text-[10px] uppercase text-[#94A3B8]">
              Active Telemetry Mode
            </dt>
            <dd className="mt-1 font-mono text-[#38BDF8]">
              {dataSource} ({connectionStatus})
            </dd>
          </div>
          <div className="rounded border border-[#253347] bg-[#0B111B] p-2.5">
            <dt className="text-[10px] uppercase text-[#94A3B8]">
              SQLite Records
            </dt>
            <dd className="mt-1 font-mono text-[#22C55E]">
              {backendIncidentCount} incidents • {backendZoneCount} zones
            </dd>
          </div>
        </dl>

        {alertMetrics && (
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5 font-mono text-[11px]">
            <div className="rounded border border-[#253347] bg-[#0B111B] p-2">
              <span className="block text-[9px] text-[#64748B]">TOTAL ALERTS</span>
              <span className="text-[#F1F5F9]">{alertMetrics.total_alerts}</span>
            </div>
            <div className="rounded border border-[#253347] bg-[#0B111B] p-2">
              <span className="block text-[9px] text-[#64748B]">ACTIVE</span>
              <span className="text-[#F59E0B]">{alertMetrics.active_alerts}</span>
            </div>
            <div className="rounded border border-[#253347] bg-[#0B111B] p-2">
              <span className="block text-[9px] text-[#64748B]">ACKNOWLEDGED</span>
              <span className="text-[#22C55E]">{alertMetrics.acknowledged_alerts}</span>
            </div>
            <div className="rounded border border-[#253347] bg-[#0B111B] p-2">
              <span className="block text-[9px] text-[#64748B]">CRITICAL</span>
              <span className="text-[#EF4444]">{alertMetrics.critical_alerts}</span>
            </div>
            <div className="rounded border border-[#253347] bg-[#0B111B] p-2">
              <span className="block text-[9px] text-[#64748B]">SUPPRESSED</span>
              <span className="text-[#94A3B8]">{alertMetrics.suppressed_count}</span>
            </div>
          </div>
        )}

        <p className="text-[11px] text-[#94A3B8]">{backendHealthNote}</p>
      </div>

      {/* Alert Thresholds */}
      <div className="rounded-lg border border-[#253347] bg-[#101925] p-4 space-y-4">
        <div className="flex items-center gap-2 border-b border-[#253347] pb-2.5">
          <Sliders className="h-4 w-4 text-[#F59E0B]" />
          <h3 className="text-[13px] font-semibold text-[#F1F5F9]">
            Operational Escalation Thresholds (Persisted via PATCH /api/v1/config)
          </h3>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label className="block text-[11px] text-[#94A3B8]">
              Dangerous Wind Speed (km/h)
            </label>
            <input
              type="number"
              value={windThreshold}
              onChange={(e) => setWindThreshold(Number(e.target.value))}
              className="mt-1 w-full rounded border border-[#253347] bg-[#0B111B] px-2.5 py-1.5 font-mono text-[13px] text-[#F1F5F9]"
            />
          </div>
          <div>
            <label className="block text-[11px] text-[#94A3B8]">
              Alert Cooldown (seconds)
            </label>
            <input
              type="number"
              value={cooldownSec}
              onChange={(e) => setCooldownSec(Number(e.target.value))}
              className="mt-1 w-full rounded border border-[#253347] bg-[#0B111B] px-2.5 py-1.5 font-mono text-[13px] text-[#F1F5F9]"
            />
          </div>
          <div>
            <label className="block text-[11px] text-[#94A3B8]">
              Critical Alert Score Threshold
            </label>
            <input
              type="number"
              value={criticalScore}
              onChange={(e) => setCriticalScore(Number(e.target.value))}
              className="mt-1 w-full rounded border border-[#253347] bg-[#0B111B] px-2.5 py-1.5 font-mono text-[13px] text-[#F1F5F9]"
            />
          </div>
        </div>

        <div className="flex items-center justify-between pt-2">
          {savedMsg ? (
            <span className="text-[11px] text-[#22C55E]">{savedMsg}</span>
          ) : (
            <span className="text-[11px] text-[#64748B]">
              Synced with backend `/api/v1/config`
            </span>
          )}
          <button
            type="button"
            onClick={() =>
              requestConfirmation({
                title: "Persist Escalation Thresholds",
                description: `Save Wind ≥ ${windThreshold} km/h, Cooldown ${cooldownSec}s, Critical Score ≥ ${criticalScore} to the backend configuration?`,
                confirmLabel: "Save Thresholds",
                severity: "info",
                onConfirm: () => {
                  void updateBackendConfig({
                    alerts: {
                      dangerous_wind_kmh: windThreshold,
                      cooldown_seconds: cooldownSec,
                      critical_score: criticalScore,
                    },
                  }).then(() =>
                    setSavedMsg("Thresholds persisted to FastAPI backend.")
                  );
                },
              })
            }
            className="rounded-md bg-[#22C55E] px-3.5 py-1.5 text-[12px] font-semibold text-[#080D14] hover:bg-[#16A34A]"
          >
            Save Thresholds
          </button>
        </div>
      </div>
    </div>
  );
}
