"""Multi-sortie coverage with coverage memory (P5: sweep the entire threat area).

When one battery cannot cover the incident, M9 returns an explicit partial plan. This
module chains sorties from the same depot: each sortie is a normal M9 plan (FINAL M8
check included) of the area NOT yet covered by earlier sorties, so nothing is flown
twice on purpose and the coverage of each sortie is counted once.

SYNTHETIC assumptions (flagged in the result):
* between sorties the drone lands, gets a battery at ``turnaround_battery_pct`` and
  relaunches after ``turnaround_min`` minutes (swap or recharge; not modeled further);
* ``weather_policy="CONSTANT_AT_AS_OF"`` (default) judges every sortie with the weather at
  the request time, like M8 does inside one mission; ``"AT_LAUNCH_TIME"`` samples it at
  each sortie's launch time instead (with the baseline grid, later sorties then become
  UNKNOWN because there are no later values).

If the whole remaining area does not fit one battery (not even as a partial plan, because
M9 truncates whole survey pieces), the sortie is planned on a square *sector* of the
remaining area nearest the depot, ``sector_sizes_m`` tried from large to small (flagged
SECTOR_DECOMPOSITION).

The chain stops at full coverage, at the first sortie that is not SIMULATION_FEASIBLE
(it is reported, not flown), when a sortie adds no coverage, or at ``max_sorties``.
Uncovered parts smaller than ``min_part_area_m2`` are reported as slivers, never hidden.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Literal, Optional

import shapely
import shapely.ops
from shapely.geometry import mapping, shape

from app.core.contracts import FeasibilityStatus, SimulationOverrides
from app.core.geo import LocalMetric
from app.modules.coverage.config import CoverageConfig
from app.modules.coverage.planner import CoveragePlanningError, plan_coverage
from app.modules.feasibility.config import FeasibilityConfig
from app.modules.incidents.validation import validate_geometry

WeatherPolicy = Literal["CONSTANT_AT_AS_OF", "AT_LAUNCH_TIME"]


def _parts(g, min_area):
    polys = []
    for p in getattr(g, "geoms", [g]):
        if p.geom_type == "Polygon" and not p.is_empty:
            polys.append(p)
        elif p.geom_type == "MultiPolygon":
            polys += list(p.geoms)
    kept = [p for p in polys if p.area >= min_area]
    return kept, sum(p.area for p in polys if p.area < min_area)


def _plannable_ll(rem, lm):
    """Metric area -> valid lon/lat GeoJSON (derived area, not the operator's polygon: re-normalized
    after projecting back, where touching parts can produce a micro self-intersection)."""
    rem_ll = lm.to_lonlat(rem).buffer(0)
    if not rem_ll.is_valid:
        rem_ll = shapely.make_valid(rem_ll)
    ll_parts, _ = _parts(rem_ll, 0.0)
    rem_ll = shapely.orient_polygons(shapely.union_all(ll_parts)) if ll_parts else shapely.Polygon()
    return json.loads(json.dumps(mapping(rem_ll)))


def plan_sorties(geometry: dict, incident_id: str, depot, weather, as_of: datetime, *,
                 max_sorties: int = 6, turnaround_min: float = 20.0, turnaround_battery_pct: float = 100.0,
                 weather_policy: WeatherPolicy = "CONSTANT_AT_AS_OF", min_part_area_m2: float = 1000.0,
                 coverage_config: Optional[CoverageConfig] = None,
                 feasibility_config: Optional[FeasibilityConfig] = None,
                 overrides: Optional[SimulationOverrides] = None, include_routes: bool = True,
                 sector_sizes_m: tuple = (4000.0, 2000.0, 1000.0), revision_id: str = "baseline:0") -> dict:
    target_ll = shape(geometry)
    c = target_ll.centroid
    lm = LocalMetric(c.x, c.y)
    target = lm.to_metric(target_ll)
    ta = target.area
    dp = lm.to_metric_xy(depot.lon, depot.lat)
    covered = shapely.Polygon()
    sorties, flags = [], ["SIMULATION_ONLY", "COVERAGE_MEMORY_ACROSS_SORTIES", "SYNTHETIC_TURNAROUND_AND_BATTERY"]
    flags.append("WEATHER_CONSTANT_ACROSS_SORTIES_ASSUMPTION" if weather_policy == "CONSTANT_AT_AS_OF"
                 else "WEATHER_SAMPLED_AT_EACH_SORTIE_LAUNCH")
    clock = 0.0
    outcome, stop_reason, sliver = None, None, 0.0
    for k in range(1, max_sorties + 1):
        remaining = shapely.difference(target, covered)
        kept, sliver = _parts(remaining, min_part_area_m2)
        if not kept:
            outcome = "FULL_COVERAGE" if sliver <= 1e-3 else "COVERED_EXCEPT_SLIVERS"
            break
        rem = shapely.union_all(kept).buffer(0)
        ov = overrides if k == 1 else SimulationOverrides(
            available=True, battery_pct=turnaround_battery_pct,
            source=f"synthetic:turnaround-before-sortie-{k}")
        launch = as_of + timedelta(seconds=clock)
        wx_time = as_of if weather_policy == "CONSTANT_AT_AS_OF" else launch
        # whole remaining area first, then sectors nearest the depot
        near = shapely.ops.nearest_points(rem, shapely.Point(dp))[0]
        areas = [(None, rem)] + [(L, shapely.intersection(rem, shapely.box(near.x - L / 2, near.y - L / 2,
                                                                             near.x + L / 2, near.y + L / 2)))
                                 for L in sector_sizes_m]
        cov, err, sector = None, None, None
        for L, area in areas:
            parts, _ = _parts(area, min_part_area_m2)
            if not parts:
                continue
            geo = _plannable_ll(shapely.union_all(parts), lm)
            if validate_geometry(geo)["status"] != "VALID":
                err = err or "REMAINING_GEOMETRY_NOT_PLANNABLE"
                continue
            try:
                trial = plan_coverage(geo, incident_id, depot, weather, wx_time, coverage_config, feasibility_config,
                                      ov, revision_id=revision_id)
            except CoveragePlanningError as exc:
                err = err or str((exc.details or {}).get("reason") or "COVERAGE_PLANNING_FAILED")
                continue
            if cov is None:
                cov, sector = trial, L                 # report the whole-area attempt if nothing fits
            if trial.selected.feasibility_status == FeasibilityStatus.SIMULATION_FEASIBLE:
                cov, sector = trial, L
                break
        if cov is None:
            outcome, stop_reason = "STOPPED", err or "REMAINING_GEOMETRY_NOT_PLANNABLE"
            sorties.append({"sortie": k, "launch_offset_s": clock, "launch_at": launch, "flown": False,
                            "status": "PLANNING_FAILED", "reason_codes": [stop_reason]})
            break
        if sector is not None and "SECTOR_DECOMPOSITION" not in flags:
            flags.append("SECTOR_DECOMPOSITION")
        s = cov.selected
        new = lm.to_metric(shape(cov.covered_geometry)) if cov.covered_geometry else shapely.Polygon()
        added = shapely.difference(shapely.intersection(new, target), covered).area
        row = {"sortie": k, "launch_offset_s": clock, "launch_at": launch, "weather_time": wx_time,
               "status": s.feasibility_status.value, "decision": s.decision.value, "partial": s.partial,
               "battery_pct_at_launch": ov.battery_pct if ov is not None else None,
               "duration_s": s.total_duration_s, "distance_m": s.total_distance_m,
               "remaining_area_before_m2": rem.area, "added_covered_area_m2": added, "sector_size_m": sector,
               "reason_codes": list(s.reason_codes), "candidate_id": s.candidate_id}
        if s.feasibility_status != FeasibilityStatus.SIMULATION_FEASIBLE:
            row["flown"] = False
            sorties.append(row)
            outcome, stop_reason = "STOPPED", f"SORTIE_{k}_{s.feasibility_status.value}"
            break
        if added <= 1.0:
            row["flown"] = False
            sorties.append(row)
            outcome, stop_reason = "STOPPED", "SORTIE_ADDS_NO_COVERAGE"
            break
        covered = shapely.union(covered, shapely.intersection(new, target))
        left = shapely.difference(target, covered).area
        row.update(flown=True, cumulative_covered_area_m2=covered.area,
                   cumulative_coverage_fraction=(1.0 if left <= 1e-3 else min(covered.area / ta, 0.999999))
                   if ta else None)
        if include_routes:
            row["route"] = s.feasibility.route.model_dump(mode="json")
            row["covered_geometry"] = cov.covered_geometry
        sorties.append(row)
        clock += (s.total_duration_s or 0.0) + turnaround_min * 60.0
    else:
        remaining = shapely.difference(target, covered)
        kept, sliver = _parts(remaining, min_part_area_m2)
        outcome = "PARTIAL_AFTER_MAX_SORTIES" if kept else ("FULL_COVERAGE" if sliver <= 1e-3 else
                                                            "COVERED_EXCEPT_SLIVERS")
    flown = [r for r in sorties if r.get("flown")]
    unc = shapely.difference(target, covered)
    total_s = sum(r["duration_s"] or 0.0 for r in flown) + turnaround_min * 60.0 * max(0, len(flown) - 1)
    frac = covered.area / ta if ta else None
    if frac is not None:
        # same rule as M9: full only within floating-point noise, never 100 % while a gap remains
        frac = 1.0 if unc.is_empty or unc.area <= 1e-3 else min(frac, 0.999999)
    return {
        "incident_id": incident_id, "depot_id": depot.depot_id, "as_of": as_of, "outcome": outcome,
        "stop_reason": stop_reason, "sorties_flown": len(flown), "sorties": sorties,
        "target_area_m2": ta, "covered_area_m2": covered.area, "coverage_fraction": frac,
        "uncovered_area_m2": max(0.0, ta - covered.area), "ignored_sliver_area_m2": sliver,
        "total_elapsed_s": total_s if flown else 0.0,
        "covered_geometry": mapping(lm.to_lonlat(covered)) if not covered.is_empty else None,
        "uncovered_geometry": mapping(lm.to_lonlat(unc)) if not unc.is_empty else None,
        "assumptions": {"turnaround_min": turnaround_min, "turnaround_battery_pct": turnaround_battery_pct,
                        "weather_policy": weather_policy, "min_part_area_m2": min_part_area_m2,
                        "classification": "SYNTHETIC"},
        "quality_flags": flags, "data_classification": "SIMULATED", "model_version": "drone-ops-0.1.0",
    }
