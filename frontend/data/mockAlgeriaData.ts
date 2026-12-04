import type {
  AlertEvent,
  FireForecast,
  FireIncident,
  ForecastScenario,
  ForestZone,
  GeographicAsset,
  HistoricalMonthlyStat,
  LatLon,
  ProtectedArea,
  RegionDefinition,
  RegionId,
  RegionalComparisonStat,
  RoadInfrastructure,
  SatelliteDetection,
  WeatherCondition,
} from "@/types/wildfire";

// Reference operational timestamp aligned with system clock (2026-12-04T11:05:00Z / 12:05 CET)
export const DEMO_REFERENCE_TIME = "2026-12-04T11:05:00Z";

export const ALGERIA_REGIONS: RegionDefinition[] = [
  {
    id: "ALL_NORTH",
    name: "Northern Algeria Tell Atlas",
    wilaya: "All Northern Sector",
    center: [36.58, 4.85],
    zoom: 7,
    monitoredForestHa: 1428500,
    dominantVegetation: "Aleppo Pine, Cork Oak, Atlas Cedar & Maquis",
    description:
      "Full Northern Tell Atlas & Kabylie-Numidian coastal forest surveillance corridor (Chlef to El Tarf).",
  },
  {
    id: "TIZI_OUZOU",
    name: "Tizi Ouzou (Kabylie)",
    wilaya: "Tizi Ouzou",
    center: [36.735, 4.38],
    zoom: 12,
    monitoredForestHa: 218400,
    dominantVegetation: "Cork Oak, Atlas Cedar & Dense Maquis",
    description:
      "High-relief Kabylie ridge corridor covering Yakouren, Azazga, Akfadou, and Djurdjura foothills.",
  },
  {
    id: "BEJAIA",
    name: "Béjaïa & Soummam Valley",
    wilaya: "Béjaïa",
    center: [36.715, 5.09],
    zoom: 11,
    monitoredForestHa: 196200,
    dominantVegetation: "Aleppo Pine, Holm Oak & Coastal Scrub",
    description:
      "Gouraya coastal massif, Tichy ridges, and Adekar-Akfadou mountain forest belt.",
  },
  {
    id: "JIJEL",
    name: "Jijel (Taza & Corniche)",
    wilaya: "Jijel",
    center: [36.71, 5.66],
    zoom: 11,
    monitoredForestHa: 184600,
    dominantVegetation: "Zean Oak, Cork Oak & Humid Coastal Forest",
    description:
      "Taza National Park biosphere and Babors mountain watershed above Ziama Mansouriah.",
  },
  {
    id: "EL_TARF",
    name: "El Tarf & El Kala",
    wilaya: "El Tarf",
    center: [36.82, 8.43],
    zoom: 11,
    monitoredForestHa: 234900,
    dominantVegetation: "Cork Oak, Eucalyptus & Wetland Edge Scrub",
    description:
      "Eastern Numidian forest belt, El Kala National Park biosphere, and Bouhadjar highlands.",
  },
  {
    id: "BLIDA",
    name: "Blida Atlas (Chréa)",
    wilaya: "Blida",
    center: [36.43, 2.88],
    zoom: 12,
    monitoredForestHa: 114300,
    dominantVegetation: "Atlas Cedar, Aleppo Pine & Holm Oak",
    description:
      "Blidean Atlas escarpment protecting Chréa National Park above Blida urban basin.",
  },
  {
    id: "OUARSENIS",
    name: "Ouarsenis Massif",
    wilaya: "Tissemsilt / Chlef",
    center: [36.11, 1.56],
    zoom: 11,
    monitoredForestHa: 162100,
    dominantVegetation: "Atlas Cedar & Semi-Arid Aleppo Pine",
    description:
      "Western Tell Atlas cedar sanctuary and Chlef valley woodland ridges.",
  },
];

/**
 * Helper to generate realistic wind-elongated elliptical/anisotropic polygons around a center
 * so observed and simulated perimeters visibly respond to wind vector and terrain slope.
 */
function buildDirectionalPolygon(
  center: LatLon,
  baseRadiusKmLat: number,
  baseRadiusKmLon: number,
  windToDeg: number,
  downwindStretchKm: number,
  irregularitySeed = 1
): LatLon[] {
  const points: LatLon[] = [];
  const steps = 16;
  const bearingRad = (windToDeg * Math.PI) / 180;
  const cosB = Math.cos(bearingRad);
  const sinB = Math.sin(bearingRad);

  for (let i = 0; i < steps; i++) {
    const theta = (i / steps) * 2 * Math.PI;
    // Local coordinates (x=East, y=North)
    const wobble = 1 + 0.1 * Math.sin(theta * 3 + irregularitySeed) + 0.06 * Math.cos(theta * 2 - irregularitySeed);
    const localForward = Math.cos(theta);
    const forwardBonus = localForward > 0 ? localForward * downwindStretchKm : localForward * (downwindStretchKm * 0.22);

    // Rotate along wind direction
    const alongWind = (baseRadiusKmLat * Math.cos(theta) * wobble) + forwardBonus;
    const crossWind = baseRadiusKmLon * Math.sin(theta) * wobble;

    const northKm = alongWind * cosB - crossWind * sinB;
    const eastKm = alongWind * sinB + crossWind * cosB;

    const dLat = northKm / 111.32;
    const dLon = eastKm / (111.32 * Math.cos((center[0] * Math.PI) / 180));
    points.push([Number((center[0] + dLat).toFixed(5)), Number((center[1] + dLon).toFixed(5))]);
  }
  points.push(points[0]);
  return points;
}

