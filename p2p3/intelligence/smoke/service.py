from __future__ import annotations

import math
from typing import Any

from shapely.geometry import shape

from ...schemas import utc_now
from ...spatial import geometry_from_geojson
from ..contracts import envelope, iso
from ..geo import geometry_centroid
from .air_quality import assess_air_quality
from .contracts import SmokeAssessmentRequest
from .dispersion import build_wind_context, public_plumes, simulate_plumes
from .emissions import estimate_emissions, estimate_fire_age
from .health_exposure import evaluate_health_exposure


COMPASS = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")


def _compass(degrees: float) -> str:
    return COMPASS[int((degrees % 360) / 22.5 + 0.5) % 16]


class SmokeService:
    def __init__(self, service):
        self.service = service
        self.store = service.artifacts
        self.datasets = service.datasets

    def assess(self, incident_id: str, request: SmokeAssessmentRequest) -> dict[str, Any]:
        row = self.service.database.one("SELECT * FROM incidents WHERE id=?", (incident_id,))
        if not row:
            raise KeyError(f"Incident not found: {incident_id}")
        geometry = geometry_from_geojson(__import__("json").loads(row["observed_geometry_json"]))
        source_lon, source_lat = geometry_centroid(geometry)
        at = request.at or utc_now()
        fire_age, age_flags = estimate_fire_age(self.service, incident_id, at)
        temporal = self.service.temporal.latest(incident_id)
        emissions = estimate_emissions(
            temporal=temporal,
            fuel_class=request.fuel_class,
            emission_factor_pm25_g_per_kg=request.emission_factor_pm25_g_per_kg,
            model_parameters=request.model_parameters,
        )
        weather_sample, weather_flags = self.datasets.nearest_weather(source_lon, source_lat, at)
        speed = request.wind_speed_kmh
        direction = request.wind_direction_from_deg
        source = "operator-override" if speed is not None or direction is not None else "nearest-weather-sample"
        if weather_sample is not None:
            speed = speed if speed is not None else weather_sample.wind_speed_kmh
            direction = direction if direction is not None else weather_sample.wind_from_deg
        if speed is None or direction is None:
            raise ValueError(
                "Smoke transport needs wind speed and direction. Supply wind_speed_kmh and "
                "wind_direction_from_deg or load a weather dataset that provides them."
            )
        wind = build_wind_context(
            wind_speed_kmh=speed,
            wind_from_deg=direction,
            source=source,
            valid_at=weather_sample.valid_at if weather_sample else None,
            flags=weather_flags,
        )
        emission_rate = (emissions.get("pollutant_emission_rates_g_per_s") or {}).get("pm2_5")
        plumes = simulate_plumes(
            source_lon=source_lon,
            source_lat=source_lat,
            wind=wind,
            horizons_minutes=request.horizons_minutes,
            at=at,
            release_duration_minutes=request.release_duration_minutes,
            release_interval_minutes=request.release_interval_minutes,
            emission_rate_g_s=emission_rate,
            decay_half_life_hours=float(request.model_parameters.get("decay_half_life_hours", 6.0)),
        )
        exposures, exposure_summary, exposure_flags = evaluate_health_exposure(
            service=self.service,
            incident_id=incident_id,
            plumes=plumes,
            source_lon=source_lon,
            source_lat=source_lat,
        )
        air_quality = assess_air_quality(request, emissions)
        assessment_id = self.store.new_id("SMOKE")
        recommendations = self._recommendations(exposures, exposure_summary)
        flags = list(
            dict.fromkeys(
                age_flags
                + exposure_flags
                + [
                    "smoke_model_unvalidated_demonstration",
                    "relative_smoke_exposure_index_not_aqi",
                    "no_quantitative_pollutant_concentration",
                    "wind_from_convention",
                ]
                + (
                    ["weather_sample_stale"]
                    if weather_sample and abs((weather_sample.valid_at - at).total_seconds()) > 86400
                    else []
                )
            )
        )
        payload = {
            **envelope(
                module="smoke_sense_intelligence",
                generated_at=utc_now(),
                incident_id=incident_id,
                snapshot_id=temporal.get("snapshot_id") if temporal else None,
                scenario_scope="OPERATIONAL_INCIDENT",
                observation_time=at,
                data_sources=[
                    str(self.datasets.weather_path),
                    "protected_zones table",
                    "temporal intelligence",
                ],
                quality_flags=flags,
                assumptions=[
                    "Smoke is released continuously from the fire source and transported by a single wind field.",
                    "Wind direction is meteorological FROM; transport uses FROM + 180 degrees.",
                    "The Gaussian-puff dispersion model is a simplified, unvalidated demonstration model.",
                    "No vertical mixing, boundary-layer height, deposition or chemical transformation is modelled.",
                    "The smoke plume is not restricted to the P2 fire polygon.",
                    "Relative exposure is not an AQI and does not represent a measured concentration.",
                ],
                uncertainty={
                    "kind": "relative-smoke-exposure",
                    "calibrated_probability": False,
                    "aqi_available": False,
                    "model": "simplified-2d-gaussian-puff",
                    "statement": "Unvalidated demonstration model; use for relative screening only.",
                },
                provenance={
                    "source_lon": source_lon,
                    "source_lat": source_lat,
                    "wind_source": source,
                    "wind_valid_at": iso(wind.valid_at),
                },
            ),
            "assessment_id": assessment_id,
            "fire_age": fire_age,
            "emissions": emissions,
            "wind": {
                "speed_kmh": wind.speed_kmh,
                "from_deg": wind.from_deg,
                "travel_direction_deg": wind.travel_bearing_deg,
                "travel_direction": _compass(wind.travel_bearing_deg),
                "source": wind.source,
                "valid_at": iso(wind.valid_at),
                "convention": "FROM direction; smoke moves toward FROM + 180 degrees.",
            },
            "source": {"lon": source_lon, "lat": source_lat},
            "plumes": public_plumes(plumes),
            "health_exposure": exposures,
            "health_exposure_summary": exposure_summary,
            "protection_recommendations": recommendations,
            "air_quality": air_quality,
            "model": {
                "name": "Earthwatch lightweight Gaussian puff",
                "validated": False,
                "wind_field": "single nearest sample",
                "release_duration_minutes": request.release_duration_minutes,
                "release_interval_minutes": request.release_interval_minutes,
                "horizons_minutes": request.horizons_minutes,
            },
            "quality_flags": flags,
        }
        self.store.save(
            artifact_type="SMOKE_ASSESSMENT",
            module="smoke_sense_intelligence",
            artifact_id=assessment_id,
            incident_id=incident_id,
            assessment_id=assessment_id,
            payload=payload,
            observation_time=at,
        )
        return payload

    def get(self, assessment_id: str) -> dict[str, Any]:
        value = self.store.get(assessment_id, artifact_type="SMOKE_ASSESSMENT")
        if not value:
            raise KeyError(f"Smoke assessment not found: {assessment_id}")
        return value["payload"]

    def latest(self, incident_id: str) -> dict[str, Any] | None:
        value = self.store.latest("SMOKE_ASSESSMENT", incident_id=incident_id)
        return value["payload"] if value else None

    def plumes(self, assessment_id: str) -> dict[str, Any]:
        payload = self.get(assessment_id)
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "id": f"{assessment_id}-{plume['horizon_minutes']}",
                    "geometry": plume["geometry"],
                    "properties": {
                        key: value
                        for key, value in plume.items()
                        if key != "geometry"
                    }
                    | {
                        "assessment_id": assessment_id,
                        "incident_id": payload["incident_id"],
                        "provenance": payload["provenance"],
                        "quality_flags": payload["quality_flags"],
                    },
                }
                for plume in payload["plumes"]
            ],
            "metadata": {
                "assessment_id": assessment_id,
                "incident_id": payload["incident_id"],
                "generated_at": payload["generated_at"],
                "wind": payload["wind"],
                "model": payload["model"],
                "note": "Relative smoke plume; not an AQI and not a measured concentration.",
            },
        }

    def health_exposure(self, assessment_id: str) -> dict[str, Any]:
        payload = self.get(assessment_id)
        return {
            "assessment_id": assessment_id,
            "incident_id": payload["incident_id"],
            "fire_age": payload["fire_age"],
            "summary": payload["health_exposure_summary"],
            "zones": payload["health_exposure"],
            "recommendations": payload["protection_recommendations"],
            "air_quality": payload["air_quality"],
            "limitations": payload["assumptions"],
        }

    def air_quality_map(self) -> dict[str, Any]:
        latest_by_incident: dict[str, dict[str, Any]] = {}
        for artifact in self.store.list("SMOKE_ASSESSMENT", limit=500):
            payload = artifact["payload"]
            incident = payload["incident_id"]
            if incident not in latest_by_incident:
                latest_by_incident[incident] = payload
        features = []
        for payload in latest_by_incident.values():
            for plume in payload["plumes"]:
                features.append(
                    {
                        "type": "Feature",
                        "id": f"{payload['assessment_id']}-{plume['horizon_minutes']}",
                        "geometry": plume["geometry"],
                        "properties": {
                            "assessment_id": payload["assessment_id"],
                            "incident_id": payload["incident_id"],
                            "horizon_minutes": plume["horizon_minutes"],
                            "horizon_iso": plume["horizon_iso"],
                            "plume_area_km2": plume["plume_area_km2"],
                            "relative_smoke_exposure_index": plume["relative_peak_index"],
                            "aqi": None,
                            "kind": "RELATIVE_SMOKE_EXPOSURE",
                        },
                    }
                )
        return {
            "type": "FeatureCollection",
            "features": features,
            "metadata": {
                "kind": "RELATIVE_SMOKE_EXPOSURE_MAP",
                "aqi_available": False,
                "note": "Relative smoke exposure plume only; not measured air quality or AQI.",
                "assessments": len(latest_by_incident),
            },
        }

    @staticmethod
    def _recommendations(exposures: list[dict[str, Any]], summary: dict[str, Any]) -> list[str]:
        actions: list[str] = []
        if summary.get("earliest_smoke_arrival_minutes") is not None:
            actions.append(
                "Issue a smoke advisory for downwind communities before the earliest estimated arrival."
            )
        if summary.get("sensitive_facilities"):
            names = ", ".join(item["name"] for item in summary["sensitive_facilities"][:5])
            actions.append(f"Notify potentially exposed sensitive facilities: {names}.")
        if any(item["exposure_severity"] in {"HIGH", "VERY_HIGH"} for item in exposures):
            actions.append("Recommend reducing outdoor exposure and review shelter air-quality readiness.")
        actions.append("Review evacuation and responder-route plans with civil protection authorities; this is advisory only.")
        actions.append("Re-run the assessment when wind, fire intensity or new satellite observations arrive.")
        return actions
