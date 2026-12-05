from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from ...spatial import geometry_from_geojson
from ..contracts import clamp, normalise, weighted_index
from ..data import Detection, WeatherSample
from ..geo import bbox_metric_bounds, metric_distance_m, metric_transformers
from .contracts import RiskAssessmentRequest, RiskWeights


COMPONENT_LABELS = {
    "weather_danger": "Weather danger (wind, temperature, humidity, precipitation)",
    "vegetation_dryness": "Vegetation / fuel dryness",
    "historical_recurrence": "Historical fire recurrence",
    "fuel_availability": "Fuel availability",
    "human_activity": "Human activity proximity",
    "terrain_susceptibility": "Terrain slope susceptibility",
}


@dataclass(slots=True)
class GridContext:
    cells: list[dict[str, Any]]
    minx: float
    miny: float
    cell_size_m: float
    columns: int
    rows: int
    forward: Any


def build_grid_context(cells: list[dict[str, Any]], bbox: list[float], cell_size_m: float) -> GridContext:
    minx, miny, maxx, maxy, _inverse = bbox_metric_bounds(bbox)
    lon = (bbox[0] + bbox[2]) / 2
    lat = (bbox[1] + bbox[3]) / 2
    forward, _ = metric_transformers(lon, lat)
    columns = max(cell["column"] for cell in cells) + 1 if cells else 0
    rows = max(cell["row"] for cell in cells) + 1 if cells else 0
    return GridContext(cells=cells, minx=minx, miny=miny, cell_size_m=cell_size_m, columns=columns, rows=rows, forward=forward)


