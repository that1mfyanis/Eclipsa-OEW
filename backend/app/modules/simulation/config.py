"""M10 configuration. Simulation time is independent of wall-clock time:
``dt_s`` fixes the deterministic step; ``speed`` and ``tick_wall_s`` only pace the
optional real-time runner and never change results."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

MODEL_VERSION = "m10-simulation-0.1.0"


class SimulationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dt_s: float = Field(default=1.0, gt=0, le=60)                  # fixed simulation step
    telemetry_interval_s: float = Field(default=10.0, gt=0)         # periodic snapshot (rounded to whole steps)
    speed: float = Field(default=1.0, gt=0, le=1e6)                 # sim seconds per wall second (runner only)
    tick_wall_s: float = Field(default=0.05, ge=0.01, le=1.0)       # runner wall period per tick
    allow_non_feasible: bool = False   # explicit what-if: simulate a non-FEASIBLE mission to its modeled failure
    start_time: Optional[datetime] = None   # default: the route's as_of (logical time)
    max_steps: int = Field(default=500_000, ge=1)

    @model_validator(mode="after")
    def _interval(self):
        if self.telemetry_interval_s < self.dt_s:
            raise ValueError("telemetry_interval_s must be >= dt_s")
        return self

    @property
    def interval_steps(self) -> int:
        return max(1, round(self.telemetry_interval_s / self.dt_s))

    @property
    def steps_per_tick(self) -> int:
        """Fixed steps advanced per real-time runner tick (at least one)."""
        return max(1, round(self.speed * self.tick_wall_s / self.dt_s))

    @property
    def tick_period_s(self) -> float:
        """Wall seconds between runner ticks so that sim time / wall time == speed."""
        return self.steps_per_tick * self.dt_s / self.speed

    def version(self) -> str:
        # pacing fields do not influence results and are excluded
        blob = json.dumps(self.model_dump(mode="json", exclude={"speed", "tick_wall_s"}), sort_keys=True).encode()
        return "m10cfg-" + hashlib.sha256(blob).hexdigest()[:12]
