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
    <div className="fixed inset-0 z-40 flex justify-end bg-[#080D14]/65 backdrop-blur-[1px]">
      <div
        className="flex h-full w-full max-w-xl flex-col border-l border-[#253347] bg-[#0B111B] shadow-2xl"
        role="dialog"
        aria-label={`Incident details for ${incident.id}`}
      >
        <div className="flex items-center justify-between border-b border-[#253347] px-5 py-3.5">
          <div>
            <p className="font-mono text-[11px] text-[#38BDF8]">
              INCIDENT INTELLIGENCE DOSSIER
            </p>
            <h2 className="text-[15px] font-semibold text-[#F1F5F9]">
              {incident.id} — {incident.title}
            </h2>
          </div>
          <button
            type="button"
            onClick={() => setDrawerIncidentId(null)}
            aria-label="Close incident drawer"
            className="rounded-md border border-[#253347] bg-[#101925] p-1.5 text-[#94A3B8] hover:text-[#F1F5F9]"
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
