"""Causal thermal neighbourhoods and a robust candidate stationary-source envelope."""

from dataclasses import dataclass
from math import atan2, cos, degrees, radians

import numpy as np
from scipy.spatial import cKDTree
from shapely import MultiPoint

EARTH = 6371008.8
DAY = 86400
PIXEL = {"MODIS": 1000., "VIIRS": 375.}


def resolution(row):
    measured = [row[k] for k in ("scan_m", "track_m") if row.get(k)]
    return max(measured) if measured else PIXEL.get(row["sensor"])

def xyz(lat, lon):
    lat, lon = np.radians(lat), np.radians(lon)
    return EARTH * np.stack((np.cos(lat)*np.cos(lon), np.cos(lat)*np.sin(lon), np.sin(lat)), axis=-1)


def arc(chord):
    return 2 * EARTH * np.arcsin(np.minimum(1, chord / (2*EARTH)))


def offsets(lat, lon, origin_lat, origin_lon):
    # Local east/north tangent approximation, only within the indexed 3 km circle.
    east = EARTH * cos(radians(origin_lat)) * np.radians((lon-origin_lon+180) % 360-180)
    return np.column_stack((east, EARTH*np.radians(lat-origin_lat)))


class Neighbourhood:
    def __init__(self, rows):
        self.t = np.array([r["acquired_at"].timestamp() for r in rows])
        self.lat = np.array([r["lat"] for r in rows])
        self.lon = np.array([r["lon"] for r in rows])
        self.sat = np.array([r["satellite"] for r in rows], dtype=object)
        self.dn = np.array([r["daynight"] for r in rows], dtype=object)
        self.frp = np.array([r["frp_mw"] for r in rows], dtype=float)
        self.xyz = xyz(self.lat, self.lon)
        # Fixed 7-day buckets bound the time and space searched in dense flare fields.
        buckets = (self.t // (7*DAY)).astype(int)
        self.trees = {}
        for k in np.unique(buckets):
            ind = np.flatnonzero(buckets == k)
            self.trees[k] = ind, cKDTree(self.xyz[ind])

    def query(self, lat, lon, start, end, meters):
        pos = xyz(lat, lon)
        found = []
        chord = 2*EARTH*np.sin(meters/(2*EARTH))
        for k in range(int(start//(7*DAY)), int(end//(7*DAY))+1):
            if k in self.trees:
                ind, tree = self.trees[k]
                subset = ind[tree.query_ball_point(pos, chord)]
                found.append(subset[(self.t[subset] >= start) & (self.t[subset] <= end)])
        return np.concatenate(found) if found else np.array([], dtype=int)


@dataclass(frozen=True)
class StationarySourceAnomalyDetector:
    min_days: int = 8
    min_span_days: int = 14
    source_radius_m: float = 750

    def assess(self, idx, hist, row, growth, vegetation):
        out = dict(stationary_baseline_days=None, envelope_radius_m=None, centroid_distance_m=None,
                   centroid_departure_m=None, frp_baseline_mw=None, frp_robust_z=None,
                   anomaly_score=None, anomaly_reasons=[])
        pix = resolution(row)
        if pix is None or len(hist) < self.min_days:
            return out
        xy = offsets(idx.lat[hist], idx.lon[hist], row["lat"], row["lon"])
        days = (idx.t[hist]//DAY).astype(int)
        # Choose a recurrent mode by distinct UTC days so a single dense pass cannot dominate.
        cells = np.floor(xy/self.source_radius_m).astype(int)
        occupied = np.unique(np.column_stack([cells, days]), axis=0)
        keys, counts = np.unique(occupied[:, :2], axis=0, return_counts=True)
        centers = (keys+0.5)*self.source_radius_m
        order = np.lexsort((np.linalg.norm(centers, axis=1), -counts))
        seed = centers[order[0]]
        core = np.linalg.norm(xy-seed, axis=1) <= self.source_radius_m
        core_days = np.unique(days[core])
        if len(core_days) < self.min_days or np.ptp(core_days) < self.min_span_days:
            return out
        # Daily medians give comparable weight to heavily and sparsely sampled days.
        centers = np.array([np.median(xy[core & (days == d)], axis=0) for d in core_days])
        center = np.median(centers, axis=0)
        radius = float(np.quantile(np.linalg.norm(xy[core]-center, axis=1), .90) + pix/2)
        distance = float(np.linalg.norm(center))
        reasons = []
        if distance > radius:
            reasons.append("OUTSIDE_THERMAL_ENVELOPE")
        if growth.get("previous_centroid_lat") is not None:
            previous = offsets(np.array([growth["previous_centroid_lat"]]), np.array([
                growth["previous_centroid_lon"]]), row["lat"], row["lon"])[0]
            out["centroid_departure_m"] = distance-float(np.linalg.norm(previous-center))
            if distance > radius and out["centroid_departure_m"] > pix:
                reasons.append("MOVING_AWAY_FROM_SOURCE")
        comparison = hist[core & (idx.sat[hist] == row["satellite"]) & (idx.dn[hist] == row["daynight"])]
        finite = comparison[np.isfinite(idx.frp[comparison])]
        if row["daynight"] and row["frp_mw"] is not None and len(np.unique(idx.t[finite]//DAY)) >= 3:
            med = float(np.median(idx.frp[finite]))
            mad = np.median(np.abs(idx.frp[finite]-med))
            out["frp_baseline_mw"] = med
            if mad > 0:
                out["frp_robust_z"] = float(.67449*(row["frp_mw"]-med)/mad)
                if out["frp_robust_z"] >= 3.5:
                    reasons.append("FRP_SPIKE")
            elif row["frp_mw"] > med + max(5., med):
                reasons.append("FRP_SPIKE_FLAT_BASELINE")
        if growth.get("new_cells") and (growth.get("centroid_shift_m") or 0) > pix:
            reasons.append("NEW_CELLS_AND_CENTROID_SHIFT")
        if distance > radius and vegetation:
            reasons.append("ESCAPE_INTO_VEGETATION")
        out.update(stationary_baseline_days=len(core_days), envelope_radius_m=radius,
                   centroid_distance_m=distance, anomaly_score=float(len(reasons)), anomaly_reasons=reasons)
        return out


def growth_features(idx, candidates, row, t):
    out = dict(new_cells=None, new_cell_fraction=None, previous_point_count=None, current_point_count=None,
               centroid_shift_m=None, displacement_bearing_deg=None, area_change_m2=None,
               area_change_m2_h=None, frp_change_mw=None, comparison_gap_h=None,
               previous_centroid_lat=None, previous_centroid_lon=None)
    pixel = resolution(row)
    if not pixel or not row["daynight"]:
        return out
    matching = candidates[(idx.sat[candidates] == row["satellite"]) & (idx.dn[candidates] == row["daynight"])]
    now = matching[idx.t[matching] >= t-300]
    earlier = matching[idx.t[matching] <= t-1800]
    if not len(earlier) or not len(now):
        return out
    end = idx.t[earlier].max()
    prev = earlier[idx.t[earlier] >= end-300]
    hours = (t-end)/3600
    a, b = [offsets(idx.lat[s], idx.lon[s], row["lat"], row["lon"]) for s in (now, prev)]
    prev_cells = set(map(tuple, np.floor(b/pixel).astype(int)))
    delta = a.mean(axis=0)-b.mean(axis=0)
    current_cells = set(map(tuple, np.floor(a/pixel).astype(int)))
    new = len(current_cells-prev_cells)
    out.update(new_cells=new, new_cell_fraction=new/len(current_cells),
               previous_point_count=len(prev), current_point_count=len(now),
               centroid_shift_m=float(np.linalg.norm(delta)), comparison_gap_h=float(hours),
               previous_centroid_lat=float(np.mean(idx.lat[prev])), previous_centroid_lon=float(np.mean(idx.lon[prev])))
    if out["centroid_shift_m"] > 0:
        out["displacement_bearing_deg"] = degrees(atan2(*delta)) % 360
    if min(len(a), len(b)) >= 3:
        areas = [MultiPoint(points).convex_hull.area for points in (a, b)]
        if min(areas) > 0:
            out["area_change_m2"] = areas[0]-areas[1]
            out["area_change_m2_h"] = out["area_change_m2"]/hours
    f, g = [idx.frp[s][np.isfinite(idx.frp[s])] for s in (now, prev)]
    if len(f) and len(g):
        out["frp_change_mw"] = float(np.median(f)-np.median(g))
    return out


def behaviour(idx, row, detector, vegetation, usable_days=None):
    t = row["acquired_at"].timestamp()
    today = int(t//DAY)*DAY
    matches = idx.query(row["lat"], row["lon"], today-30*DAY, t, 3000.)
    distances = arc(np.linalg.norm(idx.xyz[matches]-xyz(row["lat"], row["lon"]), axis=1))
    hist = idx.t[matches] < today
    days = np.unique((idx.t[matches[hist & (distances <= 1000)]]//DAY).astype(int))
    recent = matches[idx.t[matches] >= t-6*3600]
    times = np.unique(idx.t[recent])
    growth = growth_features(idx, matches[idx.t[matches] >= t-2*DAY], row, t)
    # Exclude recent 24 h from baseline even across midnight.
    anomaly = detector.assess(idx, matches[hist & (idx.t[matches] <= t-DAY)], row, growth, vegetation)
    observed = None if usable_days is None else {d for d in usable_days if today//DAY-30 <= d < today//DAY}
    ratio = len(set(days) & observed)/len(observed) if observed else None
    same_site = matches[(distances <= 1000) & (idx.t[matches] < t)]
    prior = idx.t[same_site]
    return dict(hot_days_30d=int(len(days)), hot_days_7d=int(sum(days >= today//DAY-7)),
                hours_since_nearby_detection=(t-float(prior.max()))/3600 if len(prior) else None,
                last_hot_days_ago=int(today//DAY-days[-1]) if len(days) else None,
                observed_days_30d=len(observed) if observed is not None else None,
                recurrence_fraction=ratio, detections_6h=len(recent),
                density_6h_km2=float(len(recent)/(np.pi*9)), acquisition_times_6h=len(times),
                satellites_6h=len(set(idx.sat[recent])-{None}), continuity_hours=float(np.ptp(times)/3600)
                if len(times) else None, **growth, **anomaly)
