"""Route kinematics as a pure function of elapsed simulation time.

Each leg is flown at the constant average ground speed implied by the FINAL M8
evaluation (``length_m / duration_s``), so the simulated timeline reproduces the
M8 durations exactly. Geometry is evaluated in the incident's local AEQD frame
(the frame M9 planned in):

* straight legs (OUTBOUND, SURVEY, TRANSIT, RETURN): linear interpolation;
* TURN legs: semicircle on the chord, swept clockwise for ``turn_direction=+1``
  (course rotates by π·f), matching the M8 turn-duration model.

A leg without an M8 duration (e.g. no forward progress, missing weather) cannot
be flown in the model: the track ends there (``blocked_at_s``).
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass
from typing import Optional

from app.core.contracts import FeasibilityResult, MissionRoute, SegmentKind
from app.core.geo import LocalMetric


@dataclass(frozen=True)
class Leg:
    index: int
    kind: SegmentKind
    a: tuple[float, float]
    b: tuple[float, float]
    length_m: float
    duration_s: float
    t0: float
    d0: float                     # distance flown before this leg
    course_rad: float
    turn_direction: Optional[int]

    @property
    def speed_ms(self) -> float:
        return self.length_m / self.duration_s if self.duration_s > 0 else 0.0

    def at(self, f: float) -> tuple[float, float, float]:
        """(x, y, course) at fraction f in [0, 1]."""
        ax, ay = self.a
        bx, by = self.b
        if self.kind == SegmentKind.TURN and self.turn_direction:
            cx, cy = (ax + bx) / 2, (ay + by) / 2
            rx, ry = ax - cx, ay - cy
            th = -self.turn_direction * math.pi * f          # clockwise = negative math angle
            c, s = math.cos(th), math.sin(th)
            return (cx + rx * c - ry * s, cy + rx * s + ry * c,
                    (self.course_rad + self.turn_direction * math.pi * f) % (2 * math.pi))
        return ax + (bx - ax) * f, ay + (by - ay) * f, self.course_rad


class SimulationTrackError(ValueError):
    pass


class Track:
    def __init__(self, route: MissionRoute, feasibility: FeasibilityResult, lm: LocalMetric):
        evals = {e.index: e for e in feasibility.segments}
        self.legs: list[Leg] = []
        self.blocked_at_s: Optional[float] = None
        self.blocked_segment: Optional[int] = None
        self.blocked_reasons: list[str] = []
        t = d = 0.0
        for seg in route.segments:
            ev = evals.get(seg.index)
            if ev is None or ev.duration_s is None:
                self.blocked_at_s, self.blocked_segment = t, seg.index
                self.blocked_reasons = list(ev.reason_codes) if ev else ["SEGMENT_NOT_EVALUATED"]
                break
            a = lm.to_metric_xy(seg.start.lon, seg.start.lat)
            b = lm.to_metric_xy(seg.end.lon, seg.end.lat)
            course = ev.course_rad % (2 * math.pi)
            self.legs.append(Leg(seg.index, seg.kind, a, b, ev.length_m, ev.duration_s, t, d, course,
                                 seg.turn_direction))
            t += ev.duration_s
            d += ev.length_m
        self.total_s = t                      # duration of the flyable part
        self.total_m = d
        self.complete = self.blocked_at_s is None
        self._t0 = [lg.t0 for lg in self.legs]
        self.origin = self.legs[0].a if self.legs else (
            lm.to_metric_xy(route.segments[0].start.lon, route.segments[0].start.lat))

    def leg_at(self, t: float) -> Optional[tuple[Leg, float]]:
        """(leg, fraction) at time t; the last leg at f=1 when t >= total."""
        if not self.legs:
            return None
        if t >= self.total_s:
            return self.legs[-1], 1.0
        i = max(0, bisect.bisect_right(self._t0, t) - 1)
        lg = self.legs[i]
        f = (t - lg.t0) / lg.duration_s if lg.duration_s > 0 else 1.0
        return lg, min(1.0, max(0.0, f))

    def survey_legs_completed(self, t: float) -> int:
        return sum(1 for lg in self.legs if lg.kind == SegmentKind.SURVEY and lg.t0 + lg.duration_s <= t)

    def survey_legs(self) -> list[Leg]:
        return [lg for lg in self.legs if lg.kind == SegmentKind.SURVEY]
