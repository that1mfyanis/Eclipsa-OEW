"""Independent audit of the drone role (P4 / P5 / P6, PROJECT_CONTEXT §3.4, M4 wind, M8-M11)
against the organizer raw files (`data/raw/`, identical to `track2_earthwatch.zip`).

Every expected value here is re-derived from the raw files with its own parsing and
geometry (pyproj / shapely directly), not through the M0 pipeline or the app helpers,
and then compared with what the API returns. Read-only; no network."""

from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest
import shapely
from fastapi.testclient import TestClient
from pyproj import Geod, Transformer
from shapely.geometry import LineString, shape

from app.api import missions, scenarios
from app.main import app

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
GEOD = Geod(ellps="WGS84")
OV = {"available": True, "battery_pct": 100, "source": "audit:synthetic"}


@pytest.fixture(scope="module")
def client():
    missions.REGISTRY.clear()
    with TestClient(app) as c:
        yield c
    for s in missions.REGISTRY.values():
        s.cancel_runner()
    missions.REGISTRY.clear()
    scenarios.get_store().scenarios.clear()


@pytest.fixture(scope="module")
def raw_assets():
    return json.loads((RAW / "geofences_and_uav_depots.json").read_text(encoding="utf-8"))


def _ts(s: str) -> datetime:
    s = s.strip()
    if s.isdigit():                                   # Unix seconds, not shifted (M0 policy)
        return datetime.fromtimestamp(int(s), tz=timezone.utc)
    if s.endswith("Z"):
        return datetime.fromisoformat(s[:-1] + "+00:00")
    return datetime.fromisoformat(s.replace("/", "-")).replace(tzinfo=timezone.utc)   # naive = UTC


@pytest.fixture(scope="module")
def raw_weather():
    """grid_id -> {"loc": (lon, lat), "rows": {valid_at: (speed_kmh, from_deg)}}; first row wins."""
    grids: dict = {}
    with (RAW / "wind_and_terrain_grid_6000.csv").open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            g = grids.setdefault(r["grid_id"], {"loc": (float(r["lon"]), float(r["lat"])), "rows": {}})
            t = _ts(r["timestamp"])
            if t not in g["rows"]:
                g["rows"][t] = (float(r["wind_speed_kmh"]), float(r["wind_bearing_deg"]) % 360.0)
    return grids


def _raw_sample(grids, lon, lat, as_of):
    dist = {gid: GEOD.inv(lon, lat, *g["loc"])[2] for gid, g in grids.items()}
    gid = min(dist, key=dist.get)
    t = max(t for t in grids[gid]["rows"] if t <= as_of)
    return gid, dist[gid], t, grids[gid]["rows"][t]


def _aeqd(geom):
    c = geom.centroid
    tr = Transformer.from_crs("EPSG:4326", f"+proj=aeqd +lat_0={c.y} +lon_0={c.x} +datum=WGS84 +units=m",
                              always_xy=True)
    return lambda g: shapely.transform(g, lambda xy: np.column_stack(tr.transform(xy[:, 0], xy[:, 1])))


def _plan(c, incident, depot="DEPOT-TIZI", ov=OV, **extra):
    body = {"incident_id": incident, "depot_id": depot, "overrides": {depot: ov} if ov else {}, **extra}
    r = c.post("/api/v1/coverage/plan", json=body)
    assert r.status_code == 200, r.text
    return r.json()


# ============================================================ §3.4 organizer assets
def test_depot_profile_comes_from_the_raw_file(client, raw_assets):
    api = {d["depot_id"]: d for d in client.get("/api/v1/depots").json()}
    assert set(api) == {d["depot_id"] for d in raw_assets["uav_depots"]}
    for d in raw_assets["uav_depots"]:
        a, p = api[d["depot_id"]], api[d["depot_id"]]["profile"]
        assert (a["lon"], a["lat"]) == (d["lon"], d["lat"])
        assert p["max_battery_s"] == d["max_battery_min"] * 60
        assert p["cruise_airspeed_ms"] == pytest.approx(d["cruise_airspeed_kmh"] / 3.6)
        assert p["sensor_swath_m"] == d["sensor_swath_m"]
        assert p["max_sustained_wind_ms"] == pytest.approx(d["max_safe_wind_kmh"] / 3.6)
        assert p["return_reserve_fraction"] == pytest.approx(d["mandatory_rtb_reserve_pct"] / 100)
        # not in the file: stays unknown, never assumed
        assert a["available"] is None and a["battery_pct"] is None and p["max_gust_ms"] is None


