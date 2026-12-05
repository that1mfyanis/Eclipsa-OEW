from __future__ import annotations

import math
from typing import Any

from shapely.geometry import Point, mapping, shape
from shapely.ops import unary_union

from ...spatial import geometry_from_geojson
from ..contracts import envelope, utc_now
from ..geo import area_km2, metric_distance_m, point_buffer
from .contracts import CoverageRequest


def _base_records(service, request: CoverageRequest) -> tuple[list[dict[str, Any]], list[str]]:
    flags: list[str] = []
    records: list[dict[str, Any]] = []
    if request.bases:
        for base in request.bases:
            records.append(
                {
                    "base_id": base.id,
                    "name": base.name,
                    "lon": base.lon,
                    "lat": base.lat,
                    "base_type": base.type,
                    "speed_kmh": base.effective_speed_kmh,
                    "resources": base.resources,
                    "available": True,
                    "availability_basis": "explicit_request",
                    "note": base.note,
                    "synthetic": False,
                }
            )
        return records, flags
    depots, depot_flags = service.datasets.depots()
    flags.extend(depot_flags)
    for depot in depots:
        lon, lat = depot.get("lon"), depot.get("lat")
        if not isinstance(lon, (int, float)) or not isinstance(lat, (int, float)):
            flags.append(f"depot_without_coordinates_ignored:{depot.get('id')}")
            continue
        speed = depot.get("cruise_airspeed_kmh")
        records.append(
            {
                "base_id": str(depot.get("id") or f"DEPOT-{len(records)}"),
                "name": depot.get("name") or depot.get("id"),
                "lon": float(lon),
                "lat": float(lat),
                "base_type": "UAV_DEPOT",
                "speed_kmh": float(speed) if isinstance(speed, (int, float)) and speed > 0 else 65.0,
                "resources": None,
                "available": depot.get("available"),
                "availability_basis": "dataset",
                "note": None,
                "synthetic": False,
            }
        )
    if not records:
        flags.append("no_resource_bases_available")
    if records and all(record["available"] is None for record in records):
        flags.append("base_availability_unknown_coverage_is_capability_not_readiness")
    return records, flags


def _risk_assessment(service, request: CoverageRequest) -> tuple[dict[str, Any] | None, list[str]]:
    if request.risk_assessment_id:
        return service.fire_risk.get_assessment(request.risk_assessment_id), []
    try:
        return service.fire_risk.latest(), ["latest_fire_risk_assessment_used"]
    except KeyError:
        return None, ["no_fire_risk_assessment_available"]


