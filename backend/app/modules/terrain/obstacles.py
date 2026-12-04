"""Obstacles for M8/M9: real terrain (DEM snapshot) and, optionally, geofences as keep-out.

Terrain-following model (SYNTHETIC assumptions in ``TerrainFlightConfig``): the drone
holds ``height_agl`` above the ground, so its altitude is ``ground + height_agl`` and
it may never exceed ``ceiling``. Ground above ``ceiling - height_agl`` is an obstacle.

* M8 samples every route segment (turn arcs included) every ``sample_spacing_m``:
  ground above the threshold is the hard violation ``TERRAIN_ABOVE_CEILING``; a sample
  without elevation (outside the snapshot, missing node) is ``TERRAIN_DATA_UNAVAILABLE``
  (unknown). Each interval takes at least its horizontal time and at least the time
  the vertical rate limits need; take-off climb and landing descent are added.
* M9 plans around a *keep-out polygon*: for every DEM node above the threshold (or
  without data) the square of half-width one grid step around it. Outside that polygon
  every bilinear neighbourhood is below the threshold, so a route that avoids it passes
  the M8 profile check. Geofences, when enabled, are added as given.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Optional

import shapely
from shapely.geometry import LineString, Point, box, shape

from app.core.geo import LocalMetric, geodesic

from .dem import TerrainSnapshot

SNAPSHOTS: dict[str, TerrainSnapshot] = {}
GEOFENCES: list[dict] = []          # [{"zone_id", "name", "priority", "geometry"}]; loaded from the baseline


def geofences() -> list[dict]:
    """The organizer geofences (baseline ``zones.geojson``), loaded once. They are protected
    zones for early warning; treating them as no-fly zones is an explicit assumption."""
    if not GEOFENCES:
        from app.modules.baseline.loader import load_baseline
        for f in load_baseline().zones()["features"]:
            p = f.get("properties") or {}
            GEOFENCES.append({"zone_id": p.get("id") or f.get("id"), "name": p.get("name"),
                              "priority": p.get("priority"), "category": p.get("category"),
                              "geometry": f["geometry"]})
    return GEOFENCES


def register(snap: TerrainSnapshot) -> None:
    SNAPSHOTS[snap.snapshot_id] = snap
    _model.cache_clear()


def set_geofences(features: list[dict]) -> None:
    GEOFENCES[:] = features
    _model.cache_clear()


@dataclass
class ObstacleModel:
    terrain: Optional[TerrainSnapshot]
    terrain_requested: bool
    tcfg: object                                  # TerrainFlightConfig or None
    geofences: list[dict]
    keep_out_terrain: object                      # shapely (lon/lat) or empty
    keep_out_geofences: object
    flags: list[str] = field(default_factory=list)

    @property
    def threshold_m(self) -> Optional[float]:
        return None if self.tcfg is None else self.tcfg.ceiling_amsl_m - self.tcfg.height_agl_m

    @property
    def keep_out(self):
        return shapely.union_all([self.keep_out_terrain, self.keep_out_geofences])

    def geofence_hits(self, line_ll) -> list[str]:
        return [g["zone_id"] for g in self.geofences if line_ll.intersects(g["shape"])]


def _terrain_keep_out(snap: TerrainSnapshot, threshold: float):
    s = snap.spacing_deg
    cells = []
    for j, row in enumerate(snap.elevations_m):
        for i, z in enumerate(row):
            if z is None or z > threshold:
                lon, lat = snap.node(i, j)
                cells.append(box(lon - s, lat - s, lon + s, lat + s))
    return shapely.union_all(cells) if cells else shapely.Polygon()


@lru_cache(maxsize=64)
def _model(snapshot_id: Optional[str], tkey: Optional[tuple], geofences_on: bool) -> ObstacleModel:
    from app.modules.feasibility.config import TerrainFlightConfig
    tcfg = TerrainFlightConfig(**dict(tkey)) if tkey else None
    snap = SNAPSHOTS.get(snapshot_id) if snapshot_id else None
    flags = []
    kt = shapely.Polygon()
    if tcfg is not None:
        flags += ["TERRAIN_FOLLOWING_FLIGHT_SYNTHETIC_ASSUMPTIONS", "TERRAIN_FROM_REAL_DEM_SNAPSHOT"]
        if snap is None:
            flags.append("TERRAIN_SNAPSHOT_NOT_LOADED")
        else:
            kt = _terrain_keep_out(snap, tcfg.ceiling_amsl_m - tcfg.height_agl_m)
    gfs = []
    kg = shapely.Polygon()
    if geofences_on:
        flags.append("GEOFENCES_TREATED_AS_KEEP_OUT_ASSUMPTION")
        gfs = [{**g, "shape": shape(g["geometry"])} for g in geofences()]
        kg = shapely.union_all([g["shape"] for g in gfs]) if gfs else shapely.Polygon()
    return ObstacleModel(snap, tcfg is not None, tcfg, gfs, kt, kg, flags)


def model_for(fcfg) -> Optional[ObstacleModel]:
    if fcfg is None or not fcfg.obstacles_active():
        return None
    t = fcfg.terrain
    tkey = tuple(sorted(t.model_dump().items())) if t is not None else None
    return _model(t.snapshot_id if t is not None else None, tkey, fcfg.geofences_as_keep_out)


# ---------------------------------------------------------------------------- M8 profile
def segment_samples(seg, spacing_m: float) -> list[tuple[float, float, float]]:
    """[(distance along the flown path, lon, lat)] including both ends; turns follow the
    semicircle on the chord (clockwise for turn_direction=+1), as the simulator flies it."""
    a, b = (seg.start.lon, seg.start.lat), (seg.end.lon, seg.end.lat)
    chord = geodesic(*a, *b)[0]
    is_turn = getattr(seg.kind, "value", seg.kind) == "TURN" and seg.turn_direction in (1, -1)
    length = seg.path_length_m if seg.path_length_m is not None else (math.pi * chord / 2 if is_turn else chord)
    n = max(1, math.ceil(length / spacing_m))
    if not is_turn:
        return [(length * k / n, a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]
    # local equirectangular frame (turn radii are a few hundred metres at most)
    kx = 111_320.0 * math.cos(math.radians(a[1]))
    ky = 110_574.0
    bx, by = (b[0] - a[0]) * kx, (b[1] - a[1]) * ky
    cx, cy = bx / 2, by / 2
    rx, ry = -cx, -cy
    out = []
    for k in range(n + 1):
        th = -seg.turn_direction * math.pi * k / n
        c, s = math.cos(th), math.sin(th)
        x, y = cx + rx * c - ry * s, cy + rx * s + ry * c
        out.append((length * k / n, a[0] + x / kx, a[1] + y / ky))
    return out


def profile_segment(om: ObstacleModel, seg) -> dict:
    """Terrain samples and keep-out hits for one segment."""
    spacing = om.tcfg.sample_spacing_m if om.tcfg is not None else 200.0
    pts = segment_samples(seg, spacing)
    out = {"samples": [], "missing": False, "above": False, "geofences": []}
    if om.geofences:
        out["geofences"] = om.geofence_hits(LineString([(lo, la) for _, lo, la in pts]) if len(pts) > 1
                                            else Point(pts[0][1], pts[0][2]))
    if om.tcfg is None:
        return out
    thr = om.threshold_m
    for d, lon, lat in pts:
        z = om.terrain.elevation_at(lon, lat) if om.terrain is not None else None
        if z is None:
            out["missing"] = True
        elif z > thr + 1e-6:
            out["above"] = True
        out["samples"].append((d, lon, lat, z))
    return out


def vertical_timing(om: ObstacleModel, samples, base_duration_s: float, length_m: float,
                    climb_from_ground: bool, descend_to_ground: bool) -> dict:
    """Duration of a terrain-following segment: per interval max(horizontal, climb, descent)."""
    t = om.tcfg
    agl = t.height_agl_m
    alts = [z + agl for _, _, _, z in samples]
    climb = descent = 0.0
    total = 0.0
    for k in range(1, len(samples)):
        dx = samples[k][0] - samples[k - 1][0]
        dz = alts[k] - alts[k - 1]
        h = base_duration_s * dx / length_m if length_m > 0 else 0.0
        if dz > 0:
            climb += dz
            total += max(h, dz / t.max_climb_rate_ms)
        else:
            descent += -dz
            total += max(h, -dz / t.max_descent_rate_ms)
    if len(samples) == 1:
        total = base_duration_s
    launch = agl / t.max_climb_rate_ms if climb_from_ground else 0.0
    land = agl / t.max_descent_rate_ms if descend_to_ground else 0.0
    return {"duration_s": total + launch + land, "climb_m": climb + (agl if climb_from_ground else 0.0),
            "descent_m": descent + (agl if descend_to_ground else 0.0), "launch_s": launch, "landing_s": land,
            "terrain_max_m": max(z for _, _, _, z in samples), "alts": alts}


# ---------------------------------------------------------------------------- M9 avoidance
class Avoider:
    """Shortest paths around keep-out areas in a local metric frame (visibility graph).

    ``blocked`` = keep-out buffered by the lateral margin. Graph nodes are the vertices
    of ``blocked`` grown by 1 m (so they lie just outside it); an edge is usable when the
    straight line does not enter ``blocked`` shrunk by 0.5 m.
    """

    def __init__(self, keep_out_metric, margin_m: float, simplify_m: float = 25.0):
        # buffer by margin + tol, then simplify by tol: the result still contains keep-out + margin
        # and lies within keep-out + (margin + 2 tol) = ``clearance_m``
        self.clearance_m = margin_m + 2 * simplify_m
        self.blocked = (keep_out_metric.buffer(margin_m + simplify_m, join_style="mitre", mitre_limit=2.0)
                        .simplify(simplify_m)) if not keep_out_metric.is_empty else keep_out_metric
        self.core = self.blocked.buffer(-0.5) if not self.blocked.is_empty else self.blocked
        shapely.prepare(self.core)
        grown = self.blocked.buffer(1.0, quad_segs=1) if not self.blocked.is_empty else self.blocked
        pts = []
        for poly in getattr(grown, "geoms", [grown]):
            if poly.is_empty:
                continue
            for ring in [poly.exterior, *poly.interiors]:
                pts += list(ring.coords)[:-1]
        self.nodes = [p for p in dict.fromkeys(pts) if not self.core.contains(Point(p))]
        self._adj = None

    def clear(self, a, b) -> bool:
        return self.core.is_empty or not self.core.intersects(LineString([a, b]))

    def _graph(self):
        if self._adj is None:
            n = len(self.nodes)
            self._adj = [[] for _ in range(n)]
            pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
            if pairs:
                lines = shapely.linestrings([[self.nodes[i], self.nodes[j]] for i, j in pairs])
                hit = shapely.intersects(self.core, lines)
                for (i, j), h in zip(pairs, hit):
                    if not h:
                        d = math.dist(self.nodes[i], self.nodes[j])
                        self._adj[i].append((j, d))
                        self._adj[j].append((i, d))
        return self._adj

    def path(self, a, b) -> Optional[list[tuple[float, float]]]:
        """[a, ..., b] avoiding the keep-out, or None when no such path exists (or an end is inside)."""
        if self.clear(a, b):
            return [a, b]
        if self.core.contains(Point(a)) or self.core.contains(Point(b)) or not self.nodes:
            return None
        adj = self._graph()
        n = len(self.nodes)
        lines_a = shapely.linestrings([[a, p] for p in self.nodes])
        lines_b = shapely.linestrings([[p, b] for p in self.nodes])
        vis_a = ~shapely.intersects(self.core, lines_a)
        vis_b = ~shapely.intersects(self.core, lines_b)
        src, dst = n, n + 1
        dist = {src: 0.0}
        prev: dict = {}
        heap = [(0.0, src)]
        while heap:
            d, u = heapq.heappop(heap)
            if u == dst:
                break
            if d > dist.get(u, math.inf):
                continue
            if u == src:
                nbrs = [(j, math.dist(a, self.nodes[j])) for j in range(n) if vis_a[j]]
            else:
                nbrs = list(adj[u]) + ([(dst, math.dist(self.nodes[u], b))] if vis_b[u] else [])
            for v, w in nbrs:
                nd = d + w
                if nd < dist.get(v, math.inf):
                    dist[v], prev[v] = nd, u
                    heapq.heappush(heap, (nd, v))
        if dst not in prev:
            return None
        seq, u = [], dst
        while u != src:
            seq.append(u)
            u = prev[u]
        pts = [a] + [self.nodes[i] for i in reversed(seq[1:])] + [b]
        return pts


def keep_out_metric_near(om: ObstacleModel, lm: LocalMetric, focus_ll, radius_m: float):
    """Keep-out polygons within ``radius_m`` of the focus geometry, in the local metric frame."""
    ko = om.keep_out
    if ko.is_empty:
        return ko
    region = lm.to_lonlat(lm.to_metric(focus_ll).buffer(radius_m))
    near = ko.intersection(region)
    return lm.to_metric(near) if not near.is_empty else shapely.Polygon()