def test_geofence_vertices_are_swapped_exactly_once(client, raw_assets):
    api = {f["properties"]["zone_id"]: f for f in client.get("/api/v1/geofences").json()["features"]}
    for z in raw_assets["protected_geofences"]:
        expected = shapely.Polygon([(lon, lat) for lat, lon in z["polygon"]])     # file order is [lat, lon]
        got = shape(api[z["zone_id"]]["geometry"])
        assert got.is_valid and got.symmetric_difference(expected).area < 1e-12, z["zone_id"]
    # Yakouren (GF-01) lies in Kabylie, east of Tizi Ouzou: lon ≈ 4.4, lat ≈ 36.7
    assert 4.3 < shape(api["GF-01"]["geometry"]).centroid.x < 4.5


# ============================================================ M4 wind lookup used by M8
@pytest.mark.parametrize("incident", ["INC-SYN-001", "INC-SYN-004", "INC-SYN-009"])
def test_wind_sample_matches_the_raw_grid(client, raw_weather, incident):
    """Nearest grid point by geodesic distance, latest row at or before as_of, FROM bearing -> vector."""
    as_of = datetime.fromisoformat(client.get("/api/v1/health").json()["baseline_as_of"])
    sel = _plan(client, incident)["selected"]
    segs = sel["feasibility"]["segments"]
    seg = next(s for s in segs if s["kind"] == "SURVEY")
    route_seg = sel["route"]["segments"][seg["index"]]
    gid, dist, t, (kmh, frm) = _raw_sample(raw_weather, route_seg["start"]["lon"], route_seg["start"]["lat"], as_of)
    assert seg["weather_grid_id"] == gid
    assert seg["wind_speed_ms"] == pytest.approx(kmh / 3.6)
    assert t <= as_of
    # along-track = w·d with w = (-s sinθ, -s cosθ) (air moves TO the opposite of FROM)
    s, th, c = kmh / 3.6, math.radians(frm), seg["course_rad"]
    u, v = -s * math.sin(th), -s * math.cos(th)
    assert seg["along_wind_ms"] == pytest.approx(u * math.sin(c) + v * math.cos(c), abs=1e-6)
    assert seg["cross_wind_ms"] == pytest.approx(u * math.cos(c) - v * math.sin(c), abs=1e-6)
    wq = sel["feasibility"]["weather_quality"]
    assert "WEATHER_WIND_FROM_CONVENTION_ASSUMED" in wq["flags"]


# ============================================================ M8 feasibility (P4)
def test_ground_speed_durations_and_battery_proxy_recomputed(client, raw_assets):
    sel = _plan(client, "INC-SYN-001")["selected"]
    f = sel["feasibility"]
    tas = raw_assets["uav_depots"][0]["cruise_airspeed_kmh"] / 3.6
    total = 0.0
    for e in f["segments"]:
        gs = math.sqrt(tas ** 2 - e["cross_wind_ms"] ** 2) + e["along_wind_ms"]   # PROJECT_CONTEXT M8 formula
        if e["kind"] != "TURN":                       # turns integrate the heading change; checked by M8 tests
            assert e["ground_speed_ms"] == pytest.approx(gs, rel=1e-9)
            assert e["duration_s"] == pytest.approx(e["length_m"] / gs, rel=1e-9)
        total += e["duration_s"]
    assert f["durations"]["total_s"] == pytest.approx(total, rel=1e-9)
    assert sel["total_duration_s"] == pytest.approx(total, rel=1e-9)
    # 55 min × (1.00 − 0.20) = 44 min at full battery; margin = available − required
    b = f["battery"]
    assert b["available_s"] == pytest.approx(55 * 60 * 0.8)
    assert b["required_s"] == pytest.approx(total) and b["margin_s"] == pytest.approx(44 * 60 - total)
    assert sel["feasibility_status"] == "SIMULATION_FEASIBLE" and sel["decision"] == "SIMULATED_GO"
    # the full round trip is in the check: outbound first, return last
    kinds = [s["kind"] for s in sel["route"]["segments"]]
    assert kinds[0] == "OUTBOUND" and kinds[-1] == "RETURN" and "SURVEY" in kinds