export const MOCK_INCIDENTS: FireIncident[] = [
  {
    id: "INC-DZ-2601",
    title: "Yakouren Ridge Crown Front",
    regionId: "TIZI_OUZOU",
    wilaya: "Tizi Ouzou",
    commune: "Yakouren / Azazga",
    centroid: [36.732, 4.412],
    detectedAt: "2026-12-04T08:12:00Z",
    updatedAt: "2026-12-04T11:02:00Z",
    confidencePct: 96,
    frpMw: 214.6,
    status: "CONFIRMED",
    priority: "CRITICAL",
    provenance: "OBSERVED",
    observedPerimeter: buildDirectionalPolygon([36.732, 4.412], 0.85, 0.65, 112, 0.55, 1.4),
    observedAreaHa: 184,
    spreadRateMMin: 4.8,
    elevationM: 762,
    slopeDeg: 24.5,
    aspectDeg: 118,
    fuelModel: "Cork Oak & Dense Maquis",
    drynessIndex: 0.86,
    source: "VIIRS NOAA-20 + Ground Brigade",
    operatorVerifiedBy: "Cmdr. K. Mansouri",
    notes:
      "Fast-moving head fire driven by WNW sirocco-gust corridor along Yakouren-Azazga ridge. Approaching RN12 and Azazga urban periphery.",
    isSimulated: true,
  },
  {
    id: "INC-DZ-2602",
    title: "Gouraya West Escarpment",
    regionId: "BEJAIA",
    wilaya: "Béjaïa",
    commune: "Béjaïa / Tichy",
    centroid: [36.748, 5.048],
    detectedAt: "2026-12-04T09:05:00Z",
    updatedAt: "2026-12-04T10:58:00Z",
    confidencePct: 91,
    frpMw: 148.2,
    status: "CONFIRMED",
    priority: "HIGH",
    provenance: "OBSERVED",
    observedPerimeter: buildDirectionalPolygon([36.748, 5.048], 0.68, 0.52, 135, 0.4, 2.2),
    observedAreaHa: 118,
    spreadRateMMin: 3.4,
    elevationM: 435,
    slopeDeg: 28.2,
    aspectDeg: 140,
    fuelModel: "Aleppo Pine & Coastal Scrub",
    drynessIndex: 0.81,
    source: "VIIRS S-NPP + Watchtower G2",
    operatorVerifiedBy: "Op. N. Benali",
    notes:
      "Steep coastal slope accelerating uphill convective run toward Gouraya upper ridge trail.",
    isSimulated: true,
  },
  {
    id: "INC-DZ-2603",
    title: "Taza Park Southern Ravine",
    regionId: "JIJEL",
    wilaya: "Jijel",
    commune: "Ziama Mansouriah",
    centroid: [36.698, 5.622],
    detectedAt: "2026-12-04T09:41:00Z",
    updatedAt: "2026-12-04T11:01:00Z",
    confidencePct: 84,
    frpMw: 94.5,
    status: "UNDER_VERIFICATION",
    priority: "HIGH",
    provenance: "OBSERVED",
    observedPerimeter: buildDirectionalPolygon([36.698, 5.622], 0.52, 0.44, 95, 0.3, 3.1),
    observedAreaHa: 74,
    spreadRateMMin: 2.7,
    elevationM: 588,
    slopeDeg: 21.0,
    aspectDeg: 95,
    fuelModel: "Zean Oak & Humid Understory",
    drynessIndex: 0.72,
    source: "MODIS Aqua + Thermal Cluster",
    notes:
      "Dual-pass thermal cluster inside Taza buffer zone; UAV recon dispatched from Béjaïa sector for perimeter verification.",
    isSimulated: true,
  },
  {
    id: "INC-DZ-2604",
    title: "El Kala Bouhadjar Belt",
    regionId: "EL_TARF",
    wilaya: "El Tarf",
    commune: "El Kala / Bouhadjar",
    centroid: [36.818, 8.436],
    detectedAt: "2026-12-04T07:34:00Z",
    updatedAt: "2026-12-04T10:50:00Z",
    confidencePct: 88,
    frpMw: 112.4,
    status: "MONITORING",
    priority: "MODERATE",
    provenance: "OBSERVED",
    observedPerimeter: buildDirectionalPolygon([36.818, 8.436], 0.62, 0.55, 85, 0.32, 0.8),
    observedAreaHa: 96,
    spreadRateMMin: 2.1,
    elevationM: 214,
    slopeDeg: 11.4,
    aspectDeg: 88,
    fuelModel: "Cork Oak & Wetland Scrub",
    drynessIndex: 0.69,
    source: "VIIRS NOAA-20",
    operatorVerifiedBy: "Op. R. Khelifi",
    notes:
      "Active flank bordering El Kala Biosphere buffer; firebreaks holding western sector while eastern scrub flank remains under monitoring.",
    isSimulated: true,
  },
  {
    id: "INC-DZ-2605",
    title: "Chréa North Cedar Gully",
    regionId: "BLIDA",
    wilaya: "Blida",
    commune: "Chréa",
    centroid: [36.438, 2.882],
    detectedAt: "2026-12-04T10:28:00Z",
    updatedAt: "2026-12-04T11:03:00Z",
    confidencePct: 76,
    frpMw: 47.8,
    status: "DETECTED",
    priority: "MODERATE",
    provenance: "OBSERVED",
    observedPerimeter: buildDirectionalPolygon([36.438, 2.882], 0.35, 0.3, 145, 0.2, 4.0),
    observedAreaHa: 34,
    spreadRateMMin: 1.9,
    elevationM: 1190,
    slopeDeg: 26.8,
    aspectDeg: 150,
    fuelModel: "Atlas Cedar & Holm Oak",
    drynessIndex: 0.74,
    source: "VIIRS NOAA-20 (Single Pass)",
    notes:
      "Fresh thermal anomaly detected 2.4 km northwest of Chréa village; awaiting Civil Protection spotter confirmation.",
    isSimulated: true,
  },
  {
    id: "INC-DZ-2606",
    title: "Ouarsenis Pine Clearing",
    regionId: "OUARSENIS",
    wilaya: "Tissemsilt",
    commune: "Bordj Bounaama",
    centroid: [36.098, 1.552],
    detectedAt: "2026-12-04T04:15:00Z",
    updatedAt: "2026-12-04T10:15:00Z",
    confidencePct: 93,
    frpMw: 14.2,
    status: "CONTAINED",
    priority: "LOW",
    provenance: "OBSERVED",
    observedPerimeter: buildDirectionalPolygon([36.098, 1.552], 0.42, 0.38, 105, 0.15, 2.7),
    observedAreaHa: 52,
    spreadRateMMin: 0.4,
    elevationM: 940,
    slopeDeg: 14.2,
    aspectDeg: 102,
    fuelModel: "Semi-Arid Aleppo Pine",
    drynessIndex: 0.64,
    source: "Ground Brigade + MODIS",
    operatorVerifiedBy: "Cmdr. K. Mansouri",
    notes:
      "Perimeter contained by two ground units; residual mop-up thermal hotspots monitored for flare-up.",
    isSimulated: true,
  },
];

export const MOCK_SATELLITE_DETECTIONS: SatelliteDetection[] = [
  // Yakouren cluster
  { id: "FIRMS-KAB-0585", incidentId: "INC-DZ-2601", latitude: 36.7351, longitude: 4.4152, acquiredAt: "2026-12-04T10:42:00Z", frpMw: 214.6, brightnessK: 361.4, confidence: "high", confidencePct: 96, satellite: "VIIRS_NOAA20", dayNight: "D", isSimulated: true },
  { id: "FIRMS-KAB-0586", incidentId: "INC-DZ-2601", latitude: 36.7302, longitude: 4.4188, acquiredAt: "2026-12-04T10:42:00Z", frpMw: 189.1, brightnessK: 354.8, confidence: "high", confidencePct: 94, satellite: "VIIRS_NOAA20", dayNight: "D", isSimulated: true },
  { id: "FIRMS-KAB-0587", incidentId: "INC-DZ-2601", latitude: 36.7278, longitude: 4.4069, acquiredAt: "2026-12-04T09:50:00Z", frpMw: 142.3, brightnessK: 344.1, confidence: "high", confidencePct: 91, satellite: "VIIRS_SNPP", dayNight: "D", isSimulated: true },
  { id: "FIRMS-KAB-0588", incidentId: "INC-DZ-2601", latitude: 36.7374, longitude: 4.4091, acquiredAt: "2026-12-04T08:15:00Z", frpMw: 96.4, brightnessK: 336.0, confidence: "nominal", confidencePct: 82, satellite: "MODIS_AQUA", dayNight: "D", isSimulated: true },

  // Gouraya / Béjaïa cluster
  { id: "FIRMS-BEJ-0311", incidentId: "INC-DZ-2602", latitude: 36.7494, longitude: 5.0504, acquiredAt: "2026-12-04T10:44:00Z", frpMw: 148.2, brightnessK: 349.6, confidence: "high", confidencePct: 92, satellite: "VIIRS_NOAA20", dayNight: "D", isSimulated: true },
  { id: "FIRMS-BEJ-0312", incidentId: "INC-DZ-2602", latitude: 36.7448, longitude: 5.0451, acquiredAt: "2026-12-04T09:52:00Z", frpMw: 119.8, brightnessK: 341.2, confidence: "high", confidencePct: 89, satellite: "VIIRS_SNPP", dayNight: "D", isSimulated: true },
  { id: "FIRMS-BEJ-0313", incidentId: "INC-DZ-2602", latitude: 36.7512, longitude: 5.0422, acquiredAt: "2026-12-04T09:05:00Z", frpMw: 78.5, brightnessK: 331.4, confidence: "nominal", confidencePct: 79, satellite: "MODIS_TERRA", dayNight: "D", isSimulated: true },

  // Taza / Jijel cluster
  { id: "FIRMS-JIJ-0194", incidentId: "INC-DZ-2603", latitude: 36.6991, longitude: 5.6251, acquiredAt: "2026-12-04T10:45:00Z", frpMw: 94.5, brightnessK: 338.9, confidence: "high", confidencePct: 86, satellite: "VIIRS_NOAA20", dayNight: "D", isSimulated: true },
  { id: "FIRMS-JIJ-0195", incidentId: "INC-DZ-2603", latitude: 36.6952, longitude: 5.6194, acquiredAt: "2026-12-04T09:41:00Z", frpMw: 61.3, brightnessK: 329.7, confidence: "nominal", confidencePct: 78, satellite: "MODIS_AQUA", dayNight: "D", isSimulated: true },

  // El Kala / El Tarf cluster
  { id: "FIRMS-KAL-0637", incidentId: "INC-DZ-2604", latitude: 36.8204, longitude: 8.4396, acquiredAt: "2026-12-04T10:39:00Z", frpMw: 112.4, brightnessK: 342.1, confidence: "high", confidencePct: 88, satellite: "VIIRS_SNPP", dayNight: "D", isSimulated: true },
  { id: "FIRMS-KAL-0638", incidentId: "INC-DZ-2604", latitude: 36.8151, longitude: 8.4322, acquiredAt: "2026-12-04T08:40:00Z", frpMw: 76.1, brightnessK: 332.5, confidence: "nominal", confidencePct: 81, satellite: "VIIRS_NOAA20", dayNight: "D", isSimulated: true },

  // Chréa / Blida cluster
  { id: "FIRMS-BLD-0102", incidentId: "INC-DZ-2605", latitude: 36.4392, longitude: 2.8834, acquiredAt: "2026-12-04T10:28:00Z", frpMw: 47.8, brightnessK: 325.3, confidence: "nominal", confidencePct: 76, satellite: "VIIRS_NOAA20", dayNight: "D", isSimulated: true },

  // Ouarsenis mop-up
  { id: "FIRMS-CHL-0202", incidentId: "INC-DZ-2606", latitude: 36.0989, longitude: 1.5535, acquiredAt: "2026-12-04T09:58:00Z", frpMw: 14.2, brightnessK: 311.4, confidence: "low", confidencePct: 62, satellite: "MODIS_AQUA", dayNight: "D", isSimulated: true },

  // Unassigned / isolated agricultural hotspot candidate
  { id: "FIRMS-SKK-0041", incidentId: null, latitude: 36.862, longitude: 6.912, acquiredAt: "2026-12-04T10:49:00Z", frpMw: 19.6, brightnessK: 314.8, confidence: "low", confidencePct: 54, satellite: "VIIRS_SNPP", dayNight: "D", isSimulated: true },
];

