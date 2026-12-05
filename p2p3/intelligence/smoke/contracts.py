from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from ...schemas import ensure_utc


class SmokeAssessmentRequest(BaseModel):
    at: datetime | None = None
    horizons_minutes: list[int] = Field(default_factory=lambda: [30, 60, 120, 180, 360])
    wind_speed_kmh: float | None = Field(default=None, ge=0, le=250)
    wind_direction_from_deg: float | None = Field(default=None, ge=0, lt=360)
    release_duration_minutes: int = Field(default=180, ge=15, le=720)
    release_interval_minutes: int = Field(default=15, ge=5, le=60)
    fuel_class: str | None = None
    emission_factor_pm25_g_per_kg: float | None = Field(default=None, gt=0, le=200)
    background_pm2_5_ugm3: float | None = Field(default=None, ge=0)
    background_pm10_ugm3: float | None = Field(default=None, ge=0)
    background_air_quality_source: str | None = None
    model_parameters: dict[str, Any] = Field(default_factory=dict)

    _at_utc = field_validator("at")(ensure_utc)

    @field_validator("horizons_minutes")
    @classmethod
    def horizons_sane(cls, value: list[int]) -> list[int]:
        cleaned = sorted({int(item) for item in value if 1 <= int(item) <= 1440})
        if not cleaned:
            raise ValueError("At least one horizon between 1 and 1440 minutes is required")
        return cleaned