def _targets_from_risk(assessment: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    cells = list(assessment.get("summary", {}).get("high_risk_cells") or [])
    if not cells:
        cells = sorted(
            (cell for cell in assessment.get("cells", []) if cell.get("risk_score") is not None),
            key=lambda cell: cell["risk_score"],
            reverse=True,
        )[:limit]
    targets = []
    for cell in cells:
        centre = cell.get("centre") or {}
        if centre.get("lon") is None or centre.get("lat") is None:
            continue
        targets.append(
            {
                "target_id": cell["cell_id"],
                "target_type": "RISK_CELL",
                "name": f"Fire-risk cell {cell['cell_id']}",
                "lon": centre["lon"],
                "lat": centre["lat"],
                "risk_score": cell.get("risk_score"),
                "risk_category": cell.get("risk_category"),
                "geometry": cell.get("geometry"),
            }
        )
    return targets


def _targets_from_zones(zones: list[dict[str, Any]]) -> list[dict[str, Any]]:
    targets = []
    for zone in zones:
        try:
            geometry = shape(zone["geometry"])
        except Exception:
            continue
        centroid = geometry.centroid
        targets.append(
            {
                "target_id": zone["id"],
                "target_type": "PROTECTED_ZONE",
                "name": zone["name"],
                "lon": centroid.x,
                "lat": centroid.y,
                "risk_score": None,
                "risk_category": zone.get("criticality"),
                "criticality": zone.get("criticality"),
                "category": zone.get("category"),
                "geometry": zone["geometry"],
            }
        )
    return targets


def analyze_coverage(service, request: CoverageRequest) -> dict[str, Any]:
    bases, flags = _base_records(service, request)
    assessment, risk_flags = _risk_assessment(service, request)
    flags.extend(risk_flags)
    generated = utc_now()
    thresholds = sorted({int(value) for value in request.response_minutes} | {request.target_minutes})
    if not bases:
        return {
            **envelope(
                module="recovery_intelligence",
                generated_at=generated,
                incident_id=request.incident_id,
                scenario_scope="RECOVERY_RESOURCE_COVERAGE",
                data_sources=[str(service.datasets.depots_path)],
                quality_flags=flags,
                assumptions=[
                    "Coverage is calculated from explicit base locations or the UAV depot dataset.",
                    "No base locations are fabricated when the dataset is absent.",
                ],
                uncertainty={
                    "kind": "capability-coverage",
                    "calibrated_probability": False,
                    "statement": "No coverage can be computed without base locations.",
                },
            ),
            "coverage_available": False,
            "bases": [],
            "coverage_rings": [],
            "coverage_summary": None,
            "target_analysis": None,
            "underserved_zones": [],
            "quality_flags": flags,
        }

    rings: list[dict[str, Any]] = []
    for base in bases:
        speed = max(1.0, float(base["speed_kmh"]))
        for minutes in thresholds:
            radius_m = speed * 1000.0 * minutes / 60.0
            geometry = point_buffer(Point(base["lon"], base["lat"]), radius_m)
            rings.append(
                {
                    "base_id": base["base_id"],
                    "name": base["name"],
                    "base_type": base["base_type"],
                    "response_minutes": minutes,
                    "speed_kmh": speed,
                    "radius_km": round(radius_m / 1000.0, 3),
                    "geometry": mapping(geometry),
                    "method": (
                        "DIRECT_RANGE_APPROXIMATION"
                        if "UAV" in str(base["base_type"]).upper()
                        else "STRAIGHT_LINE_EFFECTIVE_SPEED_APPROXIMATION_NOT_ROAD_NETWORK"
                    ),
                }
            )
    coverage_summary: dict[str, Any] = {"thresholds": []}
    for minutes in thresholds:
        geometries = [
            point_buffer(Point(base["lon"], base["lat"]), max(1.0, base["speed_kmh"]) * 1000.0 * minutes / 60.0)
            for base in bases
        ]
        union = unary_union(geometries)
        coverage_summary["thresholds"].append(
            {
                "minutes": minutes,
                "union_area_km2": round(area_km2(union), 3),
                "base_count": len(bases),
            }
        )
    if any("UAV" in str(base["base_type"]).upper() for base in bases):
        flags.append("uav_direct_range_ignores_terrain_battery_and_go_no_go_constraints")
    if any("UAV" not in str(base["base_type"]).upper() for base in bases):
        flags.append("ground_coverage_uses_straight_line_approximation_not_road_network")

    target_source = "NONE"
    targets: list[dict[str, Any]] = []
    if assessment is not None:
        target_source = "FIRE_RISK_ASSESSMENT"
        targets = _targets_from_risk(assessment, request.model_parameters.get("max_targets", 50))
        if not targets:
            flags.append("risk_assessment_has_no_scored_targets")
    else:
        target_source = "PROTECTED_ZONES"
        targets = _targets_from_zones(service.zones.list())

    target_analysis = _evaluate_targets(targets, bases, request.target_minutes)
    target_analysis["source"] = target_source
    target_analysis["risk_assessment_id"] = assessment.get("assessment_id") if assessment else None

    zones = service.zones.list()
    underserved = _underserved_zones(zones, bases, request.target_minutes)
    flags.extend(target_analysis.pop("quality_flags"))

    map_features = []
    for ring in rings:
        map_features.append(
            {
                "type": "Feature",
                "id": f"{ring['base_id']}-{ring['response_minutes']}",
                "geometry": ring["geometry"],
                "properties": {
                    key: value
                    for key, value in ring.items()
                    if key != "geometry"
                }
                | {"kind": "RESPONSE_COVERAGE_RING", "advisory_only": True},
            }
        )
    for target in target_analysis["targets"]:
        map_features.append(
            {
                "type": "Feature",
                "id": target["target_id"],
                "geometry": target.get("geometry")
                or {"type": "Point", "coordinates": [target["lon"], target["lat"]]},
                "properties": {
                    key: value
                    for key, value in target.items()
                    if key != "geometry"
                }
                | {"kind": "COVERAGE_TARGET"},
            }
        )

    data_sources = [str(service.datasets.depots_path), "protected_zones table"]
    if assessment is not None:
        data_sources.append(f"fire-risk assessment {assessment.get('assessment_id')}")
    assumptions = [
        "Travel time is approximated by straight-line distance divided by an effective speed.",
        "Road-network travel times, traffic, closures and terrain restrictions are not available in this dataset.",
        "UAV coverage does not model battery endurance, wind limits, airspace or GO/NO-GO constraints.",
        "Coverage shows geometric reachability, not guaranteed resource availability or safe access.",
    ]
    return {
        **envelope(
            module="recovery_intelligence",
            generated_at=generated,
            incident_id=request.incident_id,
            scenario_scope="RECOVERY_RESOURCE_COVERAGE",
            data_sources=data_sources,
            quality_flags=flags,
            assumptions=assumptions,
            uncertainty={
                "kind": "capability-coverage",
                "calibrated_probability": False,
                "statement": "Geometric coverage approximation; not a validated road-network response-time model.",
            },
        ),
        "coverage_available": True,
        "bases": bases,
        "coverage_rings": rings,
        "coverage_summary": coverage_summary,
        "target_analysis": target_analysis,
        "underserved_zones": underserved,
        "map": {
            "type": "FeatureCollection",
            "features": map_features,
            "metadata": {
                "coverage_is_advisory": True,
                "target_minutes": request.target_minutes,
                "method": "straight-line effective speed",
            },
        },
        "quality_flags": flags,
    }


def _evaluate_targets(
    targets: list[dict[str, Any]],
    bases: list[dict[str, Any]],
    target_minutes: int,
) -> dict[str, Any]:
    quality_flags: list[str] = []
    evaluated = []
    for target in targets:
        nearest = None
        for base in bases:
            distance = metric_distance_m(base["lon"], base["lat"], target["lon"], target["lat"])
            minutes = distance / 1000.0 / max(1.0, base["speed_kmh"]) * 60.0
            candidate = {
                "base_id": base["base_id"],
                "distance_km": round(distance / 1000.0, 3),
                "travel_minutes": round(minutes, 2),
            }
            if nearest is None or candidate["travel_minutes"] < nearest["travel_minutes"]:
                nearest = candidate
        evaluated.append(
            {
                **target,
                "nearest_base": nearest,
                "covered_within_target": bool(nearest and nearest["travel_minutes"] <= target_minutes),
                "coverage_deficit_minutes": (
                    round(max(0.0, nearest["travel_minutes"] - target_minutes), 2) if nearest else None
                ),
            }
        )
    covered = [item for item in evaluated if item["covered_within_target"]]
    uncovered = [item for item in evaluated if not item["covered_within_target"]]
    if targets and not bases:
        quality_flags.append("no_bases_for_target_analysis")
    summary = {
        "available": bool(targets),
        "target_minutes": target_minutes,
        "target_count": len(targets),
        "covered_target_count": len(covered),
        "uncovered_target_count": len(uncovered),
        "coverage_fraction": round(len(covered) / len(targets), 4) if targets else None,
        "mean_travel_minutes": round(
            sum(item["nearest_base"]["travel_minutes"] for item in evaluated if item["nearest_base"])
            / max(1, sum(1 for item in evaluated if item["nearest_base"])),
            2,
        ) if any(item["nearest_base"] for item in evaluated) else None,
        "statement": (
            "Coverage is a geometric capability estimate. Missing road-network and UAV feasibility data "
            "means it must not be used as a dispatch authorization."
        ),
    }
    return {"summary": summary, "targets": evaluated, "quality_flags": quality_flags}


def _underserved_zones(
    zones: list[dict[str, Any]],
    bases: list[dict[str, Any]],
    target_minutes: int,
) -> list[dict[str, Any]]:
    results = []
    for zone in zones:
        if str(zone.get("criticality", "")).upper() not in {"HIGH", "CRITICAL"}:
            continue
        try:
            geometry = geometry_from_geojson(zone["geometry"])
        except Exception:
            continue
        centroid = geometry.centroid
        best = None
        for base in bases:
            distance = metric_distance_m(base["lon"], base["lat"], centroid.x, centroid.y)
            minutes = distance / 1000.0 / max(1.0, base["speed_kmh"]) * 60.0
            if best is None or minutes < best["travel_minutes"]:
                best = {
                    "base_id": base["base_id"],
                    "distance_km": round(distance / 1000.0, 3),
                    "travel_minutes": round(minutes, 2),
                }
        if best is None or best["travel_minutes"] > target_minutes:
            results.append(
                {
                    "zone_id": zone["id"],
                    "name": zone["name"],
                    "category": zone["category"],
                    "criticality": zone["criticality"],
                    "population_estimate": zone.get("population_estimate"),
                    "nearest_base": best,
                    "deficit_minutes": (
                        round(best["travel_minutes"] - target_minutes, 2) if best else None
                    ),
                    "recommendation": "Review temporary staging or alternative access with responsible authorities.",
                }
            )
    return sorted(results, key=lambda item: (item["deficit_minutes"] or math.inf), reverse=True)
