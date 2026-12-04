"""M22 staging points (fire_access_point_generator) and the weight-free ranking.

Staging candidates are road-network nodes outside the modeled exclusion and forecast areas (never the fire
centroid); when none qualifies the answer is NO_VALID_STAGING_POINT. Ranking classifies first
(NOT_ELIGIBLE / BLOCKED / FORECAST_EXPOSED / UNKNOWN / CONDITIONAL / RECOMMENDED) and orders candidates
lexicographically; RECOMMENDED needs every required item verified.
"""

import pytest
from shapely.geometry import Point

from app.modules.medical import synthetic as syn
from app.modules.medical.config import MedicalResponseConfig
from app.modules.medical.contracts import (Attr, AttrStatus, Classification as C, ForecastResult, ForecastStatus,
                                           HospitalExposureStatus as HX, InputQuality, RouteStatus as R,
                                           RoutingOutcome, StagingStatus, TimingLevel)
from app.modules.medical.discovery import discover
from app.modules.medical.fire_access_point_generator import generate_staging_points
from app.modules.medical.hospitals import parse_hospital_geojson
from app.modules.medical.ranking import RANKING_METHOD, best_route, build_option, classify, finalize
from app.modules.medical.roads import load_network_geojson
from app.modules.medical.route_validation import combined_timing, validate_route
from app.modules.medical.routing import LocalGraphRouter
from m22_fixtures import T0, endpoint, node, resolver, synthetic_forecast, view

STEPS = [(30, (-300, -250, 700, 250), (-400, -350, 1100, 350)),
         (60, (-300, -250, 1100, 350), (-500, -400, 2100, 500))]
CFG = MedicalResponseConfig()


@pytest.fixture(scope="module")
def net():
    return load_network_geojson(syn.road_network_geojson())


@pytest.fixture(scope="module")
def world(net):
    v = view(synthetic_forecast(STEPS))
    _, recs, _ = parse_hospital_geojson(syn.hospitals_geojson())
    hosp = {c.hospital.hospital_id: c for c in discover(recs, v, net, CFG, T0)}
    res, an = resolver(net, v)
    west = hosp["SYN-H-WEST"]
    h_end = endpoint("HOSPITAL", "SYN-H-WEST", net, -8000, 0)
    p_end = endpoint("PICKUP_POINT", "P", net, -4000, -1500)
    cand = LocalGraphRouter(net).route(p_end.node_id, h_end.node_id, k=1, blocked=set(),
                                       forecast_exposed=set()).routes[0]
    route = validate_route(cand, direction="PICKUP_TO_HOSPITAL", origin=p_end, destination=h_end, departure_at=T0,
                           resolver=res, view=v, cfg=CFG,
                           destination_timing=combined_timing([west.facility_exposure, west.entrance_exposure]))
    outcome = RoutingOutcome(direction="PICKUP_TO_HOSPITAL", origin=p_end, destination=h_end, provider="LOCAL_GRAPH",
                             provider_status="OK", route_ids=[route.route_id], status=route.status)
    status, staging, _ = generate_staging_points(net, v, CFG, an.blocked_ids())
    return {"view": v, "hosp": hosp, "route": route, "outcome": outcome, "staging": staging, "an": an}


# ----------------------------------------------------------------------------- staging points
def test_staging_candidates_are_road_nodes_outside_modeled_areas(net, world):
    v, staging = world["view"], world["staging"]
    status, again, summary = generate_staging_points(net, v, CFG, world["an"].blocked_ids())
    assert status == "CANDIDATES_FOUND" and [s.staging_id for s in again] == [s.staging_id for s in staging]
    assert 1 <= len(staging) <= CFG.staging.max_candidates
    assert len({s.sector for s in staging}) == len(staging)                        # one per direction sector
    assert all(s.node_id in net.nodes and s.segment_ids for s in staging)
    assert all(s.status in (StagingStatus.CANDIDATE, StagingStatus.CANDIDATE_ENVELOPE_EXPOSED) for s in staging)
    assert all(s.label == "CANDIDATE_ONLY_NOT_A_CERTIFIED_SAFE_LOCATION" for s in staging)
    assert all(s.distance_to_exclusion_m > 0 for s in staging)                    # never the fire centroid
    assert summary["rejected_by_reason"].get("REJECTED_FORECAST_EXPOSED", 0) >= 1  # e.g. node (600, 0)
    for s in staging:
        pt = Point(syn.metric().to_metric_xy(s.lon, s.lat))
        assert not v.exclusion.intersects(pt)
        assert all(not st.central.intersects(pt) for st in v.steps)


