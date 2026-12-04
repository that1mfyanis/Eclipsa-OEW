import type { LatLon } from "@/types/wildfire";

export type FuelClass = "FOREST" | "SHRUBLAND" | "GRASSLAND";

export interface FireEnvConditions {
  windSpeedKmh: number;
  windFromDeg: number;
  slopeDeg: number;
  uphillDeg: number; // Direction uphill (deg clockwise from North)
  temperatureC: number;
  humidityPct: number;
  drynessIndex: number;
  fuelType: FuelClass;
}

const FUEL_BASE_ROS_M_MIN: Record<FuelClass, number> = {
  FOREST: 1.5,
  SHRUBLAND: 2.2,
  GRASSLAND: 3.2,
};

const clamp = (v: number, min: number, max: number) =>
  Math.min(max, Math.max(min, v));

export function bearingBetween(a: LatLon, b: LatLon): number {
  const meanLatRad = (((a[0] + b[0]) / 2) * Math.PI) / 180;
  const dNorthM = (b[0] - a[0]) * 111_320;
  const dEastM = (b[1] - a[1]) * 111_320 * Math.max(0.2, Math.cos(meanLatRad));
  return ((Math.atan2(dEastM, dNorthM) * 180) / Math.PI + 360) % 360;
}

export function angularAlignmentCos(aDeg: number, bDeg: number): number {
  const diff = (((aDeg - bDeg + 180) % 360) + 360) % 360 - 180;
  return Math.cos((diff * Math.PI) / 180);
}

/**
 * Computes directional wildfire Rate of Spread (m/min) aligned with p2p3/propagation.py:
 * base fuel ROS * dryness * temperature * humidity * anisotropic wind * topographic slope.
 */
export function computeDirectionalRosMMin(
  movementBearingDeg: number,
  env: FireEnvConditions
): number {
  const base = FUEL_BASE_ROS_M_MIN[env.fuelType] ?? 2.2;
  const dryness = 0.4 + 1.2 * clamp(env.drynessIndex, 0, 1);
  const temperature = clamp(1 + (env.temperatureC - 20) * 0.015, 0.7, 1.55);
  const humidity = clamp(1.32 - env.humidityPct * 0.0095, 0.42, 1.48);

  const windToDeg = (env.windFromDeg + 180) % 360;
  const windAlign = angularAlignmentCos(movementBearingDeg, windToDeg);
  const windFactor = clamp(
    Math.exp(0.036 * Math.max(0, env.windSpeedKmh) * windAlign),
    0.25,
    8.0
  );

  const slopeAlign = angularAlignmentCos(movementBearingDeg, env.uphillDeg);
  const slopeFactor = clamp(
    Math.exp(0.038 * clamp(env.slopeDeg, 0, 50) * slopeAlign),
    0.4,
    3.2
  );

  return Math.max(
    0.25,
    base * dryness * temperature * humidity * windFactor * slopeFactor
  );
}

/**
 * Ray-polygon intersection radius in meters from `center` along `bearingDeg`.
 */
function perimeterRadiusAlongBearingM(
  perimeter: LatLon[],
  center: LatLon,
  bearingDeg: number
): number {
  if (perimeter.length < 3) return 1100;
  const cosLat = Math.max(0.2, Math.cos((center[0] * Math.PI) / 180));
  const rad = (bearingDeg * Math.PI) / 180;
  const rx = Math.sin(rad); // East unit component
  const ry = Math.cos(rad); // North unit component

  let bestT = 950;
  let hit = false;

  for (let i = 0; i < perimeter.length - 1; i++) {
    const p1 = perimeter[i];
    const p2 = perimeter[i + 1];
    const ax = (p1[1] - center[1]) * 111_320 * cosLat;
    const ay = (p1[0] - center[0]) * 111_320;
    const bx = (p2[1] - center[1]) * 111_320 * cosLat;
    const by = (p2[0] - center[0]) * 111_320;

    const sx = bx - ax;
    const sy = by - ay;
    const denom = rx * sy - ry * sx;
    if (Math.abs(denom) < 1e-6) continue;

    const t = (ax * sy - ay * sx) / denom;
    const u = (ax * ry - ay * rx) / denom;
    if (t >= 0 && u >= -1e-6 && u <= 1 + 1e-6) {
      if (!hit || t > bestT) {
        bestT = t;
        hit = true;
      }
    }
  }
  return bestT;
}

/**
 * Builds a physically grounded 36-ray directional spread contour around the observed
 * fire perimeter for `horizonHours`, incorporating wind speed/direction, slope/aspect,
 * ambient temperature, relative humidity, dryness, and fuel model.
 */
