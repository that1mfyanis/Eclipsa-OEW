"""Real-terrain obstacles (DEM) and the optional geofence keep-out. No network: synthetic
elevation responses are built locally, and the bundled real DEM file is read from disk."""

from __future__ import annotations

import json
import math
from collections import Counter
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from shapely.geometry import LineString, Point, Polygon, box, shape

from app.api import missions
from app.api import terrain as terrain_api
from app.core.contracts import (
    DataClassification, FeasibilityStatus, MissionRoute, RouteSegment, SegmentKind, SimulationOverrides, Waypoint,
)
from app.main import app
from app.modules.coverage.planner import CoveragePlanningError, plan_coverage
from app.modules.feasibility.config import FeasibilityConfig, TerrainFlightConfig
from app.modules.feasibility.evaluator import evaluate_route
from app.modules.feasibility.preliminary import evaluate_preliminary
from app.modules.terrain import dem
from app.modules.terrain import obstacles as obs

from m8_fixtures import AS_OF, PROV, depot, out_and_back, provider

# ------------------------------------------------------------------ synthetic DEM
# Flat plain at 100 m with a north-south wall at 1500 m (lon 4.05, lat 36.67..36.75) between the
# fixture depot (4.0, 36.7) and targets to the east. Grid 0.01°: 23 x 15 nodes, 4 batches.
BBOX = (3.94, 36.64, 4.16, 36.78)
SP = 0.01
WALL_I, WALL_J = 11, range(3, 12)


def wall_grid(hole=None, wall=1500.0):
    pts, nx, ny = dem.grid_nodes(BBOX, SP)
    vals = []
    for j in range(ny):
        for i in range(nx):
            v = wall if (i == WALL_I and j in WALL_J) else 100.0
            vals.append(None if hole == (i, j) else v)
    return pts, vals


def responses(vals):
    return [{"elevation": vals[k:k + dem.BATCH]} for k in range(0, len(vals), dem.BATCH)]


@pytest.fixture()
def wall():
    obs.SNAPSHOTS.clear()
    _, vals = wall_grid()
    snap = dem.build_terrain_snapshot(BBOX, SP, responses=responses(vals))
    obs.register(snap)
    yield snap
    obs.SNAPSHOTS.clear()
    obs._model.cache_clear()


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("tests must not reach the network")
    monkeypatch.setattr(dem, "http_fetch", refuse)


def fcfg(snap_id, ceiling=1000.0, **kw):
    return FeasibilityConfig(terrain=TerrainFlightConfig(snapshot_id=snap_id, ceiling_amsl_m=ceiling, **kw))


