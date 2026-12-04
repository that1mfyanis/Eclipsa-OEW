"""M22 routing and time-dependent route validation.

Routes come only from a road graph (local network) or a routing server (OSRM, mocked here); when routing
fails nothing is invented (no straight line). Each segment is checked at the time the ambulance would be on
it: a conflict exists when the fire may arrive (previous forecast step) before the ambulance leaves the
segment plus the margin.
"""

from datetime import timedelta

import pytest

from app.modules.medical.config import MedicalResponseConfig
from app.modules.medical.contracts import ForecastResult, ForecastStatus, RouteStatus as R, TimingLevel
from app.modules.medical.routing import LocalGraphRouter, OsrmRouter, degrade
from app.modules.medical.route_validation import validate_route
from m22_fixtures import MIN, T0, endpoint, lonlat, network, node, resolver, synthetic_forecast, view

LADDER = [("S1", [(5000, 0), (6000, 0)], {"speed_kmh": 60}), ("S2", [(6000, 0), (7000, 0)], {"speed_kmh": 60}),
          ("N1", [(5000, 0), (5000, 1000)], {"speed_kmh": 60}), ("N2", [(5000, 1000), (6000, 1000)], {"speed_kmh": 60}),
          ("N3", [(6000, 1000), (7000, 1000)], {"speed_kmh": 60}), ("N4", [(7000, 1000), (7000, 0)], {"speed_kmh": 60}),
          ("M1", [(6000, 0), (6000, 1000)], {"speed_kmh": 30})]

# straight road east of the fire, 10 m/s (100 s per 1000 m segment); F1 far north; X1 crosses the fire
ROAD = [("R1", [(1000, 0), (2000, 0)], {"speed_kmh": 36}), ("R2", [(2000, 0), (3000, 0)], {"speed_kmh": 36}),
        ("R3", [(3000, 0), (4000, 0)], {"speed_kmh": 36}), ("F1", [(1000, 3000), (2000, 3000)], {"speed_kmh": 36}),
        ("X1", [(-1000, 0), (1000, 0)], {"speed_kmh": 36})]
STEPS = [(10, (-300, -300, 300, 300), (-400, -400, 400, 400)),
         (20, (-300, -300, 300, 300), (-400, -400, 2500, 400)),
         (30, (-300, -300, 2500, 300), (-400, -400, 3500, 400))]


def ids(route):
    return route.segment_ids


@pytest.fixture(scope="module")
def ladder():
    return network(LADDER)


@pytest.fixture(scope="module")
def road():
    return network(ROAD)


def plan(net, a, b, k=3, blocked=(), exposed=()):
    return LocalGraphRouter(net).route(node(net, *a), node(net, *b), k=k, blocked=set(blocked),
                                       forecast_exposed=set(exposed))


# ----------------------------------------------------------------------------- local graph routing
def test_shortest_and_k_alternatives_are_deterministic(ladder):
    r = plan(ladder, (5000, 0), (7000, 0))
    assert r.provider_status == "OK" and r.weight == "travel_time"
    assert ids(r.routes[0]) == ["S1", "S2"] and r.routes[0].duration_s == pytest.approx(120, abs=0.5)
    assert set(r.routes[0].alternative_sources) == {"SHORTEST_ON_FULL_NETWORK", "K_SHORTEST_AVOIDING_BLOCKED:1",
                                                    "SHORTEST_AVOIDING_FORECAST_EXPOSED"}
    assert ids(r.routes[1]) == ["N1", "N2", "N3", "N4"] and r.routes[1].duration_s == pytest.approx(240, abs=0.5)
    assert ids(r.routes[2]) in (["S1", "M1", "N3", "N4"], ["N1", "N2", "M1", "S2"])
    assert [ids(x) for x in plan(ladder, (5000, 0), (7000, 0)).routes] == [ids(x) for x in r.routes]
    assert all(x.in_network and x.provider == "LOCAL_GRAPH" for x in r.routes)


def test_blocked_segments_are_avoided_but_the_full_network_route_is_still_reported(ladder):
    r = plan(ladder, (5000, 0), (7000, 0), blocked={"S2"})
    by_src = {s: ids(x) for x in r.routes for s in x.alternative_sources}
    assert by_src["SHORTEST_ON_FULL_NETWORK"] == ["S1", "S2"]          # shown so its blockage can be explained
    assert by_src["K_SHORTEST_AVOIDING_BLOCKED:1"] == ["N1", "N2", "N3", "N4"]
    assert by_src["K_SHORTEST_AVOIDING_BLOCKED:2"] == ["S1", "M1", "N3", "N4"]
    assert "K_SHORTEST_AVOIDING_BLOCKED:3" not in by_src                # nothing else avoids S2
    e = plan(ladder, (5000, 0), (7000, 0), exposed={"S1"})
    assert [ids(x) for x in e.routes if "SHORTEST_AVOIDING_FORECAST_EXPOSED" in x.alternative_sources] == [
        ["N1", "N2", "N3", "N4"]]


