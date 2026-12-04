"""In-progress simulated replanning after a scenario event (simulation only).

From the mission's current simulated state (position, battery-time / synthetic
energy remaining, coverage already flown) the following alternatives are built
and each is checked by the FINAL M8 evaluator as a complete remaining route that
starts at the simulated position and ends at the depot:

* CONTINUE_CURRENT_MISSION   – the rest of the current route, re-timed under the new inputs;
* MODIFY_REMAINING_ROUTE     – M9 re-plan of the uncovered area from the current position;
* REDUCE_REMAINING_COVERAGE  – the same re-plan truncated to the budget (M9 partial planning);
* EARLY_RETURN               – end survey and fly straight back.

Completed coverage is preserved in every option (it is the starting coverage of
any successor simulation). No route is invented: if no option passes M8 the
outcome is NO_MODELED_RETURN_FEASIBLE (structured simulated emergency); if the
position or battery state is missing the outcome is UNKNOWN.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional

import shapely
from shapely.geometry import Polygon, mapping, shape

from app.core.contracts import (
    DataClassification, Depot, FeasibilityResult, FeasibilityStatus, MissionRoute, MissionState, Provenance,
    ReplanningResult, RouteSegment, SegmentKind, SimulatedDecision, SimulationOverrides, Waypoint,
)
from app.modules.coverage.planner import CoveragePlanningError, plan_coverage
from app.modules.feasibility.config import FeasibilityConfig
from app.modules.feasibility.evaluator import evaluate_route
from app.modules.incidents.validation import validate_geometry
from app.modules.simulation.engine import ACTIVE, MissionSimulator

from . import MODEL_VERSION

COMPARISON_METHOD = [
    "1. final M8 status of the complete remaining route: SIMULATION_FEASIBLE < UNKNOWN < SIMULATION_INFEASIBLE "
    "(a FEASIBLE option includes a feasible modeled return with the reserve kept)",
    "2. higher priority-sector coverage fraction (preserved + planned), only when the mission has a priority "
    "geometry (critical sector first, same rule as M9)",
    "3. higher total coverage fraction (preserved + planned)",
    "4. lower synthetic energy (Wh) when every option has it, otherwise lower modeled remaining duration",
    "5. higher remaining battery-time margin above the reserve",
    "6. fewer weather-quality issues (stale, too far, missing, gust not evaluated)",
    "7. option order CONTINUE < MODIFY < REDUCE < EARLY_RETURN (stable tie-break)",
    "No weights and no risk scores are used.",
]
ORDER = {"CONTINUE_CURRENT_MISSION": 0, "MODIFY_REMAINING_ROUTE": 1, "REDUCE_REMAINING_COVERAGE": 2,
         "EARLY_RETURN": 3}
_RANK = {FeasibilityStatus.SIMULATION_FEASIBLE: 0, FeasibilityStatus.UNKNOWN: 1,
         FeasibilityStatus.SIMULATION_INFEASIBLE: 2}
DEFAULT_MIN_PART_AREA_M2 = 1000.0   # uncovered parts below this are reported as slivers, not planned


@dataclass
class InFlightState:
    mission_id: str
    state: MissionState
    phase: MissionState
    lon: Optional[float]
    lat: Optional[float]
    course_rad: Optional[float]
    battery_pct: Optional[float]
    energy_remaining_wh: Optional[float]
    elapsed_s: float
    sim_time: datetime
    leg_index: Optional[int]
    leg_fraction: float
    covered: Any                       # metric union of flown strips (unclipped)
    flags: list[str] = field(default_factory=list)


def in_flight_state(sim: MissionSimulator, battery_override: Optional[float] = None) -> InFlightState:
    t = sim.elapsed_s
    la = sim.track.leg_at(t)
    lon = lat = course = None
    idx, f = None, 0.0
    if la:
        lg, f = la
        x, y, course = lg.at(f)
        lon, lat = sim.lm.point_to_lonlat(x, y)
        idx = lg.index
    flags = []
    batt = sim.battery.pct(t)
    if battery_override is not None:
        batt = battery_override
        flags.append("BATTERY_SET_BY_SCENARIO_EVENT")
    energy = None if sim.energy is None else sim.energy.initial_wh - sim._energy_used(t)
    phase = sim.state if sim.state in ACTIVE else sim.phase_at(t)
    return InFlightState(sim.mission.mission_id, sim.state, phase, lon, lat, course, batt, energy, t,
                         sim.start_time + timedelta(seconds=t), idx, f,
                         sim.covered_geometry(t), flags)


@dataclass
class Option:
    option_id: str
    kind: str
    route: Optional[MissionRoute]
    feasibility: Optional[FeasibilityResult]
    covered_total: Any               # metric, clipped to target
    summary: dict


def _weather_issues(f: FeasibilityResult) -> int:
    w = f.weather_quality
    return int(w.stale) + int(w.too_far) + int(w.missing) + int("GUST_NOT_EVALUATED" in f.quality_flags)


def _continue_segments(sim: MissionSimulator, st: InFlightState) -> list[RouteSegment]:
    segs = sim.mission.route.segments
    if st.leg_index is None:
        return []
    lg = next(x for x in sim.track.legs if x.index == st.leg_index)
    seg0 = segs[lg.index]
    here = Waypoint(lon=st.lon, lat=st.lat)
    out: list[RouteSegment] = []
    if st.leg_fraction < 1.0 - 1e-12:
        if seg0.kind == SegmentKind.TURN:
            out.append(RouteSegment(index=0, kind=SegmentKind.TURN, start=here, end=seg0.end,
                                    path_length_m=lg.length_m * (1.0 - st.leg_fraction), course_rad=st.course_rad,
                                    course_end_rad=seg0.course_end_rad, turn_direction=seg0.turn_direction))
        else:
            out.append(RouteSegment(index=0, kind=seg0.kind, start=here, end=seg0.end, course_rad=seg0.course_rad))
    for s in segs[lg.index + 1:]:
        out.append(s.model_copy(update={"index": len(out)}))
    return out


def replan(sim: MissionSimulator, st: InFlightState, *, depot: Depot, weather, as_of: datetime,
           fcfg: FeasibilityConfig, scenario_id: str, revision_id: str, event_id: str,
           target_metric=None, min_part_area_m2: float = DEFAULT_MIN_PART_AREA_M2) -> tuple[ReplanningResult,
                                                                                               Optional[Option]]:
    m = sim.mission
    target = target_metric if target_metric is not None else sim.coverage.target
    ta = target.area
    preserved = shapely.intersection(st.covered, target)
    remaining = shapely.difference(target, st.covered)
    parts = [g for g in getattr(remaining, "geoms", [remaining]) if not g.is_empty]
    kept = [g for g in parts if g.area >= min_part_area_m2]
    sliver = sum(g.area for g in parts if g.area < min_part_area_m2)
    remaining_kept = shapely.union_all(kept) if kept else Polygon()
    # critical sector of the mission (M9 priority geometry), clipped to the current target
    priority, pflags = None, []
    if m.priority_geometry is not None:
        priority = shapely.intersection(sim.lm.to_metric(shape(m.priority_geometry)), target)
        if priority.is_empty or priority.area <= 0.0:
            priority = None
            pflags.append("PRIORITY_GEOMETRY_OUTSIDE_TARGET")
        else:
            pflags.append("PRIORITY_SECTOR_FIRST")
    base = dict(scenario_id=scenario_id, revision_id=revision_id, generated_at=as_of,
                provenance=Provenance(source="app.modules.scenarios.replan",
                                      inputs=[m.mission_id, m.route.route_id, f"event:{event_id}"],
                                      detail={"sim_time": st.sim_time.isoformat(), "elapsed_s": st.elapsed_s}),
                data_classification=DataClassification.SIMULATED,
                quality_flags=["SIMULATION_ONLY", "NOT_A_FLIGHT_COMMAND"] + st.flags + pflags,
                model_version=MODEL_VERSION, config_version=fcfg.version(), mission_id=m.mission_id,
                event_id=event_id, comparison_method=COMPARISON_METHOD,
                preserved_covered_area_m2=preserved.area, remaining_survey_area_m2=remaining.area,
                ignored_sliver_area_m2=sliver, battery_pct=st.battery_pct, energy_remaining_wh=st.energy_remaining_wh,
                position=None if st.lon is None else {"lon": st.lon, "lat": st.lat})
    missing = []
    if st.lon is None or st.lat is None:
        missing.append("SIMULATED_POSITION_UNKNOWN")
    if st.battery_pct is None:
        missing.append("SIMULATED_BATTERY_STATE_UNKNOWN")
    if missing:
        return ReplanningResult(**base, options=[], selected_option=None, outcome="UNKNOWN",
                                decision=SimulatedDecision.SIMULATED_UNDETERMINED, reason_codes=missing), None

    ov = SimulationOverrides(available=True, battery_pct=max(0.0, min(100.0, st.battery_pct)),
                             source="in_flight_simulated_state")
    fc = fcfg
    if fcfg.energy_model is not None and st.energy_remaining_wh is not None and fcfg.energy_model.capacity_wh:
        pct = max(0.0, min(100.0, 100.0 * st.energy_remaining_wh / fcfg.energy_model.capacity_wh))
        fc = fcfg.model_copy(update={"energy_model": fcfg.energy_model.model_copy(update={"initial_pct": pct})})
    start = (st.lon, st.lat)

    def route(segs, kind) -> MissionRoute:
        return MissionRoute(
            scenario_id=scenario_id, revision_id=revision_id, generated_at=as_of,
            provenance=Provenance(source="app.modules.scenarios.replan",
                                  detail={"parent_mission_id": m.mission_id, "event_id": event_id, "option": kind}),
            data_classification=DataClassification.SIMULATED, quality_flags=["SIMULATION_ONLY", "IN_FLIGHT_REMAINING_ROUTE"],
            model_version=MODEL_VERSION, config_version=fc.version(), route_id=f"{m.mission_id}:{event_id}:{kind}",
            incident_id=m.incident_id, depot_id=m.depot_id, segments=segs)

    def option(kind, r, f, covered_total, extra=None) -> Option:
        cov = covered_total.area
        d = f.durations.total_s if f else None
        summary = {"option_id": kind, "kind": kind, "status": f.status.value if f else "UNAVAILABLE",
                   "decision": f.decision.value if f else SimulatedDecision.SIMULATED_UNDETERMINED.value,
                   "reason_codes": list(f.reason_codes) if f else [],
                   "return_feasible": bool(f and f.status == FeasibilityStatus.SIMULATION_FEASIBLE),
                   "total_covered_area_m2": cov, "total_coverage_fraction": min(1.0, cov / ta) if ta else None,
                   "added_covered_area_m2": max(0.0, cov - preserved.area), "uncovered_area_m2": max(0.0, ta - cov),
                   "priority_coverage_fraction": (min(1.0, shapely.intersection(covered_total, priority).area
                                                      / priority.area) if priority is not None else None),
                   "duration_s": d,
                   "energy_wh": f.energy.total_wh if f and f.energy.available else None,
                   "battery_margin_s": f.battery.margin_s if f else None,
                   "energy_margin_wh": f.energy.margin_wh if f and f.energy.available else None,
                   "weather_issues": _weather_issues(f) if f else None,
                   "route_id": r.route_id if r else None, "segment_count": len(r.segments) if r else 0,
                   **(extra or {})}
        return Option(kind, kind, r, f, covered_total, summary)

    opts: list[Option] = []
    # 1. continue the current route
    segs = _continue_segments(sim, st)
    if segs:
        r = route(segs, "CONTINUE_CURRENT_MISSION")
        f = evaluate_route(r, depot, weather, as_of, fc, ov, start_point=start)
        strips = [st.covered]
        for s in segs:
            if s.kind == SegmentKind.SURVEY:
                strips.append(sim.coverage.strip(sim.lm.to_metric_xy(s.start.lon, s.start.lat),
                                                 sim.lm.to_metric_xy(s.end.lon, s.end.lat)))
        opts.append(option("CONTINUE_CURRENT_MISSION", r, f,
                           shapely.intersection(shapely.union_all(strips), target)))
    # 2/3. re-plan the uncovered area from here (M9; partial = reduced coverage)
    if not remaining_kept.is_empty:
        geo = json.loads(json.dumps(mapping(sim.lm.to_lonlat(remaining_kept))))
        ccfg = sim.coverage.buffer.model_copy(update={"partial_planning": True, "include_candidate_routes": False})
        kind_start = "OUTBOUND" if st.phase == MissionState.OUTBOUND else "TRANSIT"
        # the part of the critical sector still to fly, passed to M9 only if it is a valid polygon
        prio_geo = None
        if priority is not None:
            rest = shapely.intersection(priority, remaining_kept)
            if not rest.is_empty and rest.area >= min_part_area_m2:
                cand = json.loads(json.dumps(mapping(sim.lm.to_lonlat(rest).buffer(0))))
                if validate_geometry(cand)["status"] == "VALID":
                    prio_geo = cand
                else:
                    base["quality_flags"] = base["quality_flags"] + ["PRIORITY_REMAINDER_NOT_PLANNABLE"]
        try:
            cov = plan_coverage(geo, m.incident_id, depot, weather, as_of, ccfg, fc, ov, prio_geo, scenario_id,
                                revision_id, start_point=start, start_kind=kind_start)
            s = cov.selected
            kind = "REDUCE_REMAINING_COVERAGE" if s.partial else "MODIFY_REMAINING_ROUTE"
            new = sim.lm.to_metric(shape(cov.covered_geometry)) if cov.covered_geometry else Polygon()
            opts.append(option(kind, s.feasibility.route, s.feasibility,
                               shapely.intersection(shapely.union(st.covered, new), target),
                               {"candidate_id": s.candidate_id, "partial": s.partial}))
        except CoveragePlanningError as exc:
            opts.append(Option("MODIFY_REMAINING_ROUTE", "MODIFY_REMAINING_ROUTE", None, None, preserved,
                               {"option_id": "MODIFY_REMAINING_ROUTE", "kind": "MODIFY_REMAINING_ROUTE",
                                "status": "UNAVAILABLE", "reason_codes": ["COVERAGE_REPLAN_FAILED", str(exc)],
                                "return_feasible": False}))
    # 4. early return
    r = route([RouteSegment(index=0, kind=SegmentKind.RETURN, start=Waypoint(lon=st.lon, lat=st.lat),
                            end=Waypoint(lon=depot.lon, lat=depot.lat))], "EARLY_RETURN")
    opts.append(option("EARLY_RETURN", r, evaluate_route(r, depot, weather, as_of, fc, ov, start_point=start),
                       preserved))

    evaluated = [o for o in opts if o.feasibility is not None]
    use_energy = bool(evaluated) and all(o.summary["energy_wh"] is not None for o in evaluated)

    def key(o: Option):
        s = o.summary
        cost = s["energy_wh"] if use_energy else s["duration_s"]
        margin = s["battery_margin_s"]
        return (_RANK[o.feasibility.status], -(s["priority_coverage_fraction"] or 0.0),
                -(s["total_coverage_fraction"] or 0.0),
                cost if cost is not None else math.inf, -(margin if margin is not None else -math.inf),
                s["weather_issues"], ORDER[o.kind])

    evaluated.sort(key=key)
    best = evaluated[0] if evaluated else None
    if best is not None and best.feasibility.status == FeasibilityStatus.SIMULATION_FEASIBLE:
        outcome, decision, codes, sel = best.kind, SimulatedDecision.SIMULATED_GO, [f"SELECTED:{best.kind}"], best
    elif any(o.feasibility.status == FeasibilityStatus.UNKNOWN for o in evaluated):
        outcome, decision, codes, sel = "UNKNOWN", SimulatedDecision.SIMULATED_UNDETERMINED, ["NO_FEASIBLE_OPTION_INPUTS_UNKNOWN"], None
    else:
        outcome, decision, codes, sel = ("NO_MODELED_RETURN_FEASIBLE", SimulatedDecision.SIMULATED_NO_GO,
                                         ["NO_MODELED_RETURN_FEASIBLE", "SIMULATED_EMERGENCY_OUTCOME"], None)
    ordered = evaluated + [o for o in opts if o.feasibility is None]
    return ReplanningResult(**base, options=[o.summary for o in ordered], selected_option=sel.kind if sel else None,
                            outcome=outcome, decision=decision, reason_codes=codes), sel