class RiskFeatureBuilder:
    def __init__(self, service):
        self.service = service
        self.datasets = service.datasets

    def build(
        self,
        request: RiskAssessmentRequest,
        grid: GridContext,
        *,
        as_of: datetime,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        detections, detection_flags = self.datasets.detections()
        weather, weather_flags = self.datasets.weather()
        zones = self.service.zones.list()
        weather_snapshot, weather_flags = self._weather_snapshot(weather, as_of, weather_flags)
        historical_start = as_of - timedelta(days=365)
        recent_start = as_of - timedelta(days=30)
        history = [
            detection
            for detection in detections
            if detection.acquired_at >= historical_start
            and detection.acquired_at <= as_of
            and self._in_bbox(detection.lon, detection.lat, request.bbox)
        ]
        recent = [detection for detection in history if detection.acquired_at >= recent_start]
        counts = self._cell_counts(history, grid)
        recent_counts = self._cell_counts(recent, grid)
        max_count = max(counts.values(), default=0)
        human_zones = [zone for zone in zones if _is_human_zone(zone)]
        enriched: list[dict[str, Any]] = []
        for cell in grid.cells:
            sample, sample_distance = self._nearest_weather(weather_snapshot, cell["centre_lon"], cell["centre_lat"])
            components, component_notes = self._components(
                sample=sample,
                sample_distance_km=sample_distance,
                recurrence_count=counts.get(cell["cell_id"], 0),
                recent_count=recent_counts.get(cell["cell_id"], 0),
                max_recurrence=max_count,
                cell=cell,
                human_zones=human_zones,
            )
            score, used_weights, missing, coverage = weighted_index(
                components,
                _weights_dict(request.weights),
            )
            category = _category(score)
            ranked = sorted(
                (
                    (name, value, value * used_weights.get(name, 0.0))
                    for name, value in components.items()
                    if value is not None
                ),
                key=lambda item: item[2],
                reverse=True,
            )
            main_factors = [
                {
                    "component": name,
                    "label": COMPONENT_LABELS[name],
                    "value": round(value, 4),
                    "contribution": round(contribution, 4),
                }
                for name, value, contribution in ranked[:3]
                if contribution > 0
            ]
            evidence = [
                note for note in component_notes if note
            ] + [
                f"Nearest weather sample: {sample.grid_id} at {sample_distance:.1f} km" if sample else "No weather sample available.",
                f"Historical detections in cell (365 d): {counts.get(cell['cell_id'], 0)}",
                f"Recent detections in cell (30 d): {recent_counts.get(cell['cell_id'], 0)}",
            ]
            if score is None:
                category = "UNKNOWN"
            enriched.append(
                {
                    "cell_id": cell["cell_id"],
                    "row": cell["row"],
                    "column": cell["column"],
                    "centre": {"lon": cell["centre_lon"], "lat": cell["centre_lat"]},
                    "geometry": cell["geometry"],
                    "area_km2": cell["area_km2"],
                    "risk_score": None if score is None else round(score, 4),
                    "risk_category": category,
                    "components": {
                        name: None if value is None else round(value, 4)
                        for name, value in components.items()
                    },
                    "weights_used": {name: round(value, 4) for name, value in used_weights.items()},
                    "missing_components": missing,
                    "component_coverage": round(coverage, 4),
                    "main_risk_factors": main_factors,
                    "evidence": evidence,
                    "historical_detection_count_365d": counts.get(cell["cell_id"], 0),
                    "recent_detection_count_30d": recent_counts.get(cell["cell_id"], 0),
                    "nearest_weather": (
                        {
                            "grid_id": sample.grid_id,
                            "distance_km": round(sample_distance, 2),
                            "wind_speed_kmh": sample.wind_speed_kmh,
                            "wind_from_deg": sample.wind_from_deg,
                            "dryness": sample.dryness,
                            "slope_deg": sample.slope_deg,
                            "valid_at": sample.valid_at.isoformat(),
                        }
                        if sample
                        else None
                    ),
                    "data_notes": component_notes,
                }
            )
        scores = [cell["risk_score"] for cell in enriched if cell["risk_score"] is not None]
        summary = {
            "cell_count": len(enriched),
            "scored_cell_count": len(scores),
            "unknown_cell_count": len(enriched) - len(scores),
            "max_score": max(scores) if scores else None,
            "mean_score": (sum(scores) / len(scores)) if scores else None,
            "category_counts": {
                category: sum(1 for cell in enriched if cell["risk_category"] == category)
                for category in ("VERY_LOW", "LOW", "MODERATE", "HIGH", "VERY_HIGH", "UNKNOWN")
            },
            "high_risk_cells": sorted(
                (cell for cell in enriched if cell["risk_category"] in {"HIGH", "VERY_HIGH"}),
                key=lambda cell: cell["risk_score"] or 0,
                reverse=True,
            )[:25],
            "historical_detections_considered": len(history),
            "recent_detections_considered": len(recent),
            "weather_samples_available": len(weather_snapshot),
            "quality_flags": list(
                dict.fromkeys(
                    detection_flags
                    + weather_flags
                    + [
                        "relative_susceptibility_index_not_probability",
                        "land_cover_unavailable_fuel_component_missing",
                        "missing_components_not_zero_risk",
                    ]
                )
            ),
            "data_sources": [
                str(self.datasets.detections_path),
                str(self.datasets.weather_path),
                "protected_zones table",
            ],
        }
        return enriched, summary

    @staticmethod
    def _in_bbox(lon: float, lat: float, bbox: list[float]) -> bool:
        west, south, east, north = bbox
        return west <= lon <= east and south <= lat <= north

    @staticmethod
    def _weather_snapshot(samples: list[WeatherSample], as_of: datetime, flags: list[str]) -> tuple[list[WeatherSample], list[str]]:
        if not samples:
            return [], flags + ["weather_unavailable"]
        groups: dict[tuple[float, float], list[WeatherSample]] = {}
        for sample in samples:
            groups.setdefault((round(sample.lon, 4), round(sample.lat, 4)), []).append(sample)
        selected = []
        for values in groups.values():
            selected.append(min(values, key=lambda sample: abs((sample.valid_at - as_of).total_seconds())))
        max_age = max(abs((sample.valid_at - as_of).total_seconds()) / 3600 for sample in selected)
        if max_age > 24:
            flags = flags + [f"weather_snapshot_age_hours:{max_age:.1f}"]
        return selected, flags

    @staticmethod
    def _nearest_weather(samples: list[WeatherSample], lon: float, lat: float) -> tuple[WeatherSample | None, float]:
        if not samples:
            return None, float("inf")
        best = min(samples, key=lambda sample: (sample.lon - lon) ** 2 + (sample.lat - lat) ** 2)
        distance = metric_distance_m(best.lon, best.lat, lon, lat) / 1000.0
        return best, distance

    @staticmethod
    def _cell_counts(detections: list[Detection], grid: GridContext) -> dict[str, int]:
        counts: dict[str, int] = {}
        for detection in detections:
            x, y = grid.forward(detection.lon, detection.lat)
            column = int((x - grid.minx) // grid.cell_size_m)
            row = int((y - grid.miny) // grid.cell_size_m)
            if 0 <= column < grid.columns and 0 <= row < grid.rows:
                key = f"RC-{column:04d}-{row:04d}"
                counts[key] = counts.get(key, 0) + 1
        return counts

    def _components(
        self,
        *,
        sample: WeatherSample | None,
        sample_distance_km: float,
        recurrence_count: int,
        recent_count: int,
        max_recurrence: int,
        cell: dict[str, Any],
        human_zones: list[dict[str, Any]],
    ) -> tuple[dict[str, float | None], list[str]]:
        notes: list[str] = []
        weather_components: dict[str, float | None] = {
            "wind": normalise(sample.wind_speed_kmh, 0, 60) if sample else None,
            "temperature": normalise(sample.temperature_c, 0, 45) if sample and sample.temperature_c is not None else None,
            "humidity": (1 - normalise(sample.relative_humidity_pct, 0, 100)) if sample and sample.relative_humidity_pct is not None else None,
            "precipitation": (1 - normalise(sample.precipitation_mm, 0, 10)) if sample and sample.precipitation_mm is not None else None,
        }
        weather_weights = {"wind": 0.50, "temperature": 0.20, "humidity": 0.20, "precipitation": 0.10}
        weather_danger, _, weather_missing, weather_coverage = weighted_index(weather_components, weather_weights)
        if weather_missing:
            notes.append(f"Weather components unavailable: {', '.join(weather_missing)}")
        if sample_distance_km > 100:
            notes.append(f"Nearest weather sample is {sample_distance_km:.0f} km away; treat the weather component cautiously.")
        vegetation_dryness = clamp(sample.dryness) if sample and sample.dryness is not None else None
        if vegetation_dryness is None:
            notes.append("Fuel dryness index unavailable for this cell.")
        historical_recurrence = None
        if max_recurrence > 0:
            historical_recurrence = math.log1p(recurrence_count) / math.log1p(max_recurrence)
        else:
            # No detections anywhere in the bbox means the historical record
            # cannot distinguish fire-prone from unobserved terrain.  Treating
            # that as zero recurrence risk would be a missing-data-as-zero bug.
            historical_recurrence = None
            notes.append(
                "No historical detections in the assessment bbox; recurrence cannot distinguish "
                "fire-prone from unobserved terrain, so the component is excluded rather than zero."
            )
        human_activity = None
        if human_zones:
            nearest = min(
                human_zones,
                key=lambda zone: _distance_to_zone(cell["centre_lon"], cell["centre_lat"], zone),
            )
            distance_m = _distance_to_zone(cell["centre_lon"], cell["centre_lat"], nearest)
            human_activity = 1 - clamp(distance_m / 50_000.0)
            notes.append(f"Nearest human-related zone: {nearest['name']} ({distance_m / 1000:.1f} km)")
        else:
            notes.append("No settlement/hospital proximity data available; human-activity component omitted.")
        terrain = normalise(sample.slope_deg, 0, 35) if sample and sample.slope_deg is not None else None
        if terrain is None:
            notes.append("Terrain slope unavailable for this cell.")
        components = {
            "weather_danger": weather_danger,
            "vegetation_dryness": vegetation_dryness,
            "historical_recurrence": historical_recurrence,
            "fuel_availability": None,
            "human_activity": human_activity,
            "terrain_susceptibility": terrain,
        }
        return components, notes


def _weights_dict(weights: RiskWeights) -> dict[str, float]:
    return weights.model_dump()


def _category(score: float | None) -> str:
    if score is None:
        return "UNKNOWN"
    if score < 0.20:
        return "VERY_LOW"
    if score < 0.40:
        return "LOW"
    if score < 0.60:
        return "MODERATE"
    if score < 0.80:
        return "HIGH"
    return "VERY_HIGH"


def _is_human_zone(zone: dict[str, Any]) -> bool:
    category = str(zone.get("category") or "").lower()
    name = str(zone.get("name") or "").lower()
    return any(token in category or token in name for token in ("town", "hospital", "settlement", "urban", "village", "city", "school"))


def _distance_to_zone(lon: float, lat: float, zone: dict[str, Any]) -> float:
    try:
        geometry = geometry_from_geojson(zone["geometry"])
        centroid = geometry.centroid
        return metric_distance_m(lon, lat, centroid.x, centroid.y)
    except Exception:
        return float("inf")