export const MOCK_WEATHER_BY_LOCATION: Record<string, WeatherCondition> = {
  ALL_NORTH: {
    locationId: "ALL_NORTH",
    locationName: "Northern Algeria Sector Mean",
    latitude: 36.68,
    longitude: 4.85,
    observedAt: "2026-12-04T11:00:00Z",
    temperatureC: 27.4,
    windSpeedKmh: 34,
    windGustsKmh: 48,
    windDirectionFromDeg: 288,
    relativeHumidityPct: 24,
    precipitationMm: 0.0,
    pressureHpa: 1013,
    fireWeatherIndex: 41.2,
    classification: "CURRENT_OBSERVATION",
    source: "ONM Algeria / Open-Meteo Grid (Simulated Feed)",
    isSimulated: true,
    forecast: [
      { timeLabel: "12:00", timestamp: "2026-12-04T12:00:00Z", temperatureC: 28.5, windSpeedKmh: 36, windGustsKmh: 50, windDirectionFromDeg: 290, relativeHumidityPct: 22, precipitationMm: 0 },
      { timeLabel: "14:00", timestamp: "2026-12-04T14:00:00Z", temperatureC: 29.8, windSpeedKmh: 39, windGustsKmh: 54, windDirectionFromDeg: 292, relativeHumidityPct: 19, precipitationMm: 0 },
      { timeLabel: "16:00", timestamp: "2026-12-04T16:00:00Z", temperatureC: 27.6, windSpeedKmh: 34, windGustsKmh: 47, windDirectionFromDeg: 285, relativeHumidityPct: 23, precipitationMm: 0 },
      { timeLabel: "18:00", timestamp: "2026-12-04T18:00:00Z", temperatureC: 23.1, windSpeedKmh: 26, windGustsKmh: 35, windDirectionFromDeg: 276, relativeHumidityPct: 31, precipitationMm: 0 },
      { timeLabel: "20:00", timestamp: "2026-12-04T20:00:00Z", temperatureC: 19.4, windSpeedKmh: 19, windGustsKmh: 26, windDirectionFromDeg: 268, relativeHumidityPct: 40, precipitationMm: 0 },
      { timeLabel: "22:00", timestamp: "2026-12-04T22:00:00Z", temperatureC: 17.2, windSpeedKmh: 16, windGustsKmh: 22, windDirectionFromDeg: 264, relativeHumidityPct: 46, precipitationMm: 0 },
    ],
  },
  "INC-DZ-2601": {
    locationId: "INC-DZ-2601",
    locationName: "Yakouren / Azazga (Tizi Ouzou)",
    latitude: 36.732,
    longitude: 4.412,
    observedAt: "2026-12-04T11:00:00Z",
    temperatureC: 31.2,
    windSpeedKmh: 42,
    windGustsKmh: 58,
    windDirectionFromDeg: 292, // WNW -> blowing ESE (112°)
    relativeHumidityPct: 18,
    precipitationMm: 0.0,
    pressureHpa: 1011,
    fireWeatherIndex: 54.8,
    classification: "CURRENT_OBSERVATION",
    source: "Station Azazga + ERA5 Grid (Simulated)",
    isSimulated: true,
    forecast: [
      { timeLabel: "12:00", timestamp: "2026-12-04T12:00:00Z", temperatureC: 32.4, windSpeedKmh: 44, windGustsKmh: 61, windDirectionFromDeg: 294, relativeHumidityPct: 17, precipitationMm: 0 },
      { timeLabel: "14:00", timestamp: "2026-12-04T14:00:00Z", temperatureC: 33.1, windSpeedKmh: 47, windGustsKmh: 64, windDirectionFromDeg: 296, relativeHumidityPct: 16, precipitationMm: 0 },
      { timeLabel: "16:00", timestamp: "2026-12-04T16:00:00Z", temperatureC: 30.8, windSpeedKmh: 40, windGustsKmh: 55, windDirectionFromDeg: 290, relativeHumidityPct: 19, precipitationMm: 0 },
      { timeLabel: "18:00", timestamp: "2026-12-04T18:00:00Z", temperatureC: 25.4, windSpeedKmh: 29, windGustsKmh: 41, windDirectionFromDeg: 282, relativeHumidityPct: 28, precipitationMm: 0 },
      { timeLabel: "20:00", timestamp: "2026-12-04T20:00:00Z", temperatureC: 21.8, windSpeedKmh: 22, windGustsKmh: 30, windDirectionFromDeg: 274, relativeHumidityPct: 37, precipitationMm: 0 },
      { timeLabel: "22:00", timestamp: "2026-12-04T22:00:00Z", temperatureC: 19.6, windSpeedKmh: 18, windGustsKmh: 25, windDirectionFromDeg: 270, relativeHumidityPct: 43, precipitationMm: 0 },
    ],
  },
  "INC-DZ-2602": {
    locationId: "INC-DZ-2602",
    locationName: "Gouraya Massif (Béjaïa)",
    latitude: 36.748,
    longitude: 5.048,
    observedAt: "2026-12-04T11:00:00Z",
    temperatureC: 29.4,
    windSpeedKmh: 36,
    windGustsKmh: 49,
    windDirectionFromDeg: 315, // NW -> blowing SE (135°)
    relativeHumidityPct: 24,
    precipitationMm: 0.0,
    pressureHpa: 1012,
    fireWeatherIndex: 44.1,
    classification: "CURRENT_OBSERVATION",
    source: "Béjaïa Port Meteo + Spatial Field (Simulated)",
    isSimulated: true,
    forecast: [
      { timeLabel: "12:00", timestamp: "2026-12-04T12:00:00Z", temperatureC: 30.1, windSpeedKmh: 38, windGustsKmh: 52, windDirectionFromDeg: 316, relativeHumidityPct: 23, precipitationMm: 0 },
      { timeLabel: "14:00", timestamp: "2026-12-04T14:00:00Z", temperatureC: 30.9, windSpeedKmh: 39, windGustsKmh: 53, windDirectionFromDeg: 318, relativeHumidityPct: 22, precipitationMm: 0 },
      { timeLabel: "16:00", timestamp: "2026-12-04T16:00:00Z", temperatureC: 28.4, windSpeedKmh: 33, windGustsKmh: 45, windDirectionFromDeg: 312, relativeHumidityPct: 27, precipitationMm: 0 },
      { timeLabel: "18:00", timestamp: "2026-12-04T18:00:00Z", temperatureC: 24.5, windSpeedKmh: 24, windGustsKmh: 34, windDirectionFromDeg: 305, relativeHumidityPct: 35, precipitationMm: 0 },
      { timeLabel: "20:00", timestamp: "2026-12-04T20:00:00Z", temperatureC: 21.7, windSpeedKmh: 19, windGustsKmh: 27, windDirectionFromDeg: 298, relativeHumidityPct: 44, precipitationMm: 0 },
      { timeLabel: "22:00", timestamp: "2026-12-04T22:00:00Z", temperatureC: 20.1, windSpeedKmh: 15, windGustsKmh: 21, windDirectionFromDeg: 295, relativeHumidityPct: 49, precipitationMm: 0 },
    ],
  },
  "INC-DZ-2603": {
    locationId: "INC-DZ-2603",
    locationName: "Taza Park / Ziama (Jijel)",
    latitude: 36.698,
    longitude: 5.622,
    observedAt: "2026-12-04T11:00:00Z",
    temperatureC: 27.8,
    windSpeedKmh: 28,
    windGustsKmh: 39,
    windDirectionFromDeg: 275, // W -> blowing E (95°)
    relativeHumidityPct: 31,
    precipitationMm: 0.0,
    pressureHpa: 1013,
    fireWeatherIndex: 35.6,
    classification: "CURRENT_OBSERVATION",
    source: "Jijel Ferhat Abbas Meteo (Simulated)",
    isSimulated: true,
    forecast: [
      { timeLabel: "12:00", timestamp: "2026-12-04T12:00:00Z", temperatureC: 28.4, windSpeedKmh: 30, windGustsKmh: 42, windDirectionFromDeg: 278, relativeHumidityPct: 29, precipitationMm: 0 },
      { timeLabel: "14:00", timestamp: "2026-12-04T14:00:00Z", temperatureC: 29.0, windSpeedKmh: 32, windGustsKmh: 44, windDirectionFromDeg: 280, relativeHumidityPct: 28, precipitationMm: 0 },
      { timeLabel: "16:00", timestamp: "2026-12-04T16:00:00Z", temperatureC: 26.8, windSpeedKmh: 26, windGustsKmh: 36, windDirectionFromDeg: 274, relativeHumidityPct: 33, precipitationMm: 0 },
      { timeLabel: "18:00", timestamp: "2026-12-04T18:00:00Z", temperatureC: 22.9, windSpeedKmh: 19, windGustsKmh: 27, windDirectionFromDeg: 265, relativeHumidityPct: 42, precipitationMm: 0 },
      { timeLabel: "20:00", timestamp: "2026-12-04T20:00:00Z", temperatureC: 20.2, windSpeedKmh: 15, windGustsKmh: 21, windDirectionFromDeg: 258, relativeHumidityPct: 49, precipitationMm: 0.2 },
      { timeLabel: "22:00", timestamp: "2026-12-04T22:00:00Z", temperatureC: 18.7, windSpeedKmh: 12, windGustsKmh: 17, windDirectionFromDeg: 255, relativeHumidityPct: 56, precipitationMm: 0.4 },
    ],
  },
  "INC-DZ-2604": {
    locationId: "INC-DZ-2604",
    locationName: "El Kala / Bouhadjar (El Tarf)",
    latitude: 36.818,
    longitude: 8.436,
    observedAt: "2026-12-04T11:00:00Z",
    temperatureC: 26.5,
    windSpeedKmh: 24,
    windGustsKmh: 34,
    windDirectionFromDeg: 265, // W -> blowing E (85°)
    relativeHumidityPct: 36,
    precipitationMm: 0.0,
    pressureHpa: 1014,
    fireWeatherIndex: 29.4,
    classification: "CURRENT_OBSERVATION",
    source: "El Kala Coastal Telemetry (Simulated)",
    isSimulated: true,
    forecast: [
      { timeLabel: "12:00", timestamp: "2026-12-04T12:00:00Z", temperatureC: 27.1, windSpeedKmh: 26, windGustsKmh: 36, windDirectionFromDeg: 268, relativeHumidityPct: 35, precipitationMm: 0 },
      { timeLabel: "14:00", timestamp: "2026-12-04T14:00:00Z", temperatureC: 27.6, windSpeedKmh: 27, windGustsKmh: 38, windDirectionFromDeg: 270, relativeHumidityPct: 34, precipitationMm: 0 },
      { timeLabel: "16:00", timestamp: "2026-12-04T16:00:00Z", temperatureC: 25.3, windSpeedKmh: 22, windGustsKmh: 30, windDirectionFromDeg: 264, relativeHumidityPct: 39, precipitationMm: 0 },
      { timeLabel: "18:00", timestamp: "2026-12-04T18:00:00Z", temperatureC: 21.8, windSpeedKmh: 17, windGustsKmh: 24, windDirectionFromDeg: 256, relativeHumidityPct: 48, precipitationMm: 0 },
      { timeLabel: "20:00", timestamp: "2026-12-04T20:00:00Z", temperatureC: 19.3, windSpeedKmh: 14, windGustsKmh: 19, windDirectionFromDeg: 250, relativeHumidityPct: 54, precipitationMm: 0 },
      { timeLabel: "22:00", timestamp: "2026-12-04T22:00:00Z", temperatureC: 17.8, windSpeedKmh: 11, windGustsKmh: 16, windDirectionFromDeg: 246, relativeHumidityPct: 58, precipitationMm: 0 },
    ],
  },
  "INC-DZ-2605": {
    locationId: "INC-DZ-2605",
    locationName: "Chréa Cedar Ridge (Blida)",
    latitude: 36.438,
    longitude: 2.882,
    observedAt: "2026-12-04T11:00:00Z",
    temperatureC: 23.8,
    windSpeedKmh: 27,
    windGustsKmh: 38,
    windDirectionFromDeg: 325, // NW -> blowing SE (145°)
    relativeHumidityPct: 29,
    precipitationMm: 0.0,
    pressureHpa: 1015,
    fireWeatherIndex: 31.0,
    classification: "CURRENT_OBSERVATION",
    source: "Chréa Mountain Station (Simulated)",
    isSimulated: true,
    forecast: [
      { timeLabel: "12:00", timestamp: "2026-12-04T12:00:00Z", temperatureC: 24.4, windSpeedKmh: 29, windGustsKmh: 40, windDirectionFromDeg: 326, relativeHumidityPct: 27, precipitationMm: 0 },
      { timeLabel: "14:00", timestamp: "2026-12-04T14:00:00Z", temperatureC: 24.9, windSpeedKmh: 31, windGustsKmh: 42, windDirectionFromDeg: 328, relativeHumidityPct: 26, precipitationMm: 0 },
      { timeLabel: "16:00", timestamp: "2026-12-04T16:00:00Z", temperatureC: 22.1, windSpeedKmh: 25, windGustsKmh: 35, windDirectionFromDeg: 320, relativeHumidityPct: 32, precipitationMm: 0 },
      { timeLabel: "18:00", timestamp: "2026-12-04T18:00:00Z", temperatureC: 17.5, windSpeedKmh: 19, windGustsKmh: 27, windDirectionFromDeg: 312, relativeHumidityPct: 41, precipitationMm: 0 },
      { timeLabel: "20:00", timestamp: "2026-12-04T20:00:00Z", temperatureC: 14.8, windSpeedKmh: 14, windGustsKmh: 20, windDirectionFromDeg: 304, relativeHumidityPct: 48, precipitationMm: 0 },
      { timeLabel: "22:00", timestamp: "2026-12-04T22:00:00Z", temperatureC: 13.4, windSpeedKmh: 12, windGustsKmh: 18, windDirectionFromDeg: 300, relativeHumidityPct: 53, precipitationMm: 0 },
    ],
  },
  "INC-DZ-2606": {
    locationId: "INC-DZ-2606",
    locationName: "Ouarsenis Sanctuary (Tissemsilt)",
    latitude: 36.098,
    longitude: 1.552,
    observedAt: "2026-12-04T11:00:00Z",
    temperatureC: 24.1,
    windSpeedKmh: 14,
    windGustsKmh: 21,
    windDirectionFromDeg: 285,
    relativeHumidityPct: 38,
    precipitationMm: 0.0,
    pressureHpa: 1016,
    fireWeatherIndex: 21.5,
    classification: "CURRENT_OBSERVATION",
    source: "Ouarsenis Forestry Station (Simulated)",
    isSimulated: true,
    forecast: [
      { timeLabel: "12:00", timestamp: "2026-12-04T12:00:00Z", temperatureC: 25.0, windSpeedKmh: 16, windGustsKmh: 23, windDirectionFromDeg: 286, relativeHumidityPct: 36, precipitationMm: 0 },
      { timeLabel: "14:00", timestamp: "2026-12-04T14:00:00Z", temperatureC: 25.4, windSpeedKmh: 17, windGustsKmh: 25, windDirectionFromDeg: 288, relativeHumidityPct: 35, precipitationMm: 0 },
      { timeLabel: "16:00", timestamp: "2026-12-04T16:00:00Z", temperatureC: 23.2, windSpeedKmh: 14, windGustsKmh: 20, windDirectionFromDeg: 280, relativeHumidityPct: 39, precipitationMm: 0 },
      { timeLabel: "18:00", timestamp: "2026-12-04T18:00:00Z", temperatureC: 18.6, windSpeedKmh: 10, windGustsKmh: 15, windDirectionFromDeg: 270, relativeHumidityPct: 47, precipitationMm: 0 },
      { timeLabel: "20:00", timestamp: "2026-12-04T20:00:00Z", temperatureC: 15.8, windSpeedKmh: 9, windGustsKmh: 13, windDirectionFromDeg: 266, relativeHumidityPct: 53, precipitationMm: 0 },
      { timeLabel: "22:00", timestamp: "2026-12-04T22:00:00Z", temperatureC: 14.1, windSpeedKmh: 8, windGustsKmh: 12, windDirectionFromDeg: 262, relativeHumidityPct: 58, precipitationMm: 0 },
    ],
  },
};

