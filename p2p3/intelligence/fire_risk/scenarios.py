from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from ...schemas import Scenario, SimulationRequest, TerrainRecord, WeatherClassification, WeatherRecord, utc_now
from ..contracts import envelope, iso
from ..geo import wgs84_polygon_cell
from .contracts import ScenarioRequest


class PreparedScenarioService:
    def __init__(self, service):
        self.service = service
        self.store = service.artifacts
        self.datasets = service.datasets

    def prepare(self, cell_id: str, request: ScenarioRequest) -> dict[str, Any]:
        assessment = self.service.fire_risk.get_assessment(request.assessment_id)
        cell = next((item for item in assessment["cells"] if item["cell_id"] == cell_id), None)
        if cell is None:
            raise KeyError(f"Risk cell not found: {cell_id}")
        scenario_id = self.store.new_id("RISKSCN")
        hypothetical_id = f"HYP-{scenario_id.split('-')[-1]}"
        lon = cell["centre"]["lon"]
        lat = cell["centre"]["lat"]
        ignition_geometry = wgs84_polygon_cell(lon, lat, 600.0)
        nearest_weather = cell.get("nearest_weather") or {}
        weather_sample, weather_flags = self.datasets.nearest_weather(lon, lat, None)
        if weather_sample is None:
            raise ValueError("No weather sample is available for the selected risk cell")
        classification = WeatherClassification.SYNTHETIC
        weather = WeatherRecord(
            latitude=lat,
            longitude=lon,
            timestamp=weather_sample.valid_at,
            wind_speed_kmh=weather_sample.wind_speed_kmh,
            wind_direction_from_deg=weather_sample.wind_from_deg,
            temperature_c=weather_sample.temperature_c,
            relative_humidity_pct=weather_sample.relative_humidity_pct,
            precipitation_mm=weather_sample.precipitation_mm,
            source=f"preventive-scenario/{weather_sample.source}",
            classification=classification,
            missing_fields=[
                name
                for name, value in (
                    ("temperature_c", weather_sample.temperature_c),
                    ("relative_humidity_pct", weather_sample.relative_humidity_pct),
                    ("precipitation_mm", weather_sample.precipitation_mm),
                )
                if value is None
            ],
        )
        terrain = None
        if weather_sample.slope_deg is not None:
            terrain = TerrainRecord(
                latitude=lat,
                longitude=lon,
                elevation_m=0.0,
                slope_deg=min(90.0, max(0.0, weather_sample.slope_deg)),
                aspect_deg=None,
                source="preventive-scenario/grid-slope-proxy",
                sampled_at=weather_sample.valid_at,
            )
        forest_overlap = self._overlaps_forest(ignition_geometry)
        fuel = request.default_fuel or ("FOREST" if forest_overlap else "SHRUBLAND")
        dryness = request.dryness_index if request.dryness_index is not None else (weather_sample.dryness or 0.6)
        now = utc_now()
        with self.service.database.transaction() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO incidents
                   (id,observed_geometry_json,observed_at,source,provenance,current_state,created_at,updated_at)
                   VALUES (?,?,?,?,?,'NEW',?,?)""",
                (
                    hypothetical_id,
                    json.dumps(ignition_geometry.__geo_interface__),
                    weather_sample.valid_at.isoformat(),
                    "fire-risk-preventive-scenario",
                    "SYNTHETIC",
                    now.isoformat(),
                    now.isoformat(),
                ),
            )
        simulation_request = SimulationRequest(
            incident_id=hypothetical_id,
            weather=[weather],
            terrain=[terrain] if terrain else [],
            default_fuel=fuel,
            dryness_index=dryness,
            scenarios=[Scenario.OPTIMISTIC, Scenario.BASELINE, Scenario.PESSIMISTIC],
        )
        projections = self.service.propagation.run(simulation_request)
        run_id = projections[0].run_id
        hazards = self.service.threats.assess(hypothetical_id, run_id) if self.service.zones.list() else []
        horizon_values = sorted(set(request.horizons_minutes))
        predictions = []
        seen: set[tuple[str, int]] = set()
        for projection in projections:
            if projection.horizon_minutes not in horizon_values:
                continue
            key = (projection.scenario.value, projection.horizon_minutes)
            if key in seen:
                continue
            seen.add(key)
            from ..geo import area_km2, geometry_from_geojson

            geometry = geometry_from_geojson(projection.geometry.model_dump())
            predictions.append(
                {
                    "horizon_minutes": projection.horizon_minutes,
                    "scenario": projection.scenario.value,
                    "timestamp": iso(projection.timestamp),
                    "geometry": projection.geometry.model_dump(),
                    "area_km2": round(area_km2(geometry), 4),
                    "provenance": projection.provenance.value,
                }
            )
        threat_payload = [item.model_dump(mode="json") for item in hazards]
        threatened = [item for item in threat_payload if item.get("eti_status") == "IMPACT" or item.get("intersects_observed")]
        payload = {
            **envelope(
                module="fire_risk_intelligence",
                generated_at=now,
                incident_id=hypothetical_id,
                authoritative_run_id=run_id,
                scenario_id=scenario_id,
                scenario_scope="HYPOTHETICAL_PREVENTIVE_SCENARIO",
                observation_time=weather_sample.valid_at,
                data_sources=[
                    "existing P2 propagation engine",
                    "protected_zones table",
                    f"risk assessment {assessment['assessment_id']}",
                    str(self.datasets.weather_path),
                ],
                quality_flags=weather_flags
                + [
                    "hypothetical_scenario_not_a_detected_fire",
                    "fuel_class_proxy_from_available_zones" if not request.default_fuel else "fuel_class_supplied",
                    "terrain_elevation_not_available_in_scenario",
                ],
                assumptions=[
                    "This is a preventive what-if scenario, not a detected incident and not a forecast for a real ignition.",
                    "The existing P2 algorithm and scenario envelope are reused; no propagation logic is duplicated.",
                    "The representative ignition is a 600 m square centred on the risk cell.",
                    "Fuel class is a proxy when land-cover data is unavailable.",
                ],
                uncertainty={
                    "kind": "scenario-envelope",
                    "calibrated_probability": False,
                    "statement": "Prepared response scenario, not a calibrated probability of ignition or spread.",
                },
                provenance={"assessment_id": assessment["assessment_id"], "cell_id": cell_id},
            ),
            "scenario_id": scenario_id,
            "assessment_id": assessment["assessment_id"],
            "cell_id": cell_id,
            "status": "PREPARED",
            "hypothetical_incident_id": hypothetical_id,
            "ignition_point": {"lon": lon, "lat": lat},
            "ignition_geometry": ignition_geometry.__geo_interface__,
            "risk_score": cell["risk_score"],
            "risk_category": cell["risk_category"],
            "main_risk_factors": cell["main_risk_factors"],
            "horizon_predictions": predictions,
            "threatened_zones": threatened,
            "all_threats": threat_payload,
            "recommended_actions": self._actions(cell, threatened),
            "weather_context": nearest_weather,
        }
        self.store.save(
            artifact_type="PREPARED_SCENARIO",
            module="fire_risk_intelligence",
            artifact_id=scenario_id,
            incident_id=hypothetical_id,
            assessment_id=assessment["assessment_id"],
            payload=payload,
            observation_time=weather_sample.valid_at,
        )
        return payload

    def list(self, assessment_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        values = self.store.list("PREPARED_SCENARIO", assessment_id=assessment_id, limit=limit)
        return [value["payload"] for value in values]

    def get(self, scenario_id: str) -> dict[str, Any]:
        value = self.store.get(scenario_id, artifact_type="PREPARED_SCENARIO")
        if not value:
            raise KeyError(f"Prepared scenario not found: {scenario_id}")
        return value["payload"]

    def _overlaps_forest(self, geometry) -> bool:
        for zone in self.service.zones.list():
            if str(zone.get("category", "")).lower() != "forest":
                continue
            try:
                from ...spatial import geometry_from_geojson

                if geometry_from_geojson(zone["geometry"]).distance(geometry) == 0:
                    return True
            except Exception:
                continue
        return False

    @staticmethod
    def _actions(cell: dict[str, Any], threatened: list[dict[str, Any]]) -> list[str]:
        actions = [
            "Schedule preventive UAV reconnaissance of the representative ignition corridor.",
            "Verify access roads and water supply before any field deployment.",
            "Review the prepared propagation envelope with civil protection authorities.",
        ]
        if threatened:
            names = ", ".join(str(item.get("protected_zone_id")) for item in threatened[:3])
            actions.append(f"Prioritise readiness checks for threatened zones: {names}.")
        if cell.get("risk_category") in {"HIGH", "VERY_HIGH"}:
            actions.append("Increase monitoring frequency and pre-position advisory resources near this cell.")
        return actions
