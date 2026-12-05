from __future__ import annotations

from typing import Any

from ..contracts import clamp, weighted_index


TIER_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
TIER_LABELS = {
    "P0": "IMMEDIATE_LIFE_SAFETY_EMERGENCY",
    "P1": "HIGH_URGENCY",
    "P2": "SIGNIFICANT_THREAT",
    "P3": "MONITORING_AND_CONTAINMENT",
}

COMPONENT_TO_WEIGHT = {
    "human_life_risk": "human_life_risk",
    "time_urgency": "time_urgency",
    "incident_evolution": "incident_evolution",
    "smoke_health_exposure": "smoke_health_exposure",
    "critical_infrastructure": "critical_infrastructure",
    "material_exposure": "material_exposure",
    "environmental_importance": "environmental_importance",
}


def assign_tier(assessment: dict[str, Any], sectors: list[dict[str, Any]]) -> tuple[str, list[str], list[str]]:
    reasons: list[str] = []
    flags: list[str] = []
    population = assessment["population"]
    time = assessment["time"]
    evolution = assessment["evolution"]
    components = assessment["components"]
    smoke = assessment["smoke"]
    trapped = population.get("verified_trapped_people")
    if trapped:
        reasons.append(f"{trapped} verified trapped person(s) reported by an operator.")
        return "P0", reasons, flags

    populated_threatened = [
        sector
        for sector in sectors
        if sector.get("population_counted")
        and (sector.get("population_estimate") or 0) > 0
        and sector.get("eti_minutes") is not None
    ]
    imminent_populated = [
        sector
        for sector in populated_threatened
        if sector["eti_minutes"] <= 30
    ]
    critical_threatened = [
        sector
        for sector in sectors
        if (
            sector.get("vulnerable_facility")
            or sector.get("critical_infrastructure")
            or sector.get("sector_type") in {"HOSPITAL", "SCHOOL", "CRITICAL_INFRASTRUCTURE"}
        )
        and sector.get("eti_minutes") is not None
    ]
    imminent_critical = [
        sector for sector in critical_threatened if sector["eti_minutes"] <= 30
    ]
    slack = time.get("response_slack_minutes")
    if imminent_populated or imminent_critical:
        names = ", ".join(
            sector["name"] for sector in (imminent_populated + imminent_critical)[:3]
        )
        reasons.append(f"Imminent impact within 30 minutes for: {names}.")
        return "P0", reasons, flags
    if populated_threatened and slack is not None and slack <= 0:
        reasons.append(
            "Populated areas are threatened and the estimated response slack is "
            f"{slack:.0f} minutes."
        )
        return "P0", reasons, flags
    if (
        components.get("human_life_risk") is not None
        and components["human_life_risk"] >= 0.75
        and components.get("time_urgency") is not None
        and components["time_urgency"] >= 0.75
    ):
        reasons.append("Human-life risk and time urgency are both very high.")
        return "P0", reasons, flags

    rapid_expansion = (
        evolution.get("state") in {"RAPIDLY_EXPANDING", "INTENSIFYING", "POSSIBLE_REACTIVATION"}
        or (components.get("incident_evolution") or 0) >= 0.75
    )
    if rapid_expansion and populated_threatened:
        reasons.append(
            f"Rapid incident evolution ({evolution.get('state')}) with populated areas threatened."
        )
        return "P1", reasons, flags
    if (smoke.get("sensitive_facility_peak_index") or 0) >= 0.45 and smoke.get("available"):
        reasons.append(
            "Smoke exposure affects a sensitive facility with a relative index of "
            f"{smoke['sensitive_facility_peak_index']:.2f}."
        )
        return "P1", reasons, flags
    if any(sector["eti_minutes"] <= 60 for sector in critical_threatened):
        reasons.append("Critical infrastructure is threatened within 60 minutes.")
        return "P1", reasons, flags
    if (
        components.get("human_life_risk") is not None
        and components["human_life_risk"] >= 0.60
        and (components.get("time_urgency") or 0) >= 0.60
    ):
        reasons.append("Substantial human-life exposure combined with high time urgency.")
        return "P1", reasons, flags
    if population.get("population_unknown_sector_count") and any(
        sector.get("sector_type") in {"RESIDENTIAL", "HOSPITAL", "SCHOOL"}
        and (sector.get("eti_minutes") is None or sector["eti_minutes"] <= 180)
        for sector in sectors
    ):
        reasons.append(
            "A populated or vulnerable sector is threatened but its population is unknown; "
            "urgent verification is required."
        )
        flags.append("urgent_verification_required_population_unknown")
        return "P1", reasons, flags

    if (components.get("environmental_importance") or 0) > 0:
        reasons.append("Protected ecosystem or important forest area is exposed.")
        return "P2", reasons, flags
    if populated_threatened:
        reasons.append(
            "Populated areas are threatened but the estimated impact time allows more response preparation."
        )
        return "P2", reasons, flags
    if (components.get("material_exposure") or 0) > 0:
        reasons.append("Material or agricultural assets are exposed.")
        return "P2", reasons, flags
    if assessment["components"].get("incident_evolution") is None:
        reasons.append("Incident evolution is unknown and could not be classified.")
        flags.append("verification_required_insufficient_temporal_observations")
        if sectors:
            return "P2", reasons, flags
        return "P3", reasons, flags
    reasons.append("No imminent human-life or critical-infrastructure exposure was identified.")
    if assessment["components"].get("human_life_risk") is None:
        flags.append("human_exposure_unknown_verify_before_low_priority")
    return "P3", reasons, flags


