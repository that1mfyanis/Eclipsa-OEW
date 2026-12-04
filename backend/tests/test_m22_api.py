"""M22 HTTP interface and M11 integration on the SYNTHETIC demo world (offline; P2 runs in a temp database).

Scenario A: early pickup, the direct detour has no modeled conflict. Scenario B: late pickup, the same
detour is FORECAST_CONFLICT and another route is recommended. Scenario C: an M11 wind change produces a new
P2 forecast revision and a replan; a confirmed road closure then leaves only conditional candidates.
"""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api import medical_response as mr
from app.api import scenarios
from app.api.state import get_state
from app.main import app
from app.modules.medical import synthetic as syn
from app.modules.scenarios import events as ev
from app.modules.scenarios.inputs import M22_FIELDS, ScenarioInputs, hash_dump
from app.modules.scenarios.store import ScenarioError, ScenarioStore
from m22_fixtures import polygon

M = "/api/v1/medical-response"
S = "/api/v1/scenarios"
INC = syn.INCIDENT_ID
T0 = syn.T0
ENV = ("OEW_M22_P2_DATABASE", "OEW_M22_ASSESSMENT_DIR", "OEW_M22_ROAD_NETWORK_FILES", "OEW_M22_HOSPITAL_FILES",
       "OEW_M22_OSRM_URL", "OEW_SCENARIO_DIR")
K1 = ["RN-A-04", "RL-3-02", "RN-N-02", "RL-2-02", "RN-A-02", "RN-A-01"]
NORTH_DETOUR = ["RL-4-02", "RN-N-03", "RN-N-02", "RL-2-02", "RN-A-02", "RN-A-01"]
SOUTH_ROUTE = ["RN-A-04", "RL-3-01", "RN-S-02", "RN-S-01", "RW-1-02", "RN-A-01"]
WIND_SOUTH = {"event_type": "WIND_VECTOR_CHANGE", "effective_at": "2026-12-01T23:15:00Z",
              "payload": {"wind_speed_ms": round(35 / 3.6, 3), "wind_from_deg": 180, "region_bbox": syn.region_bbox()}}
CLOSE_RN_S_02 = {"event_type": "ROAD_CLOSURE", "effective_at": "2026-12-01T23:20:00Z",
                 "payload": {"segment_ids": ["RN-S-02"], "closure_kind": "DAMAGED", "reason": "SYNTHETIC report"}}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    mp = pytest.MonkeyPatch()
    for k in ENV:
        mp.delenv(k, raising=False)
    tmp = tmp_path_factory.mktemp("m22api")
    mp.setenv("OEW_M22_P2_DATABASE", str(tmp / "p2.sqlite3"))
    mp.setenv("OEW_SCENARIO_DIR", str(tmp / "scenarios"))
    mr.get_medical_service.cache_clear()
    scenarios.get_store().scenarios.clear()
    with TestClient(app) as c:
        yield c
    scenarios.get_store().scenarios.clear()
    mr.get_medical_service.cache_clear()
    mp.undo()


def assess(c, **body):
    r = c.post(f"{M}/assessments", json={"incident_id": INC, **body})
    assert r.status_code == 200, r.text
    return r.json()


def scenario(c, sid):
    r = c.post(S, json={"scenario_id": sid, "targets": []})
    assert r.status_code == 200, r.text


def inject(c, sid, body, status=200):
    r = c.post(f"{S}/{sid}/events", json=body)
    assert r.status_code == status, r.text
    return r.json()


def top(a, key, pickup=None):
    return next(o for o in a[key] if o["rank"] == 1 and o.get("pickup_id") == pickup)


def route(a, rid):
    return next(r for r in a["dispatch_routes"] + a["transport_routes"] if r["route_id"] == rid)


def segs(r):
    return [s["segment_id"] for s in r["segments"]]


def west_routes(a, pickup):
    return [r for r in a["transport_routes"] if r["destination"]["ref_id"] == "SYN-H-WEST"
            and r["origin"]["ref_id"] == pickup]


@pytest.fixture(scope="module")
def scen_a(client):
    return assess(client, pickup_points=[syn.pickup("PICKUP-A", 0)])


@pytest.fixture(scope="module")
def scen_b(client):
    return assess(client, pickup_points=[syn.pickup("PICKUP-B", 75)])


