"""Open-Meteo adapter: parsing, units, missing values, lookup, API wiring. No network:
responses are built locally and the real HTTP fetcher is replaced by one that fails."""

from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.api import missions, weather
from app.api.state import get_state
from app.main import app
from app.modules.weather import open_meteo as om

T0 = datetime(2026, 11, 30, tzinfo=timezone.utc)
HOURS = 48
AS_OF = datetime(2026, 12, 1, 23, 0, tzinfo=timezone.utc)


def response(lat, lon, speed=2.0, frm=270.0, gust=4.0, unit="m/s", nulls=()):
    times = [int((T0 + timedelta(hours=h)).timestamp()) for h in range(HOURS)]
    spd = [None if h in nulls else speed for h in range(HOURS)]
    return {"latitude": lat + 0.01, "longitude": lon - 0.01, "elevation": 120.0,
            "hourly_units": {"time": "unixtime", "wind_speed_10m": unit, "wind_direction_10m": "°",
                             "wind_gusts_10m": "m/s"},
            "hourly": {"time": times, "wind_speed_10m": spd, "wind_direction_10m": [frm] * HOURS,
                       "wind_gusts_10m": [None if gust is None else gust] * HOURS}}


def fake_fetcher(calls, **kw):
    def f(url, params, timeout_s):
        calls.append(params)
        lats = [float(x) for x in params["latitude"].split(",")]
        lons = [float(x) for x in params["longitude"].split(",")]
        out = [response(la, lo, **kw) for la, lo in zip(lats, lons)]
        return out[0] if len(out) == 1 else out
    return f


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("tests must not reach the network")
    monkeypatch.setattr(om, "http_fetch", refuse)


@pytest.fixture()
def client(monkeypatch):
    weather.SNAPSHOTS.clear()
    weather._PROVIDERS.clear()
    missions.REGISTRY.clear()
    with TestClient(app) as c:
        yield c
    weather.SNAPSHOTS.clear()
    weather._PROVIDERS.clear()
    missions.REGISTRY.clear()


PTS = [om.Point(point_id="a", lon=4.0, lat=36.7), om.Point(point_id="b", lon=5.0, lat=36.0)]


# ----------------------------------------------------------------------------- module
def test_snapshot_parsing_lookup_and_labels():
    calls = []
    s = om.build_snapshot(PTS, date(2026, 11, 30), date(2026, 12, 1), fetcher=fake_fetcher(calls))
    p = calls[0]
    assert p["wind_speed_unit"] == "ms" and p["timeformat"] == "unixtime" and p["timezone"] == "GMT"
    assert p["hourly"] == "wind_speed_10m,wind_direction_10m,wind_gusts_10m"
    assert s.mode == "FETCHED" and s.data_classification.value == "FORECAST" and s.snapshot_id.startswith("OM-")
    w = om.OpenMeteoWeather(s)
    snap = w(4.02, 36.69, AS_OF)
    assert snap.grid_id == "open-meteo:a" and (snap.grid_lon, snap.grid_lat) == (3.99, 36.71)   # model grid point
    assert snap.valid_at == AS_OF and snap.age_s == 0 and snap.gust_ms == 4.0
    assert snap.u_ms == pytest.approx(2.0) and abs(snap.v_ms) < 1e-9          # FROM 270° (west) blows east
    assert snap.data_classification.value == "FORECAST"
    assert "WEATHER_NUMERICAL_MODEL_OUTPUT_NOT_OBSERVATION" in snap.quality_flags
    assert snap.provenance.detail["snapshot_id"] == s.snapshot_id
    assert w(4.0, 36.7, T0 - timedelta(seconds=1)) is None                    # no future value is used
    assert w(4.0, 36.7, AS_OF + timedelta(minutes=30)).valid_at == AS_OF     # latest hour at or before as_of


def test_missing_values_stay_missing():
    s = om.build_snapshot(PTS[:1], date(2026, 11, 30), date(2026, 12, 1),
                          responses=[response(36.7, 4.0, gust=None, nulls={HOURS - 1, HOURS - 2})])
    assert s.mode == "IMPORTED" and s.fetched_at is None
    pt = s.points[0]
    assert (pt.usable_hours, pt.missing_hours, pt.gust_missing_hours) == (HOURS - 2, 2, HOURS)
    snap = om.OpenMeteoWeather(s)(4.0, 36.7, AS_OF)
    assert snap.age_s == 2 * 3600 and "WEATHER_HOURLY_GAP_AT_POINT" in snap.quality_flags   # skipped null hours
    assert snap.gust_ms is None and "GUST_OBSERVATION_UNAVAILABLE" in snap.quality_flags


def test_bad_units_shapes_and_requests_are_rejected():
    d0, d1 = date(2026, 11, 30), date(2026, 12, 1)
    with pytest.raises(om.OpenMeteoError) as e:
        om.build_snapshot(PTS[:1], d0, d1, responses=[response(36.7, 4.0, unit="km/h")])
    assert e.value.code == "OPEN_METEO_UNEXPECTED_UNITS"
    with pytest.raises(om.OpenMeteoError) as e:
        om.build_snapshot(PTS, d0, d1, responses=[response(36.7, 4.0)])
    assert e.value.code == "OPEN_METEO_RESPONSE_INVALID"
    with pytest.raises(om.OpenMeteoError) as e:
        om.build_snapshot(PTS[:1], d0, d1, responses=[{"error": True, "reason": "out of range"}])
    assert e.value.code == "OPEN_METEO_RESPONSE_INVALID"
    with pytest.raises(om.OpenMeteoError) as e:
        om.build_snapshot(PTS, d1, d0, responses=[])
    assert e.value.code == "INVALID_DATE_RANGE"
    with pytest.raises(om.OpenMeteoError) as e:
        om.build_snapshot([PTS[0], PTS[0]], d0, d1, responses=[])
    assert e.value.code == "DUPLICATE_POINT_ID"