function generateForecastForIncident(
  incident: FireIncident,
  scenario: ForecastScenario
): FireForecast {
  const weather = MOCK_WEATHER_BY_LOCATION[incident.id] ?? MOCK_WEATHER_BY_LOCATION.ALL_NORTH;
  const windToDeg = (weather.windDirectionFromDeg + 180) % 360;
  const scenarioMultiplier =
    scenario === "OPTIMISTIC" ? 0.72 : scenario === "PESSIMISTIC" ? 1.38 : 1.0;

  const baseRos = Math.max(0.5, incident.spreadRateMMin * scenarioMultiplier);
  const seed = incident.centroid[0] * 10 + incident.centroid[1];

  const makeHorizon = (h: 1 | 3 | 6) => {
    const distanceKm = (baseRos * 60 * h) / 1000;
    const crossKm = 0.55 + distanceKm * 0.42;
    const baseKm = 0.75 + distanceKm * 0.55;
    const uncertaintyFactor = h === 1 ? 0.16 : h === 3 ? 0.24 : 0.34;

    const predictedPerimeter = buildDirectionalPolygon(
      incident.centroid,
      baseKm,
      crossKm,
      windToDeg,
      distanceKm * 0.9,
      seed + h * 0.4
    );

    const uncertaintyOuterPerimeter = buildDirectionalPolygon(
      incident.centroid,
      baseKm * (1 + uncertaintyFactor),
      crossKm * (1 + uncertaintyFactor),
      windToDeg,
      distanceKm * (0.9 + uncertaintyFactor * 1.1),
      seed + h * 0.4
    );

    const areaHa = Math.round(
      incident.observedAreaHa +
        Math.PI * (baseKm * 100) * (crossKm * 100) * 0.45 * scenarioMultiplier
    );

    return {
      horizonHours: h,
      predictedPerimeter,
      uncertaintyOuterPerimeter,
      predictedAreaHa: areaHa,
      uncertaintyPlusMinusHa: Math.round(areaHa * uncertaintyFactor),
      estimatedRateOfSpreadMMin: Number(
        (baseRos * (h === 1 ? 1.0 : h === 3 ? 1.08 : 0.94)).toFixed(2)
      ),
      headFireDistanceM: Math.round(distanceKm * 1000),
      confidencePct: h === 1 ? 82 : h === 3 ? 68 : 52,
      provenance: "SIMULATED" as const,
    };
  };

  return {
    incidentId: incident.id,
    runId: `SIM-${incident.id}-${scenario}-1100`,
    scenario,
    generatedAt: "2026-12-04T11:00:00Z",
    modelVersion: "Eclipsa-Rothermel-ANIS v2.4",
    provenance: "SIMULATED",
    uncertaintySummary:
      scenario === "PESSIMISTIC"
        ? "Upper-bound envelope assuming gust peaks (+38% ROS) and spotting across ridges. Planning hypothesis only."
        : scenario === "OPTIMISTIC"
          ? "Lower-bound envelope assuming active flank suppression and moderating humidity. Planning hypothesis only."
          : "Baseline anisotropic wind-slope propagation model. Simulated spread is not a verified burned area.",
    environmentalInputs: {
      windSpeedKmh: weather.windSpeedKmh,
      windDirectionFromDeg: weather.windDirectionFromDeg,
      temperatureC: weather.temperatureC,
      relativeHumidityPct: weather.relativeHumidityPct,
      precipitationMm: weather.precipitationMm,
      slopeDeg: incident.slopeDeg,
      aspectDeg: incident.aspectDeg,
      fuelType: incident.fuelModel,
      drynessIndex: incident.drynessIndex,
    },
    horizons: {
      1: makeHorizon(1),
      3: makeHorizon(3),
      6: makeHorizon(6),
    },
    isSimulated: true,
  };
}

