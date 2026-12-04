"""Minimal weather lookup used by M8 (not the full M4 service).

Method: nearest grid location by WGS84 geodesic distance, then that location's
latest sample with ``valid_at <= as_of`` (no future leakage). Distance and age
are always reported. Wind is converted to a vector once:

    FROM bearing θ (rad), speed s (m/s):  u_east = -s·sin θ,  v_north = -s·cos θ

The organizer grid is coarse (~100 km spacing) and does not state whether
values are observations or forecasts, so a sample applied at a query point is
classified ESTIMATED and flagged.
"""

from __future__ import annotations

import bisect
import math
from collections import defaultdict
from datetime import datetime
from typing import Callable, Optional

from app.core.contracts import DataClassification, Provenance, WeatherSnapshot
from app.core.geo import geodesic
from app.core.units import deg_to_rad, kmh_to_ms

WeatherProvider = Callable[[float, float, datetime], Optional[WeatherSnapshot]]

NOMINAL_STEP_S = 3600.0


def wind_vector(speed_ms: float, from_rad: float) -> tuple[float, float]:
    return -speed_ms * math.sin(from_rad), -speed_ms * math.cos(from_rad)


class GridWeather:
    def __init__(self, rows: list[dict], source: str = "m0-baseline-B:weather.parquet",
                 manifest_sha256: Optional[str] = None):
        self.source = source
        self.manifest_sha256 = manifest_sha256
        by_grid: dict[str, list[dict]] = defaultdict(list)
        self.locations: dict[str, tuple[float, float]] = {}
        for r in rows:
            by_grid[r["grid_id"]].append(r)
            self.locations.setdefault(r["grid_id"], (r["lon"], r["lat"]))
        self.series = {g: sorted(v, key=lambda r: r["valid_at"]) for g, v in by_grid.items()}
        self.times = {g: [r["valid_at"] for r in v] for g, v in self.series.items()}

    def nearest_grid(self, lon: float, lat: float) -> tuple[str, float]:
        best = min(((geodesic(lon, lat, glon, glat)[0], g) for g, (glon, glat) in self.locations.items()))
        return best[1], best[0]

    def sample(self, lon: float, lat: float, as_of: datetime) -> Optional[WeatherSnapshot]:
        if not self.locations:
            return None
        grid_id, dist = self.nearest_grid(lon, lat)
        i = bisect.bisect_right(self.times[grid_id], as_of) - 1
        if i < 0:
            return None  # no sample at or before as_of: never use a future value
        r = self.series[grid_id][i]
        speed = kmh_to_ms(r["wind_speed_kmh"])
        frm = deg_to_rad(r["wind_from_deg"])
        u, v = wind_vector(speed, frm)
        age = (as_of - r["valid_at"]).total_seconds()
        flags = ["WEATHER_NEAREST_GRID_SAMPLE", "WEATHER_SOURCE_OBS_OR_FORECAST_UNKNOWN",
                 "WEATHER_WIND_FROM_CONVENTION_ASSUMED", "GUST_OBSERVATION_UNAVAILABLE"]
        if age > NOMINAL_STEP_S:
            flags.append("WEATHER_HOURLY_GAP_AT_GRID")
        glon, glat = self.locations[grid_id]
        return WeatherSnapshot(
            grid_id=grid_id, grid_lon=glon, grid_lat=glat, query_lon=lon, query_lat=lat,
            valid_at=r["valid_at"], as_of=as_of, age_s=age, distance_m=dist,
            wind_speed_ms=speed, wind_from_rad=frm, u_ms=u, v_ms=v, gust_ms=None,
            source_wind_speed_kmh=r["wind_speed_kmh"], source_wind_from_deg=r["wind_from_deg"],
            data_classification=DataClassification.ESTIMATED,
            provenance=Provenance(source=self.source,
                                  detail={"row": (r.get("provenance") or {}).get("row"),
                                          "manifest_sha256": self.manifest_sha256}),
            quality_flags=flags,
        )

    __call__ = sample


def cached_provider(provider: WeatherProvider, decimals: int = 2) -> WeatherProvider:
    """Memoize lookups on a 10^-decimals degree lattice (0.01° ≈ 1 km, far below the
    ~100 km grid spacing). The snapshot keeps the first query point seen in its cell."""
    if getattr(provider, "_oew_cached", False):
        return provider
    cache: dict = {}

    def p(lon, lat, as_of):
        key = (round(lon, decimals), round(lat, decimals), as_of)
        if key not in cache:
            cache[key] = provider(lon, lat, as_of)
        return cache[key]
    p._oew_cached = True
    return p
