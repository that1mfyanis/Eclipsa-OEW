"""Wind-triangle ground speed (simplified, simulation only).

Conventions: course c is radians clockwise from true north; desired unit direction
d = (sin c, cos c) in (east, north). Wind vector w = (u, v) is where the air moves
TO. Along-track component a = w·d; signed crosswind x = u·cos c − v·sin c.

    forward ground speed = sqrt(TAS² − x²) + a

The aircraft crabs into the crosswind so the ground track stays on course.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class GroundSpeed:
    ground_speed_ms: Optional[float]
    along_ms: float
    cross_ms: float
    reason: Optional[str]  # None when valid


def ground_speed(tas_ms: float, course_rad: float, u_ms: float, v_ms: float) -> GroundSpeed:
    s, c = math.sin(course_rad), math.cos(course_rad)
    along = u_ms * s + v_ms * c
    cross = u_ms * c - v_ms * s
    if abs(cross) >= tas_ms:
        return GroundSpeed(None, along, cross, "CROSSWIND_EXCEEDS_AIRSPEED")
    gs = math.sqrt(tas_ms * tas_ms - cross * cross) + along
    if gs <= 0:
        return GroundSpeed(None, along, cross, "NO_FORWARD_PROGRESS")
    return GroundSpeed(gs, along, cross, None)


def turn_duration(tas_ms: float, length_m: float, course_start: float, course_end: float,
                  direction: int, u_ms: float, v_ms: float, samples: int) -> tuple[Optional[float], Optional[str], float]:
    """Integrate a constant-radius turn by splitting it into equal-length pieces
    whose headings sweep from ``course_start`` to ``course_end`` in ``direction``.
    Returns (duration_s, reason, minimum ground speed)."""
    sweep = (course_end - course_start) % (2 * math.pi)
    if direction < 0:
        sweep = sweep - 2 * math.pi if sweep else 0.0
    if length_m == 0:
        return 0.0, None, tas_ms
    piece = length_m / samples
    total, gmin = 0.0, math.inf
    for k in range(samples):
        h = course_start + sweep * (k + 0.5) / samples
        g = ground_speed(tas_ms, h, u_ms, v_ms)
        if g.reason:
            return None, g.reason, 0.0
        gmin = min(gmin, g.ground_speed_ms)
        total += piece / g.ground_speed_ms
    return total, None, gmin