def score_priority(assessment: dict[str, Any], weights) -> dict[str, Any]:
    components = {
        COMPONENT_TO_WEIGHT[name]: assessment["components"].get(name)
        for name in COMPONENT_TO_WEIGHT
    }
    score, used, missing, coverage = weighted_index(components, weights.model_dump())
    return {
        "relative_priority_score": None if score is None else round(score * 100.0, 2),
        "score_scale": "0-100 relative policy score; not a probability or lives-saved estimate.",
        "weights_used": {name: round(value, 4) for name, value in used.items()},
        "missing_components": missing,
        "component_coverage": round(coverage, 4),
    }


def rank_incident(assessment: dict[str, Any], sectors: list[dict[str, Any]], weights) -> dict[str, Any]:
    tier, reasons, tier_flags = assign_tier(assessment, sectors)
    scoring = score_priority(assessment, weights)
    components = assessment["components"]
    contributions = []
    for name, weight in weights.model_dump().items():
        value = components.get(name)
        if value is None:
            continue
        contributions.append(
            {
                "component": name,
                "value": round(value, 4),
                "weight": weight,
                "contribution": round(value * weight, 4),
            }
        )
    contributions.sort(key=lambda item: item["contribution"], reverse=True)
    dominant = contributions[:3]
    reason_lines = list(reasons)
    for item in dominant:
        label = item["component"].replace("_", " ").title()
        reason_lines.append(f"{label} component is {item['value']:.2f}.")
    if assessment["time"].get("eti_minutes") is not None:
        reason_lines.append(
            f"Estimated time to impact is {assessment['time']['eti_minutes']} minutes."
        )
    if assessment["time"].get("response_slack_minutes") is not None:
        reason_lines.append(
            "Estimated response slack is "
            f"{assessment['time']['response_slack_minutes']:.0f} minutes."
        )
    if assessment["evolution"].get("state"):
        reason_lines.append(f"Temporal evolution state is {assessment['evolution']['state']}.")
    if assessment["smoke"].get("relative_peak_index") is not None:
        reason_lines.append(
            "Relative smoke exposure peak is "
            f"{assessment['smoke']['relative_peak_index']:.2f} (not AQI)."
        )
    if scoring["relative_priority_score"] is None:
        score_text = "unavailable"
    else:
        score_text = f"{scoring['relative_priority_score']:.0f}/100"
    explanation = {
        "tier": tier,
        "tier_label": TIER_LABELS[tier],
        "headline": f"{tier} — {TIER_LABELS[tier].replace('_', ' ').title()}",
        "relative_priority_score": scoring["relative_priority_score"],
        "score_text": score_text,
        "reasons": reason_lines,
        "dominant_factors": dominant,
        "recommended_action": recommended_action(tier, assessment),
        "human_decision_required": True,
    }
    flags = list(dict.fromkeys(assessment["quality_flags"] + tier_flags))
    if scoring["component_coverage"] < 0.50:
        flags.append("priority_component_coverage_low")
    return {
        **assessment,
        "priority_tier": tier,
        "tier_label": TIER_LABELS[tier],
        "tier_order": TIER_ORDER[tier],
        "priority_score": scoring["relative_priority_score"],
        "priority_score_scale": scoring["score_scale"],
        "weights_used": scoring["weights_used"],
        "missing_components": scoring["missing_components"],
        "component_coverage": scoring["component_coverage"],
        "dominant_factors": dominant,
        "explanation": explanation,
        "quality_flags": flags,
    }


