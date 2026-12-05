from __future__ import annotations

import math
from typing import Any

from ..contracts import clamp, weighted_index
from ..geo import metric_distance_m


EVOLUTION_SCORES = {
    "RAPIDLY_EXPANDING": 0.95,
    "INTENSIFYING": 0.80,
    "POSSIBLE_REACTIVATION": 0.75,
    "NEWLY_DETECTED": 0.60,
    "PERSISTENT": 0.55,
    "STABLE": 0.35,
    "STATIONARY_SOURCE": 0.40,
    "DECLINING": 0.15,
    "INSUFFICIENT_OBSERVATIONS": None,
}

CRITICALITY_SCORE = {"CRITICAL": 1.0, "HIGH": 0.8, "WARNING": 0.55, "INFO": 0.3}


def _travel_minutes(resource: dict[str, Any], lon: float, lat: float) -> float:
    distance = metric_distance_m(resource["lon"], resource["lat"], lon, lat)
    travel = distance / 1000.0 / max(1.0, float(resource.get("speed_kmh") or 50.0)) * 60.0
    dispatch_delay = (1.0 - float(resource.get("readiness") or 0.8)) * 10.0
    return travel + dispatch_delay


def nearest_available(resources: list[dict[str, Any]], lon: float, lat: float) -> dict[str, Any] | None:
    candidates = [resource for resource in resources if resource.get("available", True)]
    if not candidates:
        return None
    best = min(candidates, key=lambda resource: _travel_minutes(resource, lon, lat))
    minutes = _travel_minutes(best, lon, lat)
    return {
        "resource_id": best.get("resource_id"),
        "resource_type": best.get("resource_type"),
        "travel_minutes": round(minutes, 2),
        "distance_km": round(
            metric_distance_m(best["lon"], best["lat"], lon, lat) / 1000.0,
            3,
        ),
        "synthetic": bool(best.get("synthetic")),
        "readiness": best.get("readiness"),
    }


def _population_risk(value: int | None) -> float | None:
    if value is None:
        return None
    return clamp(math.log1p(max(0, value)) / math.log1p(250_000))


def _temporal(service, incident_id: str, request) -> tuple[dict[str, Any] | None, list[str]]:
    payload = service.temporal.latest(incident_id)
    flags: list[str] = []
    if payload is None and getattr(request, "include_temporal_refresh", False):
        from ..temporal_intelligence.contracts import TemporalRefreshRequest

        try:
            payload = service.temporal.refresh_incident(
                incident_id,
                TemporalRefreshRequest(incident_id=incident_id),
            )
        except Exception as exc:  # pragma: no cover - defensive boundary
            flags.append(f"temporal_refresh_failed:{type(exc).__name__}")
    if payload is None:
        flags.append("temporal_intelligence_not_available")
    return payload, flags


