"""Weather-provider wrappers for synthetic perturbations (adverse scenarios, overrides)."""

from __future__ import annotations

from typing import Optional

from app.core.contracts import DataClassification
from app.core.units import normalize_rad
from app.modules.weather.sampler import wind_vector


def perturbed_provider(base_provider, speed_multiplier: float = 1.0, speed_add_ms: float = 0.0,
                       bearing_shift_rad: float = 0.0, gust_ms: Optional[float] = None, label: str = "synthetic"):
    def provider(lon, lat, as_of):
        s = base_provider(lon, lat, as_of)
        if s is None:
            return None
        speed = max(0.0, s.wind_speed_ms * speed_multiplier + speed_add_ms)
        frm = normalize_rad(s.wind_from_rad + bearing_shift_rad)
        u, v = wind_vector(speed, frm)
        return s.model_copy(update={
            "wind_speed_ms": speed, "wind_from_rad": frm, "u_ms": u, "v_ms": v,
            "gust_ms": gust_ms if gust_ms is not None else s.gust_ms,
            "data_classification": DataClassification.SYNTHETIC,
            "quality_flags": s.quality_flags + [f"SYNTHETIC_WEATHER_PERTURBATION:{label}"],
        })
    return provider
