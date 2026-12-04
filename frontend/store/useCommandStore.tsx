"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import {
  ALGERIA_REGIONS,
  DEMO_REFERENCE_TIME,
  MOCK_ALERTS,
  MOCK_FORECASTS,
  MOCK_FOREST_ZONES,
  MOCK_HISTORICAL_MONTHLY,
  MOCK_INCIDENTS,
  MOCK_PROTECTED_AREAS,
  MOCK_REGIONAL_COMPARISON,
  MOCK_ROADS_INFRASTRUCTURE,
  MOCK_SATELLITE_DETECTIONS,
  MOCK_THREATENED_ASSETS,
  MOCK_WEATHER_BY_LOCATION,
} from "@/data/mockAlgeriaData";
import {
  type AlertMetricsSummary,
  type BackendConfig,
  ForestGuardIntegrations,
  loadCommandTelemetry,
  type TelemetryBundle,
} from "@/services/api";
import type {
  AlertEvent,
  BaseMapMode,
  ConnectionStatus,
  FireForecast,
  FireIncident,
  ForecastHorizon,
  ForecastScenario,
  ForestZone,
  GeographicAsset,
  HistoricalMonthlyStat,
  IncidentStatus,
  LayerVisibility,
  NavSection,
  ProtectedArea,
  RegionDefinition,
  RegionId,
  RegionalComparisonStat,
  RoadInfrastructure,
  SatelliteDetection,
  WeatherCondition,
} from "@/types/wildfire";

interface PendingConfirmation {
  title: string;
  description: string;
  confirmLabel: string;
  severity: "warning" | "critical" | "info";
  onConfirm: () => void;
}

interface CommandContextValue {
  activeSection: NavSection;
  setActiveSection: (section: NavSection) => void;
  sidebarCollapsed: boolean;
  setSidebarCollapsed: (collapsed: boolean) => void;
  selectedRegionId: RegionId;
  setSelectedRegionId: (id: RegionId) => void;
  selectedIncidentId: string | null;
  setSelectedIncidentId: (id: string | null) => void;
  drawerIncidentId: string | null;
  setDrawerIncidentId: (id: string | null) => void;
  forecastHorizon: ForecastHorizon;
  setForecastHorizon: (h: ForecastHorizon) => void;
  forecastScenario: ForecastScenario;
  setForecastScenario: (s: ForecastScenario) => void;
  baseMapMode: BaseMapMode;
  setBaseMapMode: (mode: BaseMapMode) => void;
  layers: LayerVisibility;
  toggleLayer: (key: keyof LayerVisibility) => void;
  setLayers: React.Dispatch<React.SetStateAction<LayerVisibility>>;
  measureMode: boolean;
  setMeasureMode: (val: boolean) => void;
  mapResetTick: number;
  triggerMapReset: () => void;
  searchQuery: string;
  setSearchQuery: (q: string) => void;
  connectionStatus: ConnectionStatus;
  setConnectionStatus: (s: ConnectionStatus) => void;
  dataSource: "BACKEND_API" | "SIMULATED_DEMO";
  backendReachable: boolean;
  backendIncidentCount: number;
  backendZoneCount: number;
  backendConfig: BackendConfig | null;
  alertMetrics: AlertMetricsSummary | null;
  lastSyncAt: string;
  backendHealthNote: string;
  isLoading: boolean;
  errorMsg: string | null;
  refreshTelemetry: () => Promise<void>;
  seedBackendScenario: () => Promise<void>;
  createIncidentOnBackend: (input: {
    id: string;
    latitude: number;
    longitude: number;
    fuel: string;
    windSpeedKmh: number;
    windDirectionFromDeg: number;
  }) => Promise<void>;
  runLiveSimulation: (incidentId: string) => Promise<void>;
  updateBackendConfig: (patch: Record<string, unknown>) => Promise<void>;
  regions: RegionDefinition[];
  incidents: FireIncident[];
  detections: SatelliteDetection[];
  weatherByLocation: Record<string, WeatherCondition>;
  forecasts: Record<string, Record<ForecastScenario, FireForecast>>;
  assets: GeographicAsset[];
  protectedAreas: ProtectedArea[];
  forestZones: ForestZone[];
  roadsInfrastructure: RoadInfrastructure[];
  alerts: AlertEvent[];
  historicalMonthly: HistoricalMonthlyStat[];
  regionalComparison: RegionalComparisonStat[];
  unreadAlertsCount: number;
  selectedIncident: FireIncident | null;
  activeWeather: WeatherCondition;
  updateIncidentStatus: (incidentId: string, status: IncidentStatus) => void;
  acknowledgeAlert: (alertId: string) => void;
  resolveAlert: (alertId: string) => void;
  acknowledgeAllAlerts: () => void;
  pendingConfirmation: PendingConfirmation | null;
  requestConfirmation: (c: PendingConfirmation) => void;
  clearConfirmation: () => void;
  focusIncidentOnMap: (incidentId: string, openDrawer?: boolean) => void;
}