# ----------------------------------------------------------------------------- scenarios A and B
def test_scenario_a_early_pickup_has_a_recommended_route(scen_a):
    a = scen_a
    assert a["status"] == "RECOMMENDED_CANDIDATES_AVAILABLE" and a["human_assessment_required"] is False
    assert a["revision"] == 1 and a["revision_id"].endswith(":1") and a["previous_revision_id"] is None
    f = a["forecast"]
    assert (f["status"], f["provider"], f["revision_id"]) == ("AVAILABLE", "P2_ENGINE", f"FCST:{INC}:baseline:1")
    assert a["data_classification"] == "SYNTHETIC" and "advisory" in a["disclaimer"].lower()
    t = top(a, "transport_ranking", "PICKUP-A")
    assert (t["hospital_id"], t["classification"], t["route_status"]) == (
        "SYN-H-WEST", "RECOMMENDED_CANDIDATE", "NO_MODELED_FORECAST_CONFLICT")
    assert segs(route(a, t["route_id"])) == K1
    full = next(r for r in west_routes(a, "PICKUP-A") if "SHORTEST_ON_FULL_NETWORK" in r["alternative_source"])
    assert full["status"] == "CURRENTLY_BLOCKED" and "Blocked: segment RN-A-03" in full["explanation"]
    for r in a["dispatch_routes"] + a["transport_routes"]:
        assert r["departure_at"] and r["arrival_at"] and all(s["entry_at"] and s["exit_at"] for s in r["segments"])
    assert a["staging_status"] == "CANDIDATES_FOUND" and len(a["staging_candidates"]) == 4
    assert {o["classification"] for o in a["dispatch_ranking"] if o["hospital_id"] == "SYN-M-NORTH"} == {"NOT_ELIGIBLE"}
    assert a["direction_status"]["PICKUP_TO_HOSPITAL:PICKUP-A"] == "RECOMMENDED_CANDIDATES_AVAILABLE"


def test_scenario_b_late_pickup_avoids_the_forecast_conflict(scen_b):
    b = scen_b
    k = {segs(r)[1]: r for r in west_routes(b, "PICKUP-B") if r["alternative_source"].startswith("K_SHORTEST")}
    k1 = next(r for r in west_routes(b, "PICKUP-B") if segs(r) == K1)
    assert k1["status"] == "FORECAST_CONFLICT"
    fc = k1["first_potential_conflict"]
    assert fc["segment_id"] == "RL-3-02" and fc["kind"] == "FORECAST_CONFLICT"
    assert fc["fire_earliest_possible_arrival_at"] < fc["ambulance_exit_at"] and fc["lead_time_s"] < 0
    t = top(b, "transport_ranking", "PICKUP-B")
    assert t["hospital_id"] == "SYN-H-WEST" and t["classification"] == "RECOMMENDED_CANDIDATE"
    assert segs(route(b, t["route_id"])) == NORTH_DETOUR and route(b, t["route_id"])["status"] == "NO_MODELED_FORECAST_CONFLICT"
    assert k and b["status"] == "RECOMMENDED_CANDIDATES_AVAILABLE"
    dep = route(b, t["route_id"])["departure_at"]
    assert dep.startswith("2026-12-02T00:15:00")                       # pickup ready time, not the assessment time


# ----------------------------------------------------------------------------- read endpoints
def test_assessment_routes_road_exposure_and_revision_endpoints(client, scen_a, scen_b):
    aid = scen_a["assessment_id"]
    listed = {x["assessment_id"] for x in client.get(f"{M}/assessments").json()}
    assert {aid, scen_b["assessment_id"]} <= listed
    assert client.get(f"{M}/assessments/{aid}").json() == scen_a
    assert client.get(f"{M}/assessments/{aid}", params={"revision": 1}).json() == scen_a
    r = client.get(f"{M}/assessments/{aid}", params={"revision": 2})
    assert r.status_code == 404 and r.json()["code"] == "REVISION_NOT_FOUND"
    routes = client.get(f"{M}/assessments/{aid}/routes", params={"direction": "PICKUP_TO_HOSPITAL"}).json()
    assert routes["routes"] and all(x["direction"] == "PICKUP_TO_HOSPITAL" for x in routes["routes"])
    assert all(o["direction"] == "PICKUP_TO_HOSPITAL" for o in routes["routing_outcomes"])
    ex = client.get(f"{M}/assessments/{aid}/road-exposure").json()
    by = {s["segment_id"]: s for s in ex["segments"]}
    assert by["RN-A-03"]["status"] == "INSPECTION_REQUIRED" and by["RL-3-02"]["status"] == "FORECAST_FIRE_EXPOSED"
    assert all(s["damage_assessment"] == "NOT_ASSESSED_NO_VALIDATED_IMPACT_MODEL" for s in ex["segments"])
    assert sum(ex["counts"].values()) == len(ex["segments"]) and "not confirmed closure or damage" in ex["note"]
    only = client.get(f"{M}/assessments/{aid}/road-exposure", params={"status": "FORECAST_FIRE_EXPOSED"}).json()
    assert only["segments"] and {s["status"] for s in only["segments"]} == {"FORECAST_FIRE_EXPOSED"}
    revs = client.get(f"{M}/assessments/{aid}/revisions").json()
    assert [x["revision_id"] for x in revs] == [scen_a["revision_id"]]
    nf = client.get(f"{M}/assessments/MRA-9999")
    assert nf.status_code == 404 and nf.json()["code"] == "ASSESSMENT_NOT_FOUND"


