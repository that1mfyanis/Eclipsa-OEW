"""M8 complete-route feasibility (simulation only).

Status precedence:
1. Any *hard* violation (depot unavailable, wind/gust/crosswind/speed limit,
   malformed route) -> SIMULATION_INFEASIBLE, even if other inputs are unknown,
   because the violation holds regardless of them.
2. Otherwise any missing required input (availability, battery, usable weather,
   and gust data when ``require_gust_check``) -> UNKNOWN.
3. Otherwise the whole route (outbound + survey + turns + transit + return)
   must fit the battery-time budget, which already excludes the return reserve,
   and the synthetic energy budget when one is configured.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Optional

from app.core.contracts import (
    DataClassification, Depot, DurationBreakdown, FeasibilityResult, FeasibilityStage,
    FeasibilityStatus, MissionRoute, Provenance, RouteSegment, SegmentEvaluation, SegmentKind,
    SimulatedDecision, SimulationOverrides, UAVProfile, WeatherQuality, WeatherSnapshot,
)
from app.core.geo import destination, geodesic

from .battery import battery_budget, energy_breakdown
from .config import MODEL_VERSION, FeasibilityConfig
from .wind import ground_speed, turn_duration

PROFILE_MAX_POINTS = 400

HARD_CODES = {
    "DEPOT_UNAVAILABLE", "CRUISE_EXCEEDS_MAX_AIRSPEED", "ROUTE_EMPTY", "ROUTE_NOT_STARTING_AT_DEPOT",
    "ROUTE_NOT_ENDING_AT_DEPOT", "ROUTE_DISCONTINUOUS", "ROUTE_MISSING_RETURN", "ROUTE_INVALID_SEGMENT",
    "WIND_LIMIT_EXCEEDED", "GUST_LIMIT_EXCEEDED", "CROSSWIND_EXCEEDS_AIRSPEED", "NO_FORWARD_PROGRESS",
    "GROUND_SPEED_LIMIT_EXCEEDED", "ROUTE_NOT_STARTING_AT_START_POINT",
    # battery cannot exceed 100 %, so this holds whatever the unknown battery state is
    "EXCEEDS_BUDGET_EVEN_AT_FULL_BATTERY",
    # obstacles (only when configured): ground too high under the ceiling, or a keep-out geofence
    "TERRAIN_ABOVE_CEILING", "ROUTE_ENTERS_GEOFENCE_KEEP_OUT",
}
UNKNOWN_CODES = {
    "DEPOT_AVAILABILITY_UNKNOWN", "BATTERY_STATE_UNKNOWN", "WEATHER_UNAVAILABLE", "WEATHER_STALE",
    "WEATHER_TOO_FAR", "GUST_LIMIT_UNKNOWN", "GUST_OBSERVATION_UNKNOWN",
    "TERRAIN_DATA_UNAVAILABLE",
}
BUDGET_CODES = {"RETURN_RESERVE_VIOLATED", "NO_USABLE_BATTERY_ABOVE_RESERVE", "ENERGY_RESERVE_VIOLATED"}


def effective_profile(depot: Depot, ov: Optional[SimulationOverrides]) -> UAVProfile:
    p = depot.profile
    if ov is None:
        return p
    upd = {}
    if ov.max_gust_ms is not None:
        upd["max_gust_ms"] = ov.max_gust_ms
    if ov.max_sustained_wind_ms is not None:
        upd["max_sustained_wind_ms"] = ov.max_sustained_wind_ms
    return p.model_copy(update=upd) if upd else p


def resolve_inputs(depot: Depot, ov: Optional[SimulationOverrides]) -> dict:
    """Availability/battery come from the depot record or an explicit override; never assumed."""
    out = {}
    for name in ("available", "battery_pct"):
        ov_val = getattr(ov, name) if ov else None
        if ov_val is not None:
            out[name] = {"value": ov_val, "source": ov.source, "classification": "SYNTHETIC"}
        elif getattr(depot, name) is not None:
            out[name] = {"value": getattr(depot, name), "source": "depot_record", "classification": "SYNTHETIC"}
        else:
            out[name] = {"value": None, "source": "missing", "classification": None}
    for name in ("max_gust_ms", "max_sustained_wind_ms"):
        if ov and getattr(ov, name) is not None:
            out[name] = {"value": getattr(ov, name), "source": ov.source, "classification": "SYNTHETIC"}
    return out


class _WeatherCache:
    def __init__(self, provider, as_of):
        self.provider, self.as_of, self.cache = provider, as_of, {}

    def __call__(self, lon, lat) -> Optional[WeatherSnapshot]:
        key = (round(lon, 4), round(lat, 4))
        if key not in self.cache:
            self.cache[key] = self.provider(lon, lat, self.as_of)
        return self.cache[key]


def _segment_geometry(seg: RouteSegment) -> tuple[float, float, tuple[float, float]]:
    dist, course = geodesic(seg.start.lon, seg.start.lat, seg.end.lon, seg.end.lat)
    length = seg.path_length_m if seg.path_length_m is not None else dist
    if seg.course_rad is not None:
        course = seg.course_rad % (2 * math.pi)
    mid = destination(seg.start.lon, seg.start.lat, course, dist / 2) if dist > 0 else (seg.start.lon, seg.start.lat)
    return length, course, mid


def _validate_route(route: MissionRoute, depot: Depot, tol: float,
                    start_point: Optional[tuple[float, float]] = None) -> list[str]:
    codes = []
    segs = route.segments
    if not segs:
        return ["ROUTE_EMPTY"]
    if [s.index for s in segs] != list(range(len(segs))):
        codes.append("ROUTE_INVALID_SEGMENT")
    if start_point is not None:      # in-flight remaining route (M11): starts at the simulated position
        if geodesic(start_point[0], start_point[1], segs[0].start.lon, segs[0].start.lat)[0] > tol:
            codes.append("ROUTE_NOT_STARTING_AT_START_POINT")
    elif geodesic(depot.lon, depot.lat, segs[0].start.lon, segs[0].start.lat)[0] > tol:
        codes.append("ROUTE_NOT_STARTING_AT_DEPOT")
    if geodesic(depot.lon, depot.lat, segs[-1].end.lon, segs[-1].end.lat)[0] > tol:
        codes.append("ROUTE_NOT_ENDING_AT_DEPOT")
    if segs[-1].kind != SegmentKind.RETURN:
        codes.append("ROUTE_MISSING_RETURN")
    for a, b in zip(segs, segs[1:]):
        if geodesic(a.end.lon, a.end.lat, b.start.lon, b.start.lat)[0] > tol:
            codes.append("ROUTE_DISCONTINUOUS")
            break
    for s in segs:
        if s.kind == SegmentKind.TURN and (s.course_end_rad is None or s.turn_direction not in (1, -1)):
            if s.path_length_m:
                codes.append("ROUTE_INVALID_SEGMENT")
                break
    return codes


def evaluate_route(route: MissionRoute, depot: Depot, weather, as_of: datetime,
                   config: Optional[FeasibilityConfig] = None,
                   overrides: Optional[SimulationOverrides] = None,
                   stage: FeasibilityStage = FeasibilityStage.FINAL,
                   generated_at: Optional[datetime] = None,
                   start_point: Optional[tuple[float, float]] = None) -> FeasibilityResult:
    """``start_point`` (lon, lat): optional start of an in-flight remaining route; the route
    must still end at the depot. Default: the route starts at the depot."""
    config = config or FeasibilityConfig()
    profile = effective_profile(depot, overrides)
    inputs = resolve_inputs(depot, overrides)
    codes: list[str] = []
    flags = ["SIMULATION_ONLY", "BATTERY_TIME_PROXY_NOT_ENERGY_MODEL", "WEATHER_ASSUMED_CONSTANT_DURING_MISSION"]

    available = inputs["available"]["value"]
    battery_pct = inputs["battery_pct"]["value"]
    if available is False:
        codes.append("DEPOT_UNAVAILABLE")
    elif available is None:
        codes.append("DEPOT_AVAILABILITY_UNKNOWN")
    if battery_pct is None:
        codes.append("BATTERY_STATE_UNKNOWN")
    elif battery_pct / 100.0 <= profile.return_reserve_fraction:
        codes.append("NO_USABLE_BATTERY_ABOVE_RESERVE")

    tas = profile.cruise_airspeed_ms
    if profile.max_airspeed_ms is not None and tas > profile.max_airspeed_ms:
        codes.append("CRUISE_EXCEEDS_MAX_AIRSPEED")

    codes += _validate_route(route, depot, config.continuity_tolerance_m, start_point)
    if start_point is not None:
        flags.append("IN_FLIGHT_REMAINING_ROUTE")

    if profile.max_gust_ms is None:
        flags.append("GUST_LIMIT_UNKNOWN")
        if config.require_gust_check:
            codes.append("GUST_LIMIT_UNKNOWN")

    from app.modules.terrain.obstacles import model_for, profile_segment, vertical_timing
    om = model_for(config)
    obst = None
    if om is not None:
        flags += om.flags
        obst = {"terrain": None, "geofences": None, "flags": list(om.flags)}
        if om.tcfg is not None:
            t = om.tcfg
            obst["terrain"] = {
                "snapshot_id": t.snapshot_id, "loaded": om.terrain is not None,
                "source": om.terrain.source if om.terrain is not None else None,
                "ceiling_amsl_m": t.ceiling_amsl_m, "height_agl_m": t.height_agl_m,
                "config": t.model_dump(),
                "ground_threshold_m": om.threshold_m, "max_climb_rate_ms": t.max_climb_rate_ms,
                "max_descent_rate_ms": t.max_descent_rate_ms, "sample_spacing_m": t.sample_spacing_m,
                "max_terrain_m": None, "total_climb_m": 0.0, "total_descent_m": 0.0, "added_time_s": 0.0,
                "segments_above_ceiling": [], "segments_missing_terrain": [],
                "profile": [], "profile_columns": ["distance_m", "ground_m", "altitude_m"],
                "data_classification": {"ground_at_nodes": "OBSERVED", "ground_between_nodes": "ESTIMATED",
                                        "flight_parameters": "SYNTHETIC", "profile": "SIMULATED"}}
        if om.geofences or "GEOFENCES_TREATED_AS_KEEP_OUT_ASSUMPTION" in om.flags:
            obst["geofences"] = {"zones": [g["zone_id"] for g in om.geofences], "segments_entering": [],
                                 "assumption": "organizer protected geofences treated as no-fly zones"}
    profile_pts: list[list[float]] = []
    dist_offset = 0.0
    n_segs = len(route.segments)

    wx = _WeatherCache(weather, as_of)
    evals: list[SegmentEvaluation] = []
    wq = WeatherQuality()
    gust_evaluated = False
    for seg in route.segments:
        length, course, (mlon, mlat) = _segment_geometry(seg)
        seg_codes: list[str] = []
        snap = wx(mlon, mlat)
        gs_val = along = cross = dur = None
        if snap is None:
            seg_codes.append("WEATHER_UNAVAILABLE")
            wq.missing = True
        else:
            if snap.grid_id not in wq.grid_ids:
                wq.grid_ids.append(snap.grid_id)
            wq.max_distance_m = max(wq.max_distance_m or 0.0, snap.distance_m)
            wq.max_age_s = max(wq.max_age_s or 0.0, snap.age_s)
            wq.max_wind_speed_ms = max(wq.max_wind_speed_ms or 0.0, snap.wind_speed_ms)
            for f in snap.quality_flags:
                if f not in wq.flags:
                    wq.flags.append(f)
            if snap.age_s > config.max_weather_age_s:
                seg_codes.append("WEATHER_STALE")
                wq.stale = True
            if snap.distance_m > config.max_weather_distance_m:
                seg_codes.append("WEATHER_TOO_FAR")
                wq.too_far = True
        usable = snap is not None and not ({"WEATHER_STALE", "WEATHER_TOO_FAR"} & set(seg_codes))
        if usable:
            if snap.wind_speed_ms > profile.max_sustained_wind_ms:
                seg_codes.append("WIND_LIMIT_EXCEEDED")
            if snap.gust_ms is None:
                if config.require_gust_check:
                    seg_codes.append("GUST_OBSERVATION_UNKNOWN")
            elif profile.max_gust_ms is not None:
                gust_evaluated = True
                if snap.gust_ms > profile.max_gust_ms:
                    seg_codes.append("GUST_LIMIT_EXCEEDED")
            if seg.kind == SegmentKind.TURN and seg.course_end_rad is not None and seg.turn_direction in (1, -1):
                dur, reason, gmin = turn_duration(tas, length, course, seg.course_end_rad, seg.turn_direction,
                                                  snap.u_ms, snap.v_ms, config.turn_samples)
                g = ground_speed(tas, course, snap.u_ms, snap.v_ms)
                along, cross, gs_val = g.along_ms, g.cross_ms, (gmin if reason is None else None)
                if reason:
                    seg_codes.append(reason)
            else:
                g = ground_speed(tas, course, snap.u_ms, snap.v_ms)
                along, cross, gs_val = g.along_ms, g.cross_ms, g.ground_speed_ms
                if g.reason:
                    seg_codes.append(g.reason)
                else:
                    dur = length / gs_val
            if gs_val is not None and profile.max_ground_speed_ms is not None and gs_val > profile.max_ground_speed_ms:
                seg_codes.append("GROUND_SPEED_LIMIT_EXCEEDED")
                dur = None
        tmax = climb = descent = vtime = None
        if om is not None:
            prof = profile_segment(om, seg)
            if prof["geofences"]:
                seg_codes.append("ROUTE_ENTERS_GEOFENCE_KEEP_OUT")
                obst["geofences"]["segments_entering"].append({"index": seg.index, "zones": prof["geofences"]})
            if om.tcfg is not None:
                ot = obst["terrain"]
                known = [z for *_, z in prof["samples"] if z is not None]
                tmax = max(known) if known else None
                if tmax is not None:
                    ot["max_terrain_m"] = max(ot["max_terrain_m"] or tmax, tmax)
                if prof["above"]:
                    seg_codes.append("TERRAIN_ABOVE_CEILING")
                    ot["segments_above_ceiling"].append(seg.index)
                elif prof["missing"]:
                    seg_codes.append("TERRAIN_DATA_UNAVAILABLE")
                    ot["segments_missing_terrain"].append(seg.index)
                else:
                    first = seg.index == 0 and start_point is None
                    last = seg.index == n_segs - 1 and seg.kind == SegmentKind.RETURN
                    vt = vertical_timing(om, prof["samples"], dur or 0.0, length, first, last)
                    climb, descent = vt["climb_m"], vt["descent_m"]
                    ot["total_climb_m"] += climb
                    ot["total_descent_m"] += descent
                    if dur is not None:
                        vtime = vt["duration_s"] - dur
                        ot["added_time_s"] += vtime
                        dur = vt["duration_s"]
                    for (d, _, _, z), alt in zip(prof["samples"], vt["alts"]):
                        profile_pts.append([round(dist_offset + d, 1), round(z, 1), round(alt, 1)])
                if prof["above"] or prof["missing"]:
                    agl = om.tcfg.height_agl_m
                    for d, _, _, z in prof["samples"]:
                        profile_pts.append([round(dist_offset + d, 1), None if z is None else round(z, 1),
                                            None if z is None else round(min(z + agl, om.tcfg.ceiling_amsl_m), 1)])
        dist_offset += length
        evals.append(SegmentEvaluation(
            index=seg.index, kind=seg.kind, length_m=length, course_rad=course, airspeed_ms=tas,
            ground_speed_ms=gs_val, along_wind_ms=along, cross_wind_ms=cross,
            wind_speed_ms=snap.wind_speed_ms if snap else None, gust_ms=snap.gust_ms if snap else None,
            duration_s=dur if not seg_codes else None, weather_grid_id=snap.grid_id if snap else None,
            reason_codes=seg_codes, terrain_max_m=tmax, climb_m=climb, descent_m=descent,
            vertical_time_s=vtime))
        for c in seg_codes:
            if c not in codes:
                codes.append(c)

    # ---- durations
    by_kind: dict[str, float] = {}
    complete = bool(evals) and all(e.duration_s is not None for e in evals)
    for e in evals:
        if e.duration_s is not None:
            by_kind[e.kind.value] = by_kind.get(e.kind.value, 0.0) + e.duration_s
    total = sum(by_kind.values()) if complete else None
    durations = DurationBreakdown(
        outbound_s=by_kind.get("OUTBOUND", 0.0) if complete else None,
        survey_s=by_kind.get("SURVEY", 0.0) if complete else None,
        turn_s=by_kind.get("TURN", 0.0) if complete else None,
        transit_s=by_kind.get("TRANSIT", 0.0) if complete else None,
        return_s=by_kind.get("RETURN", 0.0) if complete else None,
        total_s=total)

    battery = battery_budget(battery_pct, profile.max_battery_s, profile.return_reserve_fraction, total)
    if battery.reserve_satisfied is False and "NO_USABLE_BATTERY_ABOVE_RESERVE" not in codes:
        codes.append("RETURN_RESERVE_VIOLATED")
    if battery_pct is None and total is not None:
        best = battery_budget(100.0, profile.max_battery_s, profile.return_reserve_fraction, total)
        if best.reserve_satisfied is False:
            codes.append("EXCEEDS_BUDGET_EVEN_AT_FULL_BATTERY")
    energy = energy_breakdown(config.energy_model, battery_pct,
                              {k: by_kind.get(k, 0.0) for k in ("OUTBOUND", "SURVEY", "TURN", "TRANSIT", "RETURN")}
                              if complete else None)
    if energy.available and energy.margin_wh is not None and energy.margin_wh < 0:
        codes.append("ENERGY_RESERVE_VIOLATED")
    if not energy.available:
        flags.append(energy.reason)

    # ---- status
    cs = set(codes)
    if cs & HARD_CODES:
        status = FeasibilityStatus.SIMULATION_INFEASIBLE
    elif cs & UNKNOWN_CODES:
        status = FeasibilityStatus.UNKNOWN
    elif cs & BUDGET_CODES:
        status = FeasibilityStatus.SIMULATION_INFEASIBLE
    elif total is None:
        status = FeasibilityStatus.UNKNOWN
        codes.append("ROUTE_DURATION_UNAVAILABLE")
    else:
        status = FeasibilityStatus.SIMULATION_FEASIBLE
        codes.append("ALL_MODELED_CHECKS_PASSED")
    decision = {FeasibilityStatus.SIMULATION_FEASIBLE: SimulatedDecision.SIMULATED_GO,
                FeasibilityStatus.SIMULATION_INFEASIBLE: SimulatedDecision.SIMULATED_NO_GO,
                FeasibilityStatus.UNKNOWN: SimulatedDecision.SIMULATED_UNDETERMINED}[status]

    if not gust_evaluated:
        flags.append("GUST_NOT_EVALUATED")
    if obst is not None and obst["terrain"] is not None:
        step = max(1, math.ceil(len(profile_pts) / PROFILE_MAX_POINTS))
        pp = profile_pts[::step]
        if profile_pts and pp[-1] is not profile_pts[-1]:
            pp.append(profile_pts[-1])
        obst["terrain"]["profile"] = pp
        if om.terrain is None:
            obst["terrain"]["note"] = "terrain snapshot not loaded: every segment is TERRAIN_DATA_UNAVAILABLE"
    crosses = [abs(e.cross_wind_ms) for e in evals if e.cross_wind_ms is not None]
    gss = [e.ground_speed_ms for e in evals if e.ground_speed_ms is not None]
    return FeasibilityResult(
        scenario_id=route.scenario_id, revision_id=route.revision_id,
        generated_at=generated_at or as_of,
        provenance=Provenance(source="app.modules.feasibility.evaluator",
                              detail={"route_id": route.route_id, "as_of": as_of.isoformat()},
                              inputs=[depot.provenance.source, *sorted({e.weather_grid_id or "" for e in evals} - {""})]),
        data_classification=DataClassification.SIMULATED,
        quality_flags=flags, model_version=MODEL_VERSION, config_version=config.version(),
        incident_id=route.incident_id, depot_id=depot.depot_id, stage=stage, status=status, decision=decision,
        reason_codes=codes, route=route, segments=evals, durations=durations, energy=energy, battery=battery,
        wind_constraints={"max_sustained_wind_ms": profile.max_sustained_wind_ms,
                          "max_observed_wind_ms": wq.max_wind_speed_ms,
                          "max_crosswind_ms": max(crosses) if crosses else None,
                          "cruise_airspeed_ms": tas,
                          "min_ground_speed_ms": min(gss) if gss else None,
                          "max_ground_speed_ms": max(gss) if gss else None,
                          "ground_speed_limit_ms": profile.max_ground_speed_ms,
                          "airspeed_limit_ms": profile.max_airspeed_ms},
        gust_constraints={"max_gust_ms": profile.max_gust_ms, "evaluated": gust_evaluated,
                          "required": config.require_gust_check,
                          "observed_gust_available": any(e.gust_ms is not None for e in evals)},
        weather_quality=wq, inputs_used=inputs, obstacles=obst,
    )
