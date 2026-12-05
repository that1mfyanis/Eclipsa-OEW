from __future__ import annotations

from typing import Any

from shapely.geometry import Point, shape

from ..contracts import clamp
from ..geo import metric_distance_m
from .dispersion import Puff, relative_exposure_at


SENSITIVE_TOKENS = ("hospital", "school", "clinic", "elderly", "retirement", "shelter", "health")


def evaluate_health_exposure(
    *,
    service,
    incident_id: str,
    plumes: list[dict[str, Any]],
    source_lon: float,
    source_lat: float,
) -> tuple[list[dict[str, Any]], dict[str, Any], list[str]]:
    zones = service.zones.list()
    flags: list[str] = []
    if not zones:
        return [], {
            "available": False,
            "exposed_population_estimate": None,
            "sensitive_facilities": [],
            "reason": "No population or facility registry is available in the operational zone table.",
        }, ["population_and_facility_data_unavailable"]
    exposures: list[dict[str, Any]] = []
    for zone in zones:
        try:
            geometry = shape(zone["geometry"])
        except Exception:
            flags.append(f"invalid_zone_geometry:{zone.get('id')}")
            continue
        centroid = geometry.centroid
        first_arrival = None
        first_index = 0.0
        max_index = 0.0
        for plume in plumes:
            plume_geometry = shape(plume["geometry"])
            puffs: list[Puff] = plume.get("_puffs") or []
            index = relative_exposure_at(
                centroid.x,
                centroid.y,
                puffs,
                peak_reference=plume.get("_raw_peak") or 0.0,
            )
            max_index = max(max_index, index)
            if first_arrival is None and (
                plume_geometry.intersects(geometry)
                or plume_geometry.intersects(Point(centroid.x, centroid.y))
                or index >= 0.20
            ):
                first_arrival = plume
                first_index = index
        if first_arrival is None and plumes:
            last = plumes[-1]
            last_index = relative_exposure_at(
                centroid.x,
                centroid.y,
                last.get("_puffs") or [],
                peak_reference=last.get("_raw_peak") or 0.0,
            )
            max_index = max(max_index, last_index)
        distance_source = metric_distance_m(source_lon, source_lat, centroid.x, centroid.y)
        category = str(zone.get("category") or "")
        name = str(zone.get("name") or "")
        sensitive = any(token in category.lower() or token in name.lower() for token in SENSITIVE_TOKENS)
        severity = _severity(max_index)
        population = zone.get("population_estimate")
        if population is not None:
            exposed_population = int(round(float(population) * min(1.0, 0.35 + max_index)))
            population_value_note = "Estimated from known zone population and relative exposure index; not an individual-level count."
        else:
            exposed_population = None
            population_value_note = "Population unknown; not interpreted as zero exposure."
        exposure = {
            "zone_id": zone.get("id"),
            "name": name,
            "category": category,
            "sensitive_facility": sensitive,
            "distance_from_source_km": round(distance_source / 1000.0, 2),
            "smoke_arrival_time": first_arrival["horizon_iso"] if first_arrival else None,
            "smoke_arrival_horizon_minutes": first_arrival["horizon_minutes"] if first_arrival else None,
            "relative_smoke_exposure_index": round(max_index, 4),
            "relative_smoke_exposure_at_arrival": round(first_index, 4),
            "exposure_severity": severity,
            "population_known": population is not None,
            "population_estimate": population,
            "estimated_population_potentially_exposed": exposed_population,
            "population_note": population_value_note,
            "recommended_monitoring": _recommendations(severity, sensitive),
        }
        exposures.append(exposure)
        if sensitive:
            flags.append(f"sensitive_facility_in_zone:{zone.get('id')}")
    exposures.sort(key=lambda item: item["relative_smoke_exposure_index"], reverse=True)
    sensitive_facilities = [item for item in exposures if item["sensitive_facility"]]
    known_population = sum(
        item["estimated_population_potentially_exposed"]
        for item in exposures
        if item["estimated_population_potentially_exposed"] is not None
    )
    summary = {
        "available": True,
        "zones_assessed": len(exposures),
        "zones_intersected_by_smoke": sum(1 for item in exposures if item["smoke_arrival_time"] is not None),
        "estimated_population_potentially_exposed": known_population if any(
            item["estimated_population_potentially_exposed"] is not None for item in exposures
        ) else None,
        "population_known_for_all_zones": all(item["population_known"] for item in exposures),
        "sensitive_facilities": sensitive_facilities,
        "earliest_smoke_arrival_minutes": min(
            (item["smoke_arrival_horizon_minutes"] for item in exposures if item["smoke_arrival_horizon_minutes"] is not None),
            default=None,
        ),
        "relative_exposure_not_aqi": True,
        "statement": "Relative smoke exposure index only; no pollutant concentration or AQI is claimed.",
    }
    return exposures, summary, flags


def _severity(index: float) -> str:
    if index >= 0.65:
        return "VERY_HIGH"
    if index >= 0.45:
        return "HIGH"
    if index >= 0.25:
        return "MODERATE"
    if index >= 0.05:
        return "LOW"
    return "MINIMAL"


def _recommendations(severity: str, sensitive: bool) -> list[str]:
    actions: list[str] = []
    if severity in {"HIGH", "VERY_HIGH"}:
        actions.append("Issue an advisory for downwind communities and review shelter air quality.")
        actions.append("Notify potentially exposed health and education facilities.")
        actions.append("Recommend reducing outdoor exposure, especially for children, older adults and people with respiratory conditions.")
    elif severity == "MODERATE":
        actions.append("Increase air-quality and symptom monitoring in the affected community.")
        actions.append("Advise sensitive individuals to limit prolonged outdoor exertion.")
    elif severity == "LOW":
        actions.append("Monitor smoke arrival and re-evaluate if wind or fire intensity changes.")
    if sensitive:
        actions.append("Confirm the facility's protective actions with local civil protection authorities.")
    return actions
