from __future__ import annotations

from typing import Any

from shapely.geometry import Point, mapping

from ..contracts import envelope, utc_now
from ..geo import metric_distance_m
from .contracts import ResourceOptimizationRequest
from .coverage import _base_records, _risk_assessment, _targets_from_risk, _targets_from_zones


def _candidate_sites(
    targets: list[dict[str, Any]],
    bases: list[dict[str, Any]],
    *,
    include_existing: bool,
) -> list[dict[str, Any]]:
    candidates = []
    if include_existing:
        for base in bases:
            candidates.append(
                {
                    "site_id": f"EXISTING-{base['base_id']}",
                    "name": base["name"],
                    "lon": base["lon"],
                    "lat": base["lat"],
                    "site_type": "EXISTING_BASE",
                    "existing_base_id": base["base_id"],
                    "geometry": mapping(Point(base["lon"], base["lat"])),
                }
            )
    for target in targets:
        candidates.append(
            {
                "site_id": f"STAGING-{target['target_id']}",
                "name": f"Candidate staging near {target['name']}",
                "lon": target["lon"],
                "lat": target["lat"],
                "site_type": "CANDIDATE_TEMPORARY_STAGING",
                "existing_base_id": None,
                "target_geometry": target.get("geometry"),
                "geometry": mapping(Point(target["lon"], target["lat"])),
            }
        )
    return candidates


def _coverage_for_site(
    site: dict[str, Any],
    targets: list[dict[str, Any]],
    *,
    speed_kmh: float,
    target_minutes: int,
) -> list[str]:
    covered = []
    for target in targets:
        distance = metric_distance_m(site["lon"], site["lat"], target["lon"], target["lat"])
        minutes = distance / 1000.0 / max(1.0, speed_kmh) * 60.0
        if minutes <= target_minutes:
            covered.append(target["target_id"])
    return covered


def _coverage_by_bases(
    bases: list[dict[str, Any]],
    targets: list[dict[str, Any]],
    *,
    target_minutes: int,
) -> set[str]:
    covered: set[str] = set()
    for base in bases:
        covered.update(
            _coverage_for_site(
                base,
                targets,
                speed_kmh=float(base["speed_kmh"]),
                target_minutes=target_minutes,
            )
        )
    return covered


