import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { IncidentStatus, ThreatLevel } from "@/types/wildfire";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatCoord(lat: number, lon: number): string {
  const latDir = lat >= 0 ? "N" : "S";
  const lonDir = lon >= 0 ? "E" : "W";
  return `${Math.abs(lat).toFixed(4)}°${latDir}, ${Math.abs(lon).toFixed(4)}°${lonDir}`;
}

export function formatUtcTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toISOString().slice(11, 16) + " UTC";
}

export function formatDateTimeUtc(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toISOString().replace("T", " ").slice(0, 16) + " UTC";
}

/** Ray casting on a ring of [lat, lon] points (the ring may be closed or not). */
export function geoJsonPolygons(geometry: { type: string; coordinates: unknown } | null): [number, number][][][] {
  if (!geometry || !Array.isArray(geometry.coordinates)) return [];
  const polygons = geometry.type === "Polygon" ? [geometry.coordinates]
    : geometry.type === "MultiPolygon" ? geometry.coordinates : [];
  return polygons.map((polygon: number[][][]) => polygon.map((ring) =>
    ring.map(([lon, lat]): [number, number] => [lat, lon])));
}

export function pointInRing(lat: number, lon: number, ring: [number, number][]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [yi, xi] = ring[i];
    const [yj, xj] = ring[j];
    if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

export function formatRelativeMinutes(iso: string, referenceIso: string): string {
  const diffMs = new Date(referenceIso).getTime() - new Date(iso).getTime();
  const mins = Math.max(0, Math.round(diffMs / 60000));
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  const rem = mins % 60;
  return rem === 0 ? `${hrs}h ago` : `${hrs}h ${rem}m ago`;
}

export function haversineKm(
  lat1: number,
  lon1: number,
  lat2: number,
  lon2: number
): number {
  const R = 6371;
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos((lat1 * Math.PI) / 180) *
      Math.cos((lat2 * Math.PI) / 180) *
      Math.sin(dLon / 2) *
      Math.sin(dLon / 2);
  return R * (2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)));
}

export function compassDirection(deg: number): string {
  const dirs = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"];
  const idx = Math.round(((deg % 360) / 22.5)) % 16;
  return dirs[idx];
}

export function getThreatColor(level: ThreatLevel): {
  text: string;
  bg: string;
  border: string;
  dot: string;
  hex: string;
} {
  switch (level) {
    case "CRITICAL":
      return {
        text: "text-[#EF4444]",
        bg: "bg-[#EF4444]/12",
        border: "border-[#EF4444]/40",
        dot: "bg-[#EF4444]",
        hex: "#EF4444",
      };
    case "HIGH":
      return {
        text: "text-[#F59E0B]",
        bg: "bg-[#F59E0B]/12",
        border: "border-[#F59E0B]/40",
        dot: "bg-[#F59E0B]",
        hex: "#F59E0B",
      };
    case "MODERATE":
      return {
        text: "text-[#38BDF8]",
        bg: "bg-[#38BDF8]/12",
        border: "border-[#38BDF8]/35",
        dot: "bg-[#38BDF8]",
        hex: "#38BDF8",
      };
    default:
      return {
        text: "text-[#22C55E]",
        bg: "bg-[#22C55E]/12",
        border: "border-[#22C55E]/35",
        dot: "bg-[#22C55E]",
        hex: "#22C55E",
      };
  }
}

export function getStatusMeta(status: IncidentStatus): {
  label: string;
  text: string;
  bg: string;
  border: string;
} {
  switch (status) {
    case "CONFIRMED":
      return {
        label: "Confirmed",
        text: "text-[#EF4444]",
        bg: "bg-[#EF4444]/12",
        border: "border-[#EF4444]/35",
      };
    case "UNDER_VERIFICATION":
      return {
        label: "Under Verification",
        text: "text-[#F59E0B]",
        bg: "bg-[#F59E0B]/12",
        border: "border-[#F59E0B]/35",
      };
    case "DETECTED":
      return {
        label: "Detected",
        text: "text-[#38BDF8]",
        bg: "bg-[#38BDF8]/12",
        border: "border-[#38BDF8]/35",
      };
    case "MONITORING":
      return {
        label: "Monitoring",
        text: "text-[#94A3B8]",
        bg: "bg-[#94A3B8]/12",
        border: "border-[#94A3B8]/30",
      };
    case "CONTAINED":
      return {
        label: "Contained",
        text: "text-[#22C55E]",
        bg: "bg-[#22C55E]/12",
        border: "border-[#22C55E]/35",
      };
  }
}

export function formatFlightDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) {
    return "—";
  }
  const total = Math.max(0, Math.round(seconds));
  const hrs = Math.floor(total / 3600);
  const mins = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  if (hrs > 0) {
    return `${hrs}:${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}
