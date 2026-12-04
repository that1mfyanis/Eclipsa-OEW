"""M22 configuration. Every value is a planning or search parameter recorded in each assessment,
not a safety distance or a certified limit. ``version()`` is a content hash."""

from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import Field, model_validator

from app.core.contracts import Model
from app.modules.feasibility.config import FeasibilityConfig

P2_STEP_MINUTES = 10      # P2 SpreadSettings.step_minutes (p2p3/config.py); forecast horizons are multiples of it


class StagingConfig(Model):
    max_candidates: int = Field(default=4, ge=1, le=20)
    search_ring_m: float = Field(default=5000.0, gt=0, description="how far beyond the exclusion area to look")
    sectors: int = Field(default=8, ge=1, le=36, description="angular sectors used to spread candidates")


class MedicalResponseConfig(Model):
    search_radius_m: float = Field(default=30_000.0, gt=0, le=150_000,
                                   description="hospital search distance from the current perimeter")
    exclusion_buffer_m: float = Field(default=0.0, ge=0,
                                      description="modeled exclusion area = observed perimeter + this buffer "
                                                  "(0 = perimeter only; no safety distance is assumed)")
    forecast_horizon_minutes: int = Field(default=120, ge=P2_STEP_MINUTES, le=360)
    lead_time_margin_s: float = Field(default=0.0, ge=0,
                                      description="the fire must be forecast to arrive at least this long after "
                                                  "the ambulance has left a segment")
    road_impact_policy: Literal["CONSERVATIVE"] = "CONSERVATIVE"
    max_route_alternatives: int = Field(default=3, ge=1, le=5)
    max_hospitals_routed: int = Field(default=10, ge=1, le=50,
                                      description="nearest discovered facilities that are routed (performance bound)")
    max_snap_distance_m: float = Field(default=250.0, gt=0,
                                       description="largest distance accepted when snapping a point to a road node")
    closure_match_tolerance_m: float = Field(default=5.0, gt=0,
                                             description="geometric match of provider route pieces to closed segments")
    max_input_age_s: float = Field(default_factory=lambda: FeasibilityConfig.model_fields["max_weather_age_s"].default,
                                   gt=0, description="older forecast inputs are STALE (default: M8's weather age)")
    facility_status_max_age_s: float = Field(default=86_400.0, gt=0,
                                             description="a facility status verified longer ago than this is STALE "
                                                         "and no longer counts as verified (planning parameter)")
    staging: StagingConfig = Field(default_factory=StagingConfig)

    @model_validator(mode="after")
    def _horizon(self):
        if self.forecast_horizon_minutes % P2_STEP_MINUTES:
            raise ValueError(f"forecast_horizon_minutes must be a multiple of {P2_STEP_MINUTES} (P2 time step)")
        return self

    def version(self) -> str:
        return hashlib.sha256(json.dumps(self.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()[:16]

    def policy(self) -> dict:
        return {
            "name": self.road_impact_policy,
            "rules": [
                "a segment the predicted fire may reach before the ambulance has left it (plus the lead-time margin) "
                "is a FORECAST_CONFLICT; the route is never positively recommended",
                "an uncertainty-envelope-only reach, or a segment reached after the forecast horizon, is "
                "FORECAST_UNCERTAIN",
                "segments inside the observed perimeter or the modeled exclusion area block the route",
                "confirmed closures and damage come only from a verified source or an explicit SYNTHETIC event",
                "forecast exposure is never converted into a closure or a damage claim",
            ],
            "lead_time_margin_s": self.lead_time_margin_s,
            "exclusion_buffer_m": self.exclusion_buffer_m,
            "forecast_horizon_minutes": self.forecast_horizon_minutes,
        }