def optimize_distribution(service, request: ResourceOptimizationRequest) -> dict[str, Any]:
    generated = utc_now()
    bases, flags = _base_records(service, request)  # type: ignore[arg-type]
    assessment, risk_flags = _risk_assessment(service, request)  # type: ignore[arg-type]
    flags.extend(risk_flags)

    if assessment is not None:
        targets = _targets_from_risk(assessment, request.candidate_high_risk_cells)
        target_source = "FIRE_RISK_HIGH_RISK_CELLS"
    else:
        targets = _targets_from_zones(service.zones.list())
        target_source = "PROTECTED_ZONES"
        flags.append("no_fire_risk_assessment_targets_from_critical_zones")
    if not targets:
        return {
            **envelope(
                module="recovery_intelligence",
                generated_at=generated,
                scenario_scope="RECOVERY_RESOURCE_OPTIMIZATION",
                data_sources=[str(service.datasets.depots_path)],
                quality_flags=flags + ["no_targets_for_optimization"],
                assumptions=[
                    "Optimization requires a FireRisk assessment or protected-zone targets.",
                    "No target coverage is invented when inputs are absent.",
                ],
            ),
            "optimization_available": False,
            "baseline": None,
            "recommended": None,
            "quality_flags": flags + ["no_targets_for_optimization"],
        }

    effective_speed = float(request.model_parameters.get("staging_speed_kmh", 50.0))
    if effective_speed <= 0:
        raise ValueError("staging_speed_kmh must be positive")
    target_minutes = request.target_minutes
    baseline_covered = _coverage_by_bases(bases, targets, target_minutes=target_minutes)
    targets_by_id = {target["target_id"]: target for target in targets}
    candidates = _candidate_sites(
        targets,
        bases,
        include_existing=request.include_existing_bases_as_candidates,
    )
    existing_baseline_ids = {base["base_id"] for base in bases}

    uncovered = set(targets_by_id) - baseline_covered
    selected: list[dict[str, Any]] = []
    used_candidate_ids: set[str] = set()
    for _ in range(request.budget):
        best = None
        for candidate in candidates:
            if candidate["site_id"] in used_candidate_ids:
                continue
            if (
                candidate["site_type"] == "EXISTING_BASE"
                and candidate["existing_base_id"] in existing_baseline_ids
            ):
                # Existing bases already contribute to the baseline; selecting
                # them again would falsely claim coverage improvement.
                continue
            covered = set(
                _coverage_for_site(
                    candidate,
                    targets,
                    speed_kmh=effective_speed,
                    target_minutes=target_minutes,
                )
            )
            new_ids = covered & uncovered
            if not new_ids:
                continue
            distances = [
                metric_distance_m(candidate["lon"], candidate["lat"], target["lon"], target["lat"])
                for target in targets
            ]
            score = (len(new_ids), -sum(distances) / len(distances))
            if best is None or score > best[0]:
                best = (score, candidate, new_ids)
        if best is None:
            break
        _, candidate, new_ids = best
        used_candidate_ids.add(candidate["site_id"])
        selected.append(
            {
                **candidate,
                "new_targets_covered": sorted(new_ids),
                "new_target_count": len(new_ids),
            }
        )
        uncovered -= new_ids

    optimized_covered = baseline_covered | {
        target_id for site in selected for target_id in site["new_targets_covered"]
    }
    baseline_summary = _coverage_summary(baseline_covered, targets, target_minutes, effective_speed)
    optimized_summary = _coverage_summary(optimized_covered, targets, target_minutes, effective_speed)
    improvement = (
        optimized_summary["coverage_fraction"] - baseline_summary["coverage_fraction"]
        if baseline_summary["coverage_fraction"] is not None
        and optimized_summary["coverage_fraction"] is not None
        else None
    )
    if request.budget == 0:
        flags.append("zero_budget_no_new_staging_selected")
    if len(selected) < request.budget and uncovered:
        flags.append("greedy_search_could_not_cover_remaining_targets_within_budget")
    flags.extend(
        [
            "optimization_is_greedy_maximal_coverage_mvp",
            "staging_locations_derived_from_high_risk_cells_not_field_surveyed",
            "no_road_network_relocation_cost_or_land_availability_modelled",
        ]
    )

    map_features = []
    for target in targets:
        map_features.append(
            {
                "type": "Feature",
                "id": target["target_id"],
                "geometry": target.get("geometry")
                or mapping(Point(target["lon"], target["lat"])),
                "properties": {
                    "target_id": target["target_id"],
                    "name": target["name"],
                    "covered_baseline": target["target_id"] in baseline_covered,
                    "covered_optimized": target["target_id"] in optimized_covered,
                    "kind": "OPTIMIZATION_TARGET",
                },
            }
        )
    for site in selected:
        map_features.append(
            {
                "type": "Feature",
                "id": site["site_id"],
                "geometry": site["geometry"],
                "properties": {
                    "site_id": site["site_id"],
                    "name": site["name"],
                    "site_type": site["site_type"],
                    "new_target_count": site["new_target_count"],
                    "kind": "RECOMMENDED_STAGING_POINT",
                    "requires_field_verification": True,
                },
            }
        )

    recommendations = []
    for site in selected:
        recommendations.append(
            f"Evaluate a temporary staging point at {site['name']} "
            f"({site['lon']:.4f}, {site['lat']:.4f}); field access, land availability and safe operations "
            "require verification before any relocation."
        )
    if uncovered:
        recommendations.append(
            f"{len(uncovered)} high-priority target(s) remain outside the {target_minutes}-minute "
            "coverage target; review additional capacity or alternative access."
        )
    recommendations.append(
        "All redistribution is advisory and must be approved by civil-protection and forestry commanders."
    )

    return {
        **envelope(
            module="recovery_intelligence",
            generated_at=generated,
            scenario_scope="RECOVERY_RESOURCE_OPTIMIZATION",
            data_sources=[
                str(service.datasets.depots_path),
                "protected_zones table",
                *([f"fire-risk assessment {assessment.get('assessment_id')}"] if assessment else []),
            ],
            quality_flags=flags,
            assumptions=[
                "The optimizer uses greedy maximal coverage; it is not a global optimum.",
                "Budget is a count of candidate staging points, not a monetary estimate.",
                "Travel time uses straight-line distance and an effective speed; no road network or traffic is modelled.",
                "Candidate staging points are derived from high-risk target locations and are not field verified.",
                "Relocation cost, land ownership, water supply and personnel constraints are not available.",
            ],
            uncertainty={
                "kind": "greedy-maximal-coverage",
                "calibrated_probability": False,
                "statement": "Scenario recommendation only; no claim that additional resources will reduce losses.",
            },
        ),
        "optimization_available": True,
        "target_source": target_source,
        "risk_assessment_id": assessment.get("assessment_id") if assessment else None,
        "budget": request.budget,
        "target_minutes": target_minutes,
        "effective_speed_kmh": effective_speed,
        "baseline": baseline_summary,
        "recommended": optimized_summary,
        "coverage_improvement_fraction": None if improvement is None else round(improvement, 4),
        "selected_staging_points": [
            {
                key: value
                for key, value in site.items()
                if key not in {"geometry", "target_geometry"}
            }
            for site in selected
        ],
        "uncovered_targets": [
            {
                **{key: value for key, value in targets_by_id[target_id].items() if key != "geometry"},
                "nearest_existing_base": _nearest_base(targets_by_id[target_id], bases),
            }
            for target_id in sorted(uncovered)
        ],
        "recommendations": recommendations,
        "map": {
            "type": "FeatureCollection",
            "features": map_features,
            "metadata": {
                "optimization_kind": "GREEDY_MAXIMAL_COVERAGE",
                "advisory_only": True,
                "target_minutes": target_minutes,
            },
        },
        "quality_flags": flags,
    }


def _coverage_summary(
    covered: set[str],
    targets: list[dict[str, Any]],
    target_minutes: int,
    speed_kmh: float,
) -> dict[str, Any]:
    return {
        "target_count": len(targets),
        "covered_target_count": len(covered),
        "uncovered_target_count": len(targets) - len(covered),
        "coverage_fraction": round(len(covered) / len(targets), 4) if targets else None,
        "target_minutes": target_minutes,
        "effective_speed_kmh": speed_kmh,
    }


def _nearest_base(target: dict[str, Any], bases: list[dict[str, Any]]) -> dict[str, Any] | None:
    best = None
    for base in bases:
        distance = metric_distance_m(base["lon"], base["lat"], target["lon"], target["lat"])
        minutes = distance / 1000.0 / max(1.0, base["speed_kmh"]) * 60.0
        candidate = {
            "base_id": base["base_id"],
            "distance_km": round(distance / 1000.0, 3),
            "travel_minutes": round(minutes, 2),
        }
        if best is None or candidate["travel_minutes"] < best["travel_minutes"]:
            best = candidate
    return best