export const MOCK_FORECASTS: Record<string, Record<ForecastScenario, FireForecast>> =
  Object.fromEntries(
    MOCK_INCIDENTS.map((inc) => [
      inc.id,
      {
        OPTIMISTIC: generateForecastForIncident(inc, "OPTIMISTIC"),
        BASELINE: generateForecastForIncident(inc, "BASELINE"),
        PESSIMISTIC: generateForecastForIncident(inc, "PESSIMISTIC"),
      },
    ])
  );

export const MOCK_FOREST_ZONES: ForestZone[] = [
  {
    id: "FOR-YAKOUREN",
    name: "Akfadou & Yakouren High Forest",
    regionId: "TIZI_OUZOU",
    species: "Cork Oak, Zean Oak & Atlas Cedar",
    canopyDensityPct: 84,
    polygon: [
      [36.68, 4.33],
      [36.79, 4.33],
      [36.79, 4.56],
      [36.68, 4.56],
      [36.68, 4.33],
    ],
  },
  {
    id: "FOR-GOURAYA",
    name: "Gouraya & Tichy Coastal Woodland",
    regionId: "BEJAIA",
    species: "Aleppo Pine & Mediterranean Maquis",
    canopyDensityPct: 76,
    polygon: [
      [36.7, 4.98],
      [36.78, 4.98],
      [36.78, 5.14],
      [36.7, 5.14],
      [36.7, 4.98],
    ],
  },
  {
    id: "FOR-TAZA",
    name: "Taza & Guerrouch Massif",
    regionId: "JIJEL",
    species: "Zean Oak & Maritime Pine",
    canopyDensityPct: 89,
    polygon: [
      [36.64, 5.54],
      [36.74, 5.54],
      [36.74, 5.74],
      [36.64, 5.74],
      [36.64, 5.54],
    ],
  },
  {
    id: "FOR-ELKALA",
    name: "El Kala Numidian Cork Belt",
    regionId: "EL_TARF",
    species: "Cork Oak & Pine Mosaic",
    canopyDensityPct: 78,
    polygon: [
      [36.76, 8.34],
      [36.88, 8.34],
      [36.88, 8.56],
      [36.76, 8.56],
      [36.76, 8.34],
    ],
  },
  {
    id: "FOR-CHREA",
    name: "Blidean Atlas Cedar Belt",
    regionId: "BLIDA",
    species: "Atlas Cedar & Holm Oak",
    canopyDensityPct: 82,
    polygon: [
      [36.4, 2.81],
      [36.47, 2.81],
      [36.47, 2.95],
      [36.4, 2.95],
      [36.4, 2.81],
    ],
  },
];

