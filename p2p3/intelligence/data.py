"""Dataset adapters for the intelligence modules.

The adapters read the existing canonical M0 exports (`data/clean`) and never
mutate raw files.  Missing datasets degrade gracefully to explicit quality
flags rather than fabricated zeros.
"""

from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from .contracts import parse_datetime


@dataclass(slots=True)
class Detection:
    detection_id: str
    lon: float
    lat: float
    acquired_at: datetime
    frp_mw: float | None
    confidence: str | None
    satellite: str | None
    sensor: str | None
    daynight: str | None
    quality_flags: list[str]

    @property
    def has_frp(self) -> bool:
        return self.frp_mw is not None and math.isfinite(self.frp_mw)


@dataclass(slots=True)
class WeatherSample:
    grid_id: str
    lon: float
    lat: float
    valid_at: datetime
    wind_speed_kmh: float | None
    wind_from_deg: float | None
    slope_deg: float | None
    dryness: float | None
    temperature_c: float | None = None
    relative_humidity_pct: float | None = None
    precipitation_mm: float | None = None
    source: str = "wind_and_terrain_grid"


@dataclass(slots=True)
class DataBundle:
    detections: list[Detection]
    weather: list[WeatherSample]
    depots: list[dict[str, Any]]
    quality_flags: list[str]
    sources: list[str]


class _CacheEntry:
    __slots__ = ("mtime", "value")

    def __init__(self, mtime: float, value: Any):
        self.mtime = mtime
        self.value = value


def _resolve(path: str | Path) -> Path:
    resolved = Path(path)
    if not resolved.is_absolute():
        resolved = Path.cwd() / resolved
    return resolved


def _float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def load_detections(path: str | Path) -> tuple[list[Detection], list[str]]:
    """Load canonical detections. Returns records and quality flags."""
    resolved = _resolve(path)
    if not resolved.exists():
        return [], [f"detections_dataset_missing:{path}"]
    rows: list[Detection] = []
    rejected = 0
    with resolved.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            acquired = parse_datetime(raw.get("acquired_at") or raw.get("acq_time"))
            lat = _float(raw.get("lat") if "lat" in raw else raw.get("latitude"))
            lon = _float(raw.get("lon") if "lon" in raw else raw.get("longitude"))
            if acquired is None or lat is None or lon is None:
                rejected += 1
                continue
            flags = raw.get("quality_flags") or ""
            rows.append(
                Detection(
                    detection_id=str(raw.get("id") or raw.get("detection_id") or f"ROW-{len(rows)}"),
                    lon=lon,
                    lat=lat,
                    acquired_at=acquired,
                    frp_mw=_float(raw.get("frp_mw")),
                    confidence=raw.get("confidence_level") or raw.get("confidence"),
                    satellite=raw.get("satellite"),
                    sensor=raw.get("sensor"),
                    daynight=raw.get("daynight"),
                    quality_flags=[item for item in flags.split(",") if item],
                )
            )
    flags: list[str] = []
    if rejected:
        flags.append(f"detections_rejected:{rejected}")
    if not rows:
        flags.append("detections_dataset_empty")
    return sorted(rows, key=lambda item: (item.acquired_at, item.detection_id)), flags


def load_weather(path: str | Path) -> tuple[list[WeatherSample], list[str]]:
    resolved = _resolve(path)
    if not resolved.exists():
        return [], [f"weather_dataset_missing:{path}"]
    rows: list[WeatherSample] = []
    rejected = 0
    with resolved.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            valid_at = parse_datetime(raw.get("valid_at") or raw.get("timestamp"))
            lat = _float(raw.get("lat") if "lat" in raw else raw.get("latitude"))
            lon = _float(raw.get("lon") if "lon" in raw else raw.get("longitude"))
            if valid_at is None or lat is None or lon is None:
                rejected += 1
                continue
            rows.append(
                WeatherSample(
                    grid_id=str(raw.get("grid_id") or f"WX-{len(rows)}"),
                    lon=lon,
                    lat=lat,
                    valid_at=valid_at,
                    wind_speed_kmh=_float(raw.get("wind_speed_kmh")),
                    wind_from_deg=_float(raw.get("wind_from_deg") or raw.get("wind_bearing_deg")),
                    slope_deg=_float(raw.get("slope_deg") or raw.get("terrain_slope_deg")),
                    dryness=_float(raw.get("dryness") or raw.get("fuel_dryness_index")),
                    temperature_c=_float(raw.get("temperature_c")),
                    relative_humidity_pct=_float(raw.get("relative_humidity_pct")),
                    precipitation_mm=_float(raw.get("precipitation_mm")),
                    source=str(raw.get("source") or "wind_and_terrain_grid"),
                )
            )
    flags = [f"weather_rejected:{rejected}"] if rejected else []
    if not rows:
        flags.append("weather_dataset_empty")
    return sorted(rows, key=lambda item: (item.valid_at, item.grid_id)), flags


