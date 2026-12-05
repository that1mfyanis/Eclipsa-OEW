from __future__ import annotations

import math
from datetime import timedelta
from typing import Any

from shapely.geometry import MultiPoint, Point

from ..contracts import clamp, ewma, iso, linear_slope, median, safe_div
from ..data import Detection
from ..geo import (
    area_km2,
    convex_hull_or_buffer,
    direction_between,
    geometry_centroid,
    grid_key,
    metric_distance_m,
)
from .tracking import ClusterSnapshot


WINDOW_HOURS = (1, 3, 6, 24)
EARTH_RADIUS_KM = 6371.0088


def _compass(degrees: float | None) -> str | None:
    if degrees is None:
        return None
    labels = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")
    return labels[int((degrees % 360) / 22.5 + 0.5) % 16]


def _opportunities(detections: list[Detection]) -> int:
    return len({int(detection.acquired_at.timestamp() // 600) for detection in detections})


def _extent(detections: list[Detection], pixel_radius_m: float):
    if not detections:
        return None
    points = [(detection.lon, detection.lat) for detection in detections]
    if len(points) == 1:
        return convex_hull_or_buffer(points, radius_m=pixel_radius_m)
    hull = MultiPoint(points).convex_hull
    return convex_hull_or_buffer(points, radius_m=pixel_radius_m) if hull.geom_type != "Polygon" else hull


def _window_summary(detections: list[Detection], start, end, pixel_radius_m: float) -> dict[str, Any]:
    selected = [detection for detection in detections if start <= detection.acquired_at <= end]
    cells = {grid_key(detection.lon, detection.lat) for detection in selected}
    frp = [detection.frp_mw for detection in selected if detection.frp_mw is not None and detection.frp_mw >= 0]
    geometry = _extent(selected, pixel_radius_m)
    extent = area_km2(geometry) if geometry is not None else None
    return {
        "start": iso(start),
        "end": iso(end),
        "detection_count": len(selected),
        "unique_active_cells": len(cells),
        "cells": cells,
        "observation_opportunities": _opportunities(selected),
        "detection_density_per_km2": safe_div(len(selected), extent),
        "extent_area_km2": extent,
        "frp_mean": safe_div(sum(frp), len(frp)) if frp else None,
        "frp_median": median(frp),
        "frp_max": max(frp) if frp else None,
        "frp_total": sum(frp) if frp else None,
    }


def _acquisition_series(detections: list[Detection], anchor, hours: int = 24) -> list[dict[str, Any]]:
    grouped: dict[int, list[float]] = {}
    for detection in detections:
        if detection.acquired_at < anchor - timedelta(hours=hours):
            continue
        if detection.frp_mw is None or detection.frp_mw < 0:
            continue
        bucket = int(detection.acquired_at.timestamp() // 600)
        grouped.setdefault(bucket, []).append(float(detection.frp_mw))
    series = []
    for bucket in sorted(grouped):
        values = grouped[bucket]
        timestamp = anchor.fromtimestamp(bucket * 600, tz=anchor.tzinfo)
        series.append({"timestamp": timestamp, "total_frp": sum(values), "mean_frp": sum(values) / len(values), "count": len(values)})
    return series


def build_temporal_features(
    *,
    incident_id: str,
    detections: list[Detection],
    snapshots: list[ClusterSnapshot],
    as_of,
    zones: list[dict[str, Any]],
    reactivation_gap_hours: float = 12.0,
    pixel_radius_m: float = 300.0,
) -> dict[str, Any]:
    if not detections:
        return {
            "first_detected_at": None,
            "last_detected_at": None,
            "observed_age_hours": None,
            "detection_growth_rate": None,
            "detection_growth_rate_normalized": None,
            "frp_trend": "UNKNOWN",
            "frp_velocity_mw_per_hour": None,
            "thermal_acceleration_mw_per_hour2": None,
            "spatial_expansion_km2_per_hour": None,
            "persistence_24h": None,
            "expansion_direction": None,
            "expansion_direction_deg": None,
            "persistent_track_id": None,
            "evidence_quality": "INSUFFICIENT",
            "windows": {},
            "recurrence_days": 0,
            "observation_gaps": [],
            "possible_reactivation": False,
            "latest_extent_area_km2": None,
            "latest_centroid": None,
            "nearest_zone": None,
            "history_count": 0,
        }
    ordered = sorted(detections, key=lambda item: item.acquired_at)
    anchor = ordered[-1].acquired_at
    first = ordered[0].acquired_at
    observed_age = (anchor - first).total_seconds() / 3600.0
    windows: dict[str, Any] = {}
    for hours in WINDOW_HOURS:
        current = _window_summary(ordered, anchor - timedelta(hours=hours), anchor, pixel_radius_m)
        previous = _window_summary(ordered, anchor - timedelta(hours=hours * 2), anchor - timedelta(hours=hours), pixel_radius_m)
        growth = (current["detection_count"] - previous["detection_count"]) / max(previous["detection_count"], 1)
        opportunities = max(current["observation_opportunities"], 1)
        current["new_cells"] = len(current["cells"] - previous["cells"])
        current["inactive_cells"] = len(previous["cells"] - current["cells"])
        current["detection_growth_rate"] = growth
        current["detection_growth_rate_normalized"] = growth / opportunities
        current["previous_detection_count"] = previous["detection_count"]
        current["previous_extent_area_km2"] = previous["extent_area_km2"]
        current["expansion_km2_per_hour"] = (
            (current["extent_area_km2"] - previous["extent_area_km2"]) / hours
            if current["extent_area_km2"] is not None and previous["extent_area_km2"] is not None
            else None
        )
        current.pop("cells", None)
        windows[f"{hours}h"] = current

    series = _acquisition_series(ordered, anchor, hours=24)
    frp_velocity = None
    thermal_acceleration = None
    frp_trend = "UNKNOWN"
    if len(series) >= 2:
        smoothed = ewma([item["total_frp"] for item in series], alpha=0.45) or 0.0
        points = [
            ((item["timestamp"] - anchor).total_seconds() / 3600.0, value)
            for item, value in zip(series, [ewma([entry["total_frp"] for entry in series[: index + 1]], 0.45) or 0.0 for index in range(len(series))])
        ]
        slope = linear_slope(points)
        frp_velocity = slope
        if len(points) >= 3:
            velocities = []
            for index in range(1, len(points)):
                dt = points[index][0] - points[index - 1][0]
                if dt > 0:
                    velocities.append(
                        (
                            (points[index][0] + points[index - 1][0]) / 2.0,
                            (points[index][1] - points[index - 1][1]) / dt,
                        )
                    )
            thermal_acceleration = linear_slope(velocities)
        reference = max(1.0, smoothed / max(len(series), 1))
        if slope is not None and abs(slope) <= 0.10 * reference:
            frp_trend = "STABLE"
        elif slope is not None and slope > 0:
            frp_trend = "INCREASING"
        elif slope is not None and slope < 0:
            frp_trend = "DECREASING"

    latest = snapshots[-1] if snapshots else None
    expansion_direction = None
    expansion_direction_deg = None
    spatial_expansion = windows.get("1h", {}).get("expansion_km2_per_hour")
    if len(snapshots) >= 2:
        first_recent = snapshots[-2]
        if latest is not None:
            distance = metric_distance_m(
                first_recent.centroid_lon,
                first_recent.centroid_lat,
                latest.centroid_lon,
                latest.centroid_lat,
            )
            if distance >= 25:
                expansion_direction_deg = direction_between(
                    first_recent.centroid_lon,
                    first_recent.centroid_lat,
                    latest.centroid_lon,
                    latest.centroid_lat,
                )
                expansion_direction = _compass(expansion_direction_deg)

    hourly_bins = sorted({int(item.acquired_at.timestamp() // 3600) for item in ordered})
    last_24h_bins = [value for value in hourly_bins if value >= int((anchor - timedelta(hours=24)).timestamp() // 3600)]
    persistence_24h = min(1.0, len(last_24h_bins) / 24.0)
    gaps: list[dict[str, Any]] = []
    for earlier, later in zip(hourly_bins, hourly_bins[1:]):
        gap = (later - earlier) / 1.0
        if gap > 2:
            gaps.append(
                {
                    "start": iso(anchor.fromtimestamp(earlier * 3600, tz=anchor.tzinfo)),
                    "end": iso(anchor.fromtimestamp(later * 3600, tz=anchor.tzinfo)),
                    "duration_hours": gap,
                }
            )
    max_gap = max((item["duration_hours"] for item in gaps), default=0.0)
    possible_reactivation = bool(
        max_gap >= reactivation_gap_hours
        and (anchor - first).total_seconds() / 3600.0 >= reactivation_gap_hours
        and (anchor.timestamp() - ordered[-2].acquired_at.timestamp()) <= 6 * 3600
        and len(ordered) >= 2
        and any(
            (ordered[-1].acquired_at.timestamp() - ordered[index].acquired_at.timestamp()) >= reactivation_gap_hours * 3600
            for index in range(len(ordered) - 1)
        )
    )
    recurrence_days = len({item.acquired_at.date() for item in ordered})
    frp_samples = [item.frp_mw for item in ordered if item.frp_mw is not None and item.frp_mw >= 0]
    if len(snapshots) >= 3 and len(ordered) >= 10 and observed_age >= 3 and len(frp_samples) >= 5:
        evidence_quality = "HIGH"
    elif len(snapshots) >= 2 and len(ordered) >= 3:
        evidence_quality = "MEDIUM"
    else:
        evidence_quality = "LOW"

    primary_track = None
    if snapshots:
        totals: dict[str, int] = {}
        for snapshot in snapshots:
            if snapshot.track_id:
                totals[snapshot.track_id] = totals.get(snapshot.track_id, 0) + snapshot.detection_count
        primary_track = max(totals, key=totals.get) if totals else None

    nearest_zone = None
    if latest is not None and zones:
        def zone_distance(zone: dict[str, Any]):
            centroid = _zone_centroid(zone)
            if centroid is None:
                return float("inf")
            return metric_distance_m(latest.centroid_lon, latest.centroid_lat, centroid[0], centroid[1])

        candidate = min(zones, key=zone_distance)
        value = zone_distance(candidate)
        if math.isfinite(value):
            nearest_zone = {
                "zone_id": candidate["id"],
                "name": candidate["name"],
                "category": candidate["category"],
                "distance_km": round(value / 1000.0, 2),
            }

    return {
        "first_detected_at": iso(first),
        "last_detected_at": iso(anchor),
        "observed_age_hours": round(observed_age, 2),
        "detection_growth_rate": windows["1h"]["detection_growth_rate"],
        "detection_growth_rate_normalized": windows["1h"]["detection_growth_rate_normalized"],
        "frp_trend": frp_trend,
        "frp_velocity_mw_per_hour": frp_velocity,
        "thermal_acceleration_mw_per_hour2": thermal_acceleration,
        "spatial_expansion_km2_per_hour": spatial_expansion,
        "persistence_24h": round(persistence_24h, 4),
        "expansion_direction": expansion_direction,
        "expansion_direction_deg": expansion_direction_deg,
        "persistent_track_id": primary_track,
        "evidence_quality": evidence_quality,
        "windows": windows,
        "recurrence_days": recurrence_days,
        "observation_gaps": gaps,
        "max_gap_hours": round(max_gap, 2),
        "possible_reactivation": possible_reactivation,
        "latest_extent_area_km2": area_km2(latest.geometry) if latest is not None else None,
        "latest_centroid": {"lon": latest.centroid_lon, "lat": latest.centroid_lat} if latest else None,
        "nearest_zone": nearest_zone,
        "history_count": len(snapshots),
        "latest_detection_count": len(ordered),
        "acquisition_series": [
            {
                "timestamp": iso(item["timestamp"]),
                "total_frp": item["total_frp"],
                "mean_frp": item["mean_frp"],
                "detection_count": item["count"],
            }
            for item in series
        ],
    }


def _zone_centroid(zone: dict[str, Any]) -> tuple[float, float] | None:
    geometry = zone.get("geometry")
    if not geometry:
        return None
    try:
        from shapely.geometry import shape

        return geometry_centroid(shape(geometry))
    except Exception:
        return None