export const MOCK_PROTECTED_AREAS: ProtectedArea[] = [
  {
    id: "GF-01",
    name: "Yakouren Cedar Forest Reserve",
    designation: "Protected Forest Reserve",
    regionId: "TIZI_OUZOU",
    wilaya: "Tizi Ouzou",
    areaHa: 12450,
    priority: "CRITICAL",
    ecosystems: "Endemic Zean & Cork Oak with Barbary macaque habitat",
    activeThreatIncidentId: "INC-DZ-2601",
    polygon: [
      [36.7, 4.36],
      [36.77, 4.36],
      [36.77, 4.48],
      [36.7, 4.48],
      [36.7, 4.36],
    ],
  },
  {
    id: "GF-02",
    name: "Gouraya National Park",
    designation: "UNESCO Biosphere Reserve",
    regionId: "BEJAIA",
    wilaya: "Béjaïa",
    areaHa: 2080,
    priority: "HIGH",
    ecosystems: "Coastal Aleppo pine cliffs, Kermes oak, marine-terrestrial interface",
    activeThreatIncidentId: "INC-DZ-2602",
    polygon: [
      [36.74, 5.02],
      [36.78, 5.02],
      [36.78, 5.1],
      [36.74, 5.1],
      [36.74, 5.02],
    ],
  },
  {
    id: "GF-03",
    name: "Taza National Park",
    designation: "UNESCO Biosphere Reserve",
    regionId: "JIJEL",
    wilaya: "Jijel",
    areaHa: 3807,
    priority: "HIGH",
    ecosystems: "Humid Zean oak & Algerian nuthatch sanctuary",
    activeThreatIncidentId: "INC-DZ-2603",
    polygon: [
      [36.66, 5.58],
      [36.72, 5.58],
      [36.72, 5.68],
      [36.66, 5.68],
      [36.66, 5.58],
    ],
  },
  {
    id: "GF-04",
    name: "El Kala Biosphere & Wetlands",
    designation: "National Park & Ramsar Site",
    regionId: "EL_TARF",
    wilaya: "El Tarf",
    areaHa: 76438,
    priority: "MODERATE",
    ecosystems: "Cork oak forests, freshwater lakes, coastal dunes",
    activeThreatIncidentId: "INC-DZ-2604",
    polygon: [
      [36.78, 8.38],
      [36.87, 8.38],
      [36.87, 8.52],
      [36.78, 8.52],
      [36.78, 8.38],
    ],
  },
  {
    id: "GF-05",
    name: "Chréa National Park",
    designation: "National Park & Biosphere",
    regionId: "BLIDA",
    wilaya: "Blida",
    areaHa: 26587,
    priority: "MODERATE",
    ecosystems: "Atlas cedar high-altitude groves",
    activeThreatIncidentId: "INC-DZ-2605",
    polygon: [
      [36.41, 2.84],
      [36.46, 2.84],
      [36.46, 2.93],
      [36.41, 2.93],
      [36.41, 2.84],
    ],
  },
  {
    id: "GF-06",
    name: "Ouarsenis Cedar Sanctuary",
    designation: "Theniet El Had National Park",
    regionId: "OUARSENIS",
    wilaya: "Tissemsilt",
    areaHa: 3424,
    priority: "LOW",
    ecosystems: "Centenary Atlas cedar & semi-arid pine ridges",
    activeThreatIncidentId: "INC-DZ-2606",
    polygon: [
      [36.08, 1.52],
      [36.14, 1.52],
      [36.14, 1.62],
      [36.08, 1.62],
      [36.08, 1.52],
    ],
  },
];

export const MOCK_ROADS_INFRASTRUCTURE: RoadInfrastructure[] = [
  {
    id: "RD-RN12",
    name: "RN12 Azazga – Yakouren Corridor",
    kind: "NATIONAL_HIGHWAY",
    regionId: "TIZI_OUZOU",
    status: "AT_RISK",
    coordinates: [
      [36.742, 4.355],
      [36.74, 4.382],
      [36.736, 4.415],
      [36.73, 4.448],
      [36.726, 4.485],
    ],
  },
  {
    id: "RD-RN9",
    name: "RN9 Béjaïa – Tichy Corniche",
    kind: "NATIONAL_HIGHWAY",
    regionId: "BEJAIA",
    status: "ADVISORY",
    coordinates: [
      [36.756, 5.035],
      [36.748, 5.068],
      [36.724, 5.105],
      [36.688, 5.145],
    ],
  },
  {
    id: "RD-RN43",
    name: "RN43 Ziama Mansouriah – Taza",
    kind: "NATIONAL_HIGHWAY",
    regionId: "JIJEL",
    status: "ADVISORY",
    coordinates: [
      [36.678, 5.505],
      [36.685, 5.565],
      [36.699, 5.612],
      [36.721, 5.675],
    ],
  },
  {
    id: "RD-RN44",
    name: "RN44 El Kala – Bouhadjar Link",
    kind: "NATIONAL_HIGHWAY",
    regionId: "EL_TARF",
    status: "OPEN",
    coordinates: [
      [36.885, 8.438],
      [36.842, 8.442],
      [36.808, 8.448],
      [36.768, 8.452],
    ],
  },
  {
    id: "PWR-KAB-220",
    name: "Sonelgaz 220kV Kabylie Grid Line",
    kind: "POWER_LINE",
    regionId: "TIZI_OUZOU",
    status: "AT_RISK",
    coordinates: [
      [36.752, 4.365],
      [36.738, 4.412],
      [36.724, 4.462],
    ],
  },
];