def test_hospitals_forecasts_and_datasets(client, scen_a):
    h = client.get(f"/api/v1/incidents/{INC}/medical-response/hospitals").json()
    by = {x["hospital"]["hospital_id"]: x for x in h["hospitals"]}
    assert set(by) == {"SYN-H-WEST", "SYN-H-NORTHEAST", "SYN-C-SOUTH", "SYN-HC-EAST", "SYN-M-NORTH"}
    e = by["SYN-HC-EAST"]
    assert e["exposure_status"] == "FORECAST_EXPOSED" and e["facility_exposure"] and e["entrance_exposure"]
    assert "never means it is operating" in h["hospital_dataset"]["note"] and h["disclaimer"]
    assert client.get("/api/v1/incidents/NOPE/medical-response/hospitals").json()["code"] == "INCIDENT_NOT_FOUND"
    fid = scen_a["forecast"]["forecast_id"]
    f = client.get(f"{M}/forecasts/{fid}").json()
    assert len(f["steps"]) == 12 and f["steps"][0]["target_at"].startswith("2026-12-01T23:10:00")
    assert f["uncertainty"]["not_probability"] is True and f["observed_perimeter_classification"] == "SYNTHETIC"
    assert client.get(f"{M}/forecasts/FC-nope").status_code == 404
    d = client.get(f"{M}/datasets").json()
    assert [n["network_id"] for n in d["road_networks"]] == [syn.NETWORK_ID]
    assert d["hospitals"]["REAL"]["records"] == 0 and d["hospitals"]["SYNTHETIC"]["records"] == 5
    assert d["routing_providers"]["OSRM"].startswith("not configured")


def test_request_validation(client):
    bad = [{"incident_id": INC, "as_of": "2026-12-01T23:00:00"},
           {"incident_id": INC, "pickup_points": [syn.pickup("P", 0), syn.pickup("P", 5)]},
           {"incident_id": INC, "routing_provider": "OTHER"},
           {"incident_id": INC, "unexpected": 1},
           {"incident_id": INC, "pickup_points": [{**syn.pickup("P", 0), "lon": 500}]}]
    for body in bad:
        assert client.post(f"{M}/assessments", json=body).status_code == 422, body
    for body, code in (({"incident_id": "NOPE"}, "INCIDENT_NOT_FOUND"),
                       ({"incident_id": INC, "scenario_id": "NOPE"}, "SCENARIO_NOT_FOUND"),
                       ({"incident_id": INC, "road_network_id": "nope"}, "ROAD_NETWORK_NOT_FOUND")):
        r = client.post(f"{M}/assessments", json=body)
        assert r.status_code == 404 and r.json()["code"] == code


def test_no_dispatch_or_command_endpoint_exists():
    paths = app.openapi()["paths"]
    m22 = {p: sorted(paths[p]) for p in paths if "medical-response" in p}
    assert m22 == {f"{M}/assessments": ["get", "post"], f"{M}/assessments/{{assessment_id}}": ["get"],
                   f"{M}/assessments/{{assessment_id}}/revisions": ["get"],
                   f"{M}/assessments/{{assessment_id}}/routes": ["get"],
                   f"{M}/assessments/{{assessment_id}}/road-exposure": ["get"],
                   f"{M}/assessments/{{assessment_id}}/replan": ["post"],
                   f"{M}/assessments/{{assessment_id}}/replay": ["post"],
                   f"{M}/forecasts/{{forecast_id}}": ["get"], f"{M}/datasets": ["get"],
                   "/api/v1/incidents/{incident_id}/medical-response/hospitals": ["get"]}
    assert not [p for p in paths if "dispatch" in p.lower() or "ambulance" in p.lower()]


