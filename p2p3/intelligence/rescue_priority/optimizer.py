from __future__ import annotations

import math
from datetime import timedelta
from typing import Any

from ..contracts import iso, utc_now
from ..geo import metric_distance_m
from .resource_inventory import inventory_summary


TIER_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
BASE_REQUIREMENTS = {
    "RESIDENTIAL": {
        "FIREFIGHTING_TEAM": 2,
        "FIRE_TRUCK": 1,
        "AMBULANCE": 1,
        "CIVIL_PROTECTION": 1,
    },
    "HOSPITAL": {
        "AMBULANCE": 1,
        "FIREFIGHTING_TEAM": 1,
        "CIVIL_PROTECTION": 1,
    },
    "SCHOOL": {
        "AMBULANCE": 1,
        "CIVIL_PROTECTION": 1,
    },
    "CRITICAL_INFRASTRUCTURE": {
        "FIREFIGHTING_TEAM": 1,
        "FIRE_TRUCK": 1,
        "UAV": 1,
    },
    "PROTECTED_ECOSYSTEM": {
        "FIREFIGHTING_TEAM": 1,
        "UAV": 1,
    },
    "FOREST_SECTOR": {
        "FIREFIGHTING_TEAM": 1,
        "UAV": 1,
    },
    "OTHER_ASSET": {
        "UAV": 1,
    },
    "INCIDENT_PERIMETER": {
        "UAV": 1,
    },
}


def requirements_for_sector(sector: dict[str, Any]) -> dict[str, int]:
    sector_type = str(sector.get("sector_type") or "OTHER_ASSET")
    requirements = dict(BASE_REQUIREMENTS.get(sector_type, BASE_REQUIREMENTS["OTHER_ASSET"]))
    tier = sector.get("sector_priority_tier")
    if tier == "P0":
        requirements["FIREFIGHTING_TEAM"] = requirements.get("FIREFIGHTING_TEAM", 0) + 1
        if sector_type == "RESIDENTIAL":
            requirements["AMBULANCE"] = max(1, requirements.get("AMBULANCE", 0))
    elif tier == "P1":
        if sector_type == "RESIDENTIAL":
            requirements["FIRE_TRUCK"] = requirements.get("FIRE_TRUCK", 0) + 1
    elif tier == "P3":
        requirements = {key: min(1, value) for key, value in requirements.items()}
    return {key: value for key, value in requirements.items() if value > 0}


def _travel_minutes(resource: dict[str, Any], lon: float, lat: float) -> float:
    distance = metric_distance_m(resource["lon"], resource["lat"], lon, lat)
    travel = distance / 1000.0 / max(1.0, float(resource.get("speed_kmh") or 50.0)) * 60.0
    return travel + (1.0 - float(resource.get("readiness") or 0.8)) * 10.0


def _resource_can_serve(resource: dict[str, Any], required_type: str, sector: dict[str, Any]) -> bool:
    if not resource.get("available", True):
        return False
    resource_type = str(resource.get("resource_type"))
    if resource_type == required_type:
        return True
    # A UAV can provide reconnaissance for any sector requirement, but it
    # cannot substitute for firefighting or medical capacity.
    if required_type == "UAV" and "recon" in " ".join(resource.get("capabilities") or []):
        return True
    return False