def test_no_valid_staging_point_when_everything_nearby_is_forecast_exposed(net):
    v = view(synthetic_forecast([(10, (-6000, -6000, 6000, 6000), None)]))
    status, cands, summary = generate_staging_points(net, v, CFG, set())
    assert status == "NO_VALID_STAGING_POINT" and cands == []
    assert summary["nodes_examined"] > 0 and summary["rejected_by_reason"]["REJECTED_FORECAST_EXPOSED"] > 0
    assert summary["rejected_examples"]


def test_staging_without_forecast_or_network_is_unknown(net):
    none = view(ForecastResult(status=ForecastStatus.UNAVAILABLE, reasons=["X"]))
    status, cands, _ = generate_staging_points(net, none, CFG, set())
    assert status == "UNKNOWN_NO_USABLE_FORECAST" and cands
    assert all(c.status == StagingStatus.UNKNOWN for c in cands)
    assert generate_staging_points(None, none, CFG, set())[0] == "UNKNOWN_NO_ROAD_NETWORK"
    buffered = view(ForecastResult(status=ForecastStatus.UNAVAILABLE, reasons=["X"]), buffer_m=900)
    _, _, summary = generate_staging_points(net, buffered, CFG, set())
    assert summary["rejected_by_reason"]["REJECTED_IN_EXCLUSION_AREA"] >= 2       # (-1000, 0) and (600, 0)


def test_nodes_with_only_blocked_roads_are_not_offered(net, world):
    v = world["view"]
    blocked = set(net.segments_at(node(net, -1000, -1500)))
    _, cands, summary = generate_staging_points(net, v, CFG, blocked)
    assert node(net, -1000, -1500) not in {c.node_id for c in cands}
    assert summary["rejected_by_reason"]["NO_USABLE_ADJACENT_SEGMENT"] >= 1


# ----------------------------------------------------------------------------- classification
def cls(world, *, transport=True, hosp="SYN-H-WEST", route="default", outcome="default", fstatus=ForecastStatus.AVAILABLE,
        quality=InputQuality.COMPLETE, staging=None, **hosp_update):
    h = world["hosp"][hosp]
    if hosp_update:
        h = h.model_copy(update={"hospital": h.hospital.model_copy(update=hosp_update)})
    return classify(transport=transport, hospital=h, route=world["route"] if route == "default" else route,
                    outcome=world["outcome"] if outcome == "default" else outcome, forecast_status=fstatus,
                    forecast_quality=quality, staging=staging)


def reroute(world, **update):
    r = world["route"]
    if "dest" in update:
        update["destination_check"] = {**r.destination_check, "status": update.pop("dest")}
    return r.model_copy(update=update)


def test_recommended_requires_every_required_item_verified(world):
    assert world["route"].status == R.NO_MODELED_FORECAST_CONFLICT
    c, verified, unknown, expl = cls(world)
    assert c == C.RECOMMENDED_CANDIDATE
    assert {"EMERGENCY_DEPARTMENT_VERIFIED", "OPERATIONAL_STATUS_VERIFIED_OPERATIONAL_FRESH",
            "NO_MODELED_FORECAST_CONFLICT_ON_ROUTE", "SEGMENT_LEVEL_TIMING",
            "DESTINATION_NOT_REACHED_BY_MODELED_GEOMETRY"} <= set(verified)
    assert "CAPACITY_STATUS_NOT_PROVIDED" in unknown                   # visible, and confirmed by a human
    assert "not a safety guarantee" in expl[0] and any("Capacity is not known" in e for e in expl)


