from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from ...schemas import ensure_utc


class SeveritySectorInput(BaseModel):
    sector_id: str | None = None
    geometry: dict[str, Any]
    dnbr: float = Field(ge=-2, le=2)
    nbr_pre_fire: float | None = None
    nbr_post_fire: float | None = None
    source: str = "imported-dnbr"
    quality_flags: list[str] = Field(default_factory=list)


class RecoveryAssessmentRequest(BaseModel):
    data_mode: Literal["SYNTHETIC_DEMONSTRATION", "IMPORTED_DNBR"] = "SYNTHETIC_DEMONSTRATION"
    sectors: list[SeveritySectorInput] = Field(default_factory=list)
    sector_size_m: float = Field(default=750, ge=100, le=5000)
    pre_fire_date: date | None = None
    post_fire_date: date | None = None
    seed: int = 42
    include_vegetation: bool = True
    model_parameters: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def imported_sectors_required(self) -> "RecoveryAssessmentRequest":
        if self.data_mode == "IMPORTED_DNBR" and not self.sectors:
            raise ValueError(
                "IMPORTED_DNBR mode requires at least one sector with explicit dNBR values; "
                "synthetic severity cannot stand in for imported imagery."
            )
        return self


class VegetationObservationInput(BaseModel):
    sector_id: str | None = None
    observed_at: datetime
    ndvi: float = Field(ge=-1, le=1)
    nbr: float | None = Field(default=None, ge=-2, le=2)
    ndmi: float | None = Field(default=None, ge=-2, le=2)
    reference_ndvi: float | None = Field(default=None, ge=-1, le=1)
    source: str = "imported-observation"
    synthetic: bool = False

    _observed_utc = field_validator("observed_at")(ensure_utc)


class VegetationRecoveryRequest(BaseModel):
    pre_fire: VegetationObservationInput
    post_fire: VegetationObservationInput
    observations: list[VegetationObservationInput] = Field(default_factory=list)
    reference_area_note: str | None = None


class BaseInput(BaseModel):
    id: str
    name: str
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    type: str = "FIRE_STATION"
    resources: int | None = Field(default=None, ge=0)
    effective_speed_kmh: float = Field(default=50, gt=0, le=160)
    note: str | None = None


class CoverageRequest(BaseModel):
    incident_id: str | None = None
    bases: list[BaseInput] | None = None
    response_minutes: list[int] = Field(default_factory=lambda: [15, 30, 60])
    target_minutes: int = Field(default=30, ge=5, le=180)
    risk_assessment_id: str | None = None
    model_parameters: dict[str, Any] = Field(default_factory=dict)


class ResourceOptimizationRequest(BaseModel):
    risk_assessment_id: str | None = None
    bases: list[BaseInput] | None = None
    budget: int = Field(default=3, ge=0, le=20)
    target_minutes: int = Field(default=30, ge=5, le=180)
    candidate_high_risk_cells: int = Field(default=30, ge=1, le=200)
    include_existing_bases_as_candidates: bool = False
    model_parameters: dict[str, Any] = Field(default_factory=dict)
