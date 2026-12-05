from __future__ import annotations

import math
from typing import Any

from shapely.geometry import shape

from ...spatial import geometry_from_geojson
from ..contracts import clamp, normalise, weighted_index
from ..geo import area_km2
from .contracts import RecoveryAssessmentRequest


DEFAULT_RPI_WEIGHTS = {
    "burn_severity": 0.25,
    "erosion_susceptibility": 0.20,
    "ecological_importance": 0.20,
    "watershed_vulnerability": 0.15,
    "human_exposure": 0.10,
    "regeneration_difficulty": 0.10,
}

PRIORITY_LABELS = ("LOW_PRIORITY", "MODERATE_PRIORITY", "HIGH_PRIORITY", "URGENT_REHABILITATION", "FIELD_ASSESSMENT_REQUIRED")
ZONE_IMPORTANCE = {"CRITICAL": 1.0, "HIGH": 0.8, "WARNING": 0.55, "INFO": 0.3}


def build_rehabilitation_plan(
    *,
    service,
    burn_payload: dict[str, Any],
    request: RecoveryAssessmentRequest,
) -> dict[str, Any]:
    zones = service.zones.list()
    zone_records = []
    for zone in zones:
        try:
            zone_records.append((zone, geometry_from_geojson(zone["geometry"])))
        except Exception:
            continue
    weights = dict(DEFAULT_RPI_WEIGHTS)
    configured = request.model_parameters.get("rpi_weights")
    if isinstance(configured, dict):
        for key, value in configured.items():
            if key in weights and isinstance(value, (int, float)):
                weights[key] = float(value)
    flags: list[str] = ["rehabilitation_priority_index_is_policy_not_validated_ecology"]
    sectors = []
    for sector in burn_payload["sectors"]:
        geometry = shape(sector["geometry"])
        centre = geometry.centroid
        sample, weather_flags = service.datasets.nearest_weather(centre.x, centre.y, None)
        flags.extend(weather_flags[:1])
        slope_norm = normalise(sample.slope_deg, 0, 35) if sample and sample.slope_deg is not None else None
        severity_norm = clamp(float(sector["dnbr"]) / 0.8) if isinstance(sector["dnbr"], (int, float)) else None
        overlaps = []
        for zone, zone_geometry in zone_records:
            if not geometry.intersects(zone_geometry):
                continue
            overlaps.append((zone, area_km2(geometry.intersection(zone_geometry))))
        ecological_values = [ZONE_IMPORTANCE.get(str(zone.get("criticality", "INFO")).upper(), 0.3) for zone, _ in overlaps]
        ecological_importance = max(ecological_values) if ecological_values else None
        watershed_values = []
        for zone, _ in overlaps:
            category = str(zone.get("category") or "").lower()
            name = str(zone.get("name") or "").lower()
            if any(token in category or token in name for token in ("wetland", "biosphere", "watershed", "river", "water", "reserve")):
                watershed_values.append(1.0)
        watershed_vulnerability = max(watershed_values) if watershed_values else None
        population_values = [
            zone.get("population_estimate")
            for zone, _ in overlaps
            if zone.get("population_estimate") is not None
        ]
        human_exposure = (
            clamp(math.log1p(max(population_values)) / math.log1p(1_000_000))
            if population_values
            else None
        )
        erosion_parts = [value for value in (severity_norm, slope_norm) if value is not None]
        erosion_susceptibility = (
            clamp(0.60 * severity_norm + 0.40 * slope_norm)
            if severity_norm is not None and slope_norm is not None
            else (severity_norm if severity_norm is not None else None)
        )
        if slope_norm is None and severity_norm is not None:
            flags.append("slope_missing_erosion_estimate_reduced")
        regeneration_difficulty = (
            clamp(0.65 * severity_norm + 0.35 * slope_norm)
            if severity_norm is not None and slope_norm is not None
            else severity_norm
        )
        components = {
            "burn_severity": severity_norm,
            "erosion_susceptibility": erosion_susceptibility,
            "ecological_importance": ecological_importance,
            "watershed_vulnerability": watershed_vulnerability,
            "human_exposure": human_exposure,
            "regeneration_difficulty": regeneration_difficulty,
        }
        rpi, used_weights, missing, coverage = weighted_index(components, weights)
        if rpi is None:
            priority = "FIELD_ASSESSMENT_REQUIRED"
        elif coverage < 0.50:
            priority = "FIELD_ASSESSMENT_REQUIRED"
        elif rpi < 0.25:
            priority = "LOW_PRIORITY"
        elif rpi < 0.45:
            priority = "MODERATE_PRIORITY"
        elif rpi < 0.65:
            priority = "HIGH_PRIORITY"
        else:
            priority = "URGENT_REHABILITATION"
        recommendations = _recommendations(
            severity=sector["severity"],
            slope=slope_norm,
            watershed=watershed_vulnerability,
            ecological=ecological_importance,
            priority=priority,
            overlaps=overlaps,
        )
        sectors.append(
            {
                **sector,
                "rehabilitation": {
                    "rpi": None if rpi is None else round(rpi, 4),
                    "priority": priority,
                    "factors": {
                        name: None if value is None else round(value, 4)
                        for name, value in components.items()
                    },
                    "weights_used": {name: round(value, 4) for name, value in used_weights.items()},
                    "missing_factors": missing,
                    "component_coverage": round(coverage, 4),
                    "recommendations": recommendations,
                    "overlapping_zones": [
                        {
                            "zone_id": zone["id"],
                            "name": zone["name"],
                            "category": zone["category"],
                            "criticality": zone.get("criticality"),
                            "overlap_km2": round(overlap, 4),
                        }
                        for zone, overlap in overlaps
                    ],
                    "slope_deg": sample.slope_deg if sample else None,
                    "requires_specialist_validation": True,
                },
            }
        )
    distribution = {label: {"sector_count": 0, "area_km2": 0.0} for label in PRIORITY_LABELS}
    recommendation_counts: dict[str, int] = {}
    for sector in sectors:
        rehab = sector["rehabilitation"]
        distribution[rehab["priority"]]["sector_count"] += 1
        distribution[rehab["priority"]]["area_km2"] += sector["area_km2"]
        for action in rehab["recommendations"]:
            recommendation_counts[action] = recommendation_counts.get(action, 0) + 1
    for bucket in distribution.values():
        bucket["area_km2"] = round(bucket["area_km2"], 4)
    ranked = sorted(
        sectors,
        key=lambda item: item["rehabilitation"]["rpi"] if item["rehabilitation"]["rpi"] is not None else -1,
        reverse=True,
    )
    summary = {
        "sector_count": len(sectors),
        "priority_distribution": distribution,
        "recommendation_counts": recommendation_counts,
        "top_priority_sectors": [
            {
                "sector_id": sector["sector_id"],
                "rpi": sector["rehabilitation"]["rpi"],
                "priority": sector["rehabilitation"]["priority"],
                "area_km2": sector["area_km2"],
                "dominant_recommendation": (
                    sector["rehabilitation"]["recommendations"][0]
                    if sector["rehabilitation"]["recommendations"]
                    else None
                ),
            }
            for sector in ranked[:20]
        ],
        "weights": weights,
        "statement": (
            "Rehabilitation Priority Index is a configurable policy score, not a validated ecological coefficient. "
            "All actions require forestry-specialist validation."
        ),
        "quality_flags": list(dict.fromkeys(flags)),
        "do_not_plant_everywhere": True,
    }
    return {
        "summary": summary,
        "sectors": sectors,
        "quality_flags": summary["quality_flags"],
    }


