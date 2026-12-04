"""M9 coverage planner (simulation only).

Pipeline per depot:
1. M8 preliminary feasibility (lower bound) — reported, never used as GO.
2. For every orientation × start direction: lawnmower ops, complete route
   (OUTBOUND, SURVEY, TURN, TRANSIT, RETURN), strip coverage, FINAL M8 check.
3. If the full route fails only on the battery/energy budget, the longest
   feasible prefix of survey pieces is planned instead (explicit PARTIAL).
4. Deterministic ranking (``RANKING_METHOD``).

Coverage = area(target ∩ ∪ strips) / area(target), where each strip is a
SURVEY piece buffered by swath/2 with the configured cap/join style. Turns,
transits, outbound and return never add coverage.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Optional

import shapely
from shapely.geometry import LineString, MultiLineString, Point, box, mapping, shape

from app.core.contracts import (
    CoverageCandidate, CoverageResult, DataClassification, Depot, FeasibilityStatus, MissionRoute, Provenance,
    RouteSegment, SegmentKind, SimulatedDecision, SimulationOverrides, Waypoint,
)
from app.core.geo import LocalMetric
from app.modules.feasibility.config import FeasibilityConfig
from app.modules.feasibility.evaluator import BUDGET_CODES, HARD_CODES, evaluate_route
from app.modules.feasibility.preliminary import evaluate_preliminary
from app.modules.incidents.validation import validate_geometry
from app.modules.terrain.obstacles import Avoider, keep_out_metric_near, model_for
from app.modules.weather.sampler import cached_provider

from .config import MODEL_VERSION, CoverageConfig
from .lines import Op, course_of, plan_ops

KEEP_OUT_REGION_MIN_M = 10_000.0     # keep-out polygons considered around depot, start and target
KEEP_OUT_AREA_NOISE_M2 = 1.0         # a target merely touching a keep-out cell edge is not "in" it

RANKING_METHOD = [
    "1. final M8 status: SIMULATION_FEASIBLE < UNKNOWN < SIMULATION_INFEASIBLE",
    "2. higher priority-sector coverage fraction (only when priority geometry is supplied: critical sector first)",
    "3. higher useful coverage fraction",
    "4. lower synthetic energy (Wh) when the Wh model is available, otherwise lower modeled duration",
    "5. fewer turns",
    "6. candidate_id (stable tie-break)",
]
BUDGET_ONLY = {"RETURN_RESERVE_VIOLATED", "EXCEEDS_BUDGET_EVEN_AT_FULL_BATTERY", "ENERGY_RESERVE_VIOLATED"}
_STATUS = {FeasibilityStatus.SIMULATION_FEASIBLE: 0, FeasibilityStatus.UNKNOWN: 1,
           FeasibilityStatus.SIMULATION_INFEASIBLE: 2}


class CoveragePlanningError(ValueError):
    def __init__(self, message: str, details=None):
        super().__init__(message)
        self.details = details


def _kind(k: str) -> SegmentKind:
    return SegmentKind(k)


def _strips(ops: list[Op], half: float, cfg: CoverageConfig):
    lines = [LineString([o.a, o.b]) for o in ops if o.kind == "SURVEY" and o.chord_m > 0]
    if not lines:
        return shapely.geometry.Polygon()
    bufs = [ln.buffer(half, cap_style=cfg.buffer_cap_style, join_style=cfg.buffer_join_style,
                      quad_segs=cfg.buffer_quad_segs, mitre_limit=cfg.buffer_mitre_limit) for ln in lines]
    return shapely.union_all(bufs)


class _Ctx:
    def __init__(self, depot, lm, depot_xy, weather, as_of, fcfg, overrides, scenario_id, revision_id, incident_id,
                 config_version, start_point=None, start_xy=None, start_kind="OUTBOUND"):
        self.depot, self.lm, self.depot_xy = depot, lm, depot_xy
        self.start_point, self.start_kind = start_point, start_kind
        self.start_xy = start_xy if start_xy is not None else depot_xy
        self.weather, self.as_of, self.fcfg, self.overrides = weather, as_of, fcfg, overrides
        self.scenario_id, self.revision_id, self.incident_id = scenario_id, revision_id, incident_id
        self.config_version = config_version
        self._wp: dict = {}
        self.avoider = None                # obstacles.Avoider when obstacles are configured
        self.keep_out_target = None        # part of the target inside the keep-out (metric)
        self.detour_failures: set = set()
        self._legs: dict = {}

    def leg(self, a, b) -> list[tuple[float, float]]:
        """Polyline for a connecting leg, around the keep-out when one is configured."""
        if self.avoider is None:
            return [a, b]
        if (a, b) not in self._legs:
            p = self.avoider.path(a, b)
            if p is None:
                self.detour_failures.add((a, b))
                p = [a, b]                 # no detour found: M8 judges the straight leg
            self._legs[(a, b)] = p
        return self._legs[(a, b)]

    def leg_length(self, a, b) -> float:
        p = self.leg(a, b)
        return sum(math.dist(u, v) for u, v in zip(p, p[1:]))

    def wp(self, xy) -> Waypoint:
        if self.start_point is not None and xy == self.start_xy:
            return Waypoint(lon=self.start_point[0], lat=self.start_point[1])
        if xy == self.depot_xy:
            return Waypoint(lon=self.depot.lon, lat=self.depot.lat)
        if xy not in self._wp:
            lon, lat = self.lm.point_to_lonlat(*xy)
            self._wp[xy] = Waypoint(lon=lon, lat=lat)
        return self._wp[xy]

    def route(self, ops: list[Op], route_id: str) -> MissionRoute:
        segs: list[RouteSegment] = []
        first, last = ops[0].a, ops[-1].b
        out_p, ret_p = self.leg(self.start_xy, first), self.leg(last, self.depot_xy)
        chain = ([Op(self.start_kind, u, v) for u, v in zip(out_p, out_p[1:])] + ops
                 + [Op("RETURN", u, v) for u, v in zip(ret_p, ret_p[1:])])
        for i, o in enumerate(chain):
            segs.append(RouteSegment(
                index=i, kind=_kind(o.kind), start=self.wp(o.a), end=self.wp(o.b),
                path_length_m=o.path_length_m, course_rad=o.course_rad if o.kind in ("SURVEY", "TURN") else None,
                course_end_rad=o.course_end_rad, turn_direction=o.turn_direction))
        return MissionRoute(
            scenario_id=self.scenario_id, revision_id=self.revision_id, generated_at=self.as_of,
            provenance=Provenance(source="app.modules.coverage.planner", detail={"route_id": route_id}),
            data_classification=DataClassification.SIMULATED, quality_flags=["SIMULATION_ONLY"],
            model_version=MODEL_VERSION, config_version=self.config_version,
            route_id=route_id, incident_id=self.incident_id, depot_id=self.depot.depot_id, segments=segs)

    def evaluate(self, ops, route_id):
        r = self.route(ops, route_id)
        return evaluate_route(r, self.depot, self.weather, self.as_of, self.fcfg, self.overrides,
                              start_point=self.start_point)


def _turn_arc(o: Op, n: int = 12) -> LineString:
    (ax, ay), (bx, by) = o.a, o.b
    cx, cy = (ax + bx) / 2, (ay + by) / 2
    rx, ry = ax - cx, ay - cy
    pts = []
    for k in range(n + 1):
        th = -o.turn_direction * math.pi * k / n
        c, s_ = math.cos(th), math.sin(th)
        pts.append((cx + rx * c - ry * s_, cy + rx * s_ + ry * c))
    return LineString(pts)


def _avoid(ctx: _Ctx, ops: list[Op]) -> list[Op]:
    """Replace TURN arcs and TRANSIT legs that enter the keep-out by detours (TRANSIT legs)."""
    av = ctx.avoider
    out: list[Op] = []
    for o in ops:
        if o.kind == "TURN" and o.turn_direction in (1, -1) and av.core.intersects(_turn_arc(o)):
            p = ctx.leg(o.a, o.b)
        elif o.kind == "TRANSIT" and not av.clear(o.a, o.b):
            p = ctx.leg(o.a, o.b)
        else:
            out.append(o)
            continue
        out += [Op("TRANSIT", u, v, course_rad=course_of(u, v)) for u, v in zip(p, p[1:])]
    return out


def _prefix(ops: list[Op], k: int) -> list[Op]:
    """Ops up to and including the k-th SURVEY op (1-based)."""
    n = 0
    for i, o in enumerate(ops):
        if o.kind == "SURVEY":
            n += 1
            if n == k:
                return ops[: i + 1]
    return ops


def _truncate(ctx: _Ctx, ops: list[Op], cid: str):
    """Largest k (survey pieces) whose prefix route is SIMULATION_FEASIBLE, by binary search."""
    total = sum(o.kind == "SURVEY" for o in ops)
    lo, hi, best = 1, total - 1, None
    while lo <= hi:
        mid = (lo + hi) // 2
        res = ctx.evaluate(_prefix(ops, mid), f"{cid}:partial{mid}")
        if res.status == FeasibilityStatus.SIMULATION_FEASIBLE:
            best, lo = (mid, res), mid + 1
        else:
            hi = mid - 1
    return best


def _candidate(ctx: _Ctx, cfg: CoverageConfig, target, priority, ops: list[Op], planned_pieces: int,
               line_count: int, orientation: int, start: int, feas, partial: bool, cid: str,
               half: float, spacing: float) -> tuple[CoverageCandidate, object, object]:
    strips = _strips(ops, half, cfg)
    covered = target.intersection(strips)
    uncovered = target.difference(strips)
    tol = cfg.numeric_area_tolerance_m2
    gaps = [g for g in getattr(uncovered, "geoms", [uncovered]) if not g.is_empty and g.area > tol]
    ta, ca = target.area, covered.area
    ua = max(0.0, ta - ca)
    full = uncovered.is_empty or uncovered.area <= tol
    # never report 100 % while a gap above floating-point noise remains
    frac = 1.0 if full else min(ca / ta, math.nextafter(1.0, 0.0))
    pr = {}
    if priority is not None:
        pa = priority.area
        pc = priority.intersection(strips).area
        pr = dict(priority_area_m2=pa, priority_covered_area_m2=pc, priority_uncovered_area_m2=max(0.0, pa - pc),
                  priority_coverage_fraction=min(1.0, pc / pa) if pa > 0 else None)
    surv = [o for o in ops if o.kind == "SURVEY"]
    turns = [o for o in ops if o.kind == "TURN"]
    trans = [o for o in ops if o.kind == "TRANSIT"]
    outbound = ctx.leg_length(ctx.start_xy, ops[0].a)
    ret = ctx.leg_length(ops[-1].b, ctx.depot_xy)
    sd, td = sum(o.length_m for o in surv), sum(o.length_m for o in turns)
    trd = sum(o.length_m for o in trans)
    d = feas.durations
    codes = list(feas.reason_codes)
    if partial:
        codes.append("PARTIAL_COVERAGE_ONLY")
    if not full:
        codes.append("COVERAGE_INCOMPLETE")
    ko_area = None
    if ctx.keep_out_target is not None:
        ko_area = ctx.keep_out_target.area
        if ko_area > KEEP_OUT_AREA_NOISE_M2:
            codes.append("TARGET_PARTLY_IN_KEEP_OUT")
    cand = CoverageCandidate(
        scenario_id=ctx.scenario_id, revision_id=ctx.revision_id, generated_at=ctx.as_of,
        provenance=Provenance(source="app.modules.coverage.planner", detail={"candidate_id": cid}),
        data_classification=DataClassification.SIMULATED,
        quality_flags=["SIMULATION_ONLY", "COVERAGE_IS_MODELED_SENSOR_FOOTPRINT"] + (["PARTIAL"] if partial else []),
        model_version=MODEL_VERSION, config_version=cfg.version(),
        candidate_id=cid, depot_id=ctx.depot.depot_id, orientation_deg=orientation, start_direction=start,
        partial=partial, line_count=line_count, survey_piece_count=len(surv), planned_survey_piece_count=planned_pieces,
        turn_count=len(turns), line_spacing_m=spacing, survey_distance_m=sd, outbound_distance_m=outbound,
        return_distance_m=ret, turn_distance_m=td, transit_distance_m=trd,
        total_distance_m=outbound + sd + td + trd + ret,
        survey_duration_s=d.survey_s, turn_duration_s=d.turn_s,
        transit_duration_s=None if d.total_s is None else d.outbound_s + d.transit_s + d.return_s,
        total_duration_s=d.total_s, energy_wh=feas.energy.total_wh if feas.energy.available else None,
        target_area_m2=ta, covered_area_m2=ca, uncovered_area_m2=ua, coverage_fraction=frac,
        full_coverage=full, gap_count=len(gaps), keep_out_target_area_m2=ko_area, **pr,
        feasibility_status=feas.status, decision=feas.decision, reason_codes=codes,
        feasibility=feas if cfg.include_candidate_routes else None,
        route=feas.route if cfg.include_candidate_routes else None)
    return cand, covered, uncovered


def _polygons(g, min_area: float = 0.0):
    """Polygonal part of a geometry, dropping slivers below ``min_area``."""
    parts = [p for p in getattr(g, "geoms", [g])
             if p.geom_type in ("Polygon", "MultiPolygon") and not p.is_empty]
    polys = []
    for p in parts:
        polys += [q for q in getattr(p, "geoms", [p]) if q.area > min_area]
    if not polys:
        return shapely.geometry.Polygon()
    return polys[0] if len(polys) == 1 else shapely.geometry.MultiPolygon(polys)


def rank_key(c: CoverageCandidate):
    """Critical sector first: with a priority geometry, a plan that covers more of it wins over a
    plan that covers more of the whole area (PROJECT_CONTEXT M9 "prioritize critical sectors").
    Without one the priority term is a constant 0, so the order is the same as before."""
    cost = c.energy_wh if c.energy_wh is not None else c.total_duration_s
    return (_STATUS[c.feasibility_status],
            -(c.priority_coverage_fraction or 0.0) if c.priority_coverage_fraction is not None else 0.0,
            -c.coverage_fraction,
            cost if cost is not None else math.inf, c.turn_count, c.candidate_id)


def plan_coverage(incident_geometry: dict, incident_id: str, depot: Depot, weather, as_of: datetime,
                  config: Optional[CoverageConfig] = None, feasibility_config: Optional[FeasibilityConfig] = None,
                  overrides: Optional[SimulationOverrides] = None, priority_geometry: Optional[dict] = None,
                  scenario_id: str = "baseline", revision_id: str = "baseline:0",
                  start_point: Optional[tuple[float, float]] = None, start_kind: str = "OUTBOUND") -> CoverageResult:
    """``start_point`` (lon, lat) plans from an in-flight position (M11 replanning) instead of the
    depot; the first leg then has kind ``start_kind`` (OUTBOUND or TRANSIT) and the route still
    returns to the depot. No preliminary depot check is made in that case."""
    if start_kind not in ("OUTBOUND", "TRANSIT"):
        raise CoveragePlanningError("start_kind must be OUTBOUND or TRANSIT", {"start_kind": start_kind})
    cfg = config or CoverageConfig()
    fcfg = feasibility_config or FeasibilityConfig()
    check = validate_geometry(incident_geometry)
    if check["status"] != "VALID":
        raise CoveragePlanningError("incident geometry failed validation (not repaired)", check)
    weather = cached_provider(weather)
    geom = shape(incident_geometry)
    c = geom.centroid
    lm = LocalMetric(c.x, c.y)
    target = lm.to_metric(geom)
    dp = lm.to_metric(Point(depot.lon, depot.lat))
    depot_xy = (dp.x, dp.y)
    start_xy = lm.to_metric_xy(*start_point) if start_point is not None else depot_xy
    flags = ["SIMULATION_ONLY"] + (["PLANNED_FROM_IN_FLIGHT_POSITION"] if start_point is not None else [])
    priority = None
    if priority_geometry is not None:
        pcheck = validate_geometry(priority_geometry)
        if pcheck["status"] != "VALID":
            raise CoveragePlanningError("priority geometry failed validation (not repaired)", pcheck)
        priority = lm.to_metric(shape(priority_geometry)).intersection(target)
        if priority.is_empty:
            flags.append("PRIORITY_GEOMETRY_OUTSIDE_TARGET")
            priority = None
    else:
        flags.append("PRIORITY_SCANNING_UNAVAILABLE_NO_VALID_PRIORITY_GEOMETRY")

    swath = depot.profile.sensor_swath_m
    spacing = swath * (1 - cfg.overlap_fraction)
    ext = swath / 2 if cfg.line_extension_m is None else cfg.line_extension_m
    half = swath / 2
    prelim = None if start_point is not None else evaluate_preliminary(
        incident_geometry, incident_id, depot, weather, as_of, fcfg, overrides, scenario_id, revision_id)
    ctx = _Ctx(depot, lm, depot_xy, weather, as_of, fcfg, overrides, scenario_id, revision_id, incident_id,
               f"{cfg.version()}+{fcfg.version()}", start_point, start_xy, start_kind)
    plan_target, keep_out_ll, obstacle_params = target, None, None
    om = model_for(fcfg)
    if om is not None:
        flags += om.flags
        focus = shapely.convex_hull(shapely.union_all(
            [geom, Point(depot.lon, depot.lat)] + ([Point(*start_point)] if start_point is not None else [])))
        fm = lm.to_metric(focus)
        radius = max(KEEP_OUT_REGION_MIN_M, 0.5 * fm.length / 2)
        ko = keep_out_metric_near(om, lm, focus, radius)
        margin = om.tcfg.lateral_margin_m if om.tcfg is not None else 100.0
        obstacle_params = {"lateral_margin_m": margin, "keep_out_region_radius_m": radius,
                           "keep_out_area_m2": ko.area, "flags": list(om.flags)}
        if not ko.is_empty:
            ctx.avoider = Avoider(ko, margin)
            ctx.keep_out_target = target.intersection(ko)
            keep_out_ll = lm.to_lonlat(ko)
            # survey lines (extended by ``ext`` past the planning area) stay outside the avoider's blocked area
            plan_target = _polygons(target.difference(ko.buffer(ctx.avoider.clearance_m + ext + 1.0,
                                                                join_style="mitre", mitre_limit=2.0)),
                                    min_area=cfg.min_piece_length_m * spacing)
            # keep only the part reachable from the start without entering the keep-out
            # (a valley closed in by terrain above the ceiling cannot be reached)
            free = box(*fm.buffer(4 * radius).bounds).difference(ctx.avoider.blocked)
            sp = Point(start_xy)
            comps = [q for q in getattr(free, "geoms", [free]) if q.geom_type == "Polygon"]
            home = [q for q in comps if q.covers(sp)]
            if home and home[0].covers(Point(depot_xy)):
                reach = _polygons(plan_target.intersection(home[0]), min_area=cfg.min_piece_length_m * spacing)
                if reach.area < plan_target.area - cfg.numeric_area_tolerance_m2:
                    flags.append("TARGET_PART_UNREACHABLE_AROUND_KEEP_OUT")
                    obstacle_params["unreachable_target_area_m2"] = plan_target.area - reach.area
                    if reach.is_empty:
                        raise CoveragePlanningError(
                            "the plannable part of the incident polygon cannot be reached without entering "
                            "a keep-out area", {"reason": "TARGET_UNREACHABLE_AROUND_KEEP_OUT",
                                                "incident_id": incident_id, "flags": om.flags})
                plan_target = reach
            if plan_target.is_empty:
                raise CoveragePlanningError("the whole incident polygon lies in or next to a keep-out area "
                                            "(terrain above the ceiling or an excluded geofence)",
                                            {"reason": "TARGET_INSIDE_KEEP_OUT", "incident_id": incident_id,
                                             "keep_out_target_area_m2": ctx.keep_out_target.area,
                                             "flags": om.flags})
            flags.append("ROUTE_PLANNED_AROUND_KEEP_OUT")
            if ctx.keep_out_target.area > KEEP_OUT_AREA_NOISE_M2:
                flags.append("TARGET_PARTLY_IN_KEEP_OUT")

    cands, geoms = [], {}
    for orient in cfg.orientations_deg:
        for start in cfg.start_directions:
            cid = f"{depot.depot_id}:{orient:03d}:{'+' if start > 0 else '-'}"
            ops, nlines = plan_ops(plan_target, orient, swath, spacing, ext, cfg.min_piece_length_m, start_xy, start)
            if not any(o.kind == "SURVEY" for o in ops):
                continue
            if ctx.avoider is not None:
                ops = _avoid(ctx, ops)
            planned = sum(o.kind == "SURVEY" for o in ops)
            feas = ctx.evaluate(ops, cid)
            use_ops, partial = ops, False
            failing = set(feas.reason_codes) & (HARD_CODES | BUDGET_CODES)
            # truncate only when the sole problem is the battery/energy budget
            if (cfg.partial_planning and feas.status == FeasibilityStatus.SIMULATION_INFEASIBLE
                    and failing and failing <= BUDGET_ONLY and planned > 1):
                best = _truncate(ctx, ops, cid)
                if best is not None:
                    k, feas = best
                    use_ops, partial = _prefix(ops, k), True
            cand, cov, unc = _candidate(ctx, cfg, target, priority, use_ops, planned, nlines, orient, start,
                                        feas, partial, cid, half, spacing)
            cands.append(cand)
            geoms[cid] = (cov, unc, use_ops, feas)
    if not cands:
        raise CoveragePlanningError("no survey line intersects the target", {"incident_id": incident_id})
    cands.sort(key=rank_key)
    sel = cands[0]
    cov, unc, sel_ops, sel_feas = geoms[sel.candidate_id]
    sel = sel.model_copy(update={"feasibility": sel_feas, "route": sel_feas.route})
    cands[0] = sel
    to_ll = lambda g: mapping(lm.to_lonlat(g)) if g is not None and not g.is_empty else None
    survey_lines = MultiLineString([[o.a, o.b] for o in sel_ops if o.kind == "SURVEY"])
    params_extra = {}
    if obstacle_params is not None:
        obstacle_params["detour_failures"] = len(ctx.detour_failures)
        params_extra["obstacles"] = obstacle_params
        if ctx.detour_failures:
            flags.append("NO_DETOUR_FOUND_FOR_SOME_LEGS")
    return CoverageResult(
        scenario_id=scenario_id, revision_id=revision_id, generated_at=as_of,
        provenance=Provenance(source="app.modules.coverage.planner",
                              inputs=[depot.provenance.source, f"incident:{incident_id}"]),
        data_classification=DataClassification.SIMULATED, quality_flags=flags,
        model_version=MODEL_VERSION, config_version=cfg.version(),
        incident_id=incident_id, depot_id=depot.depot_id, preliminary=prelim, selected=sel, candidates=cands,
        ranking_method=RANKING_METHOD, full_coverage=sel.full_coverage,
        covered_geometry=to_ll(cov), uncovered_geometry=to_ll(unc), survey_lines_geometry=to_ll(survey_lines),
        keep_out_geometry=mapping(keep_out_ll) if keep_out_ll is not None and not keep_out_ll.is_empty else None,
        parameters={"swath_m": swath, "line_spacing_max_m": spacing, "line_extension_m": ext,
                    "metric_crs": lm.crs, "coverage_config": cfg.model_dump(),
                    "feasibility_config_version": fcfg.version(), "candidates_evaluated": len(cands),
                    **params_extra})
