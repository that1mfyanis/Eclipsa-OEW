from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterable

from .database import Database
from .schemas import ProtectedZoneInput, Severity, WeatherClassification, WeatherRecord, utc_now
from .zones import ProtectedZoneService


def parse_timestamp(value: str) -> datetime:
    value = value.strip()
    if value.isdigit():
        return datetime.fromtimestamp(int(value), UTC)
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=UTC)
        except ValueError:
            pass
    raise ValueError(f"Invalid timestamp: {value!r}")


def _number(value: str, name: str, *, minimum: float | None = None, maximum: float | None = None) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} is missing or non-numeric") from exc
    if minimum is not None and result < minimum:
        raise ValueError(f"{name} is below {minimum}")
    if maximum is not None and result > maximum:
        raise ValueError(f"{name} is above {maximum}")
    return result


class DatasetImporter:
    def __init__(self, database: Database, source_dir: str | Path):
        self.database = database
        self.source_dir = Path(source_dir)

    def validate_all(self, *, persist_rejections: bool = False) -> dict[str, Any]:
        report = {
            "firms": self.validate_firms(persist_rejections=persist_rejections),
            "weather_grid": self.validate_weather_grid(persist_rejections=persist_rejections),
            "eonet": self.validate_eonet(persist_rejections=persist_rejections),
            "geofences": self.validate_geofences(persist_rejections=persist_rejections),
        }
        return report

    def validate_firms(self, *, persist_rejections: bool = False) -> dict[str, Any]:
        path = self.source_dir / "firms_thermal_detections_15000.csv"
        valid = 0
        reasons: Counter[str] = Counter()
        seen: set[str] = set()
        total = 0
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                total += 1
                try:
                    key = row["detection_id"]
                    if key in seen:
                        raise ValueError("duplicate detection_id")
                    seen.add(key)
                    _number(row["latitude"], "latitude", minimum=-90, maximum=90)
                    _number(row["longitude"], "longitude", minimum=-180, maximum=180)
                    parse_timestamp(row["acq_time"])
                    _number(row["frp_mw"], "frp_mw", minimum=0)
                    valid += 1
                except ValueError as exc:
                    reasons[str(exc)] += 1
                    if persist_rejections:
                        self._reject(path.name, row.get("detection_id"), str(exc), row)
        return {"rows": total, "valid": valid, "rejected": total - valid, "reasons": dict(reasons)}

    def validate_weather_grid(self, *, persist_rejections: bool = False) -> dict[str, Any]:
        path = self.source_dir / "wind_and_terrain_grid_6000.csv"
        valid = 0
        reasons: Counter[str] = Counter()
        records: list[WeatherRecord] = []
        total = 0
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                total += 1
                try:
                    lat = _number(row["lat"], "latitude", minimum=-90, maximum=90)
                    lon = _number(row["lon"], "longitude", minimum=-180, maximum=180)
                    timestamp = parse_timestamp(row["timestamp"])
                    speed = _number(row["wind_speed_kmh"], "wind_speed_kmh", minimum=0)
                    bearing = _number(row["wind_bearing_deg"], "wind_bearing_deg", minimum=0, maximum=359.999)
                    _number(row["terrain_slope_deg"], "terrain_slope_deg", minimum=0, maximum=90)
                    _number(row["fuel_dryness_index"], "fuel_dryness_index", minimum=0, maximum=1)
                    if len(records) < 100:
                        records.append(WeatherRecord(
                            latitude=lat, longitude=lon, timestamp=timestamp, wind_speed_kmh=speed,
                            wind_direction_from_deg=bearing, source="supplied-weather-grid",
                            classification=WeatherClassification.SYNTHETIC,
                            missing_fields=["wind_gusts_kmh", "temperature_c", "relative_humidity_pct", "precipitation_mm"],
                        ))
                    valid += 1
                except ValueError as exc:
                    reasons[str(exc)] += 1
                    if persist_rejections:
                        self._reject(path.name, f"{row.get('grid_id')}:{row.get('timestamp')}", str(exc), row)
        return {"rows": total, "valid": valid, "rejected": total - valid, "reasons": dict(reasons), "sample_records": len(records)}

    def load_weather_grid(self, *, limit: int | None = None) -> list[WeatherRecord]:
        records: list[WeatherRecord] = []
        path = self.source_dir / "wind_and_terrain_grid_6000.csv"
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                try:
                    records.append(WeatherRecord(
                        latitude=_number(row["lat"], "latitude", minimum=-90, maximum=90),
                        longitude=_number(row["lon"], "longitude", minimum=-180, maximum=180),
                        timestamp=parse_timestamp(row["timestamp"]),
                        wind_speed_kmh=_number(row["wind_speed_kmh"], "wind_speed_kmh", minimum=0),
                        wind_direction_from_deg=_number(row["wind_bearing_deg"], "wind_bearing_deg", minimum=0, maximum=359.999),
                        source="supplied-weather-grid", classification=WeatherClassification.SYNTHETIC,
                        missing_fields=["wind_gusts_kmh", "temperature_c", "relative_humidity_pct", "precipitation_mm"],
                    ))
                except ValueError:
                    continue
                if limit and len(records) >= limit:
                    break
        return records

    def validate_eonet(self, *, persist_rejections: bool = False) -> dict[str, Any]:
        path = self.source_dir / "eonet_curated_events_5000.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        valid = 0
        wildfire = 0
        reasons: Counter[str] = Counter()
        seen: set[str] = set()
        for event in payload.get("events", []):
            try:
                if event["id"] in seen:
                    raise ValueError("duplicate event id")
                seen.add(event["id"])
                wildfire += any(category.get("id") == "wildfires" for category in event.get("categories", []))
                if not event.get("geometry"):
                    raise ValueError("missing geometry")
                for geometry in event["geometry"]:
                    parse_timestamp(geometry["date"])
                    _validate_geojson_coordinates(geometry["coordinates"])
                valid += 1
            except (KeyError, ValueError) as exc:
                reasons[str(exc)] += 1
                if persist_rejections:
                    self._reject(path.name, event.get("id"), str(exc), event)
        return {"rows": len(payload.get("events", [])), "valid": valid, "rejected": len(payload.get("events", [])) - valid, "wildfire_events": wildfire, "reasons": dict(reasons)}

    def validate_geofences(self, *, persist_rejections: bool = False) -> dict[str, Any]:
        path = self.source_dir / "geofences_and_uav_depots.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        valid = 0
        reasons: Counter[str] = Counter()
        for zone in payload.get("protected_geofences", []):
            try:
                for lat, lon in zone["polygon"]:
                    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                        raise ValueError("invalid source [latitude, longitude]")
                if zone["polygon"][0] != zone["polygon"][-1]:
                    raise ValueError("polygon ring is not closed")
                valid += 1
            except (KeyError, ValueError, TypeError) as exc:
                reasons[str(exc)] += 1
                if persist_rejections:
                    self._reject(path.name, zone.get("zone_id"), str(exc), zone)
        return {"rows": len(payload.get("protected_geofences", [])), "valid": valid, "rejected": len(payload.get("protected_geofences", [])) - valid, "uav_depots_ignored_out_of_scope": len(payload.get("uav_depots", [])), "coordinate_order": "source [latitude,longitude], imported GeoJSON [longitude,latitude]", "reasons": dict(reasons)}

    def import_geofences(self) -> dict[str, Any]:
        payload = json.loads((self.source_dir / "geofences_and_uav_depots.json").read_text(encoding="utf-8"))
        service = ProtectedZoneService(self.database)
        existing_ids = {zone["id"] for zone in service.list()}
        imported, skipped, errors = [], [], []
        for raw in payload.get("protected_geofences", []):
            try:
                if raw["zone_id"] in existing_ids:
                    skipped.append(raw["zone_id"])
                    continue
                coordinates = [[lon, lat] for lat, lon in raw["polygon"]]
                category = "FOREST_RESERVE" if raw["category"] == "Forest" else "HOSPITAL"
                zone = ProtectedZoneInput(
                    id=raw["zone_id"], name=raw["name"], category=category,
                    geometry={"type": "Polygon", "coordinates": [coordinates]},
                    criticality=Severity(raw["priority"]), population_estimate=None,
                    source="supplied-geofences",
                )
                imported.append(service.create(zone))
                existing_ids.add(raw["zone_id"])
            except Exception as exc:
                errors.append({"id": raw.get("zone_id"), "error": str(exc)})
        return {
            "imported": len(imported),
            "skipped_existing": skipped,
            "errors": errors,
            "uav_depots_ignored_out_of_scope": len(payload.get("uav_depots", [])),
        }

    def _reject(self, source: str, source_key: str | None, reason: str, raw: Any) -> None:
        self.database.execute(
            "INSERT INTO import_rejections(source,source_key,reason,raw_json,created_at) VALUES (?,?,?,?,?)",
            (source, source_key, reason, json.dumps(raw), utc_now().isoformat()),
        )


def _validate_geojson_coordinates(value: Any) -> None:
    if isinstance(value, list) and len(value) >= 2 and all(isinstance(item, (int, float)) for item in value[:2]):
        lon, lat = value[:2]
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("invalid GeoJSON [longitude, latitude]")
        return
    if not isinstance(value, list):
        raise ValueError("invalid coordinate structure")
    for child in value:
        _validate_geojson_coordinates(child)

