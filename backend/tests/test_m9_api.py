"""Stage 4: M9 HTTP interface against baseline B and the synthetic incidents."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
OV = {"DEPOT-TIZI": {"available": True, "battery_pct": 100}, "DEPOT-TARF": {"available": True, "battery_pct": 100}}


def test_plan_full_coverage_case():
    r = client.post("/api/v1/coverage/plan",
                    json={"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI", "overrides": OV}).json()
    s = r["selected"]
    assert s["feasibility_status"] == "SIMULATION_FEASIBLE" and s["full_coverage"] is True
    assert s["route"]["segments"][-1]["kind"] == "RETURN" and len(r["candidates"]) == 24
    assert r["preliminary"]["stage"] == "PRELIMINARY" and r["survey_lines_geometry"]["type"] == "MultiLineString"


def test_plan_partial_case_is_explicit():
    s = client.post("/api/v1/coverage/plan",
                    json={"incident_id": "INC-SYN-007", "depot_id": "DEPOT-TIZI", "overrides": OV}).json()["selected"]
    assert s["partial"] is True and s["full_coverage"] is False and s["coverage_fraction"] < 1


def test_plan_without_overrides_is_not_go():
    s = client.post("/api/v1/coverage/plan",
                    json={"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI"}).json()["selected"]
    assert s["decision"] != "SIMULATED_GO"


def test_compare_orders_depots():
    r = client.post("/api/v1/coverage/compare", json={"incident_id": "INC-SYN-001", "overrides": OV}).json()
    assert [x["depot_id"] for x in r["results"]][0] == "DEPOT-TIZI"


def test_errors():
    assert client.post("/api/v1/coverage/plan", json={"incident_id": "INC-SYN-001"}).json()["code"] == "DEPOT_REQUIRED"
    bad = {"type": "Polygon", "coordinates": [[[4.0, 36.7], [4.1, 36.8], [4.1, 36.7], [4.0, 36.8], [4.0, 36.7]]]}
    r = client.post("/api/v1/coverage/plan", json={"incident_geometry": bad, "depot_id": "DEPOT-TIZI"})
    assert r.status_code == 422 and r.json()["code"] == "COVERAGE_PLANNING_FAILED"
