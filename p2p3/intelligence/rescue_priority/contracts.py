from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from ...schemas import ensure_utc


class PriorityWeights(BaseModel):
    human_life_risk: float = Field(default=0.30, ge=0, le=1)
    time_urgency: float = Field(default=0.25, ge=0, le=1)
    incident_evolution: float = Field(default=0.15, ge=0, le=1)
    smoke_health_exposure: float = Field(default=0.10, ge=0, le=1)
    critical_infrastructure: float = Field(default=0.10, ge=0, le=1)
    material_exposure: float = Field(default=0.05, ge=0, le=1)
    environmental_importance: float = Field(default=0.05, ge=0, le=1)

    @model_validator(mode="after")
    def at_least_one_weight(self) -> "PriorityWeights":
        if sum(self.model_dump().values()) <= 0:
            raise ValueError("At least one priority weight must be greater than zero")
        return self


class ResourceInput(BaseModel):
    resource_id: str
    resource_type: str
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    available: bool = True
    readiness: float = Field(default=0.8, ge=0, le=1)
    operational_capacity: int = Field(default=1, ge=0, le=100)
    current_assignment: str | None = None
    estimated_release_time: datetime | None = None
    speed_kmh: float = Field(default=50, gt=0, le=200)
    capabilities: list[str] = Field(default_factory=list)
    notes: str | None = None
    synthetic: bool = False

    _release_utc = field_validator("estimated_release_time")(ensure_utc)


class OperatorObservation(BaseModel):
    incident_id: str
    verified_trapped_people: int | None = Field(default=None, ge=0, le=100_000)
    verified_evacuation_route_unavailable: bool | None = None
    notes: str | None = None


class PriorityEvaluateRequest(BaseModel):
    incident_ids: list[str] | None = None
    at: datetime | None = None
    weights: PriorityWeights = Field(default_factory=PriorityWeights)
    operator_observations: list[OperatorObservation] = Field(default_factory=list)
    include_smoke: bool = True
    include_temporal_refresh: bool = False
    model_parameters: dict[str, Any] = Field(default_factory=dict)

    _at_utc = field_validator("at")(ensure_utc)


class ResourceOptimizeRequest(BaseModel):
    evaluate_id: str | None = None
    inventory: list[ResourceInput] | None = None
    reserve_fraction: float = Field(default=0.20, ge=0, le=0.90)
    target_minutes: int = Field(default=30, ge=5, le=180)
    auto_evaluate: bool = True
    model_parameters: dict[str, Any] = Field(default_factory=dict)


class ResourceSimulateRequest(BaseModel):
    evaluate_id: str | None = None
    inventory: list[ResourceInput] | None = None
    unavailable_resource_ids: list[str] = Field(default_factory=list)
    additional_resources: list[ResourceInput] = Field(default_factory=list)
    reserve_fraction: float = Field(default=0.20, ge=0, le=0.90)
    target_minutes: int = Field(default=30, ge=5, le=180)
    auto_evaluate: bool = True
    model_parameters: dict[str, Any] = Field(default_factory=dict)


class OperatorReviewRequest(BaseModel):
    evaluate_id: str
    decision: Literal["ACCEPT", "MODIFY", "REJECT"]
    operator: str = Field(min_length=1, max_length=120)
    justification: str = Field(min_length=10, max_length=4000)
    overrides: list[dict[str, Any]] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=2000)