def assess_incident(
    service,
    *,
    incident_id: str,
    centre: dict[str, float],
    sectors: list[dict[str, Any]],
    inventory: list[dict[str, Any]],
    request,
    observation: Any = None,
) -> dict[str, Any]:
    flags: list[str] = []
    evidence: list[str] = []
    lon, lat = centre["lon"], centre["lat"]

    counted = [sector for sector in sectors if sector.get("population_counted")]
    population_known = [sector for sector in counted if sector.get("population_estimate") is not None]
    population_total = (
        sum(int(sector["population_estimate"]) for sector in population_known)
        if population_known
        else None
    )
    imminent = [
        sector
        for sector in population_known
        if sector.get("eti_minutes") is not None and sector["eti_minutes"] <= 60
    ]
    population_imminent = sum(int(sector["population_estimate"]) for sector in imminent)
    population_unknown_sectors = [
        sector
        for sector in sectors
        if sector.get("sector_type") in {"RESIDENTIAL", "HOSPITAL", "SCHOOL"}
        and sector.get("population_estimate") is None
    ]
    if population_unknown_sectors:
        flags.append("population_unknown_for_threatened_sectors_not_zero_exposure")

    vulnerable = [sector for sector in sectors if sector.get("vulnerable_facility")]
    vulnerable_threatened = [
        sector
        for sector in vulnerable
        if sector.get("eti_minutes") is None or sector["eti_minutes"] <= 180
    ]

    smoke_payload = None
    if getattr(request, "include_smoke", True):
        smoke_payload = service.smoke.latest(incident_id)
    smoke_score = None
    smoke_max_index = None
    smoke_sensitive_index = None
    smoke_earliest_arrival = None
    if smoke_payload:
        exposures = smoke_payload.get("health_exposure") or []
        if exposures:
            smoke_max_index = max(
                float(item.get("relative_smoke_exposure_index") or 0.0) for item in exposures
            )
            sensitive = [
                float(item.get("relative_smoke_exposure_index") or 0.0)
                for item in exposures
                if item.get("sensitive_facility")
            ]
            smoke_sensitive_index = max(sensitive) if sensitive else 0.0
            smoke_score = clamp(smoke_max_index + (0.10 if smoke_sensitive_index >= 0.45 else 0.0))
            smoke_earliest_arrival = (
                smoke_payload.get("health_exposure_summary") or {}
            ).get("earliest_smoke_arrival_minutes")
            evidence.append(
                f"Latest smoke assessment reports a relative exposure index of {smoke_max_index:.2f}."
            )
    else:
        flags.append("smoke_assessment_not_available")

    verified_trapped = None
    route_unavailable = None
    if observation is not None:
        verified_trapped = observation.verified_trapped_people
        route_unavailable = observation.verified_evacuation_route_unavailable
        if verified_trapped:
            evidence.append(f"Operator reports {verified_trapped} verified trapped person(s).")
        if route_unavailable:
            evidence.append("Operator reports that a verified evacuation route is unavailable.")
            flags.append("verified_evacuation_route_unavailable")

    evacuation_difficulty = None
    if route_unavailable:
        evacuation_difficulty = 1.0
    elif population_known and any(
        sector.get("eti_minutes") is not None and sector["eti_minutes"] <= 60
        for sector in population_known
    ):
        evacuation_difficulty = 0.6

    population_risk = _population_risk(population_total)
    vulnerable_risk = 0.9 if vulnerable_threatened else (0.4 if vulnerable else None)
    human_components = {
        "population_exposure": population_risk,
        "vulnerable_facilities": vulnerable_risk,
        "smoke_exposure": smoke_score,
        "evacuation_difficulty": evacuation_difficulty,
    }
    human_life_risk, human_weights, human_missing, human_coverage = weighted_index(
        human_components,
        {
            "population_exposure": 0.55,
            "vulnerable_facilities": 0.20,
            "smoke_exposure": 0.15,
            "evacuation_difficulty": 0.10,
        },
    )
    if verified_trapped:
        human_life_risk = 1.0
    if human_life_risk is None and population_unknown_sectors:
        flags.append("human_life_risk_unknown_pending_verification")
    if human_missing:
        flags.append("human_life_components_missing:" + ",".join(human_missing))

    eti_values = [
        int(sector["eti_minutes"])
        for sector in sectors
        if sector.get("eti_minutes") is not None
    ]
    eti_minutes = min(eti_values) if eti_values else None
    prep_minutes = float(getattr(request, "model_parameters", {}).get("preparation_minutes", 15.0))
    nearest = nearest_available(inventory, lon, lat)
    response_time = nearest["travel_minutes"] if nearest else None
    response_slack = (
        eti_minutes - response_time - prep_minutes
        if eti_minutes is not None and response_time is not None
        else None
    )
    time_components: dict[str, float | None] = {
        "response_slack": None,
        "time_to_impact": None if eti_minutes is None else round(1.0 - clamp(eti_minutes / 720.0), 4),
    }
    if response_slack is not None:
        if response_slack <= 0:
            time_components["response_slack"] = 1.0
        elif response_slack <= 15:
            time_components["response_slack"] = 0.9
        elif response_slack <= 30:
            time_components["response_slack"] = 0.75
        elif response_slack <= 60:
            time_components["response_slack"] = 0.55
        elif response_slack <= 120:
            time_components["response_slack"] = 0.35
        elif response_slack <= 240:
            time_components["response_slack"] = 0.20
        else:
            time_components["response_slack"] = 0.10
    time_urgency, time_weights, time_missing, time_coverage = weighted_index(
        time_components,
        {"response_slack": 0.65, "time_to_impact": 0.35},
    )
    if eti_minutes is not None:
        evidence.append(f"Earliest estimated impact is {eti_minutes} minutes.")
    if response_time is not None:
        evidence.append(
            f"Nearest available resource is {response_time:.0f} minutes away before preparation."
        )
    if response_slack is not None:
        evidence.append(f"Estimated response slack is {response_slack:.0f} minutes.")
        if response_slack <= 0:
            flags.append("negative_response_slack_alternative_response_review_required")
    else:
        flags.append("response_slack_unknown")

    temporal, temporal_flags = _temporal(service, incident_id, request)
    flags.extend(temporal_flags)
    evolution_score = None
    evolution_state = None
    if temporal:
        evolution_state = temporal.get("evolution_state")
        base = EVOLUTION_SCORES.get(str(evolution_state), None)
        if base is not None:
            evolution_score = base
            growth = temporal.get("detection_growth_rate")
            expansion = temporal.get("spatial_expansion_km2_per_hour")
            if isinstance(growth, (int, float)) and growth > 0:
                evolution_score += min(0.10, growth * 0.05)
            if isinstance(expansion, (int, float)) and expansion > 0:
                evolution_score += min(0.10, expansion * 0.10)
            evolution_score = clamp(evolution_score)
        evidence.append(f"Temporal evolution state: {evolution_state}.")

    critical_sectors = [
        sector
        for sector in sectors
        if sector.get("sector_type") in {"HOSPITAL", "SCHOOL", "CRITICAL_INFRASTRUCTURE"}
        or sector.get("critical_infrastructure")
    ]
    critical_scores = []
    for sector in critical_sectors:
        eti = sector.get("eti_minutes")
        if eti is None:
            continue
        if eti <= 0:
            score = 1.0
        elif eti <= 30:
            score = 0.95
        elif eti <= 60:
            score = 0.80
        elif eti <= 180:
            score = 0.60
        elif eti <= 360:
            score = 0.40
        else:
            score = 0.25
        critical_scores.append(score)
    critical_infrastructure_risk = max(critical_scores) if critical_scores else None
    if critical_sectors and critical_infrastructure_risk is None:
        flags.append("critical_infrastructure_impact_time_unknown")

    protected = [
        sector for sector in sectors if sector.get("sector_type") == "PROTECTED_ECOSYSTEM"
    ]
    environmental_scores = []
    for sector in protected:
        criticality = CRITICALITY_SCORE.get(str(sector.get("criticality") or "INFO").upper(), 0.3)
        area = float(sector.get("area_km2") or 0.0)
        environmental_scores.append(clamp(0.6 * criticality + 0.4 * min(1.0, area / 50.0)))
    environmental_importance = max(environmental_scores) if environmental_scores else None

    material_exposure = None
    flags.append("economic_material_value_data_unavailable")

    components = {
        "human_life_risk": human_life_risk,
        "time_urgency": time_urgency,
        "incident_evolution": evolution_score,
        "smoke_health_exposure": smoke_score,
        "critical_infrastructure": critical_infrastructure_risk,
        "material_exposure": material_exposure,
        "environmental_importance": environmental_importance,
    }
    component_notes = {
        "human_life_risk": "Population exposure is a log-scaled estimate from known zone populations; unknown is not zero.",
        "time_urgency": "Combines estimated impact time with response slack and preparation time.",
        "incident_evolution": "Rule-based temporal state and thermal growth; not a calibrated spread probability.",
        "smoke_health_exposure": "Relative smoke exposure index, not AQI or measured concentration.",
        "critical_infrastructure": "Based on mapped critical facilities and estimated impact time.",
        "material_exposure": "Unavailable: no economic asset-value dataset was supplied; not treated as zero.",
        "environmental_importance": "Protected-area criticality and mapped area; not an ecological valuation.",
    }
    response_feasibility = None
    if response_slack is not None:
        # Zero slack is a coin-flip at best; positive slack raises feasibility,
        # negative slack lowers it.  This is a planning indicator, not a
        # dispatch authorization.
        response_feasibility = clamp(0.5 + response_slack / 360.0)
    if response_slack is not None and response_slack < 0:
        flags.append("standard_intervention_may_not_arrive_before_impact")

    return {
        "incident_id": incident_id,
        "centre": centre,
        "sector_count": len(sectors),
        "population": {
            "known_total_estimate": population_total,
            "imminent_estimate": population_imminent if population_known else None,
            "population_known_sector_count": len(population_known),
            "population_unknown_sector_count": len(population_unknown_sectors),
            "verified_trapped_people": verified_trapped,
            "vulnerable_facility_count": len(vulnerable),
            "vulnerable_facilities_threatened": len(vulnerable_threatened),
        },
        "smoke": {
            "available": smoke_payload is not None,
            "relative_peak_index": smoke_max_index,
            "sensitive_facility_peak_index": smoke_sensitive_index,
            "earliest_smoke_arrival_minutes": smoke_earliest_arrival,
            "aqi_available": False,
        },
        "time": {
            "eti_minutes": eti_minutes,
            "response_time_minutes": response_time,
            "preparation_minutes": prep_minutes,
            "response_slack_minutes": None if response_slack is None else round(response_slack, 2),
            "nearest_resource": nearest,
        },
        "evolution": {
            "state": evolution_state,
            "available": temporal is not None,
            "frp_trend": temporal.get("frp_trend") if temporal else None,
            "detection_growth_rate": temporal.get("detection_growth_rate") if temporal else None,
            "spatial_expansion_km2_per_hour": temporal.get("spatial_expansion_km2_per_hour") if temporal else None,
        },
        "components": {
            name: None if value is None else round(value, 4) for name, value in components.items()
        },
        "component_notes": component_notes,
        "human_life_weights": {name: round(value, 4) for name, value in human_weights.items()},
        "human_life_missing": human_missing,
        "human_life_coverage": round(human_coverage, 4),
        "time_weights": {name: round(value, 4) for name, value in time_weights.items()},
        "time_missing": time_missing,
        "time_coverage": round(time_coverage, 4),
        "critical_infrastructure_count": len(critical_sectors),
        "response_feasibility": None if response_feasibility is None else round(response_feasibility, 4),
        "evidence": evidence,
        "quality_flags": list(dict.fromkeys(flags)),
    }