# ----------------------------------------------------------------------------- revisions, replan, failures
def test_replan_publishes_immutable_revisions_with_compare_and_set(client):
    a = assess(client, pickup_points=[syn.pickup("PICKUP-A", 0)])
    aid = a["assessment_id"]
    r2 = client.post(f"{M}/assessments/{aid}/replan", json={"expected_revision": 1}).json()
    assert r2["revision"] == 2 and r2["previous_revision_id"] == a["revision_id"]
    assert r2["changes"]["summary"] == ["Triggered by REPLAN_REQUESTED.",
                                        "No change in forecast, routes, classifications or staging candidates."]
    stale = client.post(f"{M}/assessments/{aid}/replan", json={"expected_revision": 1})
    assert stale.status_code == 409 and stale.json()["code"] == "STALE_REVISION"
    assert client.get(f"{M}/assessments/{aid}", params={"revision": 1}).json() == a
    rep = client.post(f"{M}/assessments/{aid}/replay").json()
    assert rep["equivalent"] is True and rep["revisions"] == 2


def test_a_failed_recalculation_keeps_the_previous_revision(client, monkeypatch):
    a = assess(client)
    aid = a["assessment_id"]

    def boom(*args, **kw):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(mr.get_medical_service(), "_compute", boom)
    r = client.post(f"{M}/assessments/{aid}/replan")
    assert r.status_code == 500 and r.json()["code"] == "RECALCULATION_FAILED"
    assert r.json()["details"]["current_revision_id"] == a["revision_id"]
    assert client.get(f"{M}/assessments/{aid}").json() == a
    revs = client.get(f"{M}/assessments/{aid}/revisions").json()
    assert revs[-1]["failed_recalculations"][0]["error"] == "RuntimeError: synthetic failure"


# ----------------------------------------------------------------------------- M11 integration (scenario C)
def test_scenario_c_wind_change_then_road_closure(client):
    scenario(client, "M22-C")
    b = assess(client, scenario_id="M22-C", pickup_points=[syn.pickup("PICKUP-B", 75)])
    other = assess(client, pickup_points=[syn.pickup("PICKUP-B", 75)])            # baseline: not linked
    aid = b["assessment_id"]
    j = inject(client, "M22-C", WIND_SOUTH)
    rep = j["consumers"][0]
    assert rep["consumer"] == "M22" and [x["assessment_id"] for x in rep["assessments"]] == [aid]
    assert rep["assessments"][0]["action"] == "REPLANNED" and rep["assessments"][0]["revision_id"] == f"{aid}:2"
    a2 = client.get(f"{M}/assessments/{aid}").json()
    assert a2["forecast"]["revision_id"] == f"FCST:{INC}:M22-C:2" and a2["forecast"]["previous_forecast_id"]
    assert a2["triggering_event"]["event_type"] == "WIND_VECTOR_CHANGE"
    summary = a2["changes"]["summary"]
    assert summary[0].startswith("Triggered by scenario event EVT-0001 (WIND_VECTOR_CHANGE")
    assert any(s.startswith("Fire forecast changed") for s in summary)
    moved = next(s for s in summary if s.startswith("Top transport option for PICKUP-B changed"))
    assert "is now FORECAST_CONFLICT (first potential conflict on RN-N-02" in moved
    t = top(a2, "transport_ranking", "PICKUP-B")
    assert t["classification"] == "RECOMMENDED_CANDIDATE" and segs(route(a2, t["route_id"])) == SOUTH_ROUTE
    assert client.get(f"{M}/assessments/{other['assessment_id']}").json()["revision"] == 1

    inject(client, "M22-C", CLOSE_RN_S_02)
    a3 = client.get(f"{M}/assessments/{aid}").json()
    seg = next(s for s in a3["road_exposure"] if s["segment_id"] == "RN-S-02")
    assert seg["status"] == "CONFIRMED_DAMAGED" and seg["closure"]["source"] == "scenario-event:EVT-0002"
    assert a3["status"] == "CONDITIONAL_CANDIDATES_ONLY" and a3["human_assessment_required"] is True
    assert a3["direction_status"]["PICKUP_TO_HOSPITAL"] == "CONDITIONAL_CANDIDATES_ONLY"
    west = next(o for o in a3["transport_ranking"] if o["hospital_id"] == "SYN-H-WEST")
    assert west["classification"] == "FORECAST_EXPOSED" and west["rank"] is None
    assert any("RN-S-02 CONFIRMED_DAMAGED" in s for s in a3["changes"]["summary"])
    assert client.get(f"{M}/assessments/{aid}", params={"revision": 1}).json() == b      # immutable history

    gust = inject(client, "M22-C", {"event_type": "GUST_CHANGE", "payload": {"gust_ms": 12}})
    assert gust["consumers"][0]["assessments"][0]["action"] == "NOT_AFFECTED"
    assert client.get(f"{M}/assessments/{aid}").json()["revision"] == 3
    assert client.post(f"{S}/M22-C/replay").json()["equivalent"] is True
    assert client.post(f"{M}/assessments/{aid}/replay").json()["equivalent"] is True


