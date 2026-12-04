"""Live playback-speed control (REST + WebSocket): pacing changes, results do not."""

import pytest
from fastapi.testclient import TestClient

from app.api import missions
from app.main import app

OV = {"available": True, "battery_pct": 100}
BASE = "/api/v1/missions"


@pytest.fixture()
def client():
    missions.REGISTRY.clear()
    with TestClient(app) as c:
        yield c
    for s in missions.REGISTRY.values():
        s.cancel_runner()
    missions.REGISTRY.clear()


def create(c, **kw):
    r = c.post(BASE, json={"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI", "overrides": OV, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_rest_speed_change_is_pacing_only(client):
    v = create(client, simulation={"speed": 5})
    mid, cfg_version = v["mission"]["mission_id"], v["mission"]["simulation_config"]
    assert v["speed"] == 5 and v["speed_log"] == []
    client.post(f"{BASE}/{mid}/start").raise_for_status()
    client.post(f"{BASE}/{mid}/step", json={"steps": 30}).raise_for_status()
    s = client.post(f"{BASE}/{mid}/speed", json={"speed": 250}).json()
    assert s["speed"] == 250 and s["speed_log"] == [{"speed": 250.0, "at_step": 30, "at_elapsed_s": 30.0}]
    assert s["mission"]["simulation_config"] == cfg_version          # configured values unchanged
    assert s["step"] == 30                                            # no step taken by a speed change
    assert client.post(f"{BASE}/{mid}/speed", json={"speed": 0}).status_code == 422
    assert client.post(f"{BASE}/{mid}/speed", json={"speed": 2e6}).status_code == 422
    assert client.post(f"{BASE}/nope/speed", json={"speed": 2}).json()["code"] == "MISSION_NOT_FOUND"
    v = client.post(f"{BASE}/{mid}/run").json()
    assert v["state"] == "COMPLETED"
    assert client.post(f"{BASE}/{mid}/replay").json()["equivalent"] is True


def test_websocket_speed_change_wakes_a_slow_runner_and_keeps_telemetry_identical(client):
    # speed 0.001 -> one step every 1000 s of wall time: without the change it would never finish
    mid = create(client, simulation={"speed": 0.001, "tick_wall_s": 0.02})["mission"]["mission_id"]
    got, notices = [], []
    with client.websocket_connect(f"{BASE}/{mid}/telemetry/ws") as ws:
        assert ws.receive_json()["type"] == "hello"
        client.post(f"{BASE}/{mid}/start", json={"realtime": True}).raise_for_status()
        ws.send_json({"type": "set_speed", "speed": "fast"})
        ws.send_json({"type": "set_speed", "speed": 50000})
        while True:
            m = ws.receive_json()
            if m["type"] == "end":
                break
            if m["type"] == "telemetry":
                got.append(m["data"])
            else:
                notices.append(m)
    assert {"type": "error", "code": "INVALID_SPEED",
            "message": "speed must be a number in (0, 1e+06]"} in notices
    assert {"type": "speed", "speed": 50000.0} in notices
    assert got[-1]["state"] == "COMPLETED"
    assert [g["sequence"] for g in got] == list(range(len(got)))
    v = client.get(f"{BASE}/{mid}").json()
    assert v["speed"] == 50000 and v["realtime_runner_active"] is False
    # identical to a headless run of the same mission
    client.post(f"{BASE}/{mid}/restart").raise_for_status()
    client.post(f"{BASE}/{mid}/start").raise_for_status()
    client.post(f"{BASE}/{mid}/run").raise_for_status()
    headless = client.get(f"{BASE}/{mid}/telemetry").json()
    strip = lambda xs: [{k: v for k, v in x.items() if k != "run"} for x in xs]
    assert strip(headless) == strip(got)