def test_snapshot_id_is_content_addressed():
    a = om.build_snapshot(PTS, date(2026, 11, 30), date(2026, 12, 1), fetcher=fake_fetcher([]))
    b = om.build_snapshot(PTS, date(2026, 11, 30), date(2026, 12, 1), responses=a.raw_responses)
    c = om.build_snapshot(PTS, date(2026, 11, 30), date(2026, 12, 1), fetcher=fake_fetcher([], speed=3.0))
    assert a.snapshot_id == b.snapshot_id != c.snapshot_id


# ----------------------------------------------------------------------------- API
def test_api_snapshot_default_points_and_reimport(client, monkeypatch):
    calls = []
    monkeypatch.setattr(weather, "FETCHER", fake_fetcher(calls))
    s = client.post("/api/v1/weather/open-meteo/snapshots", json={})
    assert s.status_code == 200, s.text
    s = s.json()
    st = get_state()
    ids = [p["point_id"] for p in s["points"]]
    assert len(ids) == len(st.depots) + len(st.incidents)
    assert ids[0].startswith("depot:") and ids[-1].startswith("incident:")
    assert (s["start_date"], s["end_date"]) == ("2026-11-30", "2026-12-01") and "raw_responses" not in s
    full = client.get(f"/api/v1/weather/snapshots/{s['snapshot_id']}", params={"include_raw": True}).json()
    again = client.post("/api/v1/weather/open-meteo/snapshots", json={"responses": full["raw_responses"]}).json()
    assert again["snapshot_id"] == s["snapshot_id"] and len(calls) == 1          # import: no fetch
    assert [x["snapshot_id"] for x in client.get("/api/v1/weather/snapshots").json()] == [s["snapshot_id"]]
    lat = client.post("/api/v1/weather/open-meteo/snapshots", json={
        "include_depots": False, "include_incidents": False,
        "lattice": {"bbox": [0, 30, 10, 40], "spacing_deg": 0.5}})
    assert lat.json()["code"] == "TOO_MANY_POINTS"


def test_baseline_remains_the_default_source(client):
    r = client.post("/api/v1/weather/sample", json={"lon": 4.1, "lat": 36.7}).json()
    base = get_state().weather(4.1, 36.7, get_state().baseline.as_of)
    assert r["grid_id"] == base.grid_id and r["data_classification"] == "ESTIMATED"
    nf = client.post("/api/v1/coverage/plan", json={"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI",
                                                    "weather_snapshot_id": "OM-nope"})
    assert nf.status_code == 404 and nf.json()["code"] == "WEATHER_SNAPSHOT_NOT_FOUND"


@pytest.mark.parametrize("speed,status", [(2.0, "SIMULATION_FEASIBLE"), (40.0, "SIMULATION_INFEASIBLE")])
def test_feasibility_coverage_and_missions_use_the_snapshot(client, monkeypatch, speed, status):
    monkeypatch.setattr(weather, "FETCHER", fake_fetcher([], speed=speed))
    sid = client.post("/api/v1/weather/open-meteo/snapshots", json={}).json()["snapshot_id"]
    body = {"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI", "weather_snapshot_id": sid,
            "overrides": {"DEPOT-TIZI": {"available": True, "battery_pct": 100}}}
    cov = client.post("/api/v1/coverage/plan", json=body).json()
    sel = cov["selected"]
    assert sel["feasibility_status"] == status
    if status == "SIMULATION_INFEASIBLE":
        assert "WIND_LIMIT_EXCEEDED" in sel["reason_codes"]
        return
    wq = sel["feasibility"]["weather_quality"]
    assert all(g.startswith("open-meteo:") for g in wq["grid_ids"])
    assert "WEATHER_NUMERICAL_MODEL_OUTPUT_NOT_OBSERVATION" in wq["flags"]
    pre = client.post("/api/v1/feasibility/preliminary", json={
        "incident_id": "INC-SYN-001", "depot_ids": ["DEPOT-TIZI"], "weather_snapshot_id": sid,
        "overrides": body["overrides"]}).json()
    assert pre["results"][0]["reason_codes"] == ["PRELIMINARY_PASS_FINAL_ROUTE_REQUIRED"]  # lower bound passes
    reach = client.post("/api/v1/depots/DEPOT-TIZI/reachability", json={
        "weather_snapshot_id": sid, "overrides": {"available": True, "battery_pct": 100}}).json()
    assert reach["parameters"]["wind"]["grid_id"].startswith("open-meteo:")
    m = client.post("/api/v1/missions", json={**body, "overrides": {"available": True, "battery_pct": 100}}).json()
    assert m["mission"]["feasibility"]["status"] == "SIMULATION_FEASIBLE"
    mid = m["mission"]["mission_id"]
    client.post(f"/api/v1/missions/{mid}/start").raise_for_status()
    assert client.post(f"/api/v1/missions/{mid}/run").json()["state"] == "COMPLETED"
