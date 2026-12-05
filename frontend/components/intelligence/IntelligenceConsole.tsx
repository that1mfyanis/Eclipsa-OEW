"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowLeft,
  CloudFog,
  Database,
  Flame,
  Layers,
  ShieldAlert,
  Trees,
} from "lucide-react";
import type { LatLon } from "@/types/wildfire";
import {
  ensureDemoIncident,
  fetchIncidents,
  type BackendIncident,
  type CommandEvaluation,
  type CoverageResult,
  type FireRiskAssessment,
  type GeoJsonGeometry,
  type RecoveryAssessment,
  type RiskMapResult,
  type SmokeAssessment,
  type TemporalPayload,
} from "@/services/intelligenceApi";
import { IntelligenceMap } from "./IntelligenceMap";
import type {
  IntelligenceLayers,
  SeverityMapSector,
} from "./IntelligenceMapCanvas";
import { RescuePriorityPanel } from "./RescuePriorityPanel";
import { EcoRecoveryPanel } from "./EcoRecoveryPanel";
import { TemporalPanel } from "./TemporalPanel";
import { FireRiskPanel } from "./FireRiskPanel";
import { SmokeSensePanel } from "./SmokeSensePanel";

type ModuleTab = "rescue" | "recovery" | "temporal" | "risk" | "smoke";

const TABS: Array<{
  id: ModuleTab;
  label: string;
  badge: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: "rescue", label: "RescuePriority", badge: "P1", icon: ShieldAlert },
  { id: "recovery", label: "EcoRecovery", badge: "P2", icon: Trees },
  { id: "temporal", label: "Temporal", badge: "P3", icon: Activity },
  { id: "risk", label: "FireRisk", badge: "P4", icon: Flame },
  { id: "smoke", label: "SmokeSense", badge: "P5", icon: CloudFog },
];

const DEFAULT_CENTER: LatLon = [36.713, 4.153];

function geometryCenter(geometry: GeoJsonGeometry | null | undefined): LatLon {
  if (!geometry || !geometry.coordinates) return DEFAULT_CENTER;
  let ring: number[][] = [];
  if (geometry.type === "Polygon") {
    ring = (geometry.coordinates as number[][][])[0] ?? [];
  } else if (geometry.type === "MultiPolygon") {
    ring = (geometry.coordinates as number[][][][])[0]?.[0] ?? [];
  }
  if (!ring.length) return DEFAULT_CENTER;
  const sum = ring.reduce(
    (acc, [lon, lat]) => [acc[0] + lat, acc[1] + lon],
    [0, 0]
  );
  return [sum[0] / ring.length, sum[1] / ring.length];
}

