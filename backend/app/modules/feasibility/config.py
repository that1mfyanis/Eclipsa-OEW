"""M8 configuration. Every threshold here is a documented prototype choice,
not a certified limit. ``config_version`` is a content hash so results can be
traced to the exact parameters used."""

from __future__ import annotations

import hashlib
import json
from typing import ClassVar, Optional

from pydantic import BaseModel, ConfigDict, Field

MODEL_VERSION = "m8-feasibility-0.1.0"


class SyntheticEnergyModel(BaseModel):
    """Optional SYNTHETIC Wh model. Used only when every field is supplied.

    energy_Wh = power_W * duration_s / 3600 per segment kind.
    """

    model_config = ConfigDict(extra="forbid")
    capacity_wh: Optional[float] = Field(default=None, gt=0)
    initial_pct: Optional[float] = Field(default=None, ge=0, le=100)  # defaults to the battery_pct input
    reserve_pct: Optional[float] = Field(default=None, ge=0, le=100)
    power_w: dict[str, float] = Field(default_factory=dict)  # keys: SegmentKind values
    model_version: Optional[str] = None
    provenance: Optional[str] = None

    REQUIRED_KINDS: ClassVar[tuple[str, ...]] = ("OUTBOUND", "SURVEY", "TURN", "TRANSIT", "RETURN")

    def missing(self) -> list[str]:
        miss = [k for k in ("capacity_wh", "reserve_pct", "model_version", "provenance") if getattr(self, k) is None]
        miss += [f"power_w.{k}" for k in self.REQUIRED_KINDS if k not in self.power_w]
        return miss


class TerrainFlightConfig(BaseModel):
    """Terrain-following flight over a REAL DEM snapshot, with SYNTHETIC flight assumptions.

    The drone holds ``height_agl_m`` above the ground and may never exceed ``ceiling_amsl_m``
    (an operating ceiling: an airspace limit or an assumed aircraft limit; not a real
    specification of the fictional profile). Ground higher than ``ceiling - height_agl``
    is an obstacle. Climbs and descents are limited by the vertical rates and add time.
    """

    model_config = ConfigDict(extra="forbid")
    snapshot_id: str = Field(description="terrain snapshot id (POST /api/v1/terrain/snapshots)")
    ceiling_amsl_m: float = Field(gt=0, description="SYNTHETIC operating ceiling, metres above sea level")
    height_agl_m: float = Field(default=120.0, gt=0, le=1000, description="SYNTHETIC terrain-following height")
    max_climb_rate_ms: float = Field(default=3.0, gt=0, description="SYNTHETIC")
    max_descent_rate_ms: float = Field(default=4.0, gt=0, description="SYNTHETIC")
    lateral_margin_m: float = Field(default=100.0, ge=0, le=5000, description="planning clearance around obstacles")
    sample_spacing_m: float = Field(default=100.0, ge=10, le=1000, description="terrain profile sampling step")


class FeasibilityConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # weather usability (prototype choices; grid spacing is ~100 km, samples hourly)
    max_weather_age_s: float = Field(default=3 * 3600.0, gt=0)
    max_weather_distance_m: float = Field(default=75_000.0, gt=0)
    # gust: the baseline has no gust observations and no gust limit
    require_gust_check: bool = False
    # survey geometry for the preliminary estimate (M9 will build the real route)
    survey_overlap_fraction: float = Field(default=0.20, ge=0, lt=1)
    turn_samples: int = Field(default=12, ge=2)
    # route continuity tolerance
    continuity_tolerance_m: float = Field(default=1.0, gt=0)
    energy_model: Optional[SyntheticEnergyModel] = None
    # obstacles (optional; off by default so existing results are unchanged)
    terrain: Optional[TerrainFlightConfig] = None
    geofences_as_keep_out: bool = Field(
        default=False, description="ASSUMPTION: treat the organizer protected geofences as no-fly zones")

    def obstacles_active(self) -> bool:
        return self.terrain is not None or self.geofences_as_keep_out

    def without_obstacles(self) -> "FeasibilityConfig":
        return self.model_copy(update={"terrain": None, "geofences_as_keep_out": False})

    def version(self) -> str:
        d = self.model_dump(mode="json")
        if d["terrain"] is None:
            d.pop("terrain")            # unchanged hash for configs without obstacles
        if not d["geofences_as_keep_out"]:
            d.pop("geofences_as_keep_out")
        blob = json.dumps(d, sort_keys=True).encode()
        return "m8cfg-" + hashlib.sha256(blob).hexdigest()[:12]


class AdverseWeatherConfig(BaseModel):
    """Configured unfavourable conditions for robustness comparison (prototype values)."""

    model_config = ConfigDict(extra="forbid")
    wind_speed_multiplier: float = Field(default=1.5, ge=0)
    wind_speed_add_ms: float = Field(default=0.0)
    wind_bearing_shift_rad: float = 0.0
    gust_ms: Optional[float] = Field(default=None, ge=0)
    label: str = "adverse-wind-x1.5"
