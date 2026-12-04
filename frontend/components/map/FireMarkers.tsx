"use client";

import React from "react";
import L from "leaflet";
import { CircleMarker, Marker, Tooltip } from "react-leaflet";
import { formatCoord, formatUtcTime, getStatusMeta, getThreatColor } from "@/lib/utils";
import type { FireIncident, SatelliteDetection } from "@/types/wildfire";

interface FireMarkersProps {
  incidents: FireIncident[];
  detections: SatelliteDetection[];
  selectedIncidentId: string | null;
  showIncidents: boolean;
  showDetections: boolean;
  onSelectIncident: (id: string) => void;
}

function createIncidentIcon(
  incident: FireIncident,
  isSelected: boolean
): L.DivIcon {
  const color = getThreatColor(incident.priority).hex;
  const isCritical =
    incident.priority === "CRITICAL" && incident.status !== "CONTAINED";
  const ring = isCritical
    ? `<span class="incident-pulse-ring" style="position:absolute;inset:-6px;border-radius:9999px;border:1.5px solid ${color};"></span>`
    : "";
  const selectedOutline = isSelected
    ? `box-shadow:0 0 0 3px rgba(56,189,248,0.45);`
    : "";

  return L.divIcon({
    className: "forestguard-incident-marker",
    iconSize: [24, 24],
    iconAnchor: [12, 12],
    html: `
      <div style="position:relative;width:24px;height:24px;display:flex;align-items:center;justify-content:center;">
        ${ring}
        <div style="width:14px;height:14px;border-radius:9999px;background:${color};border:2px solid #080D14;${selectedOutline}"></div>
      </div>
    `,
  });
}

export function FireMarkers({
  incidents,
  detections,
  selectedIncidentId,
  showIncidents,
  showDetections,
  onSelectIncident,
}: FireMarkersProps) {
  return (
    <>
      {/* Satellite Thermal Detections (VIIRS / MODIS) */}
      {showDetections &&
        detections.map((det) => (
          <CircleMarker
            key={det.id}
            center={[det.latitude, det.longitude]}
            radius={det.confidence === "high" ? 5 : 4}
            pathOptions={{
              color: "#080D14",
              weight: 1,
              fillColor:
                det.frpMw >= 140
                  ? "#EF4444"
                  : det.frpMw >= 60
                    ? "#F59E0B"
                    : "#FACC15",
              fillOpacity: 0.9,
            }}
            eventHandlers={{
              click: () => {
                if (det.incidentId) onSelectIncident(det.incidentId);
              },
            }}
          >
            <Tooltip
              direction="top"
              offset={[0, -4]}
              className="forestguard-tooltip"
            >
              <div className="space-y-0.5 font-mono">
                <div className="font-semibold text-[#F59E0B]">
                  {det.id} ({det.satellite})
                </div>
                <div className="text-[#CBD5E1]">
                  FRP: {det.frpMw.toFixed(1)} MW • Conf: {det.confidencePct}%
                </div>
                <div className="text-[#94A3B8]">
                  Acq: {formatUtcTime(det.acquiredAt)} •{" "}
                  {formatCoord(det.latitude, det.longitude)}
                </div>
              </div>
            </Tooltip>
          </CircleMarker>
        ))}

      {/* Active Fire Incident Markers */}
      {showIncidents &&
        incidents.map((inc) => {
          const status = getStatusMeta(inc.status);
          const isSelected = inc.id === selectedIncidentId;
          return (
            <Marker
              key={inc.id}
              position={inc.centroid}
              icon={createIncidentIcon(inc, isSelected)}
              eventHandlers={{
                click: () => onSelectIncident(inc.id),
              }}
            >
              <Tooltip
                direction="top"
                offset={[0, -10]}
                className="forestguard-tooltip"
              >
                <div className="min-w-[190px] space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10px] font-semibold text-[#38BDF8]">
                      {inc.id}
                    </span>
                    <span className="font-mono text-[10px] text-[#CBD5E1]">
                      {status.label}
                    </span>
                  </div>
                  <div className="text-[12px] font-semibold text-[#F1F5F9]">
                    {inc.title}
                  </div>
                  <div className="text-[11px] text-[#94A3B8]">
                    {inc.wilaya} • Observed {inc.observedAreaHa} ha
                  </div>
                  <div className="font-mono text-[10px] text-[#F59E0B]">
                    FRP {inc.frpMw ?? "N/A"} MW • ROS {inc.spreadRateMMin} m/min
                  </div>
                </div>
              </Tooltip>
            </Marker>
          );
        })}
    </>
  );
}