@pytest.mark.parametrize("kwargs, missing", [
    ({"quality": InputQuality.REDUCED}, "FORECAST_INPUT_QUALITY_REDUCED"),
    ({"fstatus": ForecastStatus.STALE_DATA}, "FORECAST_STALE_DATA"),
    ({"operational_status": Attr(value="OPERATIONAL", status=AttrStatus.NOT_VERIFIED)},
     "OPERATIONAL_STATUS_NOT_VERIFIED_VALUE_OPERATIONAL"),
    ({"emergency_department": Attr()}, "EMERGENCY_DEPARTMENT_NOT_PROVIDED"),
])
def test_any_unverified_item_makes_a_conditional_candidate(world, kwargs, missing):
    c, _, unknown, expl = cls(world, **kwargs)
    assert c == C.CONDITIONAL_CANDIDATE and missing in unknown and missing in expl[0]


@pytest.mark.parametrize("update, missing", [
    ({"status": R.FORECAST_UNCERTAIN}, "ROUTE_FORECAST_UNCERTAIN"),
    ({"timing_level": TimingLevel.TOTAL_ONLY_LIMITED}, "TIMING_TOTAL_ONLY_LIMITED"),
    ({"dest": "ENVELOPE_EXPOSED"}, "DESTINATION_ENVELOPE_EXPOSED"),
])
def test_uncertain_routes_and_destinations_are_conditional(world, update, missing):
    c, _, unknown, _ = cls(world, route=reroute(world, **update))
    assert c == C.CONDITIONAL_CANDIDATE and missing in unknown


def test_stale_facility_verification_is_not_treated_as_verified(world):
    h = world["hosp"]["SYN-H-WEST"].model_copy(update={"freshness": "STALE"})
    c, _, unknown, _ = classify(transport=True, hospital=h, route=world["route"], outcome=world["outcome"],
                                forecast_status=ForecastStatus.AVAILABLE, forecast_quality=InputQuality.COMPLETE)
    assert c == C.CONDITIONAL_CANDIDATE and "OPERATIONAL_STATUS_VERIFIED_VALUE_OPERATIONAL_STALE" in unknown


def test_exclusions_blocks_and_forecast_exposure(world):
    v = lambda value: Attr(value=value, status=AttrStatus.VERIFIED, source="s", as_of=T0)  # noqa: E731
    assert cls(world, operational_status=v("CLOSED"))[0] == C.NOT_ELIGIBLE
    assert cls(world, capacity_status=v("FULL"))[0] == C.NOT_ELIGIBLE
    assert cls(world, transport=False, capacity_status=v("FULL"))[0] == C.RECOMMENDED_CANDIDATE  # dispatch origin
    assert cls(world, emergency_department=v(False))[3] == ["Not eligible: NO_EMERGENCY_DEPARTMENT_VERIFIED."]
    assert cls(world, transport=False, ambulance_station=v(False))[0] == C.NOT_ELIGIBLE
    for st in (R.CURRENTLY_BLOCKED, R.BLOCKED_BY_CONFIRMED_ROAD_CLOSURE, R.BLOCKED_BY_MODELED_FIRE_EXCLUSION):
        assert cls(world, route=reroute(world, status=st))[0] == C.BLOCKED
    assert cls(world, route=reroute(world, dest="IN_MODELED_HAZARD"))[0] == C.BLOCKED
    assert cls(world, route=reroute(world, status=R.FORECAST_CONFLICT))[0] == C.FORECAST_EXPOSED
    for d in ("FORECAST_EXPOSED_BEFORE_ARRIVAL", "FORECAST_EXPOSED_AFTER_ARRIVAL"):
        assert cls(world, route=reroute(world, dest=d))[0] == C.FORECAST_EXPOSED      # conservative policy
    for st in (R.UNKNOWN, R.STALE_DATA):
        assert cls(world, route=reroute(world, status=st))[0] == C.UNKNOWN