export function IntelligenceConsole() {
  const [activeTab, setActiveTab] = useState<ModuleTab>("rescue");
  const [incidents, setIncidents] = useState<BackendIncident[]>([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(
    null
  );
  const [bootError, setBootError] = useState<string | null>(null);
  const [seeding, setSeeding] = useState(false);

  const [evaluation, setEvaluation] = useState<CommandEvaluation | null>(null);
  const [recovery, setRecovery] = useState<RecoveryAssessment | null>(null);
  const [coverage, setCoverage] = useState<CoverageResult | null>(null);
  const [temporal, setTemporal] = useState<TemporalPayload | null>(null);
  const [temporalFrame, setTemporalFrame] = useState<number | null>(null);
  const [riskAssessment, setRiskAssessment] =
    useState<FireRiskAssessment | null>(null);
  const [riskMap, setRiskMap] = useState<RiskMapResult | null>(null);
  const [smoke, setSmoke] = useState<SmokeAssessment | null>(null);

  const [layers, setLayers] = useState<IntelligenceLayers>({
    risk: true,
    temporal: true,
    smoke: true,
    severity: true,
    command: true,
    coverage: true,
  });

  async function loadIncidents() {
    setBootError(null);
    try {
      const list = await fetchIncidents();
      setIncidents(list);
      if (list.length > 0 && !selectedIncidentId) {
        const preferred =
          list.find((i) => !i.id.startsWith("HYP-")) ?? list[0];
        setSelectedIncidentId(preferred.id);
      }
    } catch (err) {
      setBootError(
        err instanceof Error
          ? err.message
          : "Unable to reach P2/P3 FastAPI backend."
      );
    }
  }

  useEffect(() => {
    let cancelled = false;
    fetchIncidents()
      .then((list) => {
        if (cancelled) return;
        setIncidents(list);
        if (list.length > 0) {
          const preferred =
            list.find((i) => !i.id.startsWith("HYP-")) ?? list[0];
          setSelectedIncidentId((curr) => curr ?? preferred.id);
        }
      })
      .catch((err) => {
        if (cancelled) return;
        setBootError(
          err instanceof Error
            ? err.message
            : "Unable to reach P2/P3 FastAPI backend."
        );
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSeedDemo() {
    setSeeding(true);
    setBootError(null);
    try {
      const created = await ensureDemoIncident();
      await loadIncidents();
      setSelectedIncidentId(created.id);
    } catch (err) {
      setBootError(err instanceof Error ? err.message : String(err));
    } finally {
      setSeeding(false);
    }
  }

  const selectedIncident = useMemo(
    () => incidents.find((i) => i.id === selectedIncidentId) ?? null,
    [incidents, selectedIncidentId]
  );

  const mapCenter = useMemo(
    () => geometryCenter(selectedIncident?.observed_geometry),
    [selectedIncident]
  );

  const riskCells = useMemo(
    () =>
      (riskMap?.features ?? []).map((f) => ({
        cell_id: f.properties.cell_id,
        geometry: f.geometry,
        properties: f.properties,
      })),
    [riskMap]
  );

  const severitySectors: SeverityMapSector[] = useMemo(
    () =>
      (recovery?.sectors.burn_severity ?? []).map((s) => ({
        sector_id: s.sector_id,
        geometry: s.geometry,
        severity: s.severity,
        dnbr: s.dnbr,
        area_km2: s.area_km2,
        synthetic: s.synthetic,
      })),
    [recovery]
  );

  const incidentIds = useMemo(
    () =>
      incidents
        .filter((i) => !i.id.startsWith("HYP-"))
        .map((i) => i.id),
    [incidents]
  );

  function toggleLayer(key: keyof IntelligenceLayers) {
    setLayers((prev) => ({ ...prev, [key]: !prev[key] }));
  }

  return (
    <div className="min-h-screen bg-[#04060E] text-white">
      {/* Top Navigation */}
      <header className="sticky top-0 z-30 border-b border-white/10 bg-[#050814]/90 px-4 py-3 backdrop-blur-xl lg:px-6">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Link
              href="/cockpit"
              className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-white/5 px-2.5 py-1.5 font-mono text-xs text-white/80 hover:bg-white/10"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Cockpit
            </Link>
            <div>
              <h1 className="font-display text-sm font-semibold tracking-wider text-white sm:text-base">
                EARTHWATCH · LIFECYCLE INTELLIGENCE
              </h1>
              <p className="font-mono text-[10px] uppercase tracking-widest text-[#7DD3FC]">
                PREVENT → DETECT → MONITOR → PREDICT → RESPOND → RECOVER → LEARN
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedIncidentId ?? ""}
              onChange={(e) => setSelectedIncidentId(e.target.value || null)}
              className="rounded-lg border border-white/15 bg-[#080d1b] px-3 py-1.5 font-mono text-xs text-white"
            >
              {incidents.length === 0 && (
                <option value="">No backend incidents</option>
              )}
              {incidents.map((inc) => (
                <option key={inc.id} value={inc.id}>
                  {inc.id} ({inc.current_state})
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => void handleSeedDemo()}
              disabled={seeding}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E5B84B]/40 bg-[#E5B84B]/15 px-3 py-1.5 font-mono text-xs text-[#F6D583] hover:bg-[#E5B84B]/25 disabled:opacity-50"
            >
              <Database className="h-3.5 w-3.5" />
              {seeding ? "Seeding..." : "Ensure Demo Incident"}
            </button>
          </div>
        </div>

        {/* Module Tabs */}
        <div className="mx-auto mt-3 flex max-w-[1600px] flex-wrap gap-1.5">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 font-mono text-xs transition-colors ${
                  active
                    ? "border-[#38BDF8]/50 bg-[#38BDF8]/20 text-[#7DD3FC]"
                    : "border-white/10 bg-white/[0.03] text-white/70 hover:bg-white/[0.07]"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{tab.label}</span>
                <span className="rounded bg-white/10 px-1 py-0.2 text-[9px] text-white/60">
                  {tab.badge}
                </span>
              </button>
            );
          })}
        </div>
      </header>

      {bootError && (
        <div className="mx-auto mt-3 max-w-[1600px] px-4 lg:px-6">
          <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-200">
            Backend connection notice: {bootError}
          </div>
        </div>
      )}

      {/* Main Split Workspace */}
      <main className="mx-auto grid max-w-[1600px] grid-cols-1 gap-4 p-4 lg:grid-cols-12 lg:p-6">
        {/* Left: Geospatial Intelligence Map */}
        <section className="space-y-3 lg:col-span-6">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-[#080d1b]/90 px-3.5 py-2.5">
            <div className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-wider text-white/70">
              <Layers className="h-3.5 w-3.5 text-[#38BDF8]" />
              Map Layers
            </div>
            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  ["command", "Rescue Sectors"],
                  ["severity", "Burn Severity"],
                  ["temporal", "Temporal"],
                  ["risk", "FireRisk"],
                  ["smoke", "Smoke"],
                  ["coverage", "Coverage"],
                ] as Array<[keyof IntelligenceLayers, string]>
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => toggleLayer(key)}
                  className={`rounded border px-2 py-0.5 font-mono text-[10px] transition ${
                    layers[key]
                      ? "border-[#38BDF8]/50 bg-[#38BDF8]/20 text-[#7DD3FC]"
                      : "border-white/10 bg-white/5 text-white/45"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="h-[520px] lg:h-[680px]">
            <IntelligenceMap
              center={mapCenter}
              zoom={12}
              incidentGeometry={selectedIncident?.observed_geometry}
              incidentId={selectedIncident?.id}
              riskCells={riskCells}
              smokePlumes={smoke?.plumes ?? []}
              severitySectors={severitySectors}
              residentialSectors={evaluation?.sectors ?? []}
              temporalFootprints={temporal?.temporal_history ?? []}
              temporalFrame={temporalFrame}
              coverage={coverage}
              layers={layers}
            />
          </div>
        </section>

        {/* Right: Active Module Panel */}
        <section className="lg:col-span-6">
          {activeTab === "rescue" && (
            <RescuePriorityPanel
              incidentIds={incidentIds}
              evaluation={evaluation}
              onEvaluationChange={setEvaluation}
            />
          )}
          {activeTab === "recovery" && (
            <EcoRecoveryPanel
              incidentId={selectedIncidentId}
              recovery={recovery}
              coverage={coverage}
              onRecoveryChange={setRecovery}
              onCoverageChange={setCoverage}
            />
          )}
          {activeTab === "temporal" && (
            <TemporalPanel
              incidentId={selectedIncidentId}
              temporal={temporal}
              temporalFrame={temporalFrame}
              onTemporalChange={setTemporal}
              onFrameChange={setTemporalFrame}
            />
          )}
          {activeTab === "risk" && (
            <FireRiskPanel
              assessment={riskAssessment}
              riskMap={riskMap}
              onRiskChange={(a, m) => {
                setRiskAssessment(a);
                setRiskMap(m);
              }}
            />
          )}
          {activeTab === "smoke" && (
            <SmokeSensePanel
              incidentId={selectedIncidentId}
              smoke={smoke}
              onSmokeChange={setSmoke}
            />
          )}
        </section>
      </main>
    </div>
  );
}