export const MOCK_THREATENED_ASSETS: GeographicAsset[] = [
  {
    id: "AST-01",
    name: "Yakouren Village Centre",
    category: "SETTLEMENT",
    regionId: "TIZI_OUZOU",
    wilaya: "Tizi Ouzou",
    coordinates: [36.729, 4.438],
    populationEstimate: 6420,
    linkedIncidentId: "INC-DZ-2601",
    distanceFromPredictedPerimeterM: 380,
    estimatedTimeToImpactMin: 48,
    threatLevel: "CRITICAL",
    forecastHorizon: 1,
    classificationReason:
      "Downwind along 112° ESE slope corridor; +1h baseline spread envelope intersects western housing edge.",
    criticality: "CRITICAL",
    isSimulated: true,
  },
  {
    id: "AST-02",
    name: "Azazga EPH Regional Hospital",
    category: "HOSPITAL",
    regionId: "TIZI_OUZOU",
    wilaya: "Tizi Ouzou",
    coordinates: [36.743, 4.374],
    populationEstimate: 420,
    linkedIncidentId: "INC-DZ-2601",
    distanceFromPredictedPerimeterM: 2150,
    estimatedTimeToImpactMin: null,
    threatLevel: "HIGH",
    forecastHorizon: 3,
    classificationReason:
      "Upwind smoke exposure & primary access corridor (RN12) within +3h tactical disruption buffer.",
    criticality: "CRITICAL",
    isSimulated: true,
  },
  {
    id: "AST-03",
    name: "Lycée Technicum Yakouren",
    category: "SCHOOL",
    regionId: "TIZI_OUZOU",
    wilaya: "Tizi Ouzou",
    coordinates: [36.731, 4.443],
    populationEstimate: 890,
    linkedIncidentId: "INC-DZ-2601",
    distanceFromPredictedPerimeterM: 610,
    estimatedTimeToImpactMin: 74,
    threatLevel: "CRITICAL",
    forecastHorizon: 3,
    classificationReason:
      "Within +3h baseline simulated perimeter; daytime occupancy active.",
    criticality: "HIGH",
    isSimulated: true,
  },
  {
    id: "AST-04",
    name: "RN12 Yakouren Pass & 220kV Line",
    category: "INFRASTRUCTURE",
    regionId: "TIZI_OUZOU",
    wilaya: "Tizi Ouzou",
    coordinates: [36.734, 4.426],
    linkedIncidentId: "INC-DZ-2601",
    distanceFromPredictedPerimeterM: 120,
    estimatedTimeToImpactMin: 22,
    threatLevel: "CRITICAL",
    forecastHorizon: 1,
    classificationReason:
      "Direct intersection with +1h head fire axis; high probability of visibility loss & power line trip.",
    criticality: "CRITICAL",
    isSimulated: true,
  },
  {
    id: "AST-05",
    name: "Yakouren Cedar Forest Reserve",
    category: "PROTECTED_FOREST",
    regionId: "TIZI_OUZOU",
    wilaya: "Tizi Ouzou",
    coordinates: [36.735, 4.415],
    linkedIncidentId: "INC-DZ-2601",
    distanceFromPredictedPerimeterM: 0,
    estimatedTimeToImpactMin: 0,
    threatLevel: "CRITICAL",
    forecastHorizon: 1,
    classificationReason:
      "Observed fire footprint actively inside southern boundary of protected cedar reserve.",
    criticality: "CRITICAL",
    isSimulated: true,
  },
  {
    id: "AST-06",
    name: "Tizi Ouzou Adekar Hamlet",
    category: "SETTLEMENT",
    regionId: "TIZI_OUZOU",
    wilaya: "Tizi Ouzou",
    coordinates: [36.688, 4.618],
    populationEstimate: 3180,
    linkedIncidentId: "INC-DZ-2601",
    distanceFromPredictedPerimeterM: 4920,
    estimatedTimeToImpactMin: 315,
    threatLevel: "MODERATE",
    forecastHorizon: 6,
    classificationReason:
      "Lies inside +6h pessimistic wind-shift extension; outside baseline 3h footprint.",
    criticality: "HIGH",
    isSimulated: true,
  },
  {
    id: "AST-07",
    name: "Sidi Yahia / Gouraya Foothills",
    category: "SETTLEMENT",
    regionId: "BEJAIA",
    wilaya: "Béjaïa",
    coordinates: [36.741, 5.069],
    populationEstimate: 4850,
    linkedIncidentId: "INC-DZ-2602",
    distanceFromPredictedPerimeterM: 540,
    estimatedTimeToImpactMin: 68,
    threatLevel: "HIGH",
    forecastHorizon: 3,
    classificationReason:
      "Downslope urban interface 540 m SE of +3h simulated perimeter under 36 km/h NW winds.",
    criticality: "HIGH",
    isSimulated: true,
  },
  {
    id: "AST-08",
    name: "CHU Khellil Amrane Annex",
    category: "HOSPITAL",
    regionId: "BEJAIA",
    wilaya: "Béjaïa",
    coordinates: [36.747, 5.078],
    populationEstimate: 640,
    linkedIncidentId: "INC-DZ-2602",
    distanceFromPredictedPerimeterM: 1480,
    estimatedTimeToImpactMin: 210,
    threatLevel: "HIGH",
    forecastHorizon: 6,
    classificationReason:
      "Approached by +6h pessimistic coastal flank; emergency smoke filtration alert recommended.",
    criticality: "CRITICAL",
    isSimulated: true,
  },
  {
    id: "AST-09",
    name: "RN9 Béjaïa – Tichy Tunnel Approach",
    category: "ROAD",
    regionId: "BEJAIA",
    wilaya: "Béjaïa",
    coordinates: [36.736, 5.086],
    linkedIncidentId: "INC-DZ-2602",
    distanceFromPredictedPerimeterM: 1120,
    estimatedTimeToImpactMin: 155,
    threatLevel: "MODERATE",
    forecastHorizon: 3,
    classificationReason:
      "Primary coastal evacuation & supply arterial within +3h smoke plume sector.",
    criticality: "HIGH",
    isSimulated: true,
  },
  {
    id: "AST-10",
    name: "Ziama Mansouriah Coastal Town",
    category: "SETTLEMENT",
    regionId: "JIJEL",
    wilaya: "Jijel",
    coordinates: [36.679, 5.508],
    populationEstimate: 11200,
    linkedIncidentId: "INC-DZ-2603",
    distanceFromPredictedPerimeterM: 3200,
    estimatedTimeToImpactMin: null,
    threatLevel: "LOW",
    forecastHorizon: 6,
    classificationReason:
      "Upwind of current spread vector; low direct flame risk unless wind shifts easterly.",
    criticality: "HIGH",
    isSimulated: true,
  },
  {
    id: "AST-11",
    name: "CEM Erraguene Forest School",
    category: "SCHOOL",
    regionId: "JIJEL",
    wilaya: "Jijel",
    coordinates: [36.694, 5.654],
    populationEstimate: 310,
    linkedIncidentId: "INC-DZ-2603",
    distanceFromPredictedPerimeterM: 1340,
    estimatedTimeToImpactMin: 185,
    threatLevel: "HIGH",
    forecastHorizon: 6,
    classificationReason:
      "Downwind along 95° valley axis; intersected by +6h simulated forecast horizon.",
    criticality: "HIGH",
    isSimulated: true,
  },
  {
    id: "AST-12",
    name: "El Kala Biosphere Station",
    category: "PROTECTED_FOREST",
    regionId: "EL_TARF",
    wilaya: "El Tarf",
    coordinates: [36.824, 8.462],
    linkedIncidentId: "INC-DZ-2604",
    distanceFromPredictedPerimeterM: 890,
    estimatedTimeToImpactMin: 140,
    threatLevel: "MODERATE",
    forecastHorizon: 3,
    classificationReason:
      "Eastern scrubland buffer adjacent to +3h simulated progression.",
    criticality: "HIGH",
    isSimulated: true,
  },
  {
    id: "AST-13",
    name: "Chréa Mountain Village",
    category: "SETTLEMENT",
    regionId: "BLIDA",
    wilaya: "Blida",
    coordinates: [36.425, 2.878],
    populationEstimate: 1450,
    linkedIncidentId: "INC-DZ-2605",
    distanceFromPredictedPerimeterM: 1280,
    estimatedTimeToImpactMin: 195,
    threatLevel: "MODERATE",
    forecastHorizon: 6,
    classificationReason:
      "Steep cedar ridge uphill spread potential toward Chréa plateau within +6h.",
    criticality: "HIGH",
    isSimulated: true,
  },
];

