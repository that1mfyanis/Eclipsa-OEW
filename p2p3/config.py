from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def _env(name: str, default: str) -> str:
    return os.getenv(f"P2P3_{name}", default)


@dataclass(slots=True)
class AlertThresholds:
    frp_increase_ratio: float = 0.50
    footprint_increase_ratio: float = 0.35
    spread_rate_increase_ratio: float = 0.40
    eti_drop_minutes: int = 30
    dangerous_wind_kmh: float = 40.0
    cooldown_seconds: int = 1800
    warning_score: float = 25.0
    high_score: float = 50.0
    critical_score: float = 75.0


@dataclass(slots=True)
class ScoreWeights:
    frp_increase: float = 20.0
    footprint_expansion: float = 15.0
    spread_rate: float = 10.0
    eti: float = 30.0
    population_exposure: float = 10.0
    zone_criticality: float = 10.0
    dangerous_weather: float = 5.0


@dataclass(slots=True)
class SpreadSettings:
    cell_size_m: int = 100
    step_minutes: int = 10
    max_horizon_minutes: int = 360
    base_ros_m_min: dict[str, float] = field(default_factory=lambda: {
        "FOREST": 1.5,
        "SHRUBLAND": 2.2,
        "GRASSLAND": 3.2,
        "CROPLAND": 1.8,
        "BUILT_UP": 0.25,
        "BARE_LAND": 0.15,
        "UNKNOWN": 1.0,
        "WATER": 0.0,
    })
    scenario_multipliers: dict[str, float] = field(default_factory=lambda: {
        "OPTIMISTIC": 0.70,
        "BASELINE": 1.0,
        "PESSIMISTIC": 1.35,
    })
    wind_coefficient: float = 0.045
    slope_coefficient: float = 0.035
    minimum_ros_m_min: float = 0.05


@dataclass(slots=True)
class Settings:
    database_path: Path = Path("var/p2p3.sqlite3")
    log_level: str = "INFO"
    http_timeout_seconds: float = 15.0
    weather_cache_ttl_seconds: int = 3600
    open_meteo_forecast_url: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_archive_url: str = "https://archive-api.open-meteo.com/v1/archive"
    open_meteo_elevation_url: str = "https://api.open-meteo.com/v1/elevation"
    overpass_url: str = "https://overpass-api.de/api/interpreter"
    worldcover_enabled: bool = False
    worldcover_cache_dir: Path = Path("var/worldcover")
    detections_path: Path = Path("data/clean/detections.csv")
    weather_dataset_path: Path = Path("data/clean/weather.csv")
    depots_path: Path = Path("data/clean/depots.json")
    alerts: AlertThresholds = field(default_factory=AlertThresholds)
    weights: ScoreWeights = field(default_factory=ScoreWeights)
    spread: SpreadSettings = field(default_factory=SpreadSettings)

    @classmethod
    def from_env(cls) -> "Settings":
        spread = SpreadSettings(
            cell_size_m=int(_env("SIMULATION_CELL_SIZE_M", "100")),
            step_minutes=int(_env("SIMULATION_STEP_MINUTES", "10")),
        )
        alerts = AlertThresholds(cooldown_seconds=int(_env("ALERT_COOLDOWN_SECONDS", "1800")))
        return cls(
            database_path=Path(_env("DATABASE_PATH", "var/p2p3.sqlite3")),
            log_level=_env("LOG_LEVEL", "INFO"),
            http_timeout_seconds=float(_env("HTTP_TIMEOUT_SECONDS", "15")),
            weather_cache_ttl_seconds=int(_env("WEATHER_CACHE_TTL_SECONDS", "3600")),
            open_meteo_forecast_url=_env("OPEN_METEO_FORECAST_URL", "https://api.open-meteo.com/v1/forecast"),
            open_meteo_archive_url=_env("OPEN_METEO_ARCHIVE_URL", "https://archive-api.open-meteo.com/v1/archive"),
            open_meteo_elevation_url=_env("OPEN_METEO_ELEVATION_URL", "https://api.open-meteo.com/v1/elevation"),
            overpass_url=_env("OVERPASS_URL", "https://overpass-api.de/api/interpreter"),
            worldcover_enabled=_env("WORLDCOVER_ENABLED", "false").lower() in {"1", "true", "yes"},
            worldcover_cache_dir=Path(_env("WORLDCOVER_CACHE_DIR", "var/worldcover")),
            detections_path=Path(_env("DETECTIONS_PATH", "data/clean/detections.csv")),
            weather_dataset_path=Path(_env("WEATHER_DATASET_PATH", "data/clean/weather.csv")),
            depots_path=Path(_env("DEPOTS_PATH", "data/clean/depots.json")),
            alerts=alerts,
            spread=spread,
        )

    def public_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["database_path"] = str(self.database_path)
        value["worldcover_cache_dir"] = str(self.worldcover_cache_dir)
        value["detections_path"] = str(self.detections_path)
        value["weather_dataset_path"] = str(self.weather_dataset_path)
        value["depots_path"] = str(self.depots_path)
        return value

    def update_runtime(self, patch: dict[str, Any]) -> None:
        for section_name in ("alerts", "weights", "spread"):
            if section_name not in patch:
                continue
            section = getattr(self, section_name)
            for key, value in patch[section_name].items():
                if not hasattr(section, key):
                    raise ValueError(f"Unknown configuration key: {section_name}.{key}")
                setattr(section, key, value)

    def configuration_json(self) -> str:
        return json.dumps(self.public_dict(), sort_keys=True)

