"""Temporal Intelligence request contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from ...schemas import ensure_utc


class DetectionInput(BaseModel):
    detection_id: str | None = None
    id: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    acquired_at: datetime
    frp_mw: float | None = None
    confidence: str | None = None
    satellite: str | None = None
    sensor: str | None = None
    daynight: str | None = None

    _acquired_utc = field_validator("acquired_at")(ensure_utc)

    def lon_value(self) -> float:
        value = self.longitude if self.longitude is not None else self.lon
        if value is None:
            raise ValueError("Detection requires longitude or lon")
        return float(value)

    def lat_value(self) -> float:
        value = self.latitude if self.latitude is not None else self.lat
        if value is None:
            raise ValueError("Detection requires latitude or lat")
        return float(value)


class TemporalRefreshRequest(BaseModel):
    incident_id: str | None = None
    as_of: datetime | None = None
    history_hours: float = Field(default=720, gt=0, le=8760)
    window_minutes: int = Field(default=60, ge=5, le=720)
    cluster_radius_m: float = Field(default=2000, gt=0, le=20000)
    min_cluster_points: int = Field(default=3, ge=1, le=500)
    pixel_radius_m: float = Field(default=300, gt=0, le=5000)
    detection_buffer_km: float = Field(default=15, ge=0, le=100)
    association_threshold: float = Field(default=0.35, ge=0, le=1)
    reactivation_gap_hours: float = Field(default=12, ge=1, le=168)
    detections: list[DetectionInput] | None = None
    model_parameters: dict[str, Any] = Field(default_factory=dict)

    _as_of_utc = field_validator("as_of")(ensure_utc)