def _recommendations(
    *,
    severity: str,
    slope: float | None,
    watershed: float | None,
    ecological: float | None,
    priority: str,
    overlaps: list[tuple[dict[str, Any], float]],
) -> list[str]:
    recommendations: list[str] = []
    steep = slope is not None and slope >= 0.45
    high_severity = severity in {"HIGH_SEVERITY", "MODERATE_HIGH_SEVERITY"}
    low_severity = severity in {"LOW_SEVERITY", "UNBURNED_OR_MINIMAL_CHANGE"}
    near_settlement = any(
        any(token in str(zone.get("category", "")).lower() for token in ("town", "hospital", "settlement", "urban"))
        for zone, _ in overlaps
    )
    if high_severity and steep and (watershed or 0) > 0:
        recommendations.extend(
            [
                "Urgent soil-stabilisation assessment.",
                "Plan erosion-control measures such as mulching or suitable barriers where specialists agree.",
                "Establish watershed monitoring for post-fire sediment and runoff risk.",
            ]
        )
    elif high_severity and steep:
        recommendations.extend(
            [
                "Field assessment of erosion risk on steep slopes.",
                "Evaluate appropriate soil-protection measures with a forestry specialist.",
            ]
        )
    if low_severity or severity == "MODERATE_LOW_SEVERITY":
        recommendations.extend(
            [
                "Protect natural regeneration and avoid unnecessary intervention.",
                "Monitor vegetation recovery with comparable seasonal imagery.",
            ]
        )
    if high_severity and (ecological or 0) >= 0.75:
        recommendations.extend(
            [
                "Conduct a field ecological assessment before restoration decisions.",
                "Consider assisted natural regeneration and locally appropriate native species only if specialists confirm the need.",
            ]
        )
    if near_settlement:
        recommendations.append(
            "Review preventive vegetation management and defensible-space measures near the forest-urban interface."
        )
    if priority == "URGENT_REHABILITATION":
        recommendations.append("Schedule a specialist field inspection before the next rainy season.")
    if not recommendations:
        recommendations.append("Continue monitoring and confirm priorities through a field assessment.")
    recommendations.append("All recommended actions require validation by forestry specialists.")
    return list(dict.fromkeys(recommendations))
