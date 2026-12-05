from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from ...schemas import ensure_utc


DEFAULT_BBOX = [2.0, 35.6, 7.0, 37.2]


class RiskWeights(BaseModel):
    weather_danger: float = Field(default=0.30, ge=0, le=1)
    vegetation_dryness: float = Field(default=0.20, ge=0, le=1)
    historical_recurrence: float = Field(default=0.20, ge=0, le=1)
    fuel_availability: float = Field(default=0.15, ge=0, le=1)
    human_activity: float = Field(default=0.10, ge=0, le=1)
    terrain_susceptibility: float = Field(default=0.05, ge=0, le=1)


class RiskAssessmentRequest(BaseModel):
    bbox: list[float] = Field(default_factory=lambda: list(DEFAULT_BBOX), min_length=4, max_length=4)
    cell_size_m: float = Field(default=5000, ge=500, le=20000)
    as_of: datetime | None = None
    horizon_hours: int = Field(default=24, ge=1, le=72)
    max_cells: int = Field(default=4000, ge=1, le=10000)
    weights: RiskWeights = Field(default_factory=RiskWeights)
    include_historical_recurrence: bool = True
    model_parameters: dict[str, Any] = Field(default_factory=dict)

    _as_of_utc = field_validator("as_of")(ensure_utc)

    @model_validator(mode="after")
    def valid_bbox(self) -> "RiskAssessmentRequest":
        west, south, east, north = self.bbox
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
            raise ValueError("bbox must be [west, south, east, north] with west < east and south < north")
        return self


class ScenarioRequest(BaseModel):
    assessment_id: str | None = None
    horizons_minutes: list[int] = Field(default_factory=lambda: [60, 180, 360])
    default_fuel: str | None = None
    dryness_index: float | None = Field(default=None, ge=0, le=1)
    model_parameters: dict[str, Any] = Field(default_factory=dict)
