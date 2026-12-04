"use client";

import React, { useMemo, useState } from "react";
import { Flame, Plus, Search, X } from "lucide-react";
import { IncidentCard } from "@/components/incidents/IncidentCard";
import { IncidentDetails } from "@/components/incidents/IncidentDetails";
import { useCommandStore } from "@/store/useCommandStore";
import type { IncidentStatus } from "@/types/wildfire";

export function FireIncidentsView() {
  const {
    incidents,
    selectedIncidentId,
    setSelectedIncidentId,
    setActiveSection,
    backendReachable,
    createIncidentOnBackend,
  } = useCommandStore();

  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<"ALL" | IncidentStatus>(
    "ALL"
  );
  const [createOpen, setCreateOpen] = useState(false);
  const [newId, setNewId] = useState(
    () => `INC-DZ-${Math.floor(2700 + Math.random() * 200)}`
  );
  const [newLat, setNewLat] = useState("36.742");
  const [newLon, setNewLon] = useState("4.425");
  const [newFuel, setNewFuel] = useState("FOREST");
  const [newWindSpeed, setNewWindSpeed] = useState("34");
  const [newWindDir, setNewWindDir] = useState("285");
  const [submitting, setSubmitting] = useState(false);

  const filtered = useMemo(() => {
    return incidents.filter((inc) => {
      if (statusFilter !== "ALL" && inc.status !== statusFilter) return false;
      if (query.trim()) {
        const q = query.toLowerCase();
        return (
          inc.id.toLowerCase().includes(q) ||
          inc.title.toLowerCase().includes(q) ||
          inc.wilaya.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [incidents, query, statusFilter]);

  const activeIncident =
    filtered.find((i) => i.id === selectedIncidentId) ??
    filtered[0] ??
    incidents[0];

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await createIncidentOnBackend({
        id: newId.trim(),
        latitude: Number(newLat),
        longitude: Number(newLon),
        fuel: newFuel,
        windSpeedKmh: Number(newWindSpeed),
        windDirectionFromDeg: Number(newWindDir),
      });
      setCreateOpen(false);
      setNewId(`INC-DZ-${Math.floor(2700 + Math.random() * 200)}`);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-4">
      {createOpen && (
        <form
          onSubmit={(e) => void handleCreate(e)}
          className="rounded-lg border border-[#38BDF8]/40 bg-[#101925] p-4"
        >
          <div className="flex items-center justify-between border-b border-[#253347] pb-2.5">
            <div>
              <h3 className="text-[13px] font-semibold text-[#F1F5F9]">
                Log New Wildfire Incident & Run Backend Spread + Threat Engine
              </h3>
              <p className="text-[11px] text-[#94A3B8]">
                Persists to FastAPI SQLite (`POST /api/v1/incidents`), executes
                1h/3h/6h grid propagation, and evaluates protected zone ETI.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              className="rounded p-1 text-[#94A3B8] hover:text-[#F1F5F9]"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-6">
            <div>
              <label className="block text-[10px] text-[#94A3B8]">
                Incident ID
              </label>
              <input
                required
                value={newId}
                onChange={(e) => setNewId(e.target.value)}
                className="mt-1 w-full rounded border border-[#253347] bg-[#0B111B] px-2 py-1 font-mono text-[12px] text-[#F1F5F9]"
              />
            </div>
            <div>
              <label className="block text-[10px] text-[#94A3B8]">
                Latitude (°N)
              </label>
              <input
                required
                type="number"
                step="0.001"
                value={newLat}
                onChange={(e) => setNewLat(e.target.value)}
                className="mt-1 w-full rounded border border-[#253347] bg-[#0B111B] px-2 py-1 font-mono text-[12px] text-[#F1F5F9]"
              />
            </div>
            <div>
              <label className="block text-[10px] text-[#94A3B8]">
                Longitude (°E)
              </label>
              <input
                required
                type="number"
                step="0.001"
                value={newLon}
                onChange={(e) => setNewLon(e.target.value)}
                className="mt-1 w-full rounded border border-[#253347] bg-[#0B111B] px-2 py-1 font-mono text-[12px] text-[#F1F5F9]"
              />
            </div>
            <div>
              <label className="block text-[10px] text-[#94A3B8]">
                Fuel Class
              </label>
              <select
                value={newFuel}
                onChange={(e) => setNewFuel(e.target.value)}
                className="mt-1 w-full rounded border border-[#253347] bg-[#0B111B] px-2 py-1 text-[12px] text-[#F1F5F9]"
              >
                <option value="FOREST">FOREST</option>
                <option value="SHRUBLAND">SHRUBLAND</option>
                <option value="GRASSLAND">GRASSLAND</option>
              </select>
            </div>
            <div>
              <label className="block text-[10px] text-[#94A3B8]">
                Wind (km/h)
              </label>
              <input
                required
                type="number"
                value={newWindSpeed}
                onChange={(e) => setNewWindSpeed(e.target.value)}
                className="mt-1 w-full rounded border border-[#253347] bg-[#0B111B] px-2 py-1 font-mono text-[12px] text-[#F1F5F9]"
              />
            </div>
            <div>
              <label className="block text-[10px] text-[#94A3B8]">
                Wind From (°)
              </label>
              <input
                required
                type="number"
                min="0"
                max="359"
                value={newWindDir}
                onChange={(e) => setNewWindDir(e.target.value)}
                className="mt-1 w-full rounded border border-[#253347] bg-[#0B111B] px-2 py-1 font-mono text-[12px] text-[#F1F5F9]"
              />
            </div>
          </div>

          <div className="mt-3 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              className="rounded border border-[#253347] bg-[#141F2D] px-3 py-1.5 text-[12px] text-[#94A3B8]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting || !backendReachable}
              className="rounded bg-[#22C55E] px-3.5 py-1.5 text-[12px] font-semibold text-[#080D14] hover:bg-[#16A34A] disabled:opacity-50"
            >
              {submitting ? "Creating & Simulating..." : "Create & Run Model"}
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="flex flex-col rounded-lg border border-[#253347] bg-[#101925] lg:col-span-5">
          <div className="border-b border-[#253347] p-3.5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Flame className="h-4 w-4 text-[#EF4444]" />
                <h2 className="text-[14px] font-semibold text-[#F1F5F9]">
                  Incident Command Registry
                </h2>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-[11px] text-[#94A3B8]">
                  {filtered.length} records
                </span>
                {backendReachable && (
                  <button
                    type="button"
                    onClick={() => setCreateOpen((v) => !v)}
                    className="inline-flex items-center gap-1 rounded border border-[#22C55E]/40 bg-[#22C55E]/12 px-2 py-1 text-[11px] font-semibold text-[#22C55E] hover:bg-[#22C55E]/20"
                  >
                    <Plus className="h-3 w-3" />
                    Log Incident
                  </button>
                )}
              </div>
            </div>

            <div className="mt-2.5 flex gap-2">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#64748B]" />
                <input
                  type="text"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search ID, title, wilaya..."
                  className="w-full rounded-md border border-[#253347] bg-[#0B111B] py-1.5 pl-8 pr-2.5 text-[12px] text-[#F1F5F9] placeholder-[#64748B] focus:border-[#38BDF8] focus:outline-none"
                />
              </div>
              <select
                aria-label="Filter status"
                value={statusFilter}
                onChange={(e) =>
                  setStatusFilter(e.target.value as "ALL" | IncidentStatus)
                }
                className="rounded-md border border-[#253347] bg-[#0B111B] px-2.5 py-1.5 text-[11px] text-[#CBD5E1] focus:border-[#38BDF8] focus:outline-none"
              >
                <option value="ALL">All Statuses</option>
                <option value="CONFIRMED">Confirmed</option>
                <option value="UNDER_VERIFICATION">Under Verification</option>
                <option value="DETECTED">Detected</option>
                <option value="MONITORING">Monitoring</option>
                <option value="CONTAINED">Contained</option>
              </select>
            </div>
          </div>

          <div className="space-y-2 overflow-y-auto p-3 max-h-[650px]">
            {filtered.map((inc) => (
              <IncidentCard
                key={inc.id}
                incident={inc}
                selected={inc.id === activeIncident?.id}
                onSelect={() => setSelectedIncidentId(inc.id)}
              />
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-[#253347] bg-[#101925] p-4 lg:col-span-7">
          {activeIncident ? (
            <IncidentDetails
              incident={activeIncident}
              onJumpToPrediction={() => {
                setSelectedIncidentId(activeIncident.id);
                setActiveSection("spread-prediction");
              }}
              onJumpToThreats={() => {
                setSelectedIncidentId(activeIncident.id);
                setActiveSection("threat-assessment");
              }}
            />
          ) : (
            <p className="text-[12px] text-[#94A3B8]">
              Select an incident to inspect telemetry and verification controls.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
