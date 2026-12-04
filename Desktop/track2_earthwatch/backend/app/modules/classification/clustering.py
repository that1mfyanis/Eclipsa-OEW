"""Density-connected components of an as-of snapshot with separate space/time gates."""

from collections import deque

import numpy as np
from scipy.spatial import cKDTree

from .behaviour import EARTH, xyz


def snapshot_clusters(rows, as_of, lookback_h=6, radius_m=1500, max_gap_min=90, min_points=3):
    t = as_of.timestamp()
    rows = sorted((r for r in rows if t-lookback_h*3600 <= r["acquired_at"].timestamp() <= t),
                  key=lambda r: (r["acquired_at"], r["id"]))
    if not rows:
        return []
    pos = xyz([r["lat"] for r in rows], [r["lon"] for r in rows])
    times = np.array([r["acquired_at"].timestamp() for r in rows])
    tree = cKDTree(pos)
    chord = 2*EARTH*np.sin(radius_m/(2*EARTH))

    def neighbours(i):
        close = tree.query_ball_point(pos[i], chord)
        return sorted(j for j in close if abs(times[j]-times[i]) <= max_gap_min*60)

    visited = set()
    groups = {}
    for i, row in enumerate(rows):
        if i in visited:
            continue
        visited.add(i)
        close = neighbours(i)
        if len(close) < min_points:
            continue
        group = row["id"]
        queue = deque(close)
        groups[i] = group
        while queue:
            j = queue.popleft()
            if j in groups:
                continue
            groups[j] = group
            if j not in visited:
                visited.add(j)
                candidates = neighbours(j)
                if len(candidates) >= min_points:
                    queue.extend(k for k in candidates if k not in groups)
    return [dict(detection_id=r["id"], cluster_id=groups.get(i), as_of=as_of)
            for i, r in enumerate(rows)]