export function buildPhysicalSpreadContour(
  observedPerimeter: LatLon[],
  center: LatLon,
  horizonHours: number,
  env: FireEnvConditions
): LatLon[] {
  const cosLat = Math.max(0.2, Math.cos((center[0] * Math.PI) / 180));
  const minutes = Math.max(1, horizonHours * 60);
  const rays = 36;
  const pts: LatLon[] = [];

  for (let i = 0; i < rays; i++) {
    const bearingDeg = (i / rays) * 360;
    const rad = (bearingDeg * Math.PI) / 180;
    const baseRM = perimeterRadiusAlongBearingM(
      observedPerimeter,
      center,
      bearingDeg
    );
    const ros = computeDirectionalRosMMin(bearingDeg, env);
    const totalRM = baseRM + ros * minutes;

    const dNorthM = totalRM * Math.cos(rad);
    const dEastM = totalRM * Math.sin(rad);

    pts.push([
      center[0] + dNorthM / 111_320,
      center[1] + dEastM / (111_320 * cosLat),
    ]);
  }
  pts.push(pts[0]);
  return pts;
}

/**
 * Computes planar area in hectares (ha) of a [lat, lon] ring using local metric projection.
 */
export function computePolygonAreaHa(ring: LatLon[]): number {
  if (ring.length < 3) return 0;
  const meanLat =
    ring.reduce((acc, p) => acc + p[0], 0) / Math.max(1, ring.length);
  const cosLat = Math.max(0.2, Math.cos((meanLat * Math.PI) / 180));

  let twiceAreaM2 = 0;
  for (let i = 0; i < ring.length - 1; i++) {
    const x1 = ring[i][1] * 111_320 * cosLat;
    const y1 = ring[i][0] * 111_320;
    const x2 = ring[i + 1][1] * 111_320 * cosLat;
    const y2 = ring[i + 1][0] * 111_320;
    twiceAreaM2 += x1 * y2 - x2 * y1;
  }
  return Math.abs(twiceAreaM2) / 2 / 10_000;
}

export function formatAreaHa(ha: number): string {
  return `${Math.round(ha).toLocaleString("fr-FR")} ha`;
}

export interface ZoneThreatEstimate {
  minutes: number | null;
  label: string;
  criticality: "CRITIQUE" | "MENACÉE" | "SURVEILLÉE";
  distanceKm: number;
  rosMMin: number;
}

export function estimateZoneThreat(
  observedPerimeter: LatLon[],
  center: LatLon,
  zonePolygon: LatLon[],
  env: FireEnvConditions
): ZoneThreatEstimate {
  if (zonePolygon.length === 0) {
    return {
      minutes: null,
      label: "—",
      criticality: "SURVEILLÉE",
      distanceKm: 0,
      rosMMin: 0,
    };
  }
  const cosLat = Math.max(0.2, Math.cos((center[0] * Math.PI) / 180));

  // Find closest vertex/point on zonePolygon to fire center
  let minDistM = Infinity;
  let targetPt = zonePolygon[0];
  for (const pt of zonePolygon) {
    const dN = (pt[0] - center[0]) * 111_320;
    const dE = (pt[1] - center[1]) * 111_320 * cosLat;
    const d = Math.hypot(dN, dE);
    if (d < minDistM) {
      minDistM = d;
      targetPt = pt;
    }
  }

  const bearing = bearingBetween(center, targetPt);
  const edgeOffsetM = perimeterRadiusAlongBearingM(
    observedPerimeter,
    center,
    bearing
  );
  const remainingDistM = Math.max(0, minDistM - edgeOffsetM);
  const rosTowardZone = computeDirectionalRosMMin(bearing, env);
  const etiMinutes = remainingDistM / Math.max(0.1, rosTowardZone);
  const distanceKm = Number((remainingDistM / 1000).toFixed(1));

  if (etiMinutes > 480) {
    return {
      minutes: null,
      label: "—",
      criticality: "SURVEILLÉE",
      distanceKm,
      rosMMin: rosTowardZone,
    };
  }

  const rounded = Math.max(5, Math.round(etiMinutes));
  const hrs = Math.floor(rounded / 60);
  const mins = rounded % 60;
  const label = hrs > 0 ? `${hrs} h ${String(mins).padStart(2, "0")} min` : `${mins} min`;

  const criticality =
    rounded <= 150 ? "CRITIQUE" : rounded <= 360 ? "MENACÉE" : "SURVEILLÉE";
  return {
    minutes: rounded,
    label,
    criticality,
    distanceKm,
    rosMMin: rosTowardZone,
  };
}