def test_oneway_and_access_restrictions_are_respected_and_no_route_is_invented():
    net = network([(sid, [(7000, 0), (7000, 1000)], {**p, "oneway": True}) if sid == "N4" else
                   (sid, pts, {**p, "restrictions": ["PRIVATE_ACCESS"]} if sid == "M1" else p)
                   for sid, pts, p in LADDER])
    r = plan(net, (5000, 0), (7000, 0), blocked={"S2"})
    # N4 now runs only north (7000,0)->(7000,1000) and M1 is private: no route avoids S2
    assert [x.alternative_sources for x in r.routes] == [["SHORTEST_ON_FULL_NETWORK"]]
    assert {"NO_ROUTE_AVOIDING_CURRENTLY_BLOCKED_SEGMENTS", "NO_ROUTE_AVOIDING_FORECAST_EXPOSED_SEGMENTS"} <= set(
        r.reasons)
    back = plan(net, (7000, 0), (5000, 0), blocked={"S1", "S2"})
    assert [ids(x) for x in back.routes if "K_SHORTEST_AVOIDING_BLOCKED:1" in x.alternative_sources] == [
        ["N4", "N3", "N2", "N1"]]
    island = network(LADDER + [("I1", [(9000, 5000), (9500, 5000)], {"speed_kmh": 50})])
    none = plan(island, (5000, 0), (9000, 5000))
    assert none.provider_status == "NO_ROUTE" and none.routes == []


def test_missing_speeds_route_by_distance_and_leave_duration_unknown():
    net = network([("A", [(0, 5000), (1000, 5000)], {"speed_kmh": 50}), ("B", [(1000, 5000), (2000, 5000)], {})])
    r = plan(net, (0, 5000), (2000, 5000), k=1)
    assert r.weight == "distance" and "ROUTED_BY_DISTANCE_SPEED_MISSING_ON_SOME_SEGMENTS" in r.reasons
    assert r.routes[0].duration_s is None and r.routes[0].segment_durations_s[1] is None
    unknown_endpoint = LocalGraphRouter(net).route("N0:0", node(net, 0, 5000), k=1, blocked=set(), forecast_exposed=set())
    assert unknown_endpoint.provider_status == "NO_ROUTE" and unknown_endpoint.reasons == ["ENDPOINT_NOT_ON_NETWORK"]


# ----------------------------------------------------------------------------- time-dependent validation
def check(net, dep, *, steps=STEPS, overlay=None, cfg=None, start=(1000, 0), end=(4000, 0), result=None,
          buffer_m=0.0, cand=None):
    cfg = cfg or MedicalResponseConfig()
    v = view(result if result is not None else synthetic_forecast(steps), buffer_m=buffer_m)
    res, _ = resolver(net, v, overlay, cfg)
    if cand is None:
        cand = plan(net, start, end, k=1).routes[0]
    return validate_route(cand, direction="PICKUP_TO_HOSPITAL", origin=endpoint("PICKUP_POINT", "P", net, *start),
                          destination=endpoint("HOSPITAL", "H", net, *end), departure_at=dep, resolver=res, view=v,
                          cfg=cfg, destination_timing=None)


def test_early_passage_has_no_modeled_conflict(road):
    a = check(road, T0)
    assert [s.segment_id for s in a.segments] == ["R1", "R2", "R3"]
    assert a.status == R.NO_MODELED_FORECAST_CONFLICT and a.first_potential_conflict is None
    assert a.timing_level == TimingLevel.SEGMENT_LEVEL and a.arrival_at == T0 + timedelta(seconds=300)
    s = a.segments
    assert s[0].entry_at == T0 and s[1].entry_at == s[0].exit_at and s[2].exit_at == a.arrival_at
    assert s[0].fire_earliest_possible_arrival_at == T0 + 20 * MIN and s[0].fire_first_forecast_at == T0 + 30 * MIN
    assert "not a statement that the road is safe" in a.explanation