def test_hospital_status_and_routing_provider_events(client):
    scenario(client, "M22-H")
    a = assess(client, scenario_id="M22-H", pickup_points=[syn.pickup("PICKUP-A", 0)])
    aid = a["assessment_id"]
    inject(client, "M22-H", {"event_type": "HOSPITAL_OPERATIONAL_STATUS_CHANGE",
                             "payload": {"hospital_id": "SYN-H-WEST", "operational_status": "CLOSED"}})
    a2 = client.get(f"{M}/assessments/{aid}").json()
    w = next(h for h in a2["hospitals"] if h["hospital"]["hospital_id"] == "SYN-H-WEST")["hospital"]
    assert w["operational_status"]["value"] == "CLOSED" and w["operational_status"]["status"] == "VERIFIED"
    assert w["operational_status"]["source"] == "scenario-event:EVT-0001"
    assert {o["classification"] for o in a2["dispatch_ranking"] + a2["transport_ranking"]
            if o["hospital_id"] == "SYN-H-WEST"} == {"NOT_ELIGIBLE"}
    inject(client, "M22-H", {"event_type": "HOSPITAL_CAPACITY_STATUS_CHANGE",
                             "payload": {"hospital_id": "SYN-H-NORTHEAST", "capacity_status": "FULL"}})
    a3 = client.get(f"{M}/assessments/{aid}").json()
    assert next(o for o in a3["transport_ranking"] if o["hospital_id"] == "SYN-H-NORTHEAST")["classification"] == \
        "NOT_ELIGIBLE"
    osrm = inject(client, "M22-H", {"event_type": "ROUTING_PROVIDER_STATUS_CHANGE",
                                    "payload": {"provider": "OSRM", "status": "UNAVAILABLE"}})
    assert osrm["consumers"][0]["assessments"][0]["action"] == "NOT_AFFECTED"
    inject(client, "M22-H", {"event_type": "ROUTING_PROVIDER_STATUS_CHANGE",
                             "payload": {"provider": "LOCAL_GRAPH", "status": "DEGRADED"}})
    a4 = client.get(f"{M}/assessments/{aid}").json()
    assert {r["timing_level"] for r in a4["transport_routes"] if r["segments"]} == {"TOTAL_ONLY_LIMITED"}
    assert "RECOMMENDED_CANDIDATE" not in {o["classification"] for o in a4["transport_ranking"]}
    inject(client, "M22-H", {"event_type": "ROUTING_PROVIDER_STATUS_CHANGE",
                             "payload": {"provider": "LOCAL_GRAPH", "status": "UNAVAILABLE"}})
    a5 = client.get(f"{M}/assessments/{aid}").json()
    assert a5["dispatch_routes"] == [] and a5["transport_routes"] == []
    assert {o["provider_status"] for o in a5["routing_outcomes"]} == {"UNAVAILABLE"}
    assert {o["classification"] for o in a5["dispatch_ranking"] + a5["transport_ranking"]} <= {"UNKNOWN", "NOT_ELIGIBLE"}
    assert a5["status"] == "UNKNOWN" and a5["human_assessment_required"] is True