def recommended_action(tier: str, assessment: dict[str, Any]) -> str:
    base = {
        "P0": "Immediate operator review and allocation of feasible life-safety resources; do not authorize unsafe intervention.",
        "P1": "Urgent multi-agency review, pre-positioning where feasible, and verification of exposure estimates.",
        "P2": "Plan intervention and monitoring; confirm access and resource availability with responsible authorities.",
        "P3": "Continue monitoring and verification; re-prioritize when new observations arrive.",
    }[tier]
    slack = assessment["time"].get("response_slack_minutes")
    if slack is not None and slack < 0:
        base += (
            " Standard response may not arrive before predicted impact; trigger an alternative-response review."
        )
    return base


def rank_sectors(sectors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ranked = []
    for sector in sectors:
        eti = sector.get("eti_minutes")
        population = sector.get("population_estimate") if sector.get("population_counted") else None
        critical = bool(
            sector.get("vulnerable_facility")
            or sector.get("critical_infrastructure")
            or sector.get("sector_type") in {"HOSPITAL", "SCHOOL", "CRITICAL_INFRASTRUCTURE"}
        )
        if population and eti is not None and eti <= 30:
            tier = "P0"
        elif critical and eti is not None and eti <= 60:
            tier = "P1"
        elif eti is not None and eti <= 180:
            tier = "P2"
        elif eti is None and critical:
            tier = "P2"
        else:
            tier = "P3"
        time_score = 0.0 if eti is None else clamp(1.0 - eti / 360.0)
        population_score = 0.0 if population is None else clamp((population or 0) / 20_000.0)
        type_score = 1.0 if sector.get("vulnerable_facility") else 0.75 if critical else 0.4 if population else 0.2
        score = 0.35 * time_score + 0.40 * population_score + 0.25 * type_score
        reasons = []
        if population is not None:
            reasons.append(f"Known population estimate: {population}.")
        if eti is not None:
            reasons.append(f"Estimated impact in {eti} minutes.")
        if critical:
            reasons.append("Critical or vulnerable facility.")
        if population is None:
            reasons.append("Population unknown or counted under another incident; not treated as zero exposure.")
        ranked.append(
            {
                **sector,
                "sector_priority_tier": tier,
                "sector_priority_score": round(score * 100.0, 2),
                "sector_priority_reasons": reasons,
                "human_decision_required": True,
            }
        )
    tier_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    ranked.sort(
        key=lambda item: (
            tier_order[item["sector_priority_tier"]],
            -(item["sector_priority_score"] or 0),
            item["sector_id"],
        )
    )
    for index, sector in enumerate(ranked, start=1):
        sector["sector_rank"] = index
    return ranked
