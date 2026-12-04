from datetime import UTC, datetime

import pytest

from p2p3.schemas import WeatherClassification, WeatherRecord
from p2p3.terrain import OpenMeteoTerrainClient, slope_aspect
from p2p3.weather import OpenMeteoWeatherClient, interpolate_weather


def test_weather_parse_classification_cache_and_wind_conversion(service):
    calls = []

    def opener(url, timeout):
        calls.append(url)
        return {"hourly": {
            "time": ["2026-12-04T10:00"], "temperature_2m": [30], "relative_humidity_2m": [20],
            "precipitation": [0], "wind_speed_10m": [36], "wind_direction_10m": [270], "wind_gusts_10m": [50],
        }}

    client = OpenMeteoWeatherClient(service.database, "forecast", "archive", opener=opener)
    at = datetime(2026, 12, 4, 10, tzinfo=UTC)
    first = client.get(36.7, 4.3, at, WeatherClassification.FORECAST)
    second = client.get(36.7, 4.3, at, WeatherClassification.FORECAST)
    assert first == second
    assert len(calls) == 1
    assert first.wind_direction_to_deg == 90
    assert first.classification == WeatherClassification.FORECAST


def test_interpolation_refuses_mixed_provenance():
    at = datetime(2026, 12, 4, 10, tzinfo=UTC)
    records = [
        WeatherRecord(latitude=36.7, longitude=4.3, timestamp=at, wind_speed_kmh=10, source="a", classification="FORECAST"),
        WeatherRecord(latitude=36.8, longitude=4.3, timestamp=at, wind_speed_kmh=20, source="b", classification="SYNTHETIC"),
    ]
    with pytest.raises(ValueError, match="cannot be mixed"):
        interpolate_weather(records, 36.75, 4.3)


def test_slope_aspect_and_elevation_client(service):
    slope, aspect = slope_aspect([100] * 9, 90)
    assert slope == 0
    assert aspect is None

    def opener(url, timeout):
        # elevation increases eastward; downslope is west (270 degrees)
        return {"elevation": [90, 100, 110, 90, 100, 110, 90, 100, 110]}

    terrain = OpenMeteoTerrainClient(service.database, "elevation", opener=opener).get(36.7, 4.3)
    assert terrain.slope_deg > 0
    assert 260 < terrain.aspect_deg < 280