def allocate_resources(
    *,
    evaluation_id: str | None,
    incidents: list[dict[str, Any]],
    sectors: list[dict[str, Any]],
    inventory: list[dict[str, Any]],
    reserve_fraction: float,
    target_minutes: int,
    inventory_flags: list[str] | None = None,
) -> dict[str, Any]:
    generated = utc_now()
    flags = list(inventory_flags or [])
    available_by_type: dict[str, int] = {}
    initial_by_type: dict[str, int] = {}
    for resource in inventory:
        resource_type = str(resource.get("resource_type"))
        initial_by_type[resource_type] = initial_by_type.get(resource_type, 0) + 1
        if resource.get("available", True):
            available_by_type[resource_type] = available_by_type.get(resource_type, 0) + 1
    reserve_by_type = {
        resource_type: int(math.ceil(count * reserve_fraction))
        for resource_type, count in available_by_type.items()
    }
    used_resources: set[str] = set()
    remaining_by_type = dict(available_by_type)
    assignments: list[dict[str, Any]] = []
    unmet: list[dict[str, Any]] = []
    sector_results: list[dict[str, Any]] = []

    ordered_sectors = sorted(
        sectors,
        key=lambda sector: (
            TIER_ORDER.get(sector.get("sector_priority_tier"), 3),
            -(sector.get("sector_priority_score") or 0),
            sector.get("sector_id") or "",
        ),
    )
    for sector in ordered_sectors:
        requirements = requirements_for_sector(sector)
        sector_assignments = []
        sector_unmet = []
        for required_type, required_count in requirements.items():
            assigned_count = 0
            candidates = [
                resource
                for resource in inventory
                if resource.get("resource_id") not in used_resources
                and _resource_can_serve(resource, required_type, sector)
            ]
            candidates.sort(
                key=lambda resource: (
                    not _travel_minutes(resource, sector["centre"]["lon"], sector["centre"]["lat"])
                    <= (sector.get("eti_minutes") if sector.get("eti_minutes") is not None else 10**9),
                    _travel_minutes(resource, sector["centre"]["lon"], sector["centre"]["lat"]),
                    -float(resource.get("readiness") or 0.0),
                    str(resource.get("resource_id")),
                )
            )
            for resource in candidates:
                if assigned_count >= required_count:
                    break
                resource_type = str(resource.get("resource_type"))
                reserve = reserve_by_type.get(resource_type, 0)
                would_breach = remaining_by_type.get(resource_type, 0) - 1 < reserve
                p0 = sector.get("sector_priority_tier") == "P0"
                if would_breach and not p0:
                    sector_unmet.append(
                        {
                            "sector_id": sector["sector_id"],
                            "incident_id": sector["incident_id"],
                            "resource_type": required_type,
                            "missing_count": 1,
                            "reason_codes": ["REGIONAL_RESERVE_PRESERVED", "NO_FEASIBLE_ADDITIONAL_RESOURCE"],
                            "explanation": (
                                f"Available {required_type} would fall below the configured regional reserve "
                                f"of {reserve}."
                            ),
                        }
                    )
                    continue
                if would_breach and p0:
                    flags.append("regional_reserve_breached_for_p0_emergency")
                travel = _travel_minutes(resource, sector["centre"]["lon"], sector["centre"]["lat"])
                eti = sector.get("eti_minutes")
                before_impact = None if eti is None else travel <= eti
                if before_impact is False:
                    flags.append("resource_assignment_may_arrive_after_predicted_impact")
                reassignment = bool(resource.get("current_assignment")) and resource.get("available", True)
                if reassignment:
                    flags.append("committed_resource_reassignment_requires_operator_review")
                assignment_id = f"ASG-{len(assignments) + 1:04d}"
                assignment = {
                    "assignment_id": assignment_id,
                    "evaluate_id": evaluation_id,
                    "sector_id": sector["sector_id"],
                    "incident_id": sector["incident_id"],
                    "sector_name": sector["name"],
                    "resource_id": resource.get("resource_id"),
                    "resource_type": resource_type,
                    "resource_required_type": required_type,
                    "synthetic_resource": bool(resource.get("synthetic")),
                    "travel_time_minutes": round(travel, 2),
                    "estimated_arrival": iso(generated + timedelta(minutes=travel)),
                    "target_minutes": target_minutes,
                    "arrives_within_target_minutes": travel <= target_minutes,
                    "eti_minutes": eti,
                    "intervention_before_impact": before_impact,
                    "response_slack_after_arrival_minutes": (
                        None if eti is None else round(eti - travel, 2)
                    ),
                    "route_risk": "UNKNOWN_NO_ROAD_NETWORK",
                    "uav_feasibility": (
                        "UNKNOWN_WIND_AND_GO_NO_GO_CONSTRAINTS"
                        if resource_type == "UAV"
                        else None
                    ),
                    "reassignment_review_required": reassignment,
                    "reason": (
                        f"Greedy urgency-first allocation of {resource_type} to "
                        f"{sector.get('sector_priority_tier')} sector {sector['sector_id']}."
                    ),
                }
                assignments.append(assignment)
                sector_assignments.append(assignment)
                used_resources.add(str(resource.get("resource_id")))
                remaining_by_type[resource_type] = remaining_by_type.get(resource_type, 0) - 1
                assigned_count += 1
            if assigned_count < required_count:
                missing = required_count - assigned_count
                reason_codes = ["NO_COMPATIBLE_AVAILABLE_RESOURCE"]
                if not candidates:
                    reason_codes.append("NO_RESOURCE_OF_REQUIRED_TYPE")
                sector_unmet.append(
                    {
                        "sector_id": sector["sector_id"],
                        "incident_id": sector["incident_id"],
                        "resource_type": required_type,
                        "missing_count": missing,
                        "reason_codes": reason_codes,
                        "explanation": (
                            f"Only {assigned_count} of {required_count} required {required_type} "
                            f"could be assigned."
                        ),
                    }
                )
        unmet.extend(sector_unmet)
        sector_results.append(
            {
                "sector_id": sector["sector_id"],
                "incident_id": sector["incident_id"],
                "sector_priority_tier": sector.get("sector_priority_tier"),
                "requirements": requirements,
                "assigned_count": len(sector_assignments),
                "unmet_count": sum(item["missing_count"] for item in sector_unmet),
                "covered": len(sector_assignments) >= sum(requirements.values()),
            }
        )

    reserve_status = {
        resource_type: {
            "initial_available": available_by_type.get(resource_type, 0),
            "remaining": remaining_by_type.get(resource_type, 0),
            "required_reserve": reserve_by_type.get(resource_type, 0),
            "reserve_intact": remaining_by_type.get(resource_type, 0) >= reserve_by_type.get(resource_type, 0),
        }
        for resource_type in sorted(initial_by_type)
    }
    p0_sectors = [sector for sector in sector_results if sector["sector_priority_tier"] == "P0"]
    p0_covered = [sector for sector in p0_sectors if sector["covered"]]
    total_required = sum(sum(result["requirements"].values()) for result in sector_results)
    summary = {
        "evaluation_id": evaluation_id,
        "generated_at": iso(generated),
        "sector_count": len(sector_results),
        "requirement_count": total_required,
        "assigned_count": len(assignments),
        "unmet_count": sum(item["missing_count"] for item in unmet),
        "fully_covered_sector_count": sum(1 for result in sector_results if result["covered"]),
        "unserved_sector_count": sum(1 for result in sector_results if not result["covered"]),
        "p0_sector_count": len(p0_sectors),
        "p0_covered_sector_count": len(p0_covered),
        "p0_coverage_fraction": round(len(p0_covered) / len(p0_sectors), 4) if p0_sectors else None,
        "assignments_within_target_minutes": sum(
            1 for item in assignments if item["arrives_within_target_minutes"]
        ),
        "assignments_after_target_minutes": sum(
            1 for item in assignments if not item["arrives_within_target_minutes"]
        ),
        "reserve": reserve_status,
        "reserve_fraction": reserve_fraction,
        "target_minutes": target_minutes,
        "inventory": inventory_summary(inventory),
        "lives_saved_estimate": None,
        "intervention_effect_model_available": False,
        "statement": (
            "Greedy urgency-first allocation. Assignments are recommendations for human review; "
            "no lives-saved estimate is made and no unsafe dispatch is authorized."
        ),
    }
    if not inventory:
        flags.append("no_resource_inventory_available")
    if not assignments:
        flags.append("no_resources_assigned")
    return {
        "plan_id": f"PLAN-{generated.strftime('%Y%m%d%H%M%S')}" if evaluation_id is None else f"PLAN-{evaluation_id}",
        "evaluate_id": evaluation_id,
        "generated_at": iso(generated),
        "assignments": assignments,
        "unmet_needs": unmet,
        "sector_coverage": sector_results,
        "summary": summary,
        "quality_flags": list(dict.fromkeys(flags)),
        "assumptions": [
            "Resource inventory is synthetic unless explicitly supplied by the operator.",
            "Each resource is assigned to at most one sector in this MVP; capacity sharing is not modelled.",
            "Travel time is straight-line distance divided by effective speed plus a readiness delay.",
            "Road-network accessibility, fuel, water supply and UAV GO/NO-GO constraints are not available.",
            "Regional reserve is preserved unless a P0 life-safety emergency requires otherwise.",
        ],
        "uncertainty": {
            "kind": "greedy-resource-allocation",
            "calibrated_probability": False,
            "lives_saved_estimate": None,
            "statement": "Planning recommendation only; not a validated intervention-effect model.",
        },
    }


