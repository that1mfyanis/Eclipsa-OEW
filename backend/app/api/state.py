"""Process-wide read-only baseline state, loaded lazily once."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.core.contracts import Depot
from app.modules.baseline.loader import Baseline, load_baseline, load_synthetic_incidents
from app.modules.weather.sampler import GridWeather


@dataclass
class AppState:
    baseline: Baseline
    depots: list[Depot]
    weather: GridWeather
    incidents: dict[str, dict]


@lru_cache(maxsize=1)
def get_state() -> AppState:
    b = load_baseline()
    return AppState(baseline=b, depots=b.depots(),
                    weather=GridWeather(b.weather_rows(), manifest_sha256=b.manifest_sha256),
                    incidents=load_synthetic_incidents())
