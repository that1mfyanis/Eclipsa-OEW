from __future__ import annotations

from typing import Any

from ..contracts import clamp, linear_slope
from .contracts import VegetationObservationInput, VegetationRecoveryRequest


MILESTONE_DAYS = (30, 90, 180, 365, 730)
RECOVERY_STATES = (
    "ON_TRACK",
    "SLOW",
    "STALLED",
    "DECLINING",
    "UNKNOWN",
)


def classify_recovery(index: float | None, slope_per_30d: float | None = None) -> str:
    if index is None:
        return "UNKNOWN"
    if slope_per_30d is not None and slope_per_30d < -0.02 and index < 0.5:
        return "DECLINING"
    if index < 0:
        return "DECLINING"
    if index < 0.25:
        return "STALLED"
    if index < 0.66:
        return "SLOW"
    return "ON_TRACK"


def assess_vegetation_recovery(request: VegetationRecoveryRequest) -> dict[str, Any]:
    pre = request.pre_fire
    post = request.post_fire
    if post.observed_at <= pre.observed_at:
        raise ValueError("post_fire.observed_at must be later than pre_fire.observed_at")

    denominator = pre.ndvi - post.ndvi
    denominator_meaningful = denominator >= 0.05
    flags = [
        "ndvi_recovery_is_not_complete_ecological_recovery",
        "seasonal_comparability_required",
        "imported_observations_only_no_synthetic_default",
    ]
    if not denominator_meaningful:
        flags.append("recovery_index_denominator_not_meaningful")
    if any(item.synthetic for item in [pre, post, *request.observations]):
        flags.append("synthetic_vegetation_observation_used")

    ordered: list[VegetationObservationInput] = [pre, post]
    for observation in sorted(request.observations, key=lambda item: item.observed_at):
        if observation.observed_at in {item.observed_at for item in ordered}:
            # Keep one observation per timestamp; explicit duplicates would
            # otherwise distort the trajectory slope.
            flags.append("duplicate_vegetation_observation_timestamp_ignored")
            continue
        ordered.append(observation)
    ordered.sort(key=lambda item: item.observed_at)

    points: list[dict[str, Any]] = []
    for observation in ordered:
        days = (observation.observed_at - post.observed_at).total_seconds() / 86_400.0
        index = None
        if denominator_meaningful and observation.observed_at > post.observed_at:
            index = (observation.ndvi - post.ndvi) / denominator
        points.append(
            {
                "sector_id": observation.sector_id,
                "observed_at": observation.observed_at.isoformat(),
                "days_since_fire": round(days, 1),
                "ndvi": observation.ndvi,
                "nbr": observation.nbr,
                "ndmi": observation.ndmi,
                "reference_ndvi": observation.reference_ndvi,
                "source": observation.source,
                "synthetic": observation.synthetic,
                "recovery_index": None if index is None else round(index, 4),
                "relative_to_pre_fire_ndvi": round(
                    (observation.ndvi - pre.ndvi) / pre.ndvi, 4
                ) if pre.ndvi > 0 else None,
            }
        )

    follow_up = [point for point in points if point["days_since_fire"] > 0]
    latest = follow_up[-1] if follow_up else None
    slope_points = [
        (point["days_since_fire"], point["recovery_index"])
        for point in follow_up
        if point["recovery_index"] is not None
    ]
    slope_per_day = linear_slope(slope_points)
    slope_per_30d = slope_per_day * 30.0 if slope_per_day is not None else None
    state = classify_recovery(
        latest["recovery_index"] if latest else None,
        slope_per_30d,
    )

    milestones: list[dict[str, Any]] = []
    for milestone in MILESTONE_DAYS:
        candidates = [point for point in follow_up if point["recovery_index"] is not None]
        if not candidates:
            milestones.append({"days": milestone, "available": False, "observation": None})
            continue
        nearest = min(candidates, key=lambda point: abs(point["days_since_fire"] - milestone))
        tolerance = max(15.0, milestone * 0.25)
        if abs(nearest["days_since_fire"] - milestone) <= tolerance:
            milestones.append(
                {
                    "days": milestone,
                    "available": True,
                    "observation": {
                        "observed_at": nearest["observed_at"],
                        "days_since_fire": nearest["days_since_fire"],
                        "ndvi": nearest["ndvi"],
                        "recovery_index": nearest["recovery_index"],
                        "state": classify_recovery(nearest["recovery_index"], slope_per_30d),
                    },
                }
            )
        else:
            milestones.append(
                {
                    "days": milestone,
                    "available": False,
                    "observation": None,
                    "nearest_observation": {
                        "days_since_fire": nearest["days_since_fire"],
                        "recovery_index": nearest["recovery_index"],
                    },
                }
            )

    sector_ids = sorted({point["sector_id"] for point in points if point["sector_id"]})
    areas: dict[str, list[dict[str, Any]]] = {
        "recovering_normally": [],
        "recovering_slowly": [],
        "potential_rehabilitation_failures": [],
        "requiring_renewed_field_inspection": [],
    }
    if latest is not None:
        entry = {
            "sector_id": latest["sector_id"] or "UNSPECIFIED",
            "recovery_index": latest["recovery_index"],
            "days_since_fire": latest["days_since_fire"],
            "state": state,
        }
        if state == "ON_TRACK":
            areas["recovering_normally"].append(entry)
        elif state == "SLOW":
            areas["recovering_slowly"].append(entry)
            areas["requiring_renewed_field_inspection"].append(
                {**entry, "reason": "Recovery is slower than the pre/post-fire NDVI trajectory."}
            )
        elif state in {"STALLED", "DECLINING"}:
            areas["potential_rehabilitation_failures"].append(
                {**entry, "reason": "No meaningful NDVI recovery relative to the post-fire baseline."}
            )
            areas["requiring_renewed_field_inspection"].append(
                {**entry, "reason": "Stalled or declining vegetation signal."}
            )
        elif state == "UNKNOWN":
            areas["requiring_renewed_field_inspection"].append(
                {**entry, "reason": "Recovery index cannot be computed from the supplied observations."}
            )

    status = "MONITORED" if latest is not None else "INSUFFICIENT_OBSERVATIONS"
    if latest is None:
        flags.append("insufficient_post_fire_vegetation_observations")
    if request.reference_area_note:
        flags.append("reference_area_note_supplied")
    if not sector_ids:
        flags.append("vegetation_observations_not_linked_to_spatial_sectors")

    statement = (
        "NDVI/NBR trajectories describe spectral vegetation condition only. "
        "They do not establish complete ecological recovery, and seasonal or "
        "sensor differences can dominate the signal."
    )
    summary = {
        "status": status,
        "pre_fire_observed_at": pre.observed_at.isoformat(),
        "post_fire_observed_at": post.observed_at.isoformat(),
        "pre_fire_ndvi": pre.ndvi,
        "post_fire_ndvi": post.ndvi,
        "ndvi_denominator": round(denominator, 4),
        "denominator_meaningful": denominator_meaningful,
        "latest_ndvi": latest["ndvi"] if latest else None,
        "latest_recovery_index": latest["recovery_index"] if latest else None,
        "latest_state": state,
        "slope_per_30_days": None if slope_per_30d is None else round(slope_per_30d, 4),
        "days_since_fire": latest["days_since_fire"] if latest else None,
        "observation_count": len(follow_up),
        "sector_count": len(sector_ids),
        "milestones": milestones,
        "areas": areas,
        "historical_comparisons": _seasonal_comparison(points),
        "reference_area_note": request.reference_area_note,
        "statement": statement,
        "quality_flags": list(dict.fromkeys(flags)),
    }
    return {
        "summary": summary,
        "trajectory": points,
        "areas": areas,
        "quality_flags": summary["quality_flags"],
    }


def _seasonal_comparison(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[str, list[dict[str, Any]]] = {}
    for point in points:
        if point["recovery_index"] is None:
            continue
        month = point["observed_at"][:7]
        buckets.setdefault(month, []).append(point)
    comparisons = []
    for month, entries in sorted(buckets.items()):
        values = [entry["recovery_index"] for entry in entries if entry["recovery_index"] is not None]
        comparisons.append(
            {
                "month": month,
                "observation_count": len(entries),
                "mean_recovery_index": round(sum(values) / len(values), 4) if values else None,
                "mean_ndvi": round(sum(entry["ndvi"] for entry in entries) / len(entries), 4),
            }
        )
    return comparisons