def test_routing_failures_are_unknown_and_missing_roads_are_blocked(world):
    o = world["outcome"]
    for prov in ("FAILED", "UNAVAILABLE"):
        c, _, unknown, expl = cls(world, route=None, outcome=o.model_copy(update={"provider_status": prov}))
        assert c == C.UNKNOWN and f"ROUTING_PROVIDER_{prov}" in unknown and "none is invented" in expl[0]
    no = o.model_copy(update={"provider_status": "NO_ROUTE", "reasons": ["NO_ROUTE_AVOIDING_CURRENTLY_BLOCKED_SEGMENTS"]})
    assert cls(world, route=None, outcome=no)[0] == C.BLOCKED


def test_dispatch_rules_for_origin_hazard_and_staging_exposure(world):
    st = world["staging"][0].model_copy(update={"status": StagingStatus.CANDIDATE})
    assert cls(world, transport=False, staging=st)[0] == C.RECOMMENDED_CANDIDATE
    env = st.model_copy(update={"status": StagingStatus.CANDIDATE_ENVELOPE_EXPOSED})
    c, _, unknown, _ = cls(world, transport=False, staging=env)
    assert c == C.CONDITIONAL_CANDIDATE and "STAGING_POINT_CANDIDATE_ENVELOPE_EXPOSED" in unknown
    w = world["hosp"]["SYN-H-WEST"]
    inside = w.model_copy(update={"exposure_status": HX.CURRENTLY_IN_MODELED_HAZARD})
    c = classify(transport=False, hospital=inside, route=world["route"], outcome=world["outcome"],
                 forecast_status=ForecastStatus.AVAILABLE, forecast_quality=InputQuality.COMPLETE, staging=st)
    assert c[0] == C.BLOCKED and "origin facility is inside" in c[3][0]


# ----------------------------------------------------------------------------- ordering
def test_ranking_orders_without_weights(world):
    w, r = world["hosp"]["SYN-H-WEST"], world["route"]
    slow = r.model_copy(update={"route_id": "RT-slow", "duration_s": r.duration_s + 60})
    unverified = w.model_copy(update={"hospital": w.hospital.model_copy(update={
        "hospital_id": "H-UNVERIFIED", "operational_status": Attr(value="OPERATIONAL", status=AttrStatus.NOT_VERIFIED)})})
    closed = w.model_copy(update={"hospital": w.hospital.model_copy(update={
        "hospital_id": "H-CLOSED", "operational_status": Attr(value="CLOSED", status=AttrStatus.VERIFIED, source="s",
                                                              as_of=T0)})})
    fast_cond = w.model_copy(update={"hospital": unverified.hospital.model_copy(update={"hospital_id": "H-FAST-COND"})})
    opts = [build_option(direction="PICKUP_TO_HOSPITAL", transport=True, hospital=h, routes=rr, outcome=world["outcome"],
                         forecast_status=ForecastStatus.AVAILABLE, forecast_quality=InputQuality.COMPLETE, pickup_id="P")
            for h, rr in ((closed, [r]), (unverified, [slow]), (w, [slow, r]), (fast_cond, [r]))]
    ranked = finalize(opts)
    assert [(o.hospital_id, o.classification, o.rank) for o in ranked] == [
        ("SYN-H-WEST", C.RECOMMENDED_CANDIDATE, 1), ("H-FAST-COND", C.CONDITIONAL_CANDIDATE, 2),
        ("H-UNVERIFIED", C.CONDITIONAL_CANDIDATE, 3), ("H-CLOSED", C.NOT_ELIGIBLE, None)]
    assert ranked[0].route_id == r.route_id                              # best of its alternatives
    assert set(ranked[0].ranking_keys) == {"capability_unverified", "operational_unverified", "destination_order",
                                           "duration_unknown"}
    assert not any(ch.isdigit() and "weight" in line.lower() for line in RANKING_METHOD for ch in line)
    assert best_route([slow.model_copy(update={"status": R.NO_MODELED_FORECAST_CONFLICT}),
                       r.model_copy(update={"status": R.FORECAST_UNCERTAIN})]).route_id == "RT-slow"