def test_passage_after_the_envelope_may_arrive_is_uncertain(road):
    a = check(road, T0 + 9 * MIN)
    assert a.status == R.FORECAST_UNCERTAIN and a.segments[0].finding == "ENVELOPE_CONFLICT"
    fc = a.first_potential_conflict
    assert fc["kind"] == "ENVELOPE_CONFLICT" and fc["segment_id"] == "R1"
    assert fc["fire_earliest_possible_arrival_at"] == (T0 + 10 * MIN).isoformat() and fc["lead_time_s"] == -40.0


def test_passage_after_the_predicted_perimeter_may_arrive_is_a_conflict(road):
    a = check(road, T0 + 19 * MIN)
    assert a.status == R.FORECAST_CONFLICT
    fc = a.first_potential_conflict
    assert (fc["kind"], fc["segment_id"], fc["order"]) == ("FORECAST_CONFLICT", "R1", 0)
    assert fc["ambulance_exit_at"] == (T0 + 20 * MIN + timedelta(seconds=40)).isoformat()
    assert fc["fire_earliest_possible_arrival_at"] == (T0 + 20 * MIN).isoformat()
    assert fc["fire_predicted_by"] == (T0 + 30 * MIN).isoformat() and fc["lead_time_s"] == -40.0
    assert "First potential conflict: segment R1" in a.explanation


def test_lead_time_margin_is_applied(road):
    assert check(road, T0 + 5 * MIN).status == R.NO_MODELED_FORECAST_CONFLICT
    a = check(road, T0 + 5 * MIN, cfg=MedicalResponseConfig(lead_time_margin_s=120))
    assert a.status == R.FORECAST_UNCERTAIN and a.first_potential_conflict["segment_id"] == "R2"
    assert a.first_potential_conflict["lead_time_margin_s"] == 120


def test_total_only_timing_uses_the_whole_journey_window(road):
    seg_level = check(road, T0 + 6 * MIN)
    assert seg_level.status == R.NO_MODELED_FORECAST_CONFLICT
    cand = degrade(LocalGraphRouter(road).route(node(road, 1000, 0), node(road, 4000, 0), k=1, blocked=set(),
                                                forecast_exposed=set()), "TEST_DEGRADED").routes[0]
    a = check(road, T0 + 6 * MIN, cand=cand)
    assert a.timing_level == TimingLevel.TOTAL_ONLY_LIMITED and a.status == R.FORECAST_UNCERTAIN
    assert all(s.exit_at == a.arrival_at for s in a.segments)
    assert "TIMING_TOTAL_ONLY_LIMITED" in a.reasons
    assert "WHOLE_JOURNEY_WINDOW_USED_PER_SEGMENT_DURATION_UNKNOWN" in a.segments[0].reasons


def test_unknown_travel_time_gives_unknown_not_a_guess():
    net = network([("A", [(1000, 0), (2000, 0)], {})])
    a = check(net, T0, start=(1000, 0), end=(2000, 0))
    assert a.timing_level == TimingLevel.UNKNOWN and a.status == R.UNKNOWN and a.arrival_at is None
    assert a.segments[0].finding == "TIMING_UNKNOWN"


def test_travel_beyond_the_forecast_horizon_is_uncertain(road):
    a = check(road, T0 + 29 * MIN, start=(1000, 3000), end=(2000, 3000))
    assert a.status == R.FORECAST_UNCERTAIN and a.segments[0].finding == "BEYOND_FORECAST_HORIZON"


def test_missing_or_stale_forecast(road):
    none = ForecastResult(status=ForecastStatus.UNAVAILABLE, reasons=["X"])
    a = check(road, T0, result=none)
    assert a.status == R.UNKNOWN and {s.finding for s in a.segments} == {"FORECAST_UNAVAILABLE"}
    stale = synthetic_forecast(STEPS, as_of=T0 + 31 * MIN)
    b = check(road, T0 + 31 * MIN, result=stale, start=(1000, 3000), end=(2000, 3000))
    assert b.status == R.STALE_DATA and "FORECAST_STALE" in b.reasons


def test_closures_current_fire_and_exclusion_block_routes(road):
    closed = {"R2": {"status": "CLOSED", "verified": True, "source": "scenario-event:EVT-1"}}
    a = check(road, T0, overlay=closed)
    assert a.status == R.BLOCKED_BY_CONFIRMED_ROAD_CLOSURE and a.segments[1].finding == "BLOCKED_CONFIRMED_CLOSURE"
    b = check(road, T0, overlay={"R2": {**closed["R2"], "verified": False}})
    assert b.status == R.UNKNOWN and b.segments[1].finding == "UNVERIFIED_CLOSURE_REPORT"
    c = check(road, T0, start=(-1000, 0), end=(1000, 0))
    assert c.status == R.CURRENTLY_BLOCKED and c.segments[0].finding == "BLOCKED_CURRENT_FIRE_PERIMETER"
    d = check(road, T0, buffer_m=900)
    assert d.status == R.BLOCKED_BY_MODELED_FIRE_EXCLUSION and d.segments[0].finding == "BLOCKED_MODELED_EXCLUSION"