def test_partial_battery_uses_the_simplified_time_proxy(client):
    sel = _plan(client, "INC-SYN-001", ov={**OV, "battery_pct": 60})["selected"]
    assert sel["feasibility"]["battery"]["available_s"] == pytest.approx(55 * 60 * (0.60 - 0.20))
    sel = _plan(client, "INC-SYN-001", ov={**OV, "battery_pct": 20})["selected"]
    assert sel["feasibility_status"] == "SIMULATION_INFEASIBLE"


def test_missing_and_unavailable_depot_state(client):
    unk = _plan(client, "INC-SYN-001", ov=None)["selected"]
    assert unk["feasibility_status"] == "UNKNOWN" and unk["decision"] == "SIMULATED_UNDETERMINED"
    assert {"DEPOT_AVAILABILITY_UNKNOWN", "BATTERY_STATE_UNKNOWN"} <= set(unk["reason_codes"])
    off = _plan(client, "INC-SYN-001", ov={**OV, "available": False})["selected"]
    assert off["feasibility_status"] == "SIMULATION_INFEASIBLE" and off["decision"] == "SIMULATED_NO_GO"


def test_preliminary_distance_check_is_never_a_go(client):
    r = client.post("/api/v1/feasibility/preliminary", json={"incident_id": "INC-SYN-001",
                                                             "overrides": {"DEPOT-TIZI": OV, "DEPOT-TARF": OV}})
    assert r.status_code == 200, r.text
    res = {x["depot_id"]: x for x in r.json()["results"]}
    assert set(res) == {"DEPOT-TIZI", "DEPOT-TARF"}                      # all depots evaluated
    assert all(x["stage"] == "PRELIMINARY" and x["status"] != "SIMULATION_FEASIBLE" for x in res.values())
    assert "PRELIMINARY_PASS_FINAL_ROUTE_REQUIRED" in res["DEPOT-TIZI"]["reason_codes"]


