from __future__ import annotations

import http.client
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, date, datetime, timedelta
from typing import Any, Callable

from .database import Database
from .schemas import WeatherClassification, WeatherRecord, ensure_utc, utc_now
from .spatial import haversine_m


HOURLY_VARIABLES = (
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "wind_direction_10m",
    "wind_gusts_10m",
)


class WeatherUnavailable(RuntimeError):
    pass


class OpenMeteoWeatherClient:
    def __init__(
        self,
        database: Database,
        forecast_url: str,
        archive_url: str,
        *,
        timeout_seconds: float = 15,
        cache_ttl_seconds: int = 3600,
        opener: Callable[[str, float], dict[str, Any]] | None = None,
    ):
        self.database = database
        self.forecast_url = forecast_url
        self.archive_url = archive_url
        self.timeout_seconds = timeout_seconds
        self.cache_ttl_seconds = cache_ttl_seconds
        self.opener = opener or self._open_json

    @staticmethod
    def _open_json(url: str, timeout: float) -> dict[str, Any]:
        request = urllib.request.Request(url, headers={"User-Agent": "Eclipsa-P2P3/0.1"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        # Audit 9: any network failure (reset, TLS, bad status line) is the source being unavailable, not a 500.
        except (OSError, http.client.HTTPException, json.JSONDecodeError) as exc:
            raise WeatherUnavailable(f"Open-Meteo request failed: {exc}") from exc

    def get(
        self,
        latitude: float,
        longitude: float,
        requested_at: datetime,
        classification: WeatherClassification,
    ) -> WeatherRecord:
        requested_at = ensure_utc(requested_at)
        if classification == WeatherClassification.SYNTHETIC:
            raise ValueError("Synthetic weather must be supplied explicitly, not fetched")
        key = self._cache_key(latitude, longitude, requested_at, classification)
        cached = self.database.one(
            "SELECT record_json FROM weather_cache WHERE cache_key=? AND expires_at>?",
            (key, utc_now().isoformat()),
        )
        if cached:
            return WeatherRecord.model_validate_json(cached["record_json"])

        url = self._build_url(latitude, longitude, requested_at, classification)
        payload = self.opener(url, self.timeout_seconds)
        record = self._parse(payload, latitude, longitude, requested_at, classification)
        now = utc_now()
        expires = now + timedelta(seconds=self.cache_ttl_seconds)
        with self.database.transaction() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO weather_cache
                   (cache_key,latitude,longitude,requested_at,classification,record_json,cached_at,expires_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (key, latitude, longitude, requested_at.isoformat(), classification, record.model_dump_json(), now.isoformat(), expires.isoformat()),
            )
        return record

    def _build_url(self, lat: float, lon: float, at: datetime, classification: WeatherClassification) -> str:
        params: dict[str, str] = {
            "latitude": str(lat),
            "longitude": str(lon),
            "timezone": "UTC",
            "wind_speed_unit": "kmh",
        }
        if classification == WeatherClassification.CURRENT_OBSERVATION:
            params["current"] = ",".join(HOURLY_VARIABLES)
            endpoint = self.forecast_url
        else:
            params["hourly"] = ",".join(HOURLY_VARIABLES)
            params["start_date"] = at.date().isoformat()
            params["end_date"] = at.date().isoformat()
            endpoint = self.archive_url if classification == WeatherClassification.HISTORICAL_REANALYSIS else self.forecast_url
        return f"{endpoint}?{urllib.parse.urlencode(params)}"

    @staticmethod
    def _parse(
        payload: dict[str, Any], lat: float, lon: float, requested_at: datetime, classification: WeatherClassification
    ) -> WeatherRecord:
        source = "open-meteo-forecast"
        if classification == WeatherClassification.HISTORICAL_REANALYSIS:
            source = "open-meteo-historical-reanalysis"
        if classification == WeatherClassification.CURRENT_OBSERVATION:
            source = "open-meteo-current-model"
            block = payload.get("current") or {}
            timestamp = _parse_api_time(block.get("time")) or requested_at
            values = block
        else:
            block = payload.get("hourly") or {}
            times = [_parse_api_time(value) for value in block.get("time", [])]
            valid = [(index, value) for index, value in enumerate(times) if value]
            if not valid:
                raise WeatherUnavailable("Open-Meteo response contains no hourly timestamps")
            index, timestamp = min(valid, key=lambda pair: abs((pair[1] - requested_at).total_seconds()))
            values = {name: _at(block.get(name), index) for name in HOURLY_VARIABLES}
        mapped = {
            "wind_speed_kmh": values.get("wind_speed_10m"),
            "wind_direction_from_deg": values.get("wind_direction_10m"),
            "wind_gusts_kmh": values.get("wind_gusts_10m"),
            "temperature_c": values.get("temperature_2m"),
            "relative_humidity_pct": values.get("relative_humidity_2m"),
            "precipitation_mm": values.get("precipitation"),
        }
        missing = [name for name, value in mapped.items() if value is None]
        return WeatherRecord(
            latitude=lat,
            longitude=lon,
            timestamp=timestamp,
            source=source,
            classification=classification,
            missing_fields=missing,
            **mapped,
        )

    @staticmethod
    def _cache_key(lat: float, lon: float, at: datetime, classification: WeatherClassification) -> str:
        rounded = at.replace(minute=0, second=0, microsecond=0).isoformat()
        return f"{lat:.5f}|{lon:.5f}|{rounded}|{classification}"


def _at(values: Any, index: int) -> Any:
    if not isinstance(values, list) or index >= len(values):
        return None
    return values[index]


def _parse_api_time(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)
    except ValueError:
        return None


def sampling_points(latitude: float, longitude: float, radius_km: float = 5.0) -> list[tuple[float, float]]:
    """Center plus eight ring samples, returned as (latitude, longitude)."""
    result = [(latitude, longitude)]
    angular = radius_km / 6371.0088
    lat1, lon1 = math.radians(latitude), math.radians(longitude)
    for bearing in range(0, 360, 45):
        b = math.radians(bearing)
        lat2 = math.asin(math.sin(lat1) * math.cos(angular) + math.cos(lat1) * math.sin(angular) * math.cos(b))
        lon2 = lon1 + math.atan2(math.sin(b) * math.sin(angular) * math.cos(lat1), math.cos(angular) - math.sin(lat1) * math.sin(lat2))
        result.append((math.degrees(lat2), ((math.degrees(lon2) + 180) % 360) - 180))
    return result


def interpolate_weather(records: list[WeatherRecord], latitude: float, longitude: float) -> WeatherRecord:
    if not records:
        raise ValueError("At least one weather record is required")
    classifications = {record.classification for record in records}
    if len(classifications) != 1:
        raise ValueError("Observed, historical, forecast, and synthetic weather cannot be mixed")
    exact = [record for record in records if haversine_m(longitude, latitude, record.longitude, record.latitude) < 1]
    if exact:
        return exact[0].model_copy(update={"latitude": latitude, "longitude": longitude})
    weights = [1 / max(1.0, haversine_m(longitude, latitude, record.longitude, record.latitude)) ** 2 for record in records]

    def average(name: str) -> float | None:
        pairs = [(getattr(record, name), weight) for record, weight in zip(records, weights) if getattr(record, name) is not None]
        return sum(value * weight for value, weight in pairs) / sum(weight for _, weight in pairs) if pairs else None

    directions = [(record.wind_direction_from_deg, weight) for record, weight in zip(records, weights) if record.wind_direction_from_deg is not None]
    direction = None
    if directions:
        x = sum(math.sin(math.radians(value)) * weight for value, weight in directions)
        y = sum(math.cos(math.radians(value)) * weight for value, weight in directions)
        direction = math.degrees(math.atan2(x, y)) % 360
    mapped = {
        "wind_speed_kmh": average("wind_speed_kmh"),
        "wind_direction_from_deg": direction,
        "wind_gusts_kmh": average("wind_gusts_kmh"),
        "temperature_c": average("temperature_c"),
        "relative_humidity_pct": average("relative_humidity_pct"),
        "precipitation_mm": average("precipitation_mm"),
    }
    return WeatherRecord(
        latitude=latitude,
        longitude=longitude,
        timestamp=min(records, key=lambda record: abs((record.timestamp - records[0].timestamp).total_seconds())).timestamp,
        source="IDW(" + ",".join(sorted({record.source for record in records})) + ")",
        classification=records[0].classification,
        missing_fields=[name for name, value in mapped.items() if value is None],
        **mapped,
    )