def _assignment_keys(plan: dict[str, Any]) -> set[tuple[str, str]]:
    return {
        (str(item.get("sector_id")), str(item.get("resource_id")))
        for item in plan.get("assignments", [])
    }


def compare_plans(baseline: dict[str, Any], scenario: dict[str, Any]) -> dict[str, Any]:
    baseline_keys = _assignment_keys(baseline)
    scenario_keys = _assignment_keys(scenario)
    newly_assigned = sorted(scenario_keys - baseline_keys)
    removed = sorted(baseline_keys - scenario_keys)
    return {
        "baseline_plan_id": baseline.get("plan_id"),
        "scenario_plan_id": scenario.get("plan_id"),
        "assigned_baseline": len(baseline.get("assignments", [])),
        "assigned_scenario": len(scenario.get("assignments", [])),
        "assigned_delta": len(scenario.get("assignments", [])) - len(baseline.get("assignments", [])),
        "unmet_delta": scenario["summary"]["unmet_count"] - baseline["summary"]["unmet_count"],
        "p0_coverage_delta": (
            None
            if baseline["summary"]["p0_coverage_fraction"] is None
            or scenario["summary"]["p0_coverage_fraction"] is None
            else round(
                scenario["summary"]["p0_coverage_fraction"]
                - baseline["summary"]["p0_coverage_fraction"],
                4,
            )
        ),
        "assignments_within_target_delta": (
            scenario["summary"]["assignments_within_target_minutes"]
            - baseline["summary"]["assignments_within_target_minutes"]
        ),
        "new_assignments": [
            {"sector_id": sector_id, "resource_id": resource_id}
            for sector_id, resource_id in newly_assigned
        ],
        "removed_assignments": [
            {"sector_id": sector_id, "resource_id": resource_id}
            for sector_id, resource_id in removed
        ],
        "statement": "What-if comparison only; no claim of improved safety outcomes.",
    }