# ----------------------------------------------------------------------------- OSRM (mocked)
def osrm_doc(points, durations=None, nodes=None, code="Ok"):
    coords = [lonlat(*p) for p in points]
    n = len(coords) - 1
    ann = {} if durations is None else {"distance": [1000.0] * n, "duration": durations,
                                         "nodes": nodes or list(range(1, n + 2))}
    return {"code": code, "data_version": "test-osm-2026-11-30",
            "routes": [{"geometry": {"type": "LineString", "coordinates": coords}, "distance": 1000.0 * n,
                        "duration": float(sum(durations)) if durations else 300.0, "legs": [{"annotation": ann}]}]}


def osrm(doc_or_exc):
    calls = []

    def fetch(url, timeout):
        calls.append(url)
        if isinstance(doc_or_exc, Exception):
            raise doc_or_exc
        return doc_or_exc

    return OsrmRouter("http://osrm.test:5000", fetch=fetch), calls


ALONG = [(1000, 0), (2000, 0), (3000, 0), (4000, 0)]


def test_osrm_pieces_are_validated_by_their_own_geometry_and_matched_to_closures(road):
    router, calls = osrm(osrm_doc(ALONG, [100.0, 100.0, 100.0], [11, 12, 13, 14]))
    r = router.route(tuple(lonlat(1000, 0)), tuple(lonlat(4000, 0)), k=3)
    assert r.provider_status == "OK" and r.data_revision == "test-osm-2026-11-30"
    assert calls and "/route/v1/driving/" in calls[0] and "alternatives=true" in calls[0]
    c = r.routes[0]
    assert c.segment_ids == ["osm-node:11-12", "osm-node:12-13", "osm-node:13-14"] and not c.in_network
    a = check(road, T0 + 19 * MIN, cand=c)
    assert a.provider == "OSRM" and a.status == R.FORECAST_CONFLICT
    assert a.first_potential_conflict["segment_id"] == "osm-node:11-12"
    closed = {"R2": {"status": "DAMAGED", "verified": True, "source": "scenario-event:EVT-2"}}
    b = check(road, T0, cand=c, overlay=closed)
    assert b.status == R.BLOCKED_BY_CONFIRMED_ROAD_CLOSURE
    assert "CONFIRMED_DAMAGED:scenario-event:EVT-2" in b.segments[1].reasons


@pytest.mark.parametrize("doc, status, reason", [
    (TimeoutError("timed out"), "FAILED", "OSRM_REQUEST_FAILED:TimeoutError"),
    ({"code": "NoRoute"}, "NO_ROUTE", "OSRM_NoRoute"),
    ({"code": "InvalidQuery"}, "FAILED", "OSRM_CODE:InvalidQuery"),
    ({"code": "Ok", "routes": [{"geometry": None}]}, "NO_ROUTE", "OSRM_ROUTE_0_MALFORMED"),
])
def test_osrm_failures_return_no_route_and_never_a_straight_line(doc, status, reason):
    router, _ = osrm(doc)
    r = router.route(tuple(lonlat(1000, 0)), tuple(lonlat(4000, 0)), k=1)
    assert r.provider_status == status and r.routes == [] and reason in r.reasons


def test_osrm_without_annotations_is_total_only(road):
    router, calls = osrm(osrm_doc(ALONG))
    r = router.route(tuple(lonlat(1000, 0)), tuple(lonlat(4000, 0)), k=1)
    c = r.routes[0]
    assert "alternatives=false" in calls[0] and "OSRM_ROUTE_0_NO_PER_SEGMENT_ANNOTATION_TOTAL_ONLY" in r.reasons
    assert c.segment_ids == ["osrm:0:0", "osrm:0:1", "osrm:0:2"] and c.segment_durations_s == [None] * 3
    assert c.segment_lengths_m[0] == pytest.approx(1000, abs=2)
    assert check(road, T0, cand=c).timing_level == TimingLevel.TOTAL_ONLY_LIMITED
    with pytest.raises(ValueError):
        OsrmRouter("ftp://osrm.test")
