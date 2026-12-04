"use client";

import React from "react";
import { X } from "lucide-react";
import { useCommandStore } from "@/store/useCommandStore";
import { IncidentDetails } from "./IncidentDetails";

export function IncidentDrawer() {
  const {
    drawerIncidentId,
    setDrawerIncidentId,
    incidents,
    setSelectedIncidentId,
    setActiveSection,
  } = useCommandStore();

  if (!drawerIncidentId) return null;

  const incident = incidents.find((i) => i.id === drawerIncidentId);
  if (!incident) return null;

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-[#050711]/65 backdrop-blur-xs">
      <div
        className="cosmic-glass-elevated flex h-full w-full max-w-xl flex-col rounded-l-2xl border-l"
        role="dialog"
        aria-label={`Incident details for ${incident.id}`}
      >
        <div className="flex items-center justify-between border-b border-[#94A3B8]/13 px-5 py-3.5">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-wider text-[#38BDF8]">
              INCIDENT INTELLIGENCE DOSSIER
            </p>
            <h2 className="font-display text-[15px] font-medium text-[#E2E8F0]">
              {incident.id} — {incident.title}
            </h2>
          </div>
          <button
            type="button"
            onClick={() => setDrawerIncidentId(null)}
            aria-label="Close incident drawer"
            className="cosmic-well rounded-lg p-1.5 text-[#94A3B8] hover:text-[#E2E8F0]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          <IncidentDetails
            incident={incident}
            onJumpToPrediction={() => {
              setSelectedIncidentId(incident.id);
              setDrawerIncidentId(null);
              setActiveSection("spread-prediction");
            }}
            onJumpToThreats={() => {
              setSelectedIncidentId(incident.id);
              setDrawerIncidentId(null);
              setActiveSection("threat-assessment");
            }}
          />
        </div>
      </div>
    </div>
  );
}
