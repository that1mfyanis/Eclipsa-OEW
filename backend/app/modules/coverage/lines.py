"""Lawnmower (boustrophedon) survey geometry in a local metric CRS.

Orientation θ is the survey-line course in degrees clockwise from north. The
target is rotated by (θ − 90°) about the local origin so lines become
horizontal (+x = course θ), lines are generated and clipped there, then rotated back.

Line placement for a component of height H (perpendicular to the lines):
* H ≤ swath: one line through the middle.
* otherwise n = ceil((H − swath) / spacing) + 1 lines from miny + swath/2 to
  maxy − swath/2, evenly spread, so the actual spacing is ≤ the configured spacing.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Polygon


@dataclass(frozen=True)
class Op:
    kind: str                     # SURVEY, TURN, TRANSIT
    a: tuple[float, float]        # metric start
    b: tuple[float, float]        # metric end
    line: int = -1
    component: int = -1
    path_length_m: float | None = None
    course_rad: float | None = None
    course_end_rad: float | None = None
    turn_direction: int | None = None

    @property
    def chord_m(self) -> float:
        return math.dist(self.a, self.b)

    @property
    def length_m(self) -> float:
        return self.path_length_m if self.path_length_m is not None else self.chord_m


def course_of(a, b) -> float:
    return math.atan2(b[0] - a[0], b[1] - a[1]) % (2 * math.pi)


def _rot(pt, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (pt[0] * c - pt[1] * s, pt[0] * s + pt[1] * c)


def line_positions(miny: float, maxy: float, swath: float, spacing: float) -> list[float]:
    h = maxy - miny
    if h <= swath:
        return [miny + h / 2]
    n = math.ceil((h - swath) / spacing - 1e-9) + 1
    step = (h - swath) / (n - 1)
    return [miny + swath / 2 + i * step for i in range(n)]


def _intervals(comp_rot: Polygon, y: float, min_len: float, ext: float) -> list[tuple[float, float]]:
    minx, _, maxx, _ = comp_rot.bounds
    inter = LineString([(minx - 1.0, y), (maxx + 1.0, y)]).intersection(comp_rot)
    parts = []
    for g in getattr(inter, "geoms", [inter]):
        if g.geom_type == "LineString" and g.length >= min_len:
            xs = [c[0] for c in g.coords]
            parts.append((min(xs) - ext, max(xs) + ext))
    parts.sort()
    merged: list[list[float]] = []
    for x0, x1 in parts:
        if merged and x0 <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], x1)
        else:
            merged.append([x0, x1])
    return [(a, b) for a, b in merged]


def plan_ops(target, orientation_deg: float, swath: float, spacing: float, ext: float, min_len: float,
             depot_xy: tuple[float, float], start_direction: int) -> tuple[list[Op], int]:
    """Return (ordered operations, number of survey lines) for one candidate."""
    comps = list(target.geoms) if isinstance(target, MultiPolygon) else [target]
    comps = sorted(comps, key=lambda c: (math.dist(depot_xy, (c.centroid.x, c.centroid.y)), c.bounds))
    rot = orientation_deg - 90.0
    heading = math.radians(orientation_deg)
    ops: list[Op] = []
    line_count = 0
    for ci, comp in enumerate(comps):
        cr = affinity.rotate(comp, rot, origin=(0, 0))
        _, miny, _, maxy = cr.bounds
        line_no = 0
        for y in line_positions(miny, maxy, swath, spacing):
            ivs = _intervals(cr, y, min_len, ext)
            if not ivs:
                continue
            fwd = line_no % 2 == 0
            seq = ivs if fwd else [(b, a) for a, b in reversed(ivs)]
            for x0, x1 in seq:
                a, b = _rot((x0, y), -rot), _rot((x1, y), -rot)
                ops.append(Op("SURVEY", a, b, line=line_count, component=ci,
                              course_rad=heading if fwd else (heading + math.pi) % (2 * math.pi)))
            line_no += 1
            line_count += 1
    if start_direction < 0:
        ops = [Op(o.kind, o.b, o.a, o.line, o.component,
                  course_rad=(o.course_rad + math.pi) % (2 * math.pi)) for o in reversed(ops)]
    out: list[Op] = []
    for prev, nxt in zip([None] + ops[:-1], ops):
        if prev is not None:
            e, s = prev.b, nxt.a
            if math.dist(e, s) > 1e-6:
                if prev.component == nxt.component and prev.line != nxt.line:
                    h = prev.course_rad
                    hv = (math.sin(h), math.cos(h))
                    o = (s[0] - e[0], s[1] - e[1])
                    cross = hv[0] * o[1] - hv[1] * o[0]
                    out.append(Op("TURN", e, s, path_length_m=math.pi * math.dist(e, s) / 2, course_rad=h,
                                  course_end_rad=nxt.course_rad, turn_direction=-1 if cross > 0 else 1))
                else:
                    out.append(Op("TRANSIT", e, s, course_rad=course_of(e, s)))
        out.append(nxt)
    return out, line_count