def test_wind_limit_from_the_raw_profile_is_enforced(client, raw_assets):
    """42 km/h = 11.67 m/s. A SYNTHETIC wind just above blocks; just below does not trip the wind limit."""
    limit = raw_assets["uav_depots"][0]["max_safe_wind_kmh"] / 3.6
    out = {}
    for sid, ms in (("AUD-WIND-HI", limit + 0.3), ("AUD-WIND-LO", limit - 0.3)):
        ev = [{"event_type": "DEPOT_AVAILABILITY_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "available": True}},
              {"event_type": "BATTERY_STATE_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "battery_pct": 100}},
              {"event_type": "WIND_VECTOR_CHANGE", "payload": {"wind_speed_ms": ms, "wind_from_deg": 270}}]
        v = client.post("/api/v1/scenarios", json={"scenario_id": sid, "events": ev, "targets": [
            {"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI"}]})
        assert v.status_code == 200, v.text
        out[sid] = v.json()["outputs"]["M9:coverage:INC-SYN-001:DEPOT-TIZI"]
    assert out["AUD-WIND-HI"]["status"] == "SIMULATION_INFEASIBLE"
    assert any("WIND" in c and "LIMIT" in c for c in out["AUD-WIND-HI"]["reason_codes"]), out["AUD-WIND-HI"]
    assert not any("WIND" in c and "LIMIT" in c for c in out["AUD-WIND-LO"]["reason_codes"])


def test_depots_are_ranked_on_margin_not_distance_alone(client):
    r = client.post("/api/v1/coverage/compare", json={"incident_id": "INC-SYN-001",
                                                     "overrides": {"DEPOT-TIZI": OV, "DEPOT-TARF": OV}}).json()
    assert {x["depot_id"] for x in r["results"]} == {"DEPOT-TIZI", "DEPOT-TARF"}
    method = " ".join(r["results"][0]["ranking_method"]).lower()
    assert "coverage" in method and "duration" in method and "distance" not in method
    assert r["results"][0]["depot_id"] == "DEPOT-TIZI"     # TARF is ~380 km away: not feasible for this fire


# ============================================================ M9 coverage (P5)
@pytest.mark.parametrize("incident", ["INC-SYN-001", "INC-SYN-003", "INC-SYN-005", "INC-SYN-006", "INC-SYN-010"])
def test_coverage_fraction_recomputed_from_survey_strips(client, raw_assets, incident):
    """Union of 450 m strips (flat caps) along the flown SURVEY legs, clipped to the polygon."""
    res = _plan(client, incident)
    sel = res["selected"]
    inc = next(i for i in client.get("/api/v1/incidents").json() if i["incident_id"] == incident)
    target = shape(inc["geometry"])
    to_m = _aeqd(target)
    swath = raw_assets["uav_depots"][0]["sensor_swath_m"]
    strips = [to_m(LineString([(s["start"]["lon"], s["start"]["lat"]), (s["end"]["lon"], s["end"]["lat"])]))
              .buffer(swath / 2, cap_style="flat") for s in sel["route"]["segments"] if s["kind"] == "SURVEY"]
    tm = to_m(target)
    frac = shapely.intersection(shapely.union_all(strips), tm).area / tm.area
    assert sel["coverage_fraction"] == pytest.approx(frac, abs=2e-3)
    assert sel["line_spacing_m"] == pytest.approx(swath * (1 - 0.20))
    # never a false 100 %
    assert sel["full_coverage"] == (sel["coverage_fraction"] == 1.0)
    if sel["full_coverage"]:
        assert sel["gap_count"] == 0 and frac > 0.999
    assert len(res["candidates"]) >= 24          # ≥ 12 orientations × 2 starting ends


def test_full_plans_leave_no_gap_and_partial_plans_say_so(client):
    for inc in client.get("/api/v1/incidents").json():
        r = client.post("/api/v1/coverage/plan", json={"incident_id": inc["incident_id"], "depot_id": "DEPOT-TIZI",
                                                       "overrides": {"DEPOT-TIZI": OV}})
        if r.status_code != 200:
            assert r.json()["code"] == "COVERAGE_PLANNING_FAILED", r.text
            continue
        s = r.json()["selected"]
        if s["feasibility_status"] == "SIMULATION_FEASIBLE" and not s["partial"]:
            assert s["full_coverage"] and s["gap_count"] == 0, inc["incident_id"]
        if s["partial"]:
            assert s["coverage_fraction"] < 1 and not s["full_coverage"]


def test_critical_sector_is_flown_first_when_the_battery_is_short(client):
    """PROJECT_CONTEXT M9 'prioritize critical sectors': with a priority sector in the part one
    battery cannot reach, the selected plan must cover it as much as any feasible candidate can."""
    base = _plan(client, "INC-SYN-004")
    assert base["selected"]["partial"]
    g = shape(next(i for i in client.get("/api/v1/incidents").json() if i["incident_id"] == "INC-SYN-004")["geometry"])
    p = shape(base["uncovered_geometry"]).representative_point()
    pri = shapely.box(p.x - 0.004, p.y - 0.004, p.x + 0.004, p.y + 0.004).intersection(g)
    r = _plan(client, "INC-SYN-004", priority_geometry=json.loads(shapely.to_geojson(pri)))
    s = r["selected"]
    best = max(c["priority_coverage_fraction"] for c in r["candidates"]
               if c["feasibility_status"] == "SIMULATION_FEASIBLE")
    assert s["feasibility_status"] == "SIMULATION_FEASIBLE"
    assert s["priority_coverage_fraction"] == pytest.approx(best) and best > 0.99
    # the critical sector costs some total coverage, reported honestly (still partial, never 100 %)
    assert s["partial"] and s["coverage_fraction"] < 1
    # without a priority geometry nothing changes
    assert _plan(client, "INC-SYN-004")["selected"]["candidate_id"] == base["selected"]["candidate_id"]


def test_route_is_continuous_from_depot_to_depot(client):
    sel = _plan(client, "INC-SYN-006")["selected"]
    segs = sel["route"]["segments"]
    dep = next(d for d in client.get("/api/v1/depots").json() if d["depot_id"] == "DEPOT-TIZI")
    assert (segs[0]["start"]["lon"], segs[0]["start"]["lat"]) == pytest.approx((dep["lon"], dep["lat"]))
    assert (segs[-1]["end"]["lon"], segs[-1]["end"]["lat"]) == pytest.approx((dep["lon"], dep["lat"]))
    for a, b in zip(segs, segs[1:]):
        assert GEOD.inv(a["end"]["lon"], a["end"]["lat"], b["start"]["lon"], b["start"]["lat"])[2] < 0.5


# ============================================================ M10 flight simulation (P5)
def test_simulated_flight_matches_the_plan(client):
    sel = _plan(client, "INC-SYN-001")["selected"]
    m = client.post("/api/v1/missions", json={"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI",
                                               "overrides": OV}).json()
    mid = m["mission"]["mission_id"]
    client.post(f"/api/v1/missions/{mid}/start").raise_for_status()
    end = client.post(f"/api/v1/missions/{mid}/run").json()
    tel = client.get(f"/api/v1/missions/{mid}/telemetry").json()
    assert end["state"] == "COMPLETED"
    states = [t["state"] for t in tel]
    order = [s for i, s in enumerate(states) if i == 0 or s != states[i - 1]]
    assert order == ["PLANNED", "OUTBOUND", "SURVEY", "RETURN", "COMPLETED"] or \
        order == ["OUTBOUND", "SURVEY", "RETURN", "COMPLETED"]
    assert all(t["covered_area_m2"] == 0 for t in tel if t["state"] in ("PLANNED", "OUTBOUND"))
    bats = [t["battery_pct"] for t in tel]
    assert all(b2 <= b1 + 1e-9 for b1, b2 in zip(bats, bats[1:]))
    last = tel[-1]
    assert last["elapsed_s"] == pytest.approx(sel["total_duration_s"], abs=1.0)
    assert last["coverage_fraction"] == pytest.approx(sel["coverage_fraction"], abs=1e-6)
    assert last["battery_pct"] == pytest.approx(sel["feasibility"]["battery"]["end_battery_pct"], abs=0.05)
    assert all(t["data_classification"] == "SIMULATED" for t in tel)


# ============================================================ M11 scenario injection (P6)
def test_mid_flight_wind_change_reroutes_and_depot_loss_grounds(client):
    ready = [{"event_type": "DEPOT_AVAILABILITY_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "available": True}},
             {"event_type": "BATTERY_STATE_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "battery_pct": 100}}]
    tgt = [{"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI"}]
    client.post("/api/v1/scenarios", json={"scenario_id": "AUD-P6", "events": ready, "targets": tgt}).raise_for_status()
    v = client.post("/api/v1/scenarios/AUD-P6/missions", json={"incident_id": "INC-SYN-001",
                                                              "depot_id": "DEPOT-TIZI"}).json()
    mid = v["mission"]["mission_id"]
    client.post(f"/api/v1/missions/{mid}/start").raise_for_status()
    client.post(f"/api/v1/missions/{mid}/step", json={"steps": 700}).raise_for_status()
    r = client.post("/api/v1/scenarios/AUD-P6/events", json={
        "event_type": "WIND_VECTOR_CHANGE", "payload": {"wind_speed_ms": 9, "wind_from_deg": 90}}).json()
    eff = r["revision"]["mission_effects"]
    rp = next(e for e in eff if e["action"] == "REPLANNED")["replanning"]
    assert {o["kind"] for o in rp["options"]} >= {"CONTINUE_CURRENT_MISSION", "EARLY_RETURN"}
    assert rp["selected_option"] in {o["kind"] for o in rp["options"]}
    # a depot that becomes unavailable grounds new launches (launch gate), it does not hide the reason
    client.post("/api/v1/scenarios", json={"scenario_id": "AUD-P6B", "events": ready, "targets": tgt}).raise_for_status()
    g = client.post("/api/v1/scenarios/AUD-P6B/events", json={
        "event_type": "DEPOT_AVAILABILITY_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "available": False}}).json()
    out = client.get("/api/v1/scenarios/AUD-P6B").json()["outputs"]["M9:coverage:INC-SYN-001:DEPOT-TIZI"]
    assert out["status"] == "SIMULATION_INFEASIBLE" and "DEPOT_UNAVAILABLE" in out["reason_codes"]
    assert "M9:coverage:INC-SYN-001:DEPOT-TIZI" in g["revision"]["recalculated_outputs"]
