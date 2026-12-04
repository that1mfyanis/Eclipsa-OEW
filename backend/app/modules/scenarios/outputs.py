"""Scenario-derived outputs for configured (incident, depot) targets.

Per target pair: an M8 preliminary result and an M9 coverage plan (whose selected
candidate carries the simulated launch decision for a fresh plan). Only pairs an
event can affect are recomputed; every other output is carried over unchanged
with the revision it was computed in.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from shapely.geometry import Point, box, shape

from app.core.contracts import Depot
from app.modules.coverage.config import CoverageConfig
from app.modules.coverage.planner import CoveragePlanningError, plan_coverage
from app.modules.feasibility.config import FeasibilityConfig
from app.modules.feasibility.preliminary import evaluate_preliminary

from .events import (
    BatteryStateChange, DepotAvailabilityChange, DepotOperationalLimitChange, DepotWindLimitChange, GustChange,
    IncidentFootprintChange, SustainedWindChange, WindVectorChange,
)
from .inputs import ScenarioInputs, incident_geometry

PAIR_MARGIN_DEG = 0.02   # routes stay near the depot–incident hull (turn arcs, line extensions)


@dataclass
class EvalContext:
    inputs: ScenarioInputs
    depots: dict[str, Depot]           # effective (scenario) depots
    weather: object                    # ScenarioWeather
    base_incidents: dict[str, dict]
    scenario_id: str
    revision_id: str
    fcfg: FeasibilityConfig
    ccfg: Optional[CoverageConfig]


def keys(inc: str, dep: str) -> tuple[str, str]:
    return f"M8:preliminary:{inc}:{dep}", f"M9:coverage:{inc}:{dep}"


def region_hits(region_bbox, geometries) -> bool:
    if region_bbox is None:
        return True
    r = box(*region_bbox)
    for g in geometries:
        b = g.bounds
        if box(b[0] - PAIR_MARGIN_DEG, b[1] - PAIR_MARGIN_DEG, b[2] + PAIR_MARGIN_DEG, b[3] + PAIR_MARGIN_DEG).intersects(r):
            return True
    return False


def pair_affected(payload, inc: str, dep: str, depot: Depot, geometry: dict) -> bool:
    p = payload
    if isinstance(p, (WindVectorChange, SustainedWindChange, GustChange)):
        return region_hits(p.region_bbox, [shape(geometry).union(Point(depot.lon, depot.lat))])
    if isinstance(p, (DepotAvailabilityChange, DepotOperationalLimitChange, DepotWindLimitChange)):
        return p.depot_id == dep
    if isinstance(p, BatteryStateChange):
        return p.depot_id == dep
    if isinstance(p, IncidentFootprintChange):
        return p.incident_id == inc
    return False      # NEW_HOTSPOT: nothing existing consumes hotspots (M1–M3 missing)


def compute_pair(inc: str, dep: str, ctx: EvalContext) -> dict[str, dict]:
    k8, k9 = keys(inc, dep)
    geom = incident_geometry(inc, ctx.base_incidents, ctx.inputs)
    depot = ctx.depots[dep]
    as_of = ctx.inputs.as_of
    base = {"incident_id": inc, "depot_id": dep, "computed_in_revision": ctx.revision_id, "as_of": as_of.isoformat(),
            "data_classification": "SIMULATED"}
    pre = evaluate_preliminary(geom, inc, depot, ctx.weather, as_of, ctx.fcfg, None, ctx.scenario_id, ctx.revision_id)
    out = {k8: {**base, "key": k8, "module": "M8", "kind": "preliminary_feasibility", "status": pre.status.value,
                "decision": pre.decision.value, "reason_codes": pre.reason_codes,
                "lower_bound_total_s": pre.durations.total_s}}
    try:
        cov = plan_coverage(geom, inc, depot, ctx.weather, as_of, ctx.ccfg, ctx.fcfg, None, None,
                            ctx.scenario_id, ctx.revision_id)
        s = cov.selected
        out[k9] = {**base, "key": k9, "module": "M9", "kind": "coverage_plan", "status": s.feasibility_status.value,
                   "decision": s.decision.value, "simulated_launch_decision": s.decision.value,
                   "reason_codes": s.reason_codes, "candidate_id": s.candidate_id,
                   "coverage_fraction": s.coverage_fraction, "full_coverage": s.full_coverage, "partial": s.partial,
                   "total_duration_s": s.total_duration_s, "energy_wh": s.energy_wh,
                   "battery_margin_s": s.feasibility.battery.margin_s if s.feasibility else None}
    except CoveragePlanningError as exc:
        out[k9] = {**base, "key": k9, "module": "M9", "kind": "coverage_plan", "status": "ERROR",
                   "decision": "SIMULATED_UNDETERMINED", "reason_codes": ["COVERAGE_PLANNING_FAILED", str(exc)]}
    return out
