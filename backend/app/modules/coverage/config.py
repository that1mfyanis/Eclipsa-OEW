"""M9 configuration. Geometry settings are explicit so buffering is deterministic."""

from __future__ import annotations

import hashlib
import json
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

MODEL_VERSION = "m9-coverage-0.1.0"


class CoverageConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    overlap_fraction: float = Field(default=0.20, ge=0, lt=1)       # 450 m swath -> 360 m max spacing
    orientations_deg: list[int] = Field(default_factory=lambda: list(range(0, 180, 15)))
    start_directions: list[int] = Field(default_factory=lambda: [1, -1])
    # survey lines are extended past the clipped boundary so strip ends cover oblique edges;
    # None = half the sensor swath. The extension is flown and counted as survey distance.
    line_extension_m: Optional[float] = Field(default=None, ge=0)
    buffer_cap_style: Literal["flat", "square", "round"] = "flat"
    buffer_join_style: Literal["mitre", "round", "bevel"] = "mitre"
    buffer_quad_segs: int = Field(default=8, ge=1)
    buffer_mitre_limit: float = Field(default=5.0, gt=0)
    min_piece_length_m: float = Field(default=1.0, ge=0)
    # Only floating-point noise is ignored when declaring full coverage (0.001 m² = 10 cm²).
    numeric_area_tolerance_m2: float = Field(default=1e-3, ge=0, le=1e-2)
    turn_model: Literal["semicircle_on_chord"] = "semicircle_on_chord"
    partial_planning: bool = True
    include_candidate_routes: bool = False

    def version(self) -> str:
        blob = json.dumps(self.model_dump(mode="json"), sort_keys=True).encode()
        return "m9cfg-" + hashlib.sha256(blob).hexdigest()[:12]
