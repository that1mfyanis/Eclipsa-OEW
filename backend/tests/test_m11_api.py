"""Stage 6: M11 HTTP + WebSocket interface on baseline B (read-only) with SYNTHETIC events."""

import pytest
from fastapi.testclient import TestClient

from app.api import missions, scenarios
from app.api.state import get_state
from app.main import app

B = "/api/v1/scenarios"
READY = [{"event_type": "DEPOT_AVAILABILITY_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "available": True}},
         {"event_type": "BATTERY_STATE_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "battery_pct": 100}}]
TARGETS = [{"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI"}]


@pytest.fixture()
def client():
    scenarios.get_store().scenarios.clear()
    missions.REGISTRY.clear()
    with TestClient(app) as c:
        yield c
    for s in missions.REGISTRY.values():
        s.cancel_runner()
    missions.REGISTRY.clear()
    scenarios.get_store().scenarios.clear()


def create(c, sid="S1", events=READY, targets=TARGETS):
    r = c.post(B, json={"scenario_id": sid, "targets": targets, "events": events})
    assert r.status_code == 200, r.text
    return r.json()


def test_create_scenario_with_initial_events_and_baseline_untouched(client):
    v = create(client)
    assert v["current_revision"]["revision_id"] == "S1:2" and len(v["scenario"]["events"]) == 2
    assert v["outputs"]["M9:coverage:INC-SYN-001:DEPOT-TIZI"]["status"] == "SIMULATION_FEASIBLE"
    assert all(e["data_classification"] == "SYNTHETIC" for e in v["scenario"]["events"])
    # the baseline is unchanged: depots still UNKNOWN, baseline coverage still not GO
    assert all(d.available is None and d.battery_pct is None for d in get_state().depots)
    s = client.post("/api/v1/coverage/plan", json={"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI"}).json()
    assert s["selected"]["decision"] != "SIMULATED_GO"
    assert [r["revision_id"] for r in client.get(f"{B}/S1/revisions").json()] == ["S1:0", "S1:1", "S1:2"]
    r0 = client.get(f"{B}/S1/revisions/S1:0").json()
    assert r0["outputs"]["M9:coverage:INC-SYN-001:DEPOT-TIZI"]["status"] == "UNKNOWN" and r0["current"] is False


def test_creation_is_all_or_nothing(client):
    bad = READY + [{"event_type": "DEPOT_AVAILABILITY_CHANGE", "payload": {"depot_id": "NOPE", "available": True}}]
    r = client.post(B, json={"scenario_id": "S2", "targets": TARGETS, "events": bad})
    assert r.status_code == 422 and r.json()["code"] == "EVENT_INVALID"
    assert client.get(f"{B}/S2").status_code == 404
    assert client.post(B, json={"scenario_id": "baseline"}).json()["code"] == "SCENARIO_ID_RESERVED"
    create(client)
    assert client.post(B, json={"scenario_id": "S1"}).status_code == 409


def test_event_errors_and_stale_revision(client):
    create(client)
    r = client.post(f"{B}/S1/events", json={"event_type": "GUST_CHANGE", "payload": {"gust_ms": -1}})
    assert r.status_code == 422 and r.json()["code"] == "EVENT_INVALID" and r.json()["revision"] == "S1:2"
    r = client.post(f"{B}/S1/events", json={"event_type": "GUST_CHANGE", "payload": {"gust_ms": 5},
                                            "expected_revision_id": "S1:1"})
    assert r.status_code == 409 and r.json()["code"] == "STALE_REVISION"
    r = client.post(f"{B}/S1/events", json={"event_type": "GUST_CHANGE", "payload": {"gust_ms": 5},
                                            "expected_revision_id": "S1:2"}).json()
    assert r["revision"]["revision_id"] == "S1:3" and r["event"]["required_recalculations"] == ["M4", "M8", "M9", "M10"]


def test_ground_launch_gate_via_api(client):
    create(client)
    m = client.post(f"{B}/S1/missions", json={"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI"}).json()
    mid = m["mission"]["mission_id"]
    assert m["mission"]["scenario_id"] == "S1" and m["mission"]["revision_id"] == "S1:2"
    r = client.post(f"{B}/S1/events", json={"event_type": "DEPOT_AVAILABILITY_CHANGE",
                                            "payload": {"depot_id": "DEPOT-TIZI", "available": False}}).json()
    eff = r["revision"]["mission_effects"][0]
    assert eff["launch_blocked"] is True and eff["simulated_launch_decision"] == "SIMULATED_NO_GO"
    s = client.post(f"/api/v1/missions/{mid}/start")
    assert s.status_code == 409 and s.json()["code"] == "MISSION_NOT_SIMULATION_FEASIBLE"
    v = client.get(f"/api/v1/missions/{mid}").json()
    assert v["run"] == 1 and v["latest"]["revision_id"] == "S1:3"
    bad = client.post(f"{B}/S1/missions", json={"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI",
                                                "simulation": {"allow_non_feasible": True}})
    assert bad.json()["code"] == "ALLOW_NON_FEASIBLE_NOT_PERMITTED_IN_SCENARIOS"


def test_in_flight_replan_over_websocket(client):
    create(client)
    mid = client.post(f"{B}/S1/missions", json={"incident_id": "INC-SYN-001",
                                                "depot_id": "DEPOT-TIZI"}).json()["mission"]["mission_id"]
    client.post(f"/api/v1/missions/{mid}/start").raise_for_status()
    client.post(f"/api/v1/missions/{mid}/step", json={"steps": 900}).raise_for_status()
    n = len(client.get(f"/api/v1/missions/{mid}/telemetry").json())
    with client.websocket_connect(f"/api/v1/missions/{mid}/telemetry/ws?since={n}&scenario_id=S1") as ws:
        assert ws.receive_json()["type"] == "hello"
        r = client.post(f"{B}/S1/events", json={"event_type": "WIND_VECTOR_CHANGE",
                                                "payload": {"wind_speed_ms": 8, "wind_from_deg": 90}}).json()
        rp = r["revision"]["mission_effects"][0]["replanning"]
        succ = rp["successor_mission_id"]
        assert ws.receive_json() == {"type": "successor", "mission_id": succ}
        t = ws.receive_json()
        assert t["data"]["state"] == "REPLAN_REQUIRED" and t["data"]["reason_codes"][1].startswith("SCENARIO_EVENT:")
        assert ws.receive_json() == {"type": "end", "state": "REPLAN_REQUIRED"}
    sv = client.get(f"/api/v1/missions/{succ}").json()
    assert sv["mission"]["parent_mission_id"] == mid and sv["state"] == "SURVEY"
    assert sv["mission"]["revision_id"] == "S1:3" and sv["latest"]["covered_area_m2"] == pytest.approx(
        rp["preserved_covered_area_m2"])
    assert succ in client.get(f"{B}/S1").json()["missions"]
    assert client.post(f"/api/v1/missions/{succ}/run").json()["state"] == "COMPLETED"


def test_dependency_graph_hotspots_compare_and_replay(client):
    create(client)
    create(client, "S2")
    g = client.get(f"{B}/dependency-graph").json()
    assert g["modules"]["M1"]["exists"] is False and g["modules"]["M8"]["exists"] is True
    client.post(f"{B}/S1/events", json={"event_type": "NEW_HOTSPOT",
                                        "payload": {"hotspot_id": "H1", "lon": 4.1, "lat": 36.7}}).raise_for_status()
    client.post(f"{B}/S1/events", json={"event_type": "DEPOT_OPERATIONAL_LIMIT_CHANGE",
                                        "payload": {"depot_id": "DEPOT-TIZI",
                                                    "return_reserve_fraction": 0.7}}).raise_for_status()
    h = client.get(f"{B}/S1/hotspots").json()
    assert h["hotspots"][0]["hotspot_id"] == "H1" and h["data_classification"] == "SYNTHETIC"
    cmp = client.get(f"{B}/compare", params={"left": "S1", "right": "S2"}).json()
    row = next(x for x in cmp["comparison"] if x["key"] == "M9:coverage:INC-SYN-001:DEPOT-TIZI")
    assert row["changed"] is True and row["right"]["status"] == "SIMULATION_FEASIBLE"
    assert row["left"]["status"] == "SIMULATION_INFEASIBLE"
    assert client.post(f"{B}/S1/replay").json()["equivalent"] is True
    assert client.get(f"{B}/nope").status_code == 404
