"use client";

import React, { useState } from "react";
import { useCommandStore } from "@/store/useCommandStore";
import { ForecastSelector } from "@/components/prediction/ForecastSelector";
import { SpreadForecast } from "@/components/prediction/SpreadForecast";
import { WeatherInfluence } from "@/components/prediction/WeatherInfluence";
import { ThreatenedAssets } from "@/components/prediction/ThreatenedAssets";

export function SpreadPredictionView() {
  const {
    incidents,
    selectedIncidentId,
    setSelectedIncidentId,
    forecastHorizon,
    setForecastHorizon,
    forecastScenario,
    setForecastScenario,
    forecasts,
    assets,
    runLiveSimulation,
  } = useCommandStore();

  const [simulating, setSimulating] = useState(false);

  const activeIncident =
    incidents.find((i) => i.id === selectedIncidentId) ?? incidents[0];
  const scenarioMap = forecasts[activeIncident.id];
  const activeForecast = scenarioMap[forecastScenario];
  const incidentAssets = assets.filter(
    (a) => a.linkedIncidentId === activeIncident.id
  );

  const handleRerun = async () => {
    setSimulating(true);
    try {
      await runLiveSimulation(activeIncident.id);
    } finally {
      setSimulating(false);
    }
  };

  return (
    <div className="space-y-4">
      <ForecastSelector
        incidents={incidents}
        selectedIncidentId={activeIncident.id}
        onSelectIncident={(id) => setSelectedIncidentId(id)}
        horizon={forecastHorizon}
        onSelectHorizon={setForecastHorizon}
        scenario={forecastScenario}
        onSelectScenario={setForecastScenario}
        onRerunSimulation={() => void handleRerun()}
        simulating={simulating}
      />

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="xl:col-span-8">
          <SpreadForecast
            incident={activeIncident}
            forecast={activeForecast}
            allScenarioForecasts={scenarioMap}
            horizon={forecastHorizon}
            onSelectHorizon={setForecastHorizon}
            assets={incidentAssets}
          />
        </div>

        <div className="space-y-4 xl:col-span-4">
          <WeatherInfluence
            incident={activeIncident}
            forecast={activeForecast}
          />
          <ThreatenedAssets
            assets={incidentAssets}
            horizon={forecastHorizon}
          />
        </div>
      </div>
    </div>
  );
}
