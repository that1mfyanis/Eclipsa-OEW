"""Group thermal candidates using spatial or spatiotemporal DBSCAN."""

import hashlib
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from math import isfinite, sin

import numpy as np
from scipy.spatial import cKDTree

from .behaviour import EARTH, PIXEL, arc, xyz


@dataclass(frozen=True)
class ClusterConfig:
    algorithm: str = "st_dbscan"
    lookback_h: float = 6.0
    radius_m: float = 1100.0
    max_gap_min: float = 75.0
    min_points: int = 3
    max_radius_m: float = 2200.0
    max_span_h: float | None = 3.0

    def __post_init__(self):
        if self.algorithm not in {"dbscan", "st_dbscan"}:
            raise ValueError("Expected dbscan or st_dbscan")
        for name in ("lookback_h", "radius_m", "max_gap_min", "max_radius_m", "max_span_h"):
            value = getattr(self, name)
            if name == "max_span_h" and value is None:
                continue
            if not isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        if not self.radius_m <= self.max_radius_m < np.pi * EARTH:
            raise ValueError("Expected radius_m <= max_radius_m below a half-Earth circumference")
        if not isinstance(self.min_points, int) or self.min_points < 2:
            raise ValueError("min_points must be an integer of at least two")
        if self.algorithm == "st_dbscan" and self.max_span_h is not None:
            if self.max_span_h * 60 < self.max_gap_min:
                raise ValueError("max_span_h must cover the largest permitted edge time gap")


@dataclass(frozen=True)
class IncidentGroup:
    id: str
    detections: tuple[dict, ...]
    status: str
    core_count: int


def _instant(value):
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Expected timezone-aware acquisition and snapshot timestamps")
    return value


def _size_m(row):
    dimensions = [value for value in (row.get("scan_m"), row.get("track_m"))
                  if value is not None and isfinite(value) and value > 0]
    return max(dimensions) if dimensions else PIXEL.get(row.get("sensor"), PIXEL["VIIRS"])


def _neighbour_edges(rows, times, config):
    positions = xyz([r["lat"] for r in rows], [r["lon"] for r in rows])
    spatial_only = config.algorithm == "dbscan"
    upper = config.radius_m if spatial_only else config.max_radius_m
    max_chord = 2 * EARTH * sin(upper / (2 * EARTH))
    pairs = cKDTree(positions).query_pairs(np.nextafter(max_chord, np.inf), output_type="ndarray")
    i, j = pairs.T
    distances = arc(np.linalg.norm(positions[i] - positions[j], axis=1))
    if spatial_only:
        keep = distances <= config.radius_m
        costs = distances / config.radius_m
    else:
        pixel_m = np.array([_size_m(r) for r in rows])
        # Permit extra separation between coarse pixel centers, up to a regional
        # cap. Missing dimensions use the known sensor's nominal pixel size.
        allowance = np.maximum(0, (pixel_m[i] + pixel_m[j]) / 2 - PIXEL["VIIRS"])
        radius = np.minimum(config.max_radius_m, config.radius_m + allowance)
        gaps_min = (times[j] - times[i]) / 60  # Rows sorted by acquisition UTC.
        keep = (distances <= radius) & (gaps_min <= config.max_gap_min)
        costs = np.hypot(distances / radius, gaps_min / config.max_gap_min)
    return pairs[keep], costs[keep], distances[keep]


def _density_components(rows, times, config):
    edges, costs, spatial = _neighbour_edges(rows, times, config)
    count = len(rows)
    core = np.bincount(edges.ravel(), minlength=count) + 1 >= config.min_points
    span_s = np.inf
    if config.algorithm == "st_dbscan":
        # Repeat acquisitions at one pixel centre alone cannot establish a spatial core.
        core &= np.bincount(edges[spatial > 1e-6].ravel(), minlength=count) > 0
        if config.max_span_h is not None:
            span_s = config.max_span_h * 3600

    parent = list(range(count))
    first = parent.copy()
    last = parent.copy()
    sizes = [1] * count

    def find(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def ordered_edges(mask):
        selected = edges[mask]
        order = np.lexsort((selected[:, 1], selected[:, 0], costs[mask]))
        return selected[order]

    # Build the core-only graph, preferring strong links if a chain exceeds the
    # maximum snapshot span. Union by size keeps repeated root lookups inexpensive.
    both_core = core[edges].all(axis=1)
    for a, b in ordered_edges(both_core):
        a, b = find(a), find(b)
        if a == b:
            continue
        lo, hi = min(first[a], first[b]), max(last[a], last[b])
        if times[hi] - times[lo] > span_s:
            continue
        if sizes[a] < sizes[b]:
            a, b = b, a
        parent[b] = a
        sizes[a] += sizes[b]
        first[a], last[a] = lo, hi

    grouped = defaultdict(list)
    for index in np.flatnonzero(core):
        grouped[find(index)].append(index)
    anchors = {group: members[0] for group, members in grouped.items()}
    core_counts = {group: len(members) for group, members in grouped.items()}

    # Border points can touch more than one core. The best time/space edge wins
    # among those compatible with the component's span. Borders cannot join cores.
    attached = set()
    for a, b in ordered_edges(core[edges].sum(axis=1) == 1):
        point, nucleus = (b, a) if core[a] else (a, b)
        if point in attached:
            continue
        group = find(nucleus)
        lo, hi = min(first[group], point), max(last[group], point)
        if times[hi] - times[lo] <= span_s:
            grouped[group].append(point)
            first[group], last[group] = lo, hi
            attached.add(point)
    for group, members in grouped.items():
        if len(members) >= config.min_points:
            yield anchors[group], tuple(sorted(members)), core_counts[group]
        else:
            for index in members:
                yield index, (index,), 0
    for index in np.flatnonzero(~core):
        if index not in attached:
            yield index, (index,), 0


def cluster_candidates(rows, as_of, config=ClusterConfig()):
    """Group one dataset/scenario/revision through the timezone-aware snapshot time.

    Upstream code selects the candidates. IDs use the earliest core detection, or
    the isolated candidate's ID. Persistent incident lineage needs a tracker.
    """
    cutoff = _instant(as_of).timestamp()
    start = cutoff - config.lookback_h * 3600
    window = []
    for row in rows:
        if start <= _instant(row["acquired_at"]).timestamp() <= cutoff:
            lat, lon = row["lat"], row["lon"]
            if not (isfinite(lat) and abs(lat) <= 90 and isfinite(lon) and abs(lon) <= 180):
                raise ValueError("Expected finite WGS84 candidate latitude and longitude")
            if not isinstance(row["id"], str) or not row["id"].strip():
                raise ValueError("Expected a nonempty string detection ID")
            window.append(row)
    if not window:
        return []
    scopes = {(r.get("dataset"), r.get("scenario_id"), r.get("revision")) for r in window}
    if len(scopes) != 1 or len({r["id"] for r in window}) != len(window):
        raise ValueError("Expected unique IDs in one dataset, scenario and revision")
    window.sort(key=lambda r: (r["acquired_at"].timestamp(), r["id"]))
    times = np.array([r["acquired_at"].timestamp() for r in window])
    dataset, scenario, _ = next(iter(scopes))
    result = []
    for anchor, members, core_count in sorted(_density_components(window, times, config)):
        key = repr((dataset, scenario, window[anchor]["id"])).encode()
        key = "incident-" + hashlib.sha256(key).hexdigest()[:20]
        status = "clustered" if core_count else "isolated"
        result.append(IncidentGroup(key, tuple(window[i] for i in members), status, core_count))
    return result