def test_forecast_and_footprint_events(client):
    scenario(client, "M22-F")
    a = assess(client, scenario_id="M22-F")
    aid = a["assessment_id"]
    inject(client, "M22-F", {"event_type": "FIRE_SPREAD_RATE_CHANGE",
                             "payload": {"incident_id": INC, "hypothetical_base_ros_m_min": 6.0}})
    f = client.get(f"{M}/forecasts/" + client.get(f"{M}/assessments/{aid}").json()["forecast"]["forecast_id"]).json()
    assert f["provider"] == "P2_ENGINE" and f["weather_scenario"]["hypothetical_base_ros_m_min"] == 6.0
    assert any("hypothetical base rate of spread 6.0 m/min" in x for x in f["assumptions"])
    steps = [{"horizon_minutes": 30, "geometry": polygon((-400, -300, 400, 300))},
             {"horizon_minutes": 60, "geometry": polygon((-600, -400, 600, 400)),
              "envelope_geometry": polygon((-800, -500, 800, 500))}]
    inject(client, "M22-F", {"event_type": "FIRE_FORECAST_REVISION", "payload": {"incident_id": INC, "steps": steps}})
    a3 = client.get(f"{M}/assessments/{aid}").json()
    assert a3["forecast"]["provider"] == "SCENARIO_SYNTHETIC" and a3["forecast"]["revision_id"] == f"FCST:{INC}:M22-F:3"
    fp = polygon((-300, -200, 300, 200))
    inject(client, "M22-F", {"event_type": "INCIDENT_FOOTPRINT_CHANGE", "effective_at": "2026-12-01T23:30:00Z",
                             "payload": {"incident_id": INC, "geometry": fp}})
    a4 = client.get(f"{M}/assessments/{aid}").json()
    assert a4["incident"]["observed_at"].startswith("2026-12-01T23:30:00")
    assert any(x.startswith("SCENARIO_FOOTPRINT_OVERRIDE:") for x in a4["incident"]["flags"])
    assert a4["revision"] == 4 and "Incident perimeter changed." in a4["changes"]["summary"]


def test_m22_event_validation(client):
    scenario(client, "M22-V")
    for payload, err in (({"event_type": "ROAD_CLOSURE", "payload": {"segment_ids": ["NOPE"]}},
                          "UNKNOWN_ROAD_SEGMENT:NOPE"),
                         ({"event_type": "HOSPITAL_OPERATIONAL_STATUS_CHANGE",
                           "payload": {"hospital_id": "NOPE", "operational_status": "CLOSED"}}, "UNKNOWN_HOSPITAL:NOPE"),
                         ({"event_type": "FIRE_SPREAD_RATE_CHANGE",
                           "payload": {"incident_id": "NOPE", "hypothetical_base_ros_m_min": 3}}, "UNKNOWN_INCIDENT:NOPE"),
                         ({"event_type": "FIRE_FORECAST_REVISION", "effective_at": "2026-12-01T23:10:00Z",
                           "payload": {"incident_id": INC, "basis_time": "2026-12-01T23:20:00Z",
                                       "steps": [{"horizon_minutes": 30, "geometry": polygon((0, 0, 10, 10))}]}},
                          "FORECAST_BASIS_TIME_AFTER_EFFECTIVE_AT")):
        r = client.post(f"{S}/M22-V/events", json=payload)
        assert r.status_code == 422 and err in r.json()["details"]["errors"], r.text
    r = client.post(f"{S}/M22-V/events", json={"event_type": "FIRE_FORECAST_REVISION", "payload": {
        "incident_id": INC, "steps": [{"horizon_minutes": 30, "geometry": polygon((0, 0, 9, 9))},
                                      {"horizon_minutes": 30, "geometry": polygon((0, 0, 9, 9))}]}})
    assert r.status_code == 422
    ok = inject(client, "M22-V", {"event_type": "ROAD_REOPENING", "payload": {"segment_ids": ["RN-A-01"]}})
    assert "SEGMENT_NOT_CLOSED_IN_SCENARIO:RN-A-01" in ok["event"]["validation"]["warnings"]


def test_m22_events_need_the_attached_consumer():
    st = get_state()
    plain = ScenarioStore(st.depots, st.weather, st.incidents, st.baseline.as_of, "test-manifest")
    assert "M22" not in plain.consumers                   # hooks attach only to the API's store
    plain.create("S", [])
    with pytest.raises(ScenarioError) as exc:
        plain.inject("S", ev.EventRequest(event_type="ROAD_CLOSURE", payload={"segment_ids": ["RN-A-01"]}))
    assert "MEDICAL_RESPONSE_MODULE_NOT_ATTACHED" in exc.value.details["errors"]
    plain.inject("S", ev.EventRequest(event_type="GUST_CHANGE", payload={"gust_ms": 5}))     # others unchanged


