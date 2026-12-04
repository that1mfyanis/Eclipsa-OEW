"""Stage 3: M8 HTTP interface against baseline B (simulation only)."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_and_openapi():
    h = client.get("/api/v1/health").json()
    assert h["status"] == "ok" and h["baseline_manifest_sha256"].startswith("51f04a40")
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/api/v1/feasibility/preliminary", "/api/v1/feasibility/route"} <= set(paths)


def test_depots_keep_unknown_state():
    deps = client.get("/api/v1/depots").json()
    assert all(d["available"] is None and d["battery_pct"] is None for d in deps)


def test_preliminary_without_overrides_never_go():
    r = client.post("/api/v1/feasibility/preliminary", json={"incident_id": "INC-SYN-001"}).json()
    assert all(x["decision"] != "SIMULATED_GO" for x in r["results"])
    tizi = next(x for x in r["results"] if x["depot_id"] == "DEPOT-TIZI")
    assert tizi["status"] == "UNKNOWN" and "BATTERY_STATE_UNKNOWN" in tizi["reason_codes"]


def test_preliminary_with_overrides_ranking_and_adverse():
    body = {"incident_id": "INC-SYN-001",
            "overrides": {"DEPOT-TIZI": {"available": True, "battery_pct": 100},
                          "DEPOT-TARF": {"available": True, "battery_pct": 100}},
            "adverse": {"wind_speed_multiplier": 1.5}}
    r = client.post("/api/v1/feasibility/preliminary", json=body).json()
    assert r["ranking"]["ranked"][0]["depot_id"] == "DEPOT-TIZI"
    assert set(r["adverse"]) == {"DEPOT-TIZI", "DEPOT-TARF"}


@pytest.mark.parametrize("body,code", [
    ({"incident_id": "NOPE"}, "INCIDENT_NOT_FOUND"),
    ({}, "INCIDENT_REQUIRED"),
    ({"incident_geometry": {"type": "Polygon", "coordinates": [[[4, 36], [4.1, 36.1], [4.1, 36], [4, 36.1], [4, 36]]]}},
     "INVALID_INCIDENT_GEOMETRY"),
    ({"incident_id": "INC-SYN-001", "unexpected": 1}, "REQUEST_VALIDATION_FAILED"),
])
def test_error_envelope(body, code):
    r = client.post("/api/v1/feasibility/preliminary", json=body)
    assert r.status_code in (404, 422)
    assert set(r.json()) == {"code", "message", "details", "revision"} and r.json()["code"] == code


def test_reachability_endpoint():
    r = client.post("/api/v1/depots/DEPOT-TIZI/reachability", json={}).json()
    assert r["status"] == "UNKNOWN" and r["geometry"] is None
    r = client.post("/api/v1/depots/DEPOT-TIZI/reachability",
                    json={"overrides": {"available": True, "battery_pct": 100}}).json()
    assert r["geometry"]["type"] == "Polygon" and r["label"].startswith("MODELED_REACHABILITY")
    assert client.post("/api/v1/depots/NOPE/reachability", json={}).status_code == 404


def test_route_endpoint_round_trip():
    pre = client.post("/api/v1/feasibility/preliminary",
                      json={"incident_id": "INC-SYN-001", "depot_ids": ["DEPOT-TIZI"],
                            "overrides": {"DEPOT-TIZI": {"available": True, "battery_pct": 100}}}).json()
    route = pre["results"][0]["route"]
    r = client.post("/api/v1/feasibility/route",
                    json={"route": route, "overrides": {"available": True, "battery_pct": 100}}).json()
    assert r["stage"] == "FINAL" and r["status"] in ("SIMULATION_FEASIBLE", "SIMULATION_INFEASIBLE", "UNKNOWN")


def test_incidents_endpoint_lists_the_synthetic_polygons():
    r = client.get("/api/v1/incidents").json()
    assert [i["incident_id"] for i in r] == [f"INC-SYN-{n:03d}" for n in range(1, 16)]
    assert all(i["data_classification"] == "SYNTHETIC" and i["geometry"]["type"] in ("Polygon", "MultiPolygon")
               for i in r)
    assert r[0]["properties"]["anchor"] == "DEPOT-TIZI"
