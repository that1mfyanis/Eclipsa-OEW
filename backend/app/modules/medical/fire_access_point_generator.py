"""fire_access_point_generator: candidate ambulance staging points near the incident.

Candidates are road-network nodes (segment ends, i.e. junctions and road ends) in a ring around the
modeled exclusion area, never the polygon centroid. Each node is checked against the observed perimeter,
the exclusion area and every forecast step (predicted perimeter and uncertainty envelope); nodes whose
adjacent segments are all unusable are skipped. One candidate per angular sector (the nearest acceptable
node) spreads the choice around the fire. A candidate is a planning option, never a certified safe location.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from typing import Optional

from shapely.geometry import Point

from .config import MedicalResponseConfig
from .contracts import StagingCandidate, StagingStatus
from .road_fire_exposure_analyzer import ForecastView
from .roads import RoadNetwork

_RANK = {StagingStatus.CANDIDATE: 0, StagingStatus.CANDIDATE_ENVELOPE_EXPOSED: 1, StagingStatus.UNKNOWN: 2}


def staging_id(node_id: str) -> str:
    return "STG-" + hashlib.sha256(node_id.encode()).hexdigest()[:10]


def generate_staging_points(network: Optional[RoadNetwork], view: ForecastView, cfg: MedicalResponseConfig,
                            blocked_segment_ids: set[str]) -> tuple[str, list[StagingCandidate], dict]:
    """Return (staging_status, candidates, rejection summary)."""
    if network is None:
        return "UNKNOWN_NO_ROAD_NETWORK", [], {}
    lm, sc = view.lm, cfg.staging
    excl = view.exclusion
    ring = excl.buffer(sc.search_ring_m)
    minx, miny, maxx, maxy = lm.to_lonlat(ring).bounds
    center = excl.representative_point()
    rejected: Counter = Counter()
    per_sector: dict[int, list[tuple]] = {}
    seen = set()
    for sid in network.ids_in_bounds((minx, miny, maxx, maxy)):
        seg = network.segments[sid]
        for node in (seg.from_node, seg.to_node):
            if node in seen:
                continue
            seen.add(node)
            pt = Point(lm.to_metric_xy(*network.nodes[node]))
            d = float(excl.distance(pt))
            if d > sc.search_ring_m:
                continue
            usable = [s for s in network.segments_at(node)
                      if s not in blocked_segment_ids and not network.segments[s].restrictions]
            if not usable:
                rejected["NO_USABLE_ADJACENT_SEGMENT"] += 1
                continue
            t = view.timing(pt)
            reasons = []
            if t.in_exclusion_area:
                status = StagingStatus.REJECTED_IN_EXCLUSION_AREA
                reasons.append("INSIDE_OBSERVED_PERIMETER" if t.in_observed_perimeter else "INSIDE_EXCLUSION_BUFFER")
            elif not view.usable:
                status = StagingStatus.UNKNOWN
                reasons.append("NO_USABLE_FIRE_FORECAST_EXPOSURE_NOT_CHECKED")
            elif t.first_forecast_exposure_at is not None:
                status = StagingStatus.REJECTED_FORECAST_EXPOSED
                reasons.append(f"PREDICTED_PERIMETER_REACHES_POINT_BY:{t.first_forecast_exposure_at.isoformat()}")
            elif t.first_envelope_exposure_at is not None:
                status = StagingStatus.CANDIDATE_ENVELOPE_EXPOSED
                reasons.append(f"UNCERTAINTY_ENVELOPE_REACHES_POINT_BY:{t.first_envelope_exposure_at.isoformat()}")
            else:
                status = StagingStatus.CANDIDATE
                reasons.append(f"NOT_REACHED_BY_ANY_MODELED_GEOMETRY_BEFORE:{view.horizon_end.isoformat()}")
            if view.stale:
                reasons.append("FORECAST_STALE")
            ang = math.degrees(math.atan2(pt.x - center.x, pt.y - center.y)) % 360.0     # clockwise from north
            sector = int(ang // (360.0 / sc.sectors)) % sc.sectors
            lon, lat = network.nodes[node]
            cand = StagingCandidate(staging_id=staging_id(node), lon=lon, lat=lat, node_id=node, segment_ids=usable,
                                    distance_to_exclusion_m=round(d, 1), sector=sector, status=status, exposure=t,
                                    reasons=reasons)
            per_sector.setdefault(sector, []).append(cand)
    selected, shown_rejected = [], []
    for sector in sorted(per_sector):
        cands = sorted(per_sector[sector], key=lambda c: (c.distance_to_exclusion_m, c.node_id))
        ok = [c for c in cands if c.status in _RANK]
        for c in cands:
            if c.status not in _RANK:
                rejected[c.status.value] += 1
        if ok:
            best = min(ok, key=lambda c: (_RANK[c.status], c.distance_to_exclusion_m, c.node_id))
            selected.append(best)
            closer = [c for c in cands if c.status not in _RANK and c.distance_to_exclusion_m < best.distance_to_exclusion_m]
            shown_rejected += closer[:1]       # nearest rejected node of the sector, for the explanation
        else:
            shown_rejected += [c for c in cands if c.status not in _RANK][:1]
    selected.sort(key=lambda c: (_RANK[c.status], c.distance_to_exclusion_m, c.node_id))
    selected = selected[:sc.max_candidates]
    if not selected:
        status = "NO_VALID_STAGING_POINT"
    elif all(c.status == StagingStatus.UNKNOWN for c in selected):
        status = "UNKNOWN_NO_USABLE_FORECAST"
    else:
        status = "CANDIDATES_FOUND"
    summary = {"nodes_examined": len(seen), "rejected_by_reason": dict(sorted(rejected.items())),
               "search_ring_m": sc.search_ring_m, "sectors": sc.sectors,
               "rejected_examples": [c.model_dump(mode="json") for c in sorted(shown_rejected, key=lambda c: c.node_id)]}
    return status, selected, summary