const CommandContext = createContext<CommandContextValue | null>(null);

const DEFAULT_LAYERS: LayerVisibility = {
  satelliteDetections: true,
  activeIncidents: true,
  currentPerimeters: true,
  predicted1h: true,
  predicted3h: true,
  predicted6h: false,
  forestCoverage: true,
  protectedAreas: true,
  settlements: true,
  roadsInfrastructure: true,
};

export function CommandProvider({ children }: { children: React.ReactNode }) {
  const [activeSection, setActiveSection] = useState<NavSection>("overview");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [selectedRegionId, setSelectedRegionId] =
    useState<RegionId>("ALL_NORTH");
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(
    "INC-DZ-2601"
  );
  const [drawerIncidentId, setDrawerIncidentId] = useState<string | null>(null);
  const [forecastHorizon, setForecastHorizon] = useState<ForecastHorizon>(3);
  const [forecastScenario, setForecastScenario] =
    useState<ForecastScenario>("BASELINE");
  const [baseMapMode, setBaseMapMode] = useState<BaseMapMode>("dark-tactical");
  const [layers, setLayers] = useState<LayerVisibility>(DEFAULT_LAYERS);
  const [measureMode, setMeasureMode] = useState(false);
  const [mapResetTick, setMapResetTick] = useState(0);
  const [searchQuery, setSearchQuery] = useState("");

  const [connectionStatus, setConnectionStatus] =
    useState<ConnectionStatus>("LIVE");
  const [dataSource, setDataSource] = useState<
    "BACKEND_API" | "SIMULATED_DEMO"
  >("SIMULATED_DEMO");
  const [backendReachable, setBackendReachable] = useState(false);
  const [backendIncidentCount, setBackendIncidentCount] = useState(0);
  const [backendZoneCount, setBackendZoneCount] = useState(0);
  const [backendConfig, setBackendConfig] = useState<BackendConfig | null>(
    null
  );
  const [alertMetrics, setAlertMetrics] = useState<AlertMetricsSummary | null>(
    null
  );
  const [lastSyncAt, setLastSyncAt] = useState<string>(DEMO_REFERENCE_TIME);
  const [backendHealthNote, setBackendHealthNote] = useState<string>(
    "Probing FastAPI backend..."
  );
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [incidents, setIncidents] = useState<FireIncident[]>(MOCK_INCIDENTS);
  const [weatherByLocation, setWeatherByLocation] = useState<
    Record<string, WeatherCondition>
  >(MOCK_WEATHER_BY_LOCATION);
  const [forecasts, setForecasts] =
    useState<Record<string, Record<ForecastScenario, FireForecast>>>(
      MOCK_FORECASTS
    );
  const [assets, setAssets] = useState<GeographicAsset[]>(
    MOCK_THREATENED_ASSETS
  );
  const [protectedAreas, setProtectedAreas] = useState<ProtectedArea[]>(
    MOCK_PROTECTED_AREAS
  );
  const [alerts, setAlerts] = useState<AlertEvent[]>(MOCK_ALERTS);
  const [pendingConfirmation, setPendingConfirmation] =
    useState<PendingConfirmation | null>(null);

  const applyBundle = useCallback((bundle: TelemetryBundle) => {
    setConnectionStatus(bundle.connectionStatus);
    setDataSource(bundle.dataSource);
    setBackendReachable(bundle.backendReachable);
    setBackendIncidentCount(bundle.backendIncidentCount);
    setBackendZoneCount(bundle.backendZoneCount);
    setBackendConfig(bundle.backendConfig);
    setAlertMetrics(bundle.alertMetrics);
    setLastSyncAt(bundle.lastSyncAt);
    setBackendHealthNote(bundle.backendHealthNote);
    setIncidents(bundle.incidents);
    setWeatherByLocation(bundle.weatherByLocation);
    setForecasts(bundle.forecasts);
    setAssets(bundle.assets);
    setProtectedAreas(bundle.protectedAreas);
    setAlerts(bundle.alerts);
    setSelectedIncidentId((cur) => {
      if (cur && bundle.incidents.some((i) => i.id === cur)) return cur;
      return bundle.incidents[0]?.id ?? null;
    });
  }, []);

  const refreshTelemetry = useCallback(async () => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const bundle = await loadCommandTelemetry();
      applyBundle(bundle);
    } catch (err) {
      setConnectionStatus("OFFLINE");
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to synchronize telemetry"
      );
    } finally {
      setIsLoading(false);
    }
  }, [applyBundle]);

  useEffect(() => {
    let cancelled = false;
    loadCommandTelemetry()
      .then((bundle) => {
        if (!cancelled) applyBundle(bundle);
      })
      .catch((err) => {
        if (cancelled) return;
        setConnectionStatus("OFFLINE");
        setErrorMsg(
          err instanceof Error ? err.message : "Failed to synchronize telemetry"
        );
      });
    return () => {
      cancelled = true;
    };
  }, [applyBundle]);

  const seedBackendScenario = useCallback(async () => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      await ForestGuardIntegrations.seedAlgeriaScenarioToBackend();
      const bundle = await loadCommandTelemetry();
      applyBundle(bundle);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to seed backend SQLite DB"
      );
    } finally {
      setIsLoading(false);
    }
  }, [applyBundle]);

  const createIncidentOnBackend = useCallback(
    async (input: {
      id: string;
      latitude: number;
      longitude: number;
      fuel: string;
      windSpeedKmh: number;
      windDirectionFromDeg: number;
    }) => {
      setIsLoading(true);
      setErrorMsg(null);
      try {
        await ForestGuardIntegrations.createIncidentAndAnalyze(input);
        const bundle = await loadCommandTelemetry();
        applyBundle(bundle);
        setSelectedIncidentId(input.id);
      } catch (err) {
        setErrorMsg(
          err instanceof Error ? err.message : "Failed to create incident"
        );
        throw err;
      } finally {
        setIsLoading(false);
      }
    },
    [applyBundle]
  );

  const runLiveSimulation = useCallback(
    async (incidentId: string) => {
      const target = incidents.find((i) => i.id === incidentId);
      if (!target) return;
      const w = weatherByLocation[incidentId] ?? weatherByLocation.ALL_NORTH;
      setIsLoading(true);
      setErrorMsg(null);
      try {
        if (backendReachable && dataSource === "BACKEND_API") {
          await ForestGuardIntegrations.runSpreadSimulation(target, w);
          const bundle = await loadCommandTelemetry();
          applyBundle(bundle);
        }
      } catch (err) {
        setErrorMsg(
          err instanceof Error ? err.message : "Spread simulation failed"
        );
      } finally {
        setIsLoading(false);
      }
    },
    [incidents, weatherByLocation, backendReachable, dataSource, applyBundle]
  );

  const updateBackendConfig = useCallback(
    async (patch: Record<string, unknown>) => {
      if (!backendReachable) return;
      try {
        const updated = await ForestGuardIntegrations.updateBackendConfig(patch);
        setBackendConfig(updated);
      } catch (err) {
        setErrorMsg(
          err instanceof Error ? err.message : "Failed to update backend config"
        );
      }
    },
    [backendReachable]
  );

  const toggleLayer = useCallback((key: keyof LayerVisibility) => {
    setLayers((prev) => ({ ...prev, [key]: !prev[key] }));
  }, []);

  const triggerMapReset = useCallback(() => {
    setMapResetTick((n) => n + 1);
  }, []);

  const updateIncidentStatus = useCallback(
    (incidentId: string, status: IncidentStatus) => {
      const nowIso = new Date().toISOString();
      const target = incidents.find((i) => i.id === incidentId);

      if (
        target &&
        backendReachable &&
        dataSource === "BACKEND_API" &&
        (status === "CONFIRMED" || status === "CONTAINED")
      ) {
        void ForestGuardIntegrations.assessIncidentSnapshot(target, status)
          .then(() => loadCommandTelemetry())
          .then((bundle) => applyBundle(bundle))
          .catch(() => null);
      }

      setIncidents((prev) =>
        prev.map((inc) =>
          inc.id === incidentId
            ? {
                ...inc,
                status,
                updatedAt: nowIso,
                operatorVerifiedBy:
                  status === "CONFIRMED" || status === "CONTAINED"
                    ? "Cmdr. K. Mansouri"
                    : inc.operatorVerifiedBy,
              }
            : inc
        )
      );

      if (target) {
        const statusAlert: AlertEvent = {
          id: `ALT-${Date.now().toString().slice(-4)}`,
          incidentId,
          category: "OPERATOR_VERIFIED",
          title: `Operator Updated Status → ${status.replace("_", " ")}`,
          description: `Cmdr. K. Mansouri updated ${incidentId} (${target.title}) status to ${status.replace("_", " ")}.`,
          severity: status === "CONTAINED" ? "LOW" : target.priority,
          timestamp: nowIso,
          acknowledged: true,
          acknowledgedBy: "Cmdr. K. Mansouri",
          regionId: target.regionId,
          isSimulated: true,
        };
        setAlerts((prev) => [statusAlert, ...prev]);
      }
    },
    [incidents, backendReachable, dataSource, applyBundle]
  );

  const acknowledgeAlert = useCallback(
    (alertId: string) => {
      if (backendReachable) {
        void ForestGuardIntegrations.acknowledgeAlert(
          alertId,
          "Cmdr. K. Mansouri"
        );
      }
      setAlerts((prev) =>
        prev.map((a) =>
          a.id === alertId
            ? { ...a, acknowledged: true, acknowledgedBy: "Cmdr. K. Mansouri" }
            : a
        )
      );
    },
    [backendReachable]
  );

  const resolveAlert = useCallback(
    (alertId: string) => {
      if (backendReachable) {
        void ForestGuardIntegrations.resolveAlert(alertId).then(() =>
          refreshTelemetry()
        );
      }
      setAlerts((prev) =>
        prev.map((a) =>
          a.id === alertId
            ? { ...a, acknowledged: true, acknowledgedBy: "Resolved" }
            : a
        )
      );
    },
    [backendReachable, refreshTelemetry]
  );

  const acknowledgeAllAlerts = useCallback(() => {
    const unacked = alerts.filter((a) => !a.acknowledged);
    if (backendReachable) {
      unacked.forEach((a) => {
        void ForestGuardIntegrations.acknowledgeAlert(
          a.id,
          "Cmdr. K. Mansouri"
        );
      });
    }
    setAlerts((prev) =>
      prev.map((a) => ({
        ...a,
        acknowledged: true,
        acknowledgedBy: a.acknowledgedBy ?? "Cmdr. K. Mansouri",
      }))
    );
  }, [alerts, backendReachable]);

  const requestConfirmation = useCallback((c: PendingConfirmation) => {
    setPendingConfirmation(c);
  }, []);

  const clearConfirmation = useCallback(() => {
    setPendingConfirmation(null);
  }, []);

  const focusIncidentOnMap = useCallback(
    (incidentId: string, openDrawer = true) => {
      const inc = incidents.find((i) => i.id === incidentId);
      setSelectedIncidentId(incidentId);
      if (inc) {
        setSelectedRegionId(inc.regionId);
      }
      if (openDrawer) {
        setDrawerIncidentId(incidentId);
      }
    },
    [incidents]
  );

  const selectedIncident = useMemo(
    () => incidents.find((i) => i.id === selectedIncidentId) ?? null,
    [incidents, selectedIncidentId]
  );

  const activeWeather = useMemo(() => {
    if (selectedIncident && weatherByLocation[selectedIncident.id]) {
      return weatherByLocation[selectedIncident.id];
    }
    const regionIncident = incidents.find(
      (i) => i.regionId === selectedRegionId
    );
    if (regionIncident && weatherByLocation[regionIncident.id]) {
      return weatherByLocation[regionIncident.id];
    }
    return weatherByLocation.ALL_NORTH;
  }, [selectedIncident, selectedRegionId, incidents, weatherByLocation]);

  const unreadAlertsCount = useMemo(
    () => alerts.filter((a) => !a.acknowledged).length,
    [alerts]
  );

  const value: CommandContextValue = {
    activeSection,
    setActiveSection,
    sidebarCollapsed,
    setSidebarCollapsed,
    selectedRegionId,
    setSelectedRegionId,
    selectedIncidentId,
    setSelectedIncidentId,
    drawerIncidentId,
    setDrawerIncidentId,
    forecastHorizon,
    setForecastHorizon,
    forecastScenario,
    setForecastScenario,
    baseMapMode,
    setBaseMapMode,
    layers,
    toggleLayer,
    setLayers,
    measureMode,
    setMeasureMode,
    mapResetTick,
    triggerMapReset,
    searchQuery,
    setSearchQuery,
    connectionStatus,
    setConnectionStatus,
    dataSource,
    backendReachable,
    backendIncidentCount,
    backendZoneCount,
    backendConfig,
    alertMetrics,
    lastSyncAt,
    backendHealthNote,
    isLoading,
    errorMsg,
    refreshTelemetry,
    seedBackendScenario,
    createIncidentOnBackend,
    runLiveSimulation,
    updateBackendConfig,
    regions: ALGERIA_REGIONS,
    incidents,
    detections: MOCK_SATELLITE_DETECTIONS,
    weatherByLocation,
    forecasts,
    assets,
    protectedAreas,
    forestZones: MOCK_FOREST_ZONES,
    roadsInfrastructure: MOCK_ROADS_INFRASTRUCTURE,
    alerts,
    historicalMonthly: MOCK_HISTORICAL_MONTHLY,
    regionalComparison: MOCK_REGIONAL_COMPARISON,
    unreadAlertsCount,
    selectedIncident,
    activeWeather,
    updateIncidentStatus,
    acknowledgeAlert,
    resolveAlert,
    acknowledgeAllAlerts,
    pendingConfirmation,
    requestConfirmation,
    clearConfirmation,
    focusIncidentOnMap,
  };

  return (
    <CommandContext.Provider value={value}>{children}</CommandContext.Provider>
  );
}

export function useCommandStore() {
  const ctx = useContext(CommandContext);
  if (!ctx) {
    throw new Error("useCommandStore must be used inside CommandProvider");
  }
  return ctx;
}