def load_depots(path: str | Path) -> tuple[list[dict[str, Any]], list[str]]:
    resolved = _resolve(path)
    if not resolved.exists():
        return [], [f"depots_dataset_missing:{path}"]
    try:
        payload = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [], [f"depots_dataset_invalid:{exc}"]
    if isinstance(payload, dict):
        payload = payload.get("uav_depots") or payload.get("depots") or []
    if not isinstance(payload, list):
        return [], ["depots_dataset_invalid_shape"]
    return payload, []


class DatasetRepository:
    """Cached, read-only access to existing datasets.

    The cache is keyed by path modification time, so repeated assessment calls
    are cheap while manual dataset replacement is picked up automatically.
    """

    def __init__(
        self,
        *,
        detections_path: str | Path = "data/clean/detections.csv",
        weather_path: str | Path = "data/clean/weather.csv",
        depots_path: str | Path = "data/clean/depots.json",
    ):
        self.detections_path = detections_path
        self.weather_path = weather_path
        self.depots_path = depots_path
        self._cache: dict[str, _CacheEntry] = {}

    def _cached(self, key: str, path: str | Path, loader):
        resolved = _resolve(path)
        mtime = resolved.stat().st_mtime if resolved.exists() else -1.0
        entry = self._cache.get(key)
        if entry is None or entry.mtime != mtime:
            entry = _CacheEntry(mtime, loader(path))
            self._cache[key] = entry
        return entry.value

    def detections(self) -> tuple[list[Detection], list[str]]:
        return self._cached("detections", self.detections_path, load_detections)

    def weather(self) -> tuple[list[WeatherSample], list[str]]:
        return self._cached("weather", self.weather_path, load_weather)

    def depots(self) -> tuple[list[dict[str, Any]], list[str]]:
        return self._cached("depots", self.depots_path, load_depots)

    def bundle(self) -> DataBundle:
        detections, detection_flags = self.detections()
        weather, weather_flags = self.weather()
        depots, depot_flags = self.depots()
        sources = []
        for path in (self.detections_path, self.weather_path, self.depots_path):
            if _resolve(path).exists():
                sources.append(str(path))
        return DataBundle(
            detections=detections,
            weather=weather,
            depots=depots,
            quality_flags=detection_flags + weather_flags + depot_flags,
            sources=sources,
        )

    def nearest_weather(
        self,
        lon: float,
        lat: float,
        at: datetime | None,
        *,
        max_age_hours: float = 48.0,
    ) -> tuple[WeatherSample | None, list[str]]:
        samples, flags = self.weather()
        if not samples:
            return None, flags + ["weather_unavailable"]
        reference = at or samples[-1].valid_at
        candidates = [
            sample
            for sample in samples
            if abs((sample.valid_at - reference).total_seconds()) <= max_age_hours * 3600
        ]
        if not candidates:
            candidates = samples
            flags = flags + ["weather_time_window_expanded"]
        # Spatial distance dominates; time proximity breaks ties.  The grid is
        # coarse, so this is explicitly a nearest-sample lookup, not interpolation.
        best = min(
            candidates,
            key=lambda sample: (
                (sample.lon - lon) ** 2 * math.cos(math.radians(lat)) ** 2 + (sample.lat - lat) ** 2,
                abs((sample.valid_at - reference).total_seconds()),
            ),
        )
        distance_km = _haversine_km(best.lon, best.lat, lon, lat)
        if distance_km > 250:
            flags = flags + [f"weather_sample_distant:{distance_km:.0f}km"]
        return best, flags + [f"weather_nearest_distance_km:{distance_km:.1f}"]

    def weather_field(self, at: datetime | None = None) -> tuple[list[WeatherSample], list[str]]:
        return self.weather()


def _haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    radius = 6_371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def filter_detections(
    detections: Iterable[Detection],
    *,
    bbox: tuple[float, float, float, float] | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    max_records: int | None = None,
) -> list[Detection]:
    result: list[Detection] = []
    for detection in detections:
        if bbox:
            west, south, east, north = bbox
            if not (west <= detection.lon <= east and south <= detection.lat <= north):
                continue
        if start and detection.acquired_at < start:
            continue
        if end and detection.acquired_at > end:
            continue
        result.append(detection)
        if max_records and len(result) >= max_records:
            break
    return result
