from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from shapely.geometry import Point
from shapely.ops import unary_union

from ..contracts import clamp, iso
from ..geo import (
    area_km2,
    ellipse_wgs84,
    metric_distance_m,
    point_buffer,
    to_metric,
    metric_transformers,
)
from shapely.geometry import mapping


@dataclass(slots=True)
class Puff:
    release_minutes: float
    age_minutes: float
    centre_lon: float
    centre_lat: float
    downwind_signature_m: float
    sigma_m: float
    relative_mass: float
    geometry: Any


@dataclass(slots=True)
class WindContext:
    speed_kmh: float
    from_deg: float
    travel_bearing_deg: float
    source: str
    valid_at: datetime | None
    quality_flags: list[str]


def build_wind_context(
    *,
    wind_speed_kmh: float | None,
    wind_from_deg: float | None,
    source: str,
    valid_at: datetime | None,
    flags: list[str] | None = None,
) -> WindContext:
    if wind_speed_kmh is None or wind_from_deg is None:
        raise ValueError("Smoke transport requires both wind speed and wind direction FROM")
    return WindContext(
        speed_kmh=float(wind_speed_kmh),
        from_deg=float(wind_from_deg),
        travel_bearing_deg=(float(wind_from_deg) + 180.0) % 360.0,
        source=source,
        valid_at=valid_at,
        quality_flags=list(flags or []),
    )


def simulate_plumes(
    *,
    source_lon: float,
    source_lat: float,
    wind: WindContext,
    horizons_minutes: list[int],
    at: datetime,
    release_duration_minutes: int,
    release_interval_minutes: int,
    emission_rate_g_s: float | None,
    decay_half_life_hours: float = 6.0,
) -> list[dict[str, Any]]:
    speed_mps = wind.speed_kmh / 3.6
    results: list[dict[str, Any]] = []
    for horizon in horizons_minutes:
        puffs: list[Puff] = []
        # Continuous release from the recent active period through the horizon.
        release = -float(release_duration_minutes)
        while release <= horizon:
            age = float(horizon) - release
            if age > 0:
                age_hours = age / 60.0
                downwind_m = speed_mps * age * 60.0
                sigma_m = max(100.0, 120.0 * math.sqrt(age))
                major = max(200.0, 300.0 * math.sqrt(age))
                minor = max(80.0, 120.0 * math.sqrt(age))
                decay = 0.5 ** (age_hours / decay_half_life_hours)
                mass = (emission_rate_g_s or 1.0) * release_interval_minutes * 60.0 * decay
                geometry = ellipse_wgs84(
                    source_lon,
                    source_lat,
                    major,
                    minor,
                    wind.travel_bearing_deg,
                    offset_m=downwind_m,
                )
                centre = geometry.centroid
                puffs.append(
                    Puff(
                        release_minutes=release,
                        age_minutes=age,
                        centre_lon=centre.x,
                        centre_lat=centre.y,
                        downwind_signature_m=downwind_m,
                        sigma_m=sigma_m,
                        relative_mass=mass,
                        geometry=geometry,
                    )
                )
            release += release_interval_minutes
        if not puffs:
            continue
        source_buffer = point_buffer(Point(source_lon, source_lat), 500.0)
        plume = unary_union([source_buffer, *[puff.geometry for puff in puffs]])
        oldest = max(puffs, key=lambda puff: puff.age_minutes)
        raw_peak = max(
            (
                _puff_contribution(puff, puff.centre_lon, puff.centre_lat)
                for puff in puffs
            ),
            default=0.0,
        )
        results.append(
            {
                "horizon_minutes": horizon,
                "horizon_iso": iso(at + timedelta(minutes=horizon)),
                "geometry": mapping(plume),
                "plume_area_km2": round(area_km2(plume), 4),
                "puff_count": len(puffs),
                "oldest_smoke_age_minutes": round(oldest.age_minutes, 1),
                "downwind_extent_km": round(oldest.downwind_signature_m / 1000.0, 2),
                "travel_direction_deg": wind.travel_bearing_deg,
                "wind_from_deg": wind.from_deg,
                "wind_speed_kmh": wind.speed_kmh,
                "relative_peak_index": 1.0 if raw_peak > 0 else 0.0,
                "_puffs": puffs,
                "_raw_peak": raw_peak,
            }
        )
    return results


def relative_exposure_at(
    lon: float,
    lat: float,
    puffs: list[Puff],
    *,
    peak_reference: float,
) -> float:
    if not puffs or peak_reference <= 0:
        return 0.0
    value = sum(_puff_contribution(puff, lon, lat) for puff in puffs)
    return clamp(value / peak_reference)


def _puff_contribution(puff: Puff, lon: float, lat: float) -> float:
    distance = metric_distance_m(lon, lat, puff.centre_lon, puff.centre_lat)
    sigma = max(100.0, puff.sigma_m)
    return puff.relative_mass * math.exp(-(distance * distance) / (2 * sigma * sigma)) / (2 * math.pi * sigma * sigma)


def public_plumes(plumes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for plume in plumes:
        result.append({key: value for key, value in plume.items() if not key.startswith("_")})
    return result
