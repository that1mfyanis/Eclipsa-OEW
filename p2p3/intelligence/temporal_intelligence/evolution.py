from __future__ import annotations

from typing import Any

from .contracts import TemporalRefreshRequest


DEFAULT_THRESHOLDS = {
    "new_incident_age_hours": 6.0,
    "minimum_windows": 2,
    "minimum_detections": 3,
    "rapid_expansion_km2_per_hour": 0.50,
    "rapid_growth_rate": 1.0,
    "intensifying_frp_velocity": 0.10,
    "expansion_change_km2_per_hour": 0.05,
    "stationary_displacement_m": 750.0,
    "persistent_age_hours": 24.0,
    "persistence_fraction": 0.50,
}


def classify_evolution(
    features: dict[str, Any],
    *,
    request: TemporalRefreshRequest | None = None,
    snapshots: list[Any] | None = None,
) -> dict[str, Any]:
    thresholds = dict(DEFAULT_THRESHOLDS)
    if request and isinstance(request.model_parameters.get("evolution"), dict):
        for key, value in request.model_parameters["evolution"].items():
            if key in thresholds and isinstance(value, (int, float)):
                thresholds[key] = float(value)
    snapshots = snapshots or []
    detection_count = features.get("latest_detection_count", 0) or 0
    age = features.get("observed_age_hours")
    expansion = features.get("spatial_expansion_km2_per_hour")
    growth = features.get("detection_growth_rate")
    frp_trend = features.get("frp_trend")
    velocity = features.get("frp_velocity_mw_per_hour")
    persistence = features.get("persistence_24h")
    accumulation = features.get("latest_centroid") is not None and len(snapshots) >= 2
    displacement = 0.0
    if accumulation:
        from ..geo import metric_distance_m

        displacement = metric_distance_m(
            snapshots[0].centroid_lon,
            snapshots[0].centroid_lat,
            snapshots[-1].centroid_lon,
            snapshots[-1].centroid_lat,
        )

    def result(state: str, reasons: list[str], explanation: str, confidence: str = "MEDIUM") -> dict[str, Any]:
        return {
            "evolution_state": state,
            "evolution_reasons": reasons,
            "explanation": explanation,
            "classification_thresholds": thresholds,
            "classification_confidence": confidence,
        }

    if detection_count == 0:
        return result(
            "INSUFFICIENT_OBSERVATIONS",
            ["No thermal detections were associated with this incident in the selected history window."],
            "No temporal evolution can be inferred without observations; this is not evidence of extinction.",
            "LOW",
        )
    if features.get("possible_reactivation"):
        return result(
            "POSSIBLE_REACTIVATION",
            [
                f"A gap of {features.get('max_gap_hours', 0):.1f} h separates observation clusters.",
                "Recent detections resumed after the configured inactivity gap.",
            ],
            "Detections resumed after a long observation gap. Satellite coverage, not fire behaviour, may explain the gap; field verification is required.",
            "LOW",
        )
    if len(snapshots) < thresholds["minimum_windows"] or detection_count < thresholds["minimum_detections"]:
        return result(
            "INSUFFICIENT_OBSERVATIONS",
            [
                f"{detection_count} detection(s) across {len(snapshots)} window(s).",
                "At least two windows and three detections are required for a temporal classification.",
            ],
            "Too few comparable observations to classify the incident's evolution.",
            "LOW",
        )
    if age is not None and age <= thresholds["new_incident_age_hours"]:
        return result(
            "NEWLY_DETECTED",
            [f"Observed age is {age:.1f} h.", "Only the initial observation window is available."],
            "The incident was first observed recently and has not yet produced a comparable multi-window trend.",
            "MEDIUM" if detection_count >= 10 else "LOW",
        )
    if (
        displacement <= thresholds["stationary_displacement_m"]
        and (expansion is None or abs(expansion) <= thresholds["expansion_change_km2_per_hour"])
        and age is not None
        and age >= 6
        and detection_count >= thresholds["minimum_detections"] * 2
    ):
        return result(
            "STATIONARY_SOURCE",
            [
                f"Centroid displacement is {displacement:.0f} m over the observed history.",
                f"1 h extent change is {expansion if expansion is not None else 'unknown'} km²/h.",
                "Repeated detections remain spatially concentrated.",
            ],
            "The thermal signal is persistent but spatially stationary; this pattern is compatible with a stationary source, though a smouldering fire cannot be excluded.",
            "MEDIUM",
        )
    if (
        (expansion is not None and expansion >= thresholds["rapid_expansion_km2_per_hour"])
        or (
            growth is not None
            and growth >= thresholds["rapid_growth_rate"]
            and frp_trend == "INCREASING"
        )
    ):
        return result(
            "RAPIDLY_EXPANDING",
            [
                f"Detection growth rate is {growth:.2f}." if growth is not None else "Detection growth is unavailable.",
                f"Extent change is {expansion:.2f} km²/h." if expansion is not None else "Extent change is unavailable.",
                f"FRP trend is {frp_trend}.",
            ],
            "Detection growth and/or thermal-footprint expansion exceed the configured rapid-expansion thresholds.",
            "HIGH" if features.get("evidence_quality") == "HIGH" else "MEDIUM",
        )
    if (
        (frp_trend == "INCREASING" and velocity is not None and velocity > thresholds["intensifying_frp_velocity"])
        or (growth is not None and growth > 0 and expansion is not None and expansion > 0)
    ):
        return result(
            "INTENSIFYING",
            [
                f"FRP velocity is {velocity:.2f} MW/h." if velocity is not None else "FRP velocity is unavailable.",
                f"Detection growth is {growth:.2f}." if growth is not None else "Detection growth is unavailable.",
                f"Extent change is {expansion:.2f} km²/h." if expansion is not None else "Extent change is unavailable.",
            ],
            "Thermal intensity and/or the thermal footprint are increasing relative to the preceding comparable window.",
            "MEDIUM",
        )
    if (
        (frp_trend == "DECREASING" and (velocity is None or velocity < 0))
        or (growth is not None and growth < 0 and (expansion is None or expansion <= 0))
    ):
        return result(
            "DECLINING",
            [
                f"FRP trend is {frp_trend}.",
                f"Detection growth is {growth:.2f}." if growth is not None else "Detection growth is unavailable.",
                f"Extent change is {expansion:.2f} km²/h." if expansion is not None else "Extent change is unavailable.",
            ],
            "Recent comparable observations show a decrease in thermal intensity and/or detection activity. This is not proof of extinction.",
            "LOW" if features.get("evidence_quality") == "LOW" else "MEDIUM",
        )
    if (
        persistence is not None
        and persistence >= thresholds["persistence_fraction"]
        and age is not None
        and age >= thresholds["persistent_age_hours"]
    ):
        return result(
            "PERSISTENT",
            [
                f"Observed age is {age:.1f} h.",
                f"Persistence over the last 24 h is {persistence:.0%} of hourly windows.",
                "No dominant intensification or decline signal was detected.",
            ],
            "The incident has remained active across a sustained period without a dominant short-term trend.",
            "MEDIUM",
        )
    return result(
        "STABLE",
        [
            f"Detection growth is {growth:.2f}." if growth is not None else "Detection growth is unavailable.",
            f"FRP trend is {frp_trend}.",
            "Changes remain inside the configured stable band.",
        ],
        "The available comparable observations show no dominant growth, decline or reactivation signal.",
        "MEDIUM" if features.get("evidence_quality") != "LOW" else "LOW",
    )
