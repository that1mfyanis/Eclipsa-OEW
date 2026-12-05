"""Shared contracts and small numeric helpers for the intelligence modules."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any, Iterable, Mapping


MODEL_VERSION = "earthwatch-intelligence-1.0"
DEFAULT_TIMEZONE = UTC


def utc_now() -> datetime:
    return datetime.now(UTC)


def parse_datetime(value: Any) -> datetime | None:
    """Parse a timestamp defensively. Naive values are assumed UTC (documented)."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    text = str(value).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        for pattern in ("%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
            try:
                parsed = datetime.strptime(text, pattern)
                break
            except ValueError:
                continue
        else:
            return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def iso(value: datetime | None) -> str | None:
    return value.astimezone(UTC).isoformat() if value else None


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def safe_div(numerator: float | None, denominator: float | None, default: float | None = None) -> float | None:
    if numerator is None or denominator is None or denominator == 0:
        return default
    value = numerator / denominator
    return value if math.isfinite(value) else default


def normalise(value: float | None, low: float, high: float) -> float | None:
    """Normalise a value to [0, 1], returning None for missing inputs."""
    if value is None or not math.isfinite(value) or high == low:
        return None
    return clamp((value - low) / (high - low))


def weighted_index(
    components: Mapping[str, float | None],
    weights: Mapping[str, float],
) -> tuple[float | None, dict[str, float], list[str], float]:
    """Weighted relative index with explicit missing-component handling.

    Missing components are never interpreted as zero risk.  Weights are
    renormalised over the components actually available.  Returns the score,
    the weights used (renormalised), the list of missing component names and
    the fraction of the original weight mass that was available.
    """
    available = {name: value for name, value in components.items() if value is not None}
    missing = [name for name in components if name not in available]
    if not available:
        return None, {}, missing, 0.0
    total = sum(weights.get(name, 0.0) for name in available)
    if total <= 0:
        return None, {}, missing, 0.0
    used = {name: weights.get(name, 0.0) / total for name in available}
    score = sum(float(available[name]) * weight for name, weight in used.items())
    original = sum(weights.get(name, 0.0) for name in components)
    coverage = total / original if original > 0 else 0.0
    return clamp(score), used, missing, clamp(coverage)


def categorical(value: float | None, thresholds: Iterable[tuple[float, str]], *, missing: str = "UNKNOWN") -> str:
    if value is None:
        return missing
    for upper, label in thresholds:
        if value < upper:
            return label
    return list(thresholds)[-1][1]


def linear_slope(points: list[tuple[float, float]]) -> float | None:
    """Least-squares slope of (x, y) points, returning y units per x unit."""
    if len(points) < 2:
        return None
    n = float(len(points))
    mean_x = sum(x for x, _ in points) / n
    mean_y = sum(y for _, y in points) / n
    denominator = sum((x - mean_x) ** 2 for x, _ in points)
    if denominator == 0:
        return None
    return sum((x - mean_x) * (y - mean_y) for x, y in points) / denominator


def ewma(values: list[float], alpha: float = 0.4) -> float | None:
    if not values:
        return None
    result = values[0]
    for value in values[1:]:
        result = alpha * value + (1 - alpha) * result
    return result


def median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[middle])
    return (ordered[middle - 1] + ordered[middle]) / 2.0


def envelope(
    *,
    module: str,
    generated_at: datetime | None = None,
    incident_id: str | None = None,
    snapshot_id: str | None = None,
    authoritative_run_id: str | None = None,
    scenario_id: str | None = None,
    scenario_scope: str | None = None,
    observation_time: datetime | str | None = None,
    data_sources: list[str] | None = None,
    quality_flags: list[str] | None = None,
    assumptions: list[str] | None = None,
    uncertainty: dict[str, Any] | None = None,
    provenance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Uniform result metadata required by the shared technical architecture."""
    observation = observation_time
    if isinstance(observation, datetime):
        observation = iso(observation)
    return {
        "module": module,
        "incident_id": incident_id,
        "snapshot_id": snapshot_id,
        "authoritative_run_id": authoritative_run_id,
        "scenario_id": scenario_id,
        "scenario_scope": scenario_scope,
        "generated_at": iso(generated_at or utc_now()),
        "observation_time": observation,
        "model_version": MODEL_VERSION,
        "data_sources": data_sources or [],
        "quality_flags": list(dict.fromkeys(quality_flags or [])),
        "assumptions": assumptions or [],
        "uncertainty": uncertainty or {
            "kind": "relative-index",
            "calibrated_probability": False,
            "statement": "Deterministic decision-support index; not a calibrated probability.",
        },
        "provenance": provenance or {"engine": "earthwatch-intelligence", "version": MODEL_VERSION},
    }


def geojson_feature(geometry: dict[str, Any], properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "Feature", "geometry": geometry, "properties": properties}


def feature_collection(features: list[dict[str, Any]], **metadata: Any) -> dict[str, Any]:
    return {"type": "FeatureCollection", "features": features, "metadata": metadata}
