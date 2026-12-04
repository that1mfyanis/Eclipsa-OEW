"""Stage 5: M10 HTTP + WebSocket interface on baseline B with the SYNTHETIC incidents."""

import time

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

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
    body = {"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI", "overrides": OV, **kw}
    r = c.post(BASE, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def wait_for(pred, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.01)
    return False


def test_create_is_planned_and_idempotent(client):
    v = create(client)
    assert v["state"] == "PLANNED" and v["latest"]["data_classification"] == "SIMULATED"
    assert v["mission"]["feasibility"]["status"] == "SIMULATION_FEASIBLE"
    assert create(client)["mission"]["mission_id"] == v["mission"]["mission_id"]
    assert [m["mission_id"] for m in client.get(BASE).json()] == [v["mission"]["mission_id"]]


def test_rest_lifecycle_and_replay(client):
    mid = create(client)["mission"]["mission_id"]
    assert client.post(f"{BASE}/{mid}/start").json()["state"] == "OUTBOUND"
    assert client.post(f"{BASE}/{mid}/step", json={"steps": 60}).json()["step"] == 60
    assert client.post(f"{BASE}/{mid}/pause").json()["state"] == "PAUSED"
    assert client.post(f"{BASE}/{mid}/step", json={"steps": 60}).json()["step"] == 60
    client.post(f"{BASE}/{mid}/resume").raise_for_status()
    v = client.post(f"{BASE}/{mid}/run").json()
    assert v["state"] == "COMPLETED" and v["latest"]["reason_codes"] == ["ROUTE_COMPLETED"]
    tel = client.get(f"{BASE}/{mid}/telemetry", params={"since": 5, "limit": 3}).json()
    assert [t["sequence"] for t in tel] == [5, 6, 7]
    rep = client.post(f"{BASE}/{mid}/replay").json()
    assert rep["equivalent"] is True and rep["commands"] == 3
    cov = client.get(f"{BASE}/{mid}/coverage").json()
    assert cov["data_classification"] == "SIMULATED" and cov["geometry"]["type"] in ("Polygon", "MultiPolygon")
    assert cov["covered_area_m2"] == pytest.approx(v["mission"]["planned_covered_area_m2"], rel=1e-9)
    r = client.post(f"{BASE}/{mid}/restart").json()
    assert r["state"] == "PLANNED" and r["run"] == 1


def test_errors_use_envelope(client):
    mid = create(client)["mission"]["mission_id"]
    r = client.post(f"{BASE}/{mid}/pause")
    assert r.status_code == 409 and r.json()["code"] == "INVALID_TRANSITION"
    assert client.post(f"{BASE}/{mid}/step").json()["code"] == "SIMULATION_NOT_RUNNING"
    assert client.post(f"{BASE}/nope/start").status_code == 404
    r = client.post(f"{BASE}/{mid}/abort", json={"reason": "bad reason!"})
    assert r.status_code == 422


def test_non_feasible_mission_refused_without_overrides(client):
    r = client.post(BASE, json={"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI"}).json()
    assert r["mission"]["feasibility"]["status"] == "UNKNOWN"
    s = client.post(f"{BASE}/{r['mission']['mission_id']}/start")
    assert s.status_code == 409 and s.json()["code"] == "MISSION_NOT_SIMULATION_FEASIBLE"


def test_websocket_history_then_live_then_end(client):
    mid = create(client)["mission"]["mission_id"]
    with client.websocket_connect(f"{BASE}/{mid}/telemetry/ws") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "hello" and hello["scenario_id"] == "baseline" and hello["revision_id"] == "baseline:0"
        assert hello["data_classification"] == "SIMULATED"
        first = ws.receive_json()
        assert first["type"] == "telemetry" and first["data"]["state"] == "PLANNED"
        client.post(f"{BASE}/{mid}/start").raise_for_status()
        client.post(f"{BASE}/{mid}/run").raise_for_status()
        seqs = [0]
        while True:
            m = ws.receive_json()
            if m["type"] == "end":
                assert m["state"] == "COMPLETED"
                break
            assert m["type"] == "telemetry" and m["data"]["mission_id"] == mid
            seqs.append(m["data"]["sequence"])
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
        assert e.value.code == 1000
    assert seqs == list(range(len(client.get(f"{BASE}/{mid}/telemetry").json())))


def test_websocket_realtime_runner_matches_headless(client):
    sim_cfg = {"speed": 20000, "tick_wall_s": 0.02}
    mid = create(client, simulation=sim_cfg)["mission"]["mission_id"]
    got = []
    with client.websocket_connect(f"{BASE}/{mid}/telemetry/ws") as ws:
        ws.receive_json()
        client.post(f"{BASE}/{mid}/start", json={"realtime": True}).raise_for_status()
        assert client.post(f"{BASE}/{mid}/step").json()["code"] == "REALTIME_RUNNER_ACTIVE"
        while True:
            m = ws.receive_json()
            if m["type"] == "end":
                break
            got.append(m["data"])
    assert [g["sequence"] for g in got] == list(range(len(got)))
    assert got[-1]["state"] == "COMPLETED"
    assert client.post(f"{BASE}/{mid}/replay").json()["equivalent"] is True
    # same mission run headless gives the same telemetry
    client.post(f"{BASE}/{mid}/restart").raise_for_status()
    client.post(f"{BASE}/{mid}/start").raise_for_status()
    client.post(f"{BASE}/{mid}/run").raise_for_status()
    headless = client.get(f"{BASE}/{mid}/telemetry").json()
    strip = lambda xs: [{k: v for k, v in x.items() if k != "run"} for x in xs]
    assert strip(headless) == strip(got)


def test_websocket_since_ping_invalid_message_and_restart(client):
    mid = create(client)["mission"]["mission_id"]
    client.post(f"{BASE}/{mid}/start").raise_for_status()
    client.post(f"{BASE}/{mid}/step", json={"steps": 100}).raise_for_status()
    n = len(client.get(f"{BASE}/{mid}/telemetry").json())
    with client.websocket_connect(f"{BASE}/{mid}/telemetry/ws?since={n - 2}") as ws:
        ws.receive_json()
        assert [ws.receive_json()["data"]["sequence"] for _ in range(2)] == [n - 2, n - 1]
        ws.send_text("not json")
        assert ws.receive_json()["code"] == "INVALID_MESSAGE"
        ws.send_json({"type": "ping"})
        assert ws.receive_json() == {"type": "pong"}
        client.post(f"{BASE}/{mid}/restart").raise_for_status()
        assert ws.receive_json() == {"type": "restart", "run": 1}
        m = ws.receive_json()
        assert m["data"]["sequence"] == 0 and m["data"]["run"] == 1 and m["data"]["state"] == "PLANNED"


def test_websocket_unknown_mission_and_revision_mismatch(client):
    with client.websocket_connect(f"{BASE}/MSN-missing/telemetry/ws") as ws:
        assert ws.receive_json()["code"] == "MISSION_NOT_FOUND"
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
        assert e.value.code == 4404
    mid = create(client)["mission"]["mission_id"]
    with client.websocket_connect(f"{BASE}/{mid}/telemetry/ws?revision_id=baseline:9") as ws:
        assert ws.receive_json()["code"] == "REVISION_MISMATCH"
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
        assert e.value.code == 4409
    with client.websocket_connect(f"{BASE}/{mid}/telemetry/ws?scenario_id=baseline&revision_id=baseline:0") as ws:
        assert ws.receive_json()["type"] == "hello"


def test_websocket_disconnect_unsubscribes_and_simulation_continues(client):
    mid = create(client)["mission"]["mission_id"]
    sess = missions.REGISTRY[mid]
    with client.websocket_connect(f"{BASE}/{mid}/telemetry/ws") as ws:
        ws.receive_json()
        assert wait_for(lambda: len(sess.subscribers) == 1)
    assert wait_for(lambda: len(sess.subscribers) == 0)
    client.post(f"{BASE}/{mid}/start").raise_for_status()
    assert client.post(f"{BASE}/{mid}/run").json()["state"] == "COMPLETED"


# ------------------------------------------------------------- slow WebSocket clients (bounded queue)
def test_subscriber_queue_is_bounded_and_overflow_drops_instead_of_blocking():
    import asyncio
    loop = asyncio.new_event_loop()
    try:
        sub = missions._Subscriber(loop, asyncio.Queue(maxsize=2))
        for i in range(5):
            sub.offer({"type": "speed", "i": i})
        assert sub.overflowed and sub.queue.qsize() == 2
        assert [sub.queue.get_nowait()["i"] for _ in range(2)] == [0, 1]   # oldest kept, in order
        sub.offer({"type": "speed", "i": 9})
        assert sub.queue.empty()                                            # nothing more once overflowed
    finally:
        loop.close()


def test_slow_websocket_client_is_closed_with_resume_point_and_nothing_is_lost(client, monkeypatch):
    monkeypatch.setattr(missions, "SUBSCRIBER_QUEUE_MAX", 1)
    mid = create(client)["mission"]["mission_id"]
    sess = missions.REGISTRY[mid]
    client.post(f"{BASE}/{mid}/start").raise_for_status()
    client.post(f"{BASE}/{mid}/step", json={"steps": 50}).raise_for_status()
    n = len(client.get(f"{BASE}/{mid}/telemetry").json())
    with client.websocket_connect(f"{BASE}/{mid}/telemetry/ws") as ws:
        assert ws.receive_json()["type"] == "hello"
        seqs = [ws.receive_json()["data"]["sequence"] for _ in range(n)]
        assert seqs == list(range(n))
        assert wait_for(lambda: len(sess.subscribers) == 1)
        sub = next(iter(sess.subscribers))
        assert sub.queue.maxsize == 1

        def burst():                       # one callback on the socket's loop: deterministic overflow
            for k in range(3):
                sub.offer({"type": "speed", "speed": float(k + 1)})
        sub.loop.call_soon_threadsafe(burst)
        assert ws.receive_json() == {"type": "speed", "speed": 1.0}      # queued message still delivered
        err = ws.receive_json()
        assert err["type"] == "error" and err["code"] == "SUBSCRIBER_TOO_SLOW"
        assert err["resume_since"] == n and err["run"] == 0
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
        assert e.value.code == 1013
    assert wait_for(lambda: len(sess.subscribers) == 0)
    # reconnect from the resume point: the history continues without a gap
    client.post(f"{BASE}/{mid}/step", json={"steps": 30}).raise_for_status()
    with client.websocket_connect(f"{BASE}/{mid}/telemetry/ws?since={err['resume_since']}") as ws:
        assert ws.receive_json()["type"] == "hello"
        assert ws.receive_json()["data"]["sequence"] == n


def test_create_mission_stores_the_priority_sector(client):
    inc = client.get("/api/v1/incidents").json()
    geom = next(f for f in inc if f["incident_id"] == "INC-SYN-001")["geometry"]
    plain = create(client)["mission"]
    withp = create(client, priority_geometry=geom)["mission"]
    assert plain["priority_geometry"] is None and withp["priority_geometry"] == geom
    assert withp["mission_id"] != plain["mission_id"]
    assert create(client)["mission"]["mission_id"] == plain["mission_id"]     # ids without a sector unchanged