export const MOCK_ALERTS: AlertEvent[] = [
  {
    id: "ALT-901",
    incidentId: "INC-DZ-2601",
    category: "SETTLEMENT_EXPOSED",
    title: "Settlement Entered +1h Forecast Threat Zone",
    description:
      "Yakouren Village Centre (pop. ~6,420) entered simulated +1h spread perimeter (ETI 48 min, baseline model).",
    severity: "CRITICAL",
    timestamp: "2026-12-04T11:02:00Z",
    acknowledged: false,
    regionId: "TIZI_OUZOU",
    score: 94.2,
    isSimulated: true,
  },
  {
    id: "ALT-902",
    incidentId: "INC-DZ-2601",
    category: "THREAT_CHANGED",
    title: "Threat Escalated: RN12 & 220kV Line",
    description:
      "Wind gusts increased to 58 km/h at Azazga; spread rate revised from 3.6 to 4.8 m/min.",
    severity: "CRITICAL",
    timestamp: "2026-12-04T10:55:00Z",
    acknowledged: false,
    regionId: "TIZI_OUZOU",
    score: 89.5,
    isSimulated: true,
  },
  {
    id: "ALT-903",
    incidentId: "INC-DZ-2602",
    category: "FORECAST_UPDATED",
    title: "Forecast Updated: Gouraya Escarpment (+1h/+3h/+6h)",
    description:
      "Eclipsa-Rothermel-ANIS v2.4 completed run SIM-INC-DZ-2602-BASELINE; 3h projected area 264 ha (±63 ha).",
    severity: "HIGH",
    timestamp: "2026-12-04T10:48:00Z",
    acknowledged: true,
    acknowledgedBy: "Op. N. Benali",
    regionId: "BEJAIA",
    score: 76.0,
    isSimulated: true,
  },
  {
    id: "ALT-904",
    incidentId: "INC-DZ-2605",
    category: "SATELLITE_DETECTION",
    title: "New VIIRS NOAA-20 Thermal Anomaly — Chréa",
    description:
      "Single-pass hotspot detected at 36.4392°N, 2.8834°E (FRP 47.8 MW, confidence 76%). Awaiting verification.",
    severity: "MODERATE",
    timestamp: "2026-12-04T10:28:00Z",
    acknowledged: false,
    regionId: "BLIDA",
    score: 61.4,
    isSimulated: true,
  },
  {
    id: "ALT-905",
    incidentId: "INC-DZ-2603",
    category: "INCIDENT_CREATED",
    title: "New Incident Logged: Taza Park Southern Ravine",
    description:
      "Correlated MODIS Aqua & VIIRS detections inside Taza National Park buffer zone (74 ha observed).",
    severity: "HIGH",
    timestamp: "2026-12-04T09:45:00Z",
    acknowledged: true,
    acknowledgedBy: "Cmdr. K. Mansouri",
    regionId: "JIJEL",
    score: 71.8,
    isSimulated: true,
  },
  {
    id: "ALT-906",
    incidentId: "INC-DZ-2601",
    category: "OPERATOR_VERIFIED",
    title: "Operator Verified Active Perimeter — INC-DZ-2601",
    description:
      "Cmdr. K. Mansouri confirmed crown fire front via Civil Protection sector dispatch.",
    severity: "INFO" as never, // Normalized safely below
    timestamp: "2026-12-04T09:12:00Z",
    acknowledged: true,
    acknowledgedBy: "Cmdr. K. Mansouri",
    regionId: "TIZI_OUZOU",
    score: 52.0,
    isSimulated: true,
  } as AlertEvent,
];

// Normalize ALT-906 severity cleanly to ThreatLevel
MOCK_ALERTS[5].severity = "LOW";

export const MOCK_HISTORICAL_MONTHLY: HistoricalMonthlyStat[] = [
  { month: "Jan", incidents2026Sim: 4, incidents2025: 3, burnedAreaHa: 48, avgTempC: 15, avgWindKmh: 21, avgHumidityPct: 68 },
  { month: "Feb", incidents2026Sim: 6, incidents2025: 5, burnedAreaHa: 72, avgTempC: 16, avgWindKmh: 23, avgHumidityPct: 64 },
  { month: "Mar", incidents2026Sim: 9, incidents2025: 8, burnedAreaHa: 145, avgTempC: 19, avgWindKmh: 25, avgHumidityPct: 58 },
  { month: "Apr", incidents2026Sim: 14, incidents2025: 11, burnedAreaHa: 290, avgTempC: 22, avgWindKmh: 24, avgHumidityPct: 52 },
  { month: "May", incidents2026Sim: 23, incidents2025: 19, burnedAreaHa: 640, avgTempC: 26, avgWindKmh: 26, avgHumidityPct: 44 },
  { month: "Jun", incidents2026Sim: 48, incidents2025: 42, burnedAreaHa: 2180, avgTempC: 31, avgWindKmh: 29, avgHumidityPct: 33 },
  { month: "Jul", incidents2026Sim: 94, incidents2025: 86, burnedAreaHa: 6840, avgTempC: 36, avgWindKmh: 34, avgHumidityPct: 24 },
  { month: "Aug", incidents2026Sim: 112, incidents2025: 104, burnedAreaHa: 9420, avgTempC: 37, avgWindKmh: 36, avgHumidityPct: 22 },
  { month: "Sep", incidents2026Sim: 52, incidents2025: 47, burnedAreaHa: 2610, avgTempC: 32, avgWindKmh: 28, avgHumidityPct: 34 },
  { month: "Oct", incidents2026Sim: 24, incidents2025: 21, burnedAreaHa: 710, avgTempC: 26, avgWindKmh: 25, avgHumidityPct: 45 },
  { month: "Nov", incidents2026Sim: 12, incidents2025: 9, burnedAreaHa: 240, avgTempC: 21, avgWindKmh: 24, avgHumidityPct: 54 },
  { month: "Dec", incidents2026Sim: 8, incidents2025: 6, burnedAreaHa: 190, avgTempC: 18, avgWindKmh: 27, avgHumidityPct: 48 },
];

export const MOCK_REGIONAL_COMPARISON: RegionalComparisonStat[] = [
  { regionId: "TIZI_OUZOU", wilaya: "Tizi Ouzou", incidentsYtd: 88, highSeverityCount: 24, burnedAreaHa: 6420, monitoredForestHa: 218400, avgResponseMin: 18 },
  { regionId: "BEJAIA", wilaya: "Béjaïa", incidentsYtd: 74, highSeverityCount: 19, burnedAreaHa: 4890, monitoredForestHa: 196200, avgResponseMin: 21 },
  { regionId: "EL_TARF", wilaya: "El Tarf", incidentsYtd: 69, highSeverityCount: 16, burnedAreaHa: 4310, monitoredForestHa: 234900, avgResponseMin: 24 },
  { regionId: "JIJEL", wilaya: "Jijel", incidentsYtd: 54, highSeverityCount: 12, burnedAreaHa: 2940, monitoredForestHa: 184600, avgResponseMin: 22 },
  { regionId: "BLIDA", wilaya: "Blida (Chréa)", incidentsYtd: 39, highSeverityCount: 8, burnedAreaHa: 1420, monitoredForestHa: 114300, avgResponseMin: 16 },
  { regionId: "OUARSENIS", wilaya: "Ouarsenis", incidentsYtd: 31, highSeverityCount: 6, burnedAreaHa: 1180, monitoredForestHa: 162100, avgResponseMin: 27 },
];

export function getRegionById(id: RegionId): RegionDefinition {
  return ALGERIA_REGIONS.find((r) => r.id === id) ?? ALGERIA_REGIONS[0];
}