def target(x0=4.08, y0=36.70, x1=4.10, y1=36.715):
    return {"type": "Polygon", "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}


OV = SimulationOverrides(available=True, battery_pct=100.0, source="test:synthetic")


# ------------------------------------------------------------------ DEM snapshot
def test_dem_fetch_batches_and_parses():
    pts, vals = wall_grid(hole=(0, 0))
    calls = []

    def fetch(url, params, timeout_s):
        calls.append(params)
        lats = params["latitude"].split(",")
        assert len(lats) == len(params["longitude"].split(",")) <= dem.BATCH
        k = sum(len(c["latitude"].split(",")) for c in calls[:-1])
        return {"elevation": vals[k:k + len(lats)]}

    snap = dem.build_terrain_snapshot(BBOX, SP, fetcher=fetch, now=AS_OF)
    assert len(calls) == math.ceil(len(pts) / dem.BATCH) == 4
    assert (snap.nx, snap.ny, snap.mode, snap.missing_points) == (23, 15, "FETCHED", 1)
    assert snap.data_classification == DataClassification.OBSERVED
    assert snap.elevations_m[0][0] is None and snap.max_elevation_m == 1500.0
    # same responses imported -> same id (reproducible)
    again = dem.build_terrain_snapshot(BBOX, SP, responses=dem.raw_responses(snap))
    assert again.snapshot_id == snap.snapshot_id and again.mode == "IMPORTED"


def test_elevation_lookup_is_bilinear_and_never_fills_missing():
    _, vals = wall_grid(hole=(2, 2))
    s = dem.build_terrain_snapshot(BBOX, SP, responses=responses(vals))
    lon_w, lat = s.node(WALL_I, 5)
    assert s.elevation_at(lon_w, lat) == pytest.approx(1500.0)
    assert s.elevation_at(lon_w - SP / 2, lat) == pytest.approx(800.0)        # halfway down the wall
    assert s.elevation_at(BBOX[0] - 0.001, 36.7) is None                      # outside the grid
    hx, hy = s.node(2, 2)
    assert s.elevation_at(hx + SP / 3, hy + SP / 3) is None                   # next to a missing node


@pytest.mark.parametrize("bbox,spacing,code", [
    ((4.0, 36.0, 3.0, 37.0), 0.01, "INVALID_BBOX"),
    ((4.0, 36.0, 4.1, 36.1), 0.5, "INVALID_SPACING"),
    ((3.0, 36.0, 5.0, 37.0), 0.01, "TOO_MANY_POINTS"),
])
def test_dem_request_validation(bbox, spacing, code):
    with pytest.raises(dem.TerrainError) as e:
        dem.build_terrain_snapshot(bbox, spacing, responses=[])
    assert e.value.code == code


def test_dem_wrong_response_length_is_rejected():
    with pytest.raises(dem.TerrainError) as e:
        dem.build_terrain_snapshot(BBOX, SP, responses=[{"elevation": [1.0]}] * 4)
    assert e.value.code == "ELEVATION_RESPONSE_INVALID"


def test_paced_fetcher_retries_rate_limits_only():
    sleeps, n = [], {"k": 0}

    def flaky(url, params, timeout_s):
        n["k"] += 1
        if n["k"] < 3:
            raise dem.TerrainError(502, "ELEVATION_REQUEST_REJECTED", "429", {"http_status": 429})
        return {"elevation": [1.0]}

    f = dem.paced(flaky, pause_s=11.0, backoff_s=20.0, sleep=sleeps.append)
    assert f("u", {}, 1.0) == {"elevation": [1.0]}
    assert sleeps == [20.0, 40.0]
    f("u", {}, 1.0)
    assert sleeps[-1] == 11.0                                                 # pause between requests

    def broken(url, params, timeout_s):
        raise dem.TerrainError(502, "ELEVATION_REQUEST_REJECTED", "400", {"http_status": 400})
    with pytest.raises(dem.TerrainError):
        dem.paced(broken, sleep=sleeps.append)("u", {}, 1.0)


# ------------------------------------------------------------------ M8 terrain checks
def test_straight_route_over_the_wall_is_infeasible(wall):
    d = depot()
    r = out_and_back(d, course_deg=90.0, dist_m=6_000.0)                       # crosses lon 4.05
    res = evaluate_route(r, d, provider(), AS_OF, fcfg(wall.snapshot_id, ceiling=1000.0))
    assert res.status == FeasibilityStatus.SIMULATION_INFEASIBLE
    assert "TERRAIN_ABOVE_CEILING" in res.reason_codes
    t = res.obstacles["terrain"]
    assert t["segments_above_ceiling"] == [0, 1] and t["ground_threshold_m"] == 880.0
    assert all(e.duration_s is None for e in res.segments)
    # a ceiling high enough clears the wall; climbing 1400 m at 3 m/s adds time
    ok = evaluate_route(r, d, provider(), AS_OF, fcfg(wall.snapshot_id, ceiling=2000.0))
    assert ok.status == FeasibilityStatus.SIMULATION_FEASIBLE
    base = evaluate_route(r, d, provider(), AS_OF)
    assert ok.durations.total_s > base.durations.total_s + 1400 / 3.0
    assert ok.obstacles["terrain"]["total_climb_m"] >= 1400 + 120
    prof = ok.obstacles["terrain"]["profile"]
    assert prof and all(alt <= 2000.0 + 1e-6 and alt == pytest.approx(g + 120.0, abs=0.11) for _, g, alt in prof)


def test_route_off_the_snapshot_or_without_snapshot_is_unknown(wall):
    d = depot()
    r = out_and_back(d, course_deg=270.0, dist_m=9_000.0)                     # leaves the grid at 3.94 E
    res = evaluate_route(r, d, provider(), AS_OF, fcfg(wall.snapshot_id))
    assert res.status == FeasibilityStatus.UNKNOWN and "TERRAIN_DATA_UNAVAILABLE" in res.reason_codes
    res2 = evaluate_route(r, d, provider(), AS_OF, fcfg("TR-notloaded"))
    assert res2.status == FeasibilityStatus.UNKNOWN and "TERRAIN_SNAPSHOT_NOT_LOADED" in res2.quality_flags


def test_flat_route_only_adds_launch_and_landing(wall):
    d = depot()
    r = out_and_back(d, course_deg=0.0, dist_m=3_000.0)
    cfg = fcfg(wall.snapshot_id, ceiling=1000.0, height_agl_m=120.0, max_climb_rate_ms=3.0, max_descent_rate_ms=4.0)
    res = evaluate_route(r, d, provider(), AS_OF, cfg)
    base = evaluate_route(r, d, provider(), AS_OF)
    assert res.status == FeasibilityStatus.SIMULATION_FEASIBLE
    assert res.durations.total_s == pytest.approx(base.durations.total_s + 120 / 3.0 + 120 / 4.0)
    assert res.segments[0].vertical_time_s == pytest.approx(40.0) and res.segments[-1].vertical_time_s == pytest.approx(30.0)


def test_vertical_rates_bound_steep_intervals():
    om = obs.ObstacleModel(None, True, TerrainFlightConfig(snapshot_id="x", ceiling_amsl_m=5000.0),
                           [], Polygon(), Polygon())
    samples = [(0.0, 0, 0, 100.0), (100.0, 0, 0, 400.0), (200.0, 0, 0, 0.0)]  # +300 m then -400 m
    vt = obs.vertical_timing(om, samples, base_duration_s=10.0, length_m=200.0,
                             climb_from_ground=False, descend_to_ground=False)
    assert vt["duration_s"] == pytest.approx(300 / 3.0 + 400 / 4.0)
    assert (vt["climb_m"], vt["descent_m"]) == (300.0, 400.0)


def test_config_versions_unchanged_without_obstacles():
    import hashlib
    c = FeasibilityConfig()
    d = c.model_dump(mode="json")
    d.pop("terrain"), d.pop("geofences_as_keep_out")
    legacy = "m8cfg-" + hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[:12]
    assert c.version() == legacy
    assert fcfg("TR-x").version() != legacy
    assert FeasibilityConfig(geofences_as_keep_out=True).version() != legacy
    assert fcfg("TR-x").without_obstacles().version() == legacy


# ------------------------------------------------------------------ M9 planning around terrain
def test_planner_detours_around_the_wall(wall):
    d = depot()
    res = plan_coverage(target(), "INC-T", d, provider(), AS_OF, feasibility_config=fcfg(wall.snapshot_id),
                        overrides=OV)
    sel = res.selected
    assert sel.feasibility_status == FeasibilityStatus.SIMULATION_FEASIBLE
    kinds = Counter(s.kind for s in sel.route.segments)
    assert kinds[SegmentKind.OUTBOUND] >= 2 and kinds[SegmentKind.RETURN] >= 2
    assert "ROUTE_PLANNED_AROUND_KEEP_OUT" in res.quality_flags
    assert not sel.feasibility.obstacles["terrain"]["segments_above_ceiling"]
    wall_cells = shape(res.keep_out_geometry)
    for s in sel.route.segments:
        assert not LineString([(s.start.lon, s.start.lat), (s.end.lon, s.end.lat)]).intersects(wall_cells)
    # distances include the detour
    straight = plan_coverage(target(), "INC-T", d, provider(), AS_OF, overrides=OV).selected
    assert sel.outbound_distance_m + sel.return_distance_m > straight.outbound_distance_m + straight.return_distance_m
    # the preliminary lower bound ignores obstacles, and says so
    assert "OBSTACLES_IGNORED_IN_LOWER_BOUND" in res.preliminary.quality_flags
    assert res.preliminary.config_version == fcfg(wall.snapshot_id).version()


def test_target_on_the_wall_is_refused_or_partly_excluded(wall):
    d = depot()
    with pytest.raises(CoveragePlanningError) as e:
        plan_coverage(target(4.048, 36.70, 4.052, 36.72), "INC-T", d, provider(), AS_OF,
                      feasibility_config=fcfg(wall.snapshot_id), overrides=OV)
    assert e.value.details["reason"] == "TARGET_INSIDE_KEEP_OUT"
    res = plan_coverage(target(4.03, 36.70, 4.08, 36.715), "INC-T", d, provider(), AS_OF,
                        feasibility_config=fcfg(wall.snapshot_id), overrides=OV)
    sel = res.selected
    assert "TARGET_PARTLY_IN_KEEP_OUT" in sel.reason_codes and sel.keep_out_target_area_m2 > 0
    assert not sel.full_coverage and sel.coverage_fraction < 1.0


def test_valley_closed_in_by_terrain_is_unreachable():
    obs.SNAPSHOTS.clear()
    pts, nx, ny = dem.grid_nodes(BBOX, SP)
    ring = {(i, j) for i in range(12, 19) for j in range(4, 11)} - {(i, j) for i in range(14, 17) for j in range(6, 9)}
    vals = [1500.0 if (i, j) in ring else 100.0 for j in range(ny) for i in range(nx)]
    snap = dem.build_terrain_snapshot(BBOX, SP, responses=responses(vals))
    obs.register(snap)
    try:
        lon, lat = snap.node(15, 7)
        with pytest.raises(CoveragePlanningError) as e:                     # wholly inside the valley
            plan_coverage(target(lon - 0.004, lat - 0.004, lon + 0.004, lat + 0.004), "INC-T", depot(),
                          provider(), AS_OF, feasibility_config=fcfg(snap.snapshot_id), overrides=OV)
        assert e.value.details["reason"] == "TARGET_UNREACHABLE_AROUND_KEEP_OUT"
        # straddling the ring: the outside part is planned, the valley part is reported
        wlon, _ = snap.node(19, 7)
        res = plan_coverage(target(lon - 0.004, lat - 0.004, wlon + 0.03, lat + 0.004), "INC-T", depot(),
                            provider(), AS_OF, feasibility_config=fcfg(snap.snapshot_id), overrides=OV)
        assert "TARGET_PART_UNREACHABLE_AROUND_KEEP_OUT" in res.quality_flags
        assert res.parameters["obstacles"]["unreachable_target_area_m2"] > 0
        assert not res.selected.full_coverage
    finally:
        obs.SNAPSHOTS.clear()
        obs._model.cache_clear()


def test_avoider_paths():
    av = obs.Avoider(box(-100, -1000, 100, 1000), margin_m=50.0, simplify_m=10.0)
    p = av.path((-2000.0, 0.0), (2000.0, 0.0))
    assert p is not None and len(p) >= 3
    assert all(not av.core.intersects(LineString([a, b])) for a, b in zip(p, p[1:]))
    assert av.path((-2000.0, 0.0), (-2000.0, 500.0)) == [(-2000.0, 0.0), (-2000.0, 500.0)]
    assert av.path((0.0, 0.0), (2000.0, 0.0)) is None                          # start inside


# ------------------------------------------------------------------ geofences (assumption, off by default)
def _route_across(d, lon_from, lat, lon_to):
    a, b = Waypoint(lon=lon_from, lat=lat), Waypoint(lon=lon_to, lat=lat)
    segs = [RouteSegment(index=0, kind=SegmentKind.OUTBOUND, start=Waypoint(lon=d.lon, lat=d.lat), end=a),
            RouteSegment(index=1, kind=SegmentKind.SURVEY, start=a, end=b),
            RouteSegment(index=2, kind=SegmentKind.RETURN, start=b, end=Waypoint(lon=d.lon, lat=d.lat))]
    return MissionRoute(generated_at=AS_OF, provenance=PROV, data_classification=DataClassification.SIMULATED,
                        model_version="t", config_version="t", route_id="R", incident_id="I", depot_id=d.depot_id,
                        segments=segs)


def test_geofence_keep_out_only_when_requested():
    d = depot(lon=4.30, lat=36.74)
    r = _route_across(d, 4.33, 36.74, 4.50)                                    # crosses GF-01 / GF-02
    off = evaluate_route(r, d, provider(), AS_OF)
    assert "ROUTE_ENTERS_GEOFENCE_KEEP_OUT" not in off.reason_codes and off.obstacles is None
    on = evaluate_route(r, d, provider(), AS_OF, FeasibilityConfig(geofences_as_keep_out=True))
    assert on.status == FeasibilityStatus.SIMULATION_INFEASIBLE
    assert "ROUTE_ENTERS_GEOFENCE_KEEP_OUT" in on.reason_codes
    assert "GEOFENCES_TREATED_AS_KEEP_OUT_ASSUMPTION" in on.quality_flags
    hit = {z for s in on.obstacles["geofences"]["segments_entering"] for z in s["zones"]}
    assert {"GF-01", "GF-02"} <= hit


def test_planner_avoids_a_geofence_when_requested():
    d = depot(lon=8.3138, lat=36.7672)
    g = target(8.385, 36.80, 8.415, 36.82)                                     # west edge of GF-03
    res = plan_coverage(g, "INC-T", d, provider(), AS_OF, overrides=OV,
                        feasibility_config=FeasibilityConfig(geofences_as_keep_out=True))
    sel = res.selected
    assert "TARGET_PARTLY_IN_KEEP_OUT" in sel.reason_codes
    gf03 = next(shape(z["geometry"]) for z in obs.geofences() if z["zone_id"] == "GF-03")
    inside = sel.keep_out_target_area_m2
    assert inside > 0 and sel.coverage_fraction < 1.0
    for s in sel.route.segments:
        assert not LineString([(s.start.lon, s.start.lat), (s.end.lon, s.end.lat)]).intersects(gf03)
    plain = plan_coverage(g, "INC-T", d, provider(), AS_OF, overrides=OV).selected
    assert "TARGET_PARTLY_IN_KEEP_OUT" not in plain.reason_codes


# ------------------------------------------------------------------ API, examples, telemetry
@pytest.fixture()
def client():
    obs.SNAPSHOTS.clear()
    obs._model.cache_clear()
    missions.REGISTRY.clear()
    with TestClient(app) as c:
        yield c
    obs.SNAPSHOTS.clear()
    obs._model.cache_clear()
    missions.REGISTRY.clear()


def test_terrain_api(client, monkeypatch):
    _, vals = wall_grid()
    r = client.post("/api/v1/terrain/snapshots", json={"bbox": list(BBOX), "spacing_deg": SP,
                                                       "responses": responses(vals)})
    assert r.status_code == 200, r.text
    sid = r.json()["snapshot_id"]
    assert client.get("/api/v1/terrain/snapshots").json()[0]["snapshot_id"] == sid
    full = client.get(f"/api/v1/terrain/snapshots/{sid}", params={"include_grid": True, "include_raw": True}).json()
    assert len(full["elevations_m"]) == 15 and len(full["responses"]) == 4
    e = client.get(f"/api/v1/terrain/snapshots/{sid}/elevation", params={"lon": 4.05, "lat": 36.70}).json()
    assert e["elevation_m"] == pytest.approx(1500.0)
    ko = client.get(f"/api/v1/terrain/snapshots/{sid}/keep-out", params={"ceiling_amsl_m": 1000}).json()
    assert shape(ko["geometry"]).contains(Point(4.05, 36.70)) and ko["properties"]["ground_threshold_m"] == 880
    assert client.get("/api/v1/terrain/snapshots/TR-nope").status_code == 404
    assert client.post("/api/v1/terrain/snapshots", json={"bbox": [4, 36, 4.1, 36.1], "spacing_deg": 0.01,
                                                          "responses": [{"elevation": [1]}]}).status_code == 422
    # fetch path goes through the installable fetcher (never the network here)
    monkeypatch.setattr(terrain_api, "FETCHER", lambda url, params, t: {
        "elevation": [100.0] * len(params["latitude"].split(","))})
    r2 = client.post("/api/v1/terrain/snapshots", json={"bbox": [4.0, 36.0, 4.05, 36.05], "spacing_deg": 0.01})
    assert r2.status_code == 200 and r2.json()["mode"] == "FETCHED"
    assert client.post("/api/v1/terrain/snapshots/bundled/..%2Fx").status_code in (404, 422)
    assert client.post("/api/v1/terrain/snapshots/bundled/nope").status_code == 404
    gf = client.get("/api/v1/geofences").json()
    assert [f["properties"]["zone_id"] for f in gf["features"]] == ["GF-01", "GF-02", "GF-03", "GF-04"]


def test_bundled_real_dem_and_all_examples(client):
    """The shipped examples on the real Kabylie DEM behave as their files say."""
    r = client.post("/api/v1/terrain/snapshots/bundled/dem_kabylie_0p02")
    assert r.status_code == 200, r.text
    doc = client.get("/api/v1/terrain/examples").json()
    assert r.json()["snapshot_id"] == doc["terrain_snapshot"]["snapshot_id"]
    assert r.json()["missing_points"] == 0 and r.json()["max_elevation_m"] > 2000
    assert len(doc["examples"]) >= 8
    for ex in doc["examples"]:
        res = client.post("/api/v1/coverage/plan", json=ex["request"])
        exp = ex["expect"]
        if "http_status" in exp:
            assert res.status_code == exp["http_status"], ex["id"]
            assert res.json()["details"]["reason"] == exp["reason"], ex["id"]
            continue
        assert res.status_code == 200, (ex["id"], res.text)
        sel = res.json()["selected"]
        assert sel["feasibility_status"] == exp["status"], (ex["id"], sel["reason_codes"])
        assert set(exp["codes"]) <= set(sel["reason_codes"]), (ex["id"], sel["reason_codes"])
        kinds = Counter(s["kind"] for s in sel["route"]["segments"])
        assert kinds["OUTBOUND"] >= exp.get("min_outbound_legs", 1), ex["id"]
        assert kinds["RETURN"] >= exp.get("min_return_legs", 1), ex["id"]


def test_mission_telemetry_reports_terrain_altitude(client):
    client.post("/api/v1/terrain/snapshots/bundled/dem_kabylie_0p02")
    ex = {e["id"]: e for e in client.get("/api/v1/terrain/examples").json()["examples"]}["EX-T2"]["request"]
    body = {**{k: v for k, v in ex.items() if k != "overrides"}, "overrides": ex["overrides"]["DEPOT-TIZI"]}
    m = client.post("/api/v1/missions", json=body)
    assert m.status_code == 200, m.text
    mid = m.json()["mission"]["mission_id"]
    assert client.post(f"/api/v1/missions/{mid}/start", json={"realtime": False}).status_code == 200
    assert client.post(f"/api/v1/missions/{mid}/run").status_code == 200
    tl = client.get(f"/api/v1/missions/{mid}/telemetry").json()
    air = [t for t in tl if t["state"] in ("OUTBOUND", "SURVEY", "RETURN")]
    assert air and all(t["altitude_amsl_m"] == pytest.approx(t["ground_elevation_m"] + 120, abs=0.11) for t in air)
    assert all(t["altitude_amsl_m"] <= 700 for t in air)
    assert tl[-1]["state"] == "COMPLETED" and tl[-1]["altitude_amsl_m"] == tl[-1]["ground_elevation_m"]


def test_scenario_in_flight_replan_keeps_terrain(client):
    """A scenario created with a terrain config replans in flight around the same terrain."""
    from app.api import scenarios
    scenarios.get_store().scenarios.clear()
    try:
        client.post("/api/v1/terrain/snapshots/bundled/dem_kabylie_0p02").raise_for_status()
        terr = {"terrain": {"snapshot_id": "TR-a5698d97853c", "ceiling_amsl_m": 700}}
        ready = [{"event_type": "DEPOT_AVAILABILITY_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "available": True}},
                 {"event_type": "BATTERY_STATE_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "battery_pct": 100}}]
        r = client.post("/api/v1/scenarios", json={
            "scenario_id": "T1", "targets": [{"incident_id": "INC-SYN-002", "depot_id": "DEPOT-TIZI"}],
            "events": ready, "feasibility_config": terr})
        assert r.status_code == 200, r.text
        m = client.post("/api/v1/scenarios/T1/missions", json={"incident_id": "INC-SYN-002", "depot_id": "DEPOT-TIZI"})
        assert m.status_code == 200, m.text
        mission = m.json()["mission"]
        assert mission["feasibility"]["obstacles"]["terrain"]["ceiling_amsl_m"] == 700
        mid = mission["mission_id"]
        client.post(f"/api/v1/missions/{mid}/start").raise_for_status()
        client.post(f"/api/v1/missions/{mid}/step", json={"steps": 900}).raise_for_status()
        ev = client.post("/api/v1/scenarios/T1/events", json={"event_type": "WIND_VECTOR_CHANGE",
                                                              "payload": {"wind_speed_ms": 6, "wind_from_deg": 90}})
        assert ev.status_code == 200, ev.text
        rp = ev.json()["revision"]["mission_effects"][0]["replanning"]
        succ = rp["successor_mission_id"]
        assert succ
        sv = client.get(f"/api/v1/missions/{succ}").json()
        feas = sv["mission"]["feasibility"]
        assert feas["obstacles"]["terrain"]["ceiling_amsl_m"] == 700
        assert not feas["obstacles"]["terrain"]["segments_above_ceiling"]
        assert client.post(f"/api/v1/missions/{succ}/run").json()["state"] == "COMPLETED"
    finally:
        for s in missions.REGISTRY.values():
            s.cancel_runner()
        scenarios.get_store().scenarios.clear()
