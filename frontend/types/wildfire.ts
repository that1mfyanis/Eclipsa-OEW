export type NavSection =
  | "overview"
  | "live-monitoring"
  | "incidents"
  | "spread-prediction"
  | "threat-assessment"
  | "protected-areas"
  | "weather"
  | "analytics"
  | "reports"
  | "settings";

export type RegionId =
  | "ALL_NORTH"
  | "TIZI_OUZOU"
  | "BEJAIA"
  | "JIJEL"
  | "EL_TARF"
  | "BLIDA"
  | "OUARSENIS";

export type IncidentStatus =
  | "DETECTED"
  | "UNDER_VERIFICATION"
  | "CONFIRMED"
  | "MONITORING"
  | "CONTAINED";

export type ThreatLevel = "LOW" | "MODERATE" | "HIGH" | "CRITICAL";

export type ForecastHorizon = 1 | 3 | 6;

export type ForecastScenario = "OPTIMISTIC" | "BASELINE" | "PESSIMISTIC";

export type ConnectionStatus = "LIVE" | "DELAYED" | "OFFLINE";

export type ProvenanceType = "OBSERVED" | "SIMULATED" | "SYNTHETIC";

export type LatLon = [number, number]; // [lat, lon] for Leaflet polygons/markers

export type BaseMapMode = "dark-tactical" | "osm-standard" | "satellite";

export interface LayerVisibility {
  satelliteDetections: boolean;
  activeIncidents: boolean;
  currentPerimeters: boolean;
  predicted1h: boolean;
  predicted3h: boolean;
  predicted6h: boolean;
  forestCoverage: boolean;
  protectedAreas: boolean;
  settlements: boolean;
  roadsInfrastructure: boolean;
}

export interface RegionDefinition {
  id: RegionId;
  name: string;
  wilaya: string;
  center: LatLon;
  zoom: number;
  monitoredForestHa: number;
  dominantVegetation: string;
  description: string;
}

export interface FireIncident {
  id: string;
  title: string;
  regionId: RegionId;
  wilaya: string;
  commune: string;
  centroid: LatLon;
  detectedAt: string;
  updatedAt: string;
  confidencePct: number;
  frpMw: number | null;
  status: IncidentStatus;
  priority: ThreatLevel;
  provenance: ProvenanceType;
  observedPerimeter: LatLon[];
  observedAreaHa: number;
  spreadRateMMin: number;
  elevationM: number;
  slopeDeg: number;
  aspectDeg: number;
  fuelModel: string;
  drynessIndex: number;
  source: string;
  operatorVerifiedBy?: string;
  notes: string;
  isSimulated: boolean;
}

export interface SatelliteDetection {
  id: string;
  incidentId: string | null;
  latitude: number;
  longitude: number;
  acquiredAt: string;
  frpMw: number;
  brightnessK: number;
  confidence: "high" | "nominal" | "low";
  confidencePct: number;
  satellite: "VIIRS_NOAA20" | "VIIRS_SNPP" | "MODIS_AQUA" | "MODIS_TERRA";
  dayNight: "D" | "N";
  isSimulated: boolean;
}

export interface WeatherForecastPoint {
  timeLabel: string;
  timestamp: string;
  temperatureC: number;
  windSpeedKmh: number;
  windGustsKmh: number;
  windDirectionFromDeg: number;
  relativeHumidityPct: number;
  precipitationMm: number;
}

export interface WeatherCondition {
  locationId: string; // matches incidentId or regionId
  locationName: string;
  latitude: number;
  longitude: number;
  observedAt: string;
  temperatureC: number;
  windSpeedKmh: number;
  windGustsKmh: number;
  windDirectionFromDeg: number;
  relativeHumidityPct: number;
  precipitationMm: number;
  pressureHpa: number;
  fireWeatherIndex: number;
  classification: "CURRENT_OBSERVATION" | "FORECAST" | "SIMULATED";
  source: string;
  forecast: WeatherForecastPoint[];
  isSimulated: boolean;
}

export interface FireForecastHorizon {
  horizonHours: ForecastHorizon;
  predictedPerimeter: LatLon[];
  uncertaintyOuterPerimeter: LatLon[];
  predictedAreaHa: number;
  uncertaintyPlusMinusHa: number;
  estimatedRateOfSpreadMMin: number;
  headFireDistanceM: number;
  confidencePct: number;
  provenance: "SIMULATED";
}

export interface FireForecast {
  incidentId: string;
  runId: string;
  scenario: ForecastScenario;
  generatedAt: string;
  modelVersion: string;
  provenance: "SIMULATED";
  uncertaintySummary: string;
  environmentalInputs: {
    windSpeedKmh: number;
    windDirectionFromDeg: number;
    temperatureC: number;
    relativeHumidityPct: number;
    precipitationMm: number;
    slopeDeg: number;
    aspectDeg: number;
    fuelType: string;
    drynessIndex: number;
  };
  horizons: Record<ForecastHorizon, FireForecastHorizon>;
  isSimulated: boolean;
}

export type AssetCategory =
  | "SETTLEMENT"
  | "PROTECTED_FOREST"
  | "HOSPITAL"
  | "SCHOOL"
  | "ROAD"
  | "INFRASTRUCTURE";

export interface GeographicAsset {
  id: string;
  name: string;
  category: AssetCategory;
  regionId: RegionId;
  wilaya: string;
  coordinates: LatLon;
  polygon?: LatLon[];
  polyline?: LatLon[];
  populationEstimate?: number;
  linkedIncidentId: string;
  distanceFromPredictedPerimeterM: number;
  estimatedTimeToImpactMin: number | null;
  threatLevel: ThreatLevel;
  forecastHorizon: ForecastHorizon;
  classificationReason: string;
  criticality: ThreatLevel;
  isSimulated: boolean;
}

export interface ProtectedArea {
  id: string;
  name: string;
  designation: string;
  regionId: RegionId;
  wilaya: string;
  areaHa: number;
  priority: ThreatLevel;
  polygon: LatLon[];
  ecosystems: string;
  activeThreatIncidentId: string | null;
}

export interface ForestZone {
  id: string;
  name: string;
  regionId: RegionId;
  species: string;
  canopyDensityPct: number;
  polygon: LatLon[];
}

export interface RoadInfrastructure {
  id: string;
  name: string;
  kind: "NATIONAL_HIGHWAY" | "REGIONAL_ROAD" | "POWER_LINE" | "WATER_PIPELINE";
  regionId: RegionId;
  coordinates: LatLon[];
  status: "OPEN" | "ADVISORY" | "AT_RISK";
}

export type AlertCategory =
  | "SATELLITE_DETECTION"
  | "INCIDENT_CREATED"
  | "FORECAST_UPDATED"
  | "THREAT_CHANGED"
  | "SETTLEMENT_EXPOSED"
  | "OPERATOR_VERIFIED";

export interface AlertEvent {
  id: string;
  incidentId: string;
  category: AlertCategory;
  title: string;
  description: string;
  severity: ThreatLevel;
  timestamp: string;
  acknowledged: boolean;
  acknowledgedBy?: string;
  regionId: RegionId;
  score?: number;
  isSimulated: boolean;
}

export interface HistoricalMonthlyStat {
  month: string;
  incidents2026Sim: number;
  incidents2025: number;
  burnedAreaHa: number;
  avgTempC: number;
  avgWindKmh: number;
  avgHumidityPct: number;
}

export interface RegionalComparisonStat {
  regionId: RegionId;
  wilaya: string;
  incidentsYtd: number;
  highSeverityCount: number;
  burnedAreaHa: number;
  monitoredForestHa: number;
  avgResponseMin: number;
}
