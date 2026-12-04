"""Preliminary feasibility: an optimistic LOWER BOUND evaluated before M9 builds a route.

Virtual route (never flown): depot -> nearest point of the incident polygon,
survey of length A / swath (the minimum line length that can sweep area A with
the sensor swath, no overlap, no turns) flown half in each direction along the
orientation that is fastest under the sampled wind, then straight back.

* If even this lower bound fails, the result is SIMULATION_INFEASIBLE / SIMULATED_NO_GO.
* If it passes, the result is UNKNOWN / SIMULATED_UNDETERMINED with
  PRELIMINARY_PASS_FINAL_ROUTE_REQUIRED: a GO is never issued from a straight-line
  estimate; the final check runs on the complete M9 route.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Optional

from shapely.geometry import Point, shape
from shapely.ops import nearest_points

from app.core.contracts import (
    DataClassification, Depot, FeasibilityResult, FeasibilityStage, FeasibilityStatus, MissionRoute,
    Provenance, RouteSegment, SegmentKind, SimulatedDecision, SimulationOverrides, Waypoint,
)
from app.core.geo import LocalMetric

from .config import MODEL_VERSION, FeasibilityConfig
from .evaluator import evaluate_route
from .wind import ground_speed

ORIENTATIONS_DEG = tuple(range(0, 180, 15))


def _fastest_survey_course(tas, u, v) -> float:
    best = None
    for deg in ORIENTATIONS_DEG:
        c = math.radians(deg)
        a, b = ground_speed(tas, c, u, v), ground_speed(tas, c + math.pi, u, v)
        if a.reason or b.reason:
            continue
        t = 1 / a.ground_speed_ms + 1 / b.ground_speed_ms
        if best is None or t < best[0]:
            best = (t, c)
    return best[1] if best else 0.0


def evaluate_preliminary(incident_geometry: dict, incident_id: str, depot: Depot, weather, as_of: datetime,
                         config: Optional[FeasibilityConfig] = None,
                         overrides: Optional[SimulationOverrides] = None,
                         scenario_id: str = "baseline", revision_id: str = "baseline:0") -> FeasibilityResult:
    config = config or FeasibilityConfig()
    geom = shape(incident_geometry)
    lm = LocalMetric(depot.lon, depot.lat)
    g = lm.to_metric(geom)
    near = nearest_points(g, Point(0.0, 0.0))[0]
    nlon, nlat = lm.point_to_lonlat(near.x, near.y)
    area = g.area
    swath = depot.profile.sensor_swath_m
    spacing = swath * (1 - config.survey_overlap_fraction)
    lower_len = area / swath

    snap = weather(nlon, nlat, as_of)
    course = _fastest_survey_course(depot.profile.cruise_airspeed_ms, snap.u_ms, snap.v_ms) if snap else 0.0

    d, n = Waypoint(lon=depot.lon, lat=depot.lat), Waypoint(lon=nlon, lat=nlat)
    segs = [
        RouteSegment(index=0, kind=SegmentKind.OUTBOUND, start=d, end=n),
        RouteSegment(index=1, kind=SegmentKind.SURVEY, start=n, end=n, path_length_m=lower_len / 2, course_rad=course),
        RouteSegment(index=2, kind=SegmentKind.SURVEY, start=n, end=n, path_length_m=lower_len / 2,
                     course_rad=(course + math.pi) % (2 * math.pi)),
        RouteSegment(index=3, kind=SegmentKind.RETURN, start=n, end=d),
    ]
    route = MissionRoute(
        scenario_id=scenario_id, revision_id=revision_id, generated_at=as_of,
        provenance=Provenance(source="app.modules.feasibility.preliminary", detail={"method": "lower_bound"}),
        data_classification=DataClassification.SIMULATED, quality_flags=["VIRTUAL_ROUTE_NOT_FLOWN"],
        model_version=MODEL_VERSION, config_version=config.version(),
        route_id=f"prelim:{incident_id}:{depot.depot_id}", incident_id=incident_id, depot_id=depot.depot_id,
        segments=segs, virtual=True)
    # Obstacles are ignored by the lower bound (a detour can only make the route longer); the
    # final M9 route is checked against them. The config version still names the requested config.
    res = evaluate_route(route, depot, weather, as_of, config.without_obstacles(), overrides,
                         stage=FeasibilityStage.PRELIMINARY)
    res = res.model_copy(update={"config_version": config.version()})
    if config.obstacles_active():
        route = route.model_copy(update={"config_version": config.version()})
        res = res.model_copy(update={"route": route,
                                     "quality_flags": res.quality_flags + ["OBSTACLES_IGNORED_IN_LOWER_BOUND"]})

    # informational full-survey estimate (no wind, prototype geometry; not used for the decision)
    rect = g.minimum_rotated_rectangle
    xs, ys = rect.exterior.coords.xy
    sides = sorted({round(math.dist((xs[i], ys[i]), (xs[i + 1], ys[i + 1])), 3) for i in range(4)})
    short = sides[0] if sides else 0.0
    lines = max(1, math.ceil(short / spacing)) if short > 0 else 1
    est_survey = area / spacing
    est_turns = (lines - 1) * math.pi * spacing / 2
    info = {
        "method": "lower_bound_virtual_route",
        "incident_area_m2": area,
        "nearest_point": {"lon": nlon, "lat": nlat},
        "nearest_distance_m": near.distance(Point(0, 0)),
        "depot_inside_incident": g.contains(Point(0, 0)),
        "lower_bound_survey_length_m": lower_len,
        "lower_bound_survey_course_rad": course,
        "estimate_line_spacing_m": spacing,
        "estimate_survey_length_m": est_survey,
        "estimate_line_count": lines,
        "estimate_turn_length_m": est_turns,
        "estimate_survey_and_turn_s_no_wind": (est_survey + est_turns) / depot.profile.cruise_airspeed_ms,
        "estimate_note": "Informational only; the decision uses the lower bound. Final route comes from M9.",
    }
    codes = list(res.reason_codes)
    status, decision = res.status, res.decision
    if res.status == FeasibilityStatus.SIMULATION_FEASIBLE:
        codes = [c for c in codes if c != "ALL_MODELED_CHECKS_PASSED"] + ["PRELIMINARY_PASS_FINAL_ROUTE_REQUIRED"]
        status, decision = FeasibilityStatus.UNKNOWN, SimulatedDecision.SIMULATED_UNDETERMINED
    elif res.status == FeasibilityStatus.SIMULATION_INFEASIBLE:
        codes.append("PRELIMINARY_LOWER_BOUND_FAILS")
    return res.model_copy(update={"status": status, "decision": decision, "reason_codes": codes,
                                  "informational": info,
                                  "quality_flags": res.quality_flags + ["PRELIMINARY_LOWER_BOUND"]})