# ----------------------------------------------------------------------------- compatibility
def test_scenario_hashes_without_m22_layers_match_the_pre_m22_layout():
    pre_m22 = {"as_of", "depot_patches", "wind_layers", "incident_geometries", "hotspots", "mission_battery"}
    x = ScenarioInputs(as_of=T0)
    assert set(hash_dump(x)) == pre_m22 and set(ScenarioInputs.model_fields) == pre_m22 | set(M22_FIELDS)
    y = x.model_copy(update={"road_closures": {"RN-A-01": {"status": "CLOSED"}}})
    assert "road_closures" in hash_dump(y)


def test_a_scenario_file_saved_before_m22_still_imports_with_matching_hashes(client):
    doc = json.loads((Path(__file__).parent / "fixtures" / "m11_scenario_saved_before_m22.json").read_text("utf-8"))
    sid = doc["scenario_id"]
    scenarios.get_store().scenarios.pop(sid, None)
    r = client.post(f"{S}/import", json=doc)
    assert r.status_code == 200, r.text
    assert r.json()["origin"]["verified_revisions"] == len(doc["revisions"]) == 4
    assert client.post(f"{S}/{sid}/replay").json()["equivalent"] is True
    g = client.get(f"{S}/dependency-graph").json()
    assert g["extension_consumers"] == {"INCIDENT_FOOTPRINT": ["M22"], "WIND": ["M22"]}


# ----------------------------------------------------------------------------- providers, other incidents, determinism
def test_osrm_failures_never_produce_an_invented_route(client, monkeypatch):
    from app.modules.medical.routing import OsrmRouter
    svc = mr.get_medical_service()
    monkeypatch.setattr(svc, "osrm", None)
    a = assess(client, routing_provider="OSRM", pickup_points=[syn.pickup("P", 0)])
    assert {o["provider_status"] for o in a["routing_outcomes"]} == {"UNAVAILABLE"}
    assert a["dispatch_routes"] == a["transport_routes"] == [] and a["status"] == "UNKNOWN"

    def down(url, timeout):
        raise TimeoutError("no answer")

    monkeypatch.setattr(svc, "osrm", OsrmRouter("http://osrm.test:5000", fetch=down))
    b = assess(client, routing_provider="OSRM", pickup_points=[syn.pickup("P", 0)])
    assert {o["provider_status"] for o in b["routing_outcomes"]} == {"FAILED"}
    assert b["transport_routes"] == [] and {o["classification"] for o in b["transport_ranking"]} <= {"UNKNOWN",
                                                                                                  "NOT_ELIGIBLE"}
    monkeypatch.setattr(svc, "osrm", OsrmRouter("http://osrm.test:5000", fetch=lambda u, t: {"code": "NoRoute"}))
    c = assess(client, routing_provider="OSRM", pickup_points=[syn.pickup("P", 0)])
    assert {o["status"] for o in c["routing_outcomes"]} == {"NO_ROUTE"}
    assert c["status"] == "NO_MODELED_RELIABLE_ROUTE" and c["human_assessment_required"] is True


def test_drone_registry_incident_without_local_data_stays_unknown(client):
    a = assess(client, incident_id="INC-SYN-001")
    assert a["status"] == "UNKNOWN" and a["human_assessment_required"] is True
    assert "INCIDENT_GEOMETRY_IS_A_SURVEY_TARGET_POLYGON_NOT_AN_OBSERVED_FIRE_PERIMETER" in a["incident"]["flags"]
    assert "NO_ROAD_NETWORK_FOR_INCIDENT_AREA" in a["missing_information"]
    assert any(m.startswith("NO_FACILITY_WITHIN_SEARCH_RADIUS") for m in a["missing_information"])
    assert a["dispatch_routes"] == [] and a["staging_status"] == "UNKNOWN_NO_ROAD_NETWORK"


def test_identical_requests_give_identical_assessments(client):
    def strip(d):
        return {k: v for k, v in d.items() if k not in ("assessment_id", "revision_id")}
    x = assess(client, pickup_points=[syn.pickup("PICKUP-A", 0)])
    y = assess(client, pickup_points=[syn.pickup("PICKUP-A", 0)])
    assert x["assessment_id"] != y["assessment_id"] and strip(x) == strip(y)
