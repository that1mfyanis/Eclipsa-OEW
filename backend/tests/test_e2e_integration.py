"""Stage 7: end-to-end integration M0 → M8 → M9 → M10 → M11 on baseline B, plus the
cross-cutting guarantees of master prompt §17. Incidents and events are SYNTHETIC; every
UAV output is SIMULATED (offline software simulation, not flight authorization)."""

import hashlib
import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api import missions, scenarios
from app.api.state import get_state
from app.main import app
from app.modules.baseline.verify_m0 import DEFAULT_BUNDLE, DEFAULT_RAW, ROOT

INC, DEP = "INC-SYN-001", "DEPOT-TIZI"
OV = {"available": True, "battery_pct": 100}
CLASSES = {"OBSERVED", "ESTIMATED", "FORECAST", "SYNTHETIC", "SIMULATED"}
STATUS_DECISION = {"SIMULATION_FEASIBLE": "SIMULATED_GO", "SIMULATION_INFEASIBLE": "SIMULATED_NO_GO",
                   "UNKNOWN": "SIMULATED_UNDETERMINED"}
PROTECTED = sorted(DEFAULT_BUNDLE.rglob("*")) + sorted(DEFAULT_RAW.glob("*")) + [
    ROOT / "data/synthetic/incident_polygons.geojson"]
FRONTEND_EXT = {".html", ".htm", ".css", ".scss", ".sass", ".less", ".js", ".jsx", ".ts", ".tsx", ".vue",
                ".svelte", ".mjs", ".cjs"}
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules"}
DEMO_DIR = ROOT / "demo"   # standalone demo viewer, approved by the user 2026-12-04; never part of the backend


def digest(paths):
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()}


def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


def check_invariants(payloads):
    """Labels preserved; no infeasible/unknown result carries a positive simulated decision."""
    n_class = n_dec = 0
    for d in walk(payloads):
        if "data_classification" in d and d["data_classification"] is not None:
            assert d["data_classification"] in CLASSES
            n_class += 1
        if "sim_time" in d and "mission_id" in d:                 # telemetry
            assert d["data_classification"] == "SIMULATED"
        if "event_type" in d and "sequence" in d:                 # scenario events
            assert d["data_classification"] == "SYNTHETIC"
        for sk, dk in (("status", "decision"), ("feasibility_status", "decision"),
                       ("status", "simulated_launch_decision")):
            if d.get(sk) in STATUS_DECISION and dk in d:
                assert d[dk] == STATUS_DECISION[d[sk]], d
                n_dec += 1
    assert n_class > 50 and n_dec > 20       # the checks really ran over substantial output


def run_flow(c: TestClient) -> dict:
    """The whole backend path through the public API. Returns every response body."""
    out: dict = {}
    # ---- M0 baseline (read-only) and missing values stay unknown
    out["health"] = c.get("/api/v1/health").json()
    out["depots"] = c.get("/api/v1/depots").json()
    out["prelim_unknown"] = c.post("/api/v1/feasibility/preliminary", json={"incident_id": INC}).json()
    out["cov_unknown"] = c.post("/api/v1/coverage/plan", json={"incident_id": INC, "depot_id": DEP}).json()
    # ---- M8 with explicit simulation inputs
    out["prelim"] = c.post("/api/v1/feasibility/preliminary",
                           json={"incident_id": INC, "overrides": {DEP: OV, "DEPOT-TARF": OV}}).json()
    out["reach"] = c.post(f"/api/v1/depots/{DEP}/reachability", json={"overrides": OV}).json()
    # ---- M9 plan + compare; the selected route re-checked through the M8 API
    plan = c.post("/api/v1/coverage/plan", json={"incident_id": INC, "depot_id": DEP, "overrides": {DEP: OV}}).json()
    out["plan"] = plan
    out["compare"] = c.post("/api/v1/coverage/compare",
                            json={"incident_id": INC, "overrides": {DEP: OV, "DEPOT-TARF": OV}}).json()
    out["route_check"] = c.post("/api/v1/feasibility/route",
                                json={"route": plan["selected"]["route"], "overrides": OV}).json()
    # ---- M10 mission on the M9 plan
    m = c.post("/api/v1/missions", json={"incident_id": INC, "depot_id": DEP, "overrides": OV}).json()
    mid = m["mission"]["mission_id"]
    c.post(f"/api/v1/missions/{mid}/start").raise_for_status()
    c.post(f"/api/v1/missions/{mid}/step", json={"steps": 300}).raise_for_status()
    c.post(f"/api/v1/missions/{mid}/pause").raise_for_status()
    c.post(f"/api/v1/missions/{mid}/resume").raise_for_status()
    out["mission"] = c.post(f"/api/v1/missions/{mid}/run").json()
    out["telemetry"] = c.get(f"/api/v1/missions/{mid}/telemetry").json()
    out["mission_replay"] = c.post(f"/api/v1/missions/{mid}/replay").json()
    # ---- M11 scenario: events, launch gate, in-flight replanning, replay, stale rejection
    ready = [{"event_type": "DEPOT_AVAILABILITY_CHANGE", "payload": {"depot_id": DEP, "available": True}},
             {"event_type": "BATTERY_STATE_CHANGE", "payload": {"depot_id": DEP, "battery_pct": 100}}]
    out["scenario"] = c.post("/api/v1/scenarios", json={"scenario_id": "E2E", "events": ready,
                                                        "targets": [{"incident_id": INC, "depot_id": DEP}]}).json()
    sm = c.post("/api/v1/scenarios/E2E/missions", json={"incident_id": INC, "depot_id": DEP}).json()
    smid = sm["mission"]["mission_id"]
    c.post(f"/api/v1/missions/{smid}/start").raise_for_status()
    c.post(f"/api/v1/missions/{smid}/step", json={"steps": 900}).raise_for_status()
    out["wind"] = c.post("/api/v1/scenarios/E2E/events",
                         json={"event_type": "WIND_VECTOR_CHANGE",
                               "payload": {"wind_speed_ms": 8, "wind_from_deg": 90}}).json()
    rp = out["wind"]["revision"]["mission_effects"][0]["replanning"]
    succ = rp["successor_mission_id"]
    out["successor"] = c.post(f"/api/v1/missions/{succ}/run").json()
    out["parent"] = c.get(f"/api/v1/missions/{smid}").json()
    out["stale"] = c.post("/api/v1/scenarios/E2E/events",
                          json={"event_type": "GUST_CHANGE", "payload": {"gust_ms": 3},
                                "expected_revision_id": "E2E:2"}).json()
    out["hotspot"] = c.post("/api/v1/scenarios/E2E/events",
                            json={"event_type": "NEW_HOTSPOT",
                                  "payload": {"hotspot_id": "H-E2E", "lon": 4.1, "lat": 36.7}}).json()
    out["revisions"] = c.get("/api/v1/scenarios/E2E/revisions").json()
    out["scenario_replay"] = c.post("/api/v1/scenarios/E2E/replay").json()
    out["cov_unknown_after"] = c.post("/api/v1/coverage/plan", json={"incident_id": INC, "depot_id": DEP}).json()
    out["depots_after"] = c.get("/api/v1/depots").json()
    return out


def fresh():
    scenarios.get_store().scenarios.clear()
    missions.REGISTRY.clear()


@pytest.fixture(scope="module")
def flows():
    before = digest(PROTECTED)
    runs = []
    for _ in range(2):
        fresh()
        with TestClient(app) as c:
            runs.append(run_flow(c))
    fresh()
    return before, digest(PROTECTED), runs


def test_end_to_end_chain(flows):
    _, _, (o, _) = flows
    assert o["health"]["baseline_manifest_sha256"].startswith("51f04a40")
    # M9 selected candidate re-checked by M8 gives the same verdict and duration
    sel = o["plan"]["selected"]
    assert sel["feasibility_status"] == o["route_check"]["status"] == "SIMULATION_FEASIBLE"
    assert o["route_check"]["durations"]["total_s"] == pytest.approx(sel["total_duration_s"], rel=1e-12)
    assert o["compare"]["results"][0]["depot_id"] == DEP
    # M10 reproduces the M9 plan and M8 budget
    last = o["mission"]["latest"]
    assert o["mission"]["state"] == "COMPLETED" and last["covered_area_m2"] == pytest.approx(sel["covered_area_m2"], rel=1e-9)
    assert last["elapsed_s"] == pytest.approx(sel["total_duration_s"], rel=1e-12)
    assert last["battery_pct"] == pytest.approx(sel["feasibility"]["battery"]["end_battery_pct"], rel=1e-12)
    assert o["mission_replay"]["equivalent"] is True
    # M11 replanning preserved coverage and completed from the simulated position
    rp = o["wind"]["revision"]["mission_effects"][0]["replanning"]
    assert rp["decision"] == "SIMULATED_GO" and o["parent"]["state"] == "REPLAN_REQUIRED"
    assert o["successor"]["state"] == "COMPLETED"
    assert o["successor"]["latest"]["covered_area_m2"] >= rp["preserved_covered_area_m2"]
    assert o["successor"]["mission"]["parent_mission_id"] == o["parent"]["mission"]["mission_id"]
    assert o["stale"]["code"] == "STALE_REVISION"
    assert o["hotspot"]["revision"]["recalculated_outputs"] == []
    assert [r["revision_id"] for r in o["revisions"]] == ["E2E:0", "E2E:1", "E2E:2", "E2E:3", "E2E:4"]
    assert o["scenario_replay"]["equivalent"] is True


def test_missing_values_remain_unknown(flows):
    _, _, (o, _) = flows
    for key in ("depots", "depots_after"):
        assert all(d["available"] is None and d["battery_pct"] is None for d in o[key])
    from app.modules.feasibility.evaluator import HARD_CODES
    for r in o["prelim_unknown"]["results"]:          # battery/availability unknown in the baseline
        assert r["decision"] != "SIMULATED_GO"
        if r["status"] == "UNKNOWN":
            assert {"BATTERY_STATE_UNKNOWN", "DEPOT_AVAILABILITY_UNKNOWN"} <= set(r["reason_codes"])
        else:   # only a violation that holds whatever the unknown values are
            assert r["status"] == "SIMULATION_INFEASIBLE" and set(r["reason_codes"]) & HARD_CODES
    for key in ("cov_unknown", "cov_unknown_after"):
        assert o[key]["selected"]["feasibility_status"] == "UNKNOWN"
        assert o[key]["selected"]["decision"] == "SIMULATED_UNDETERMINED"
    # preliminary passes are never GO, even with full simulated inputs
    assert all(r["decision"] != "SIMULATED_GO" for r in o["prelim"]["results"])


def test_labels_and_status_decision_consistency_everywhere(flows):
    _, _, runs = flows
    check_invariants(runs[0])


def test_baseline_and_inputs_are_never_written(flows):
    before, after, _ = flows
    assert any(k.endswith("manifest.json") for k in before) and len(before) >= 25 and before == after
    assert all(d.available is None and d.battery_pct is None for d in get_state().depots)


def test_repeated_runs_are_equivalent(flows):
    _, _, (a, b) = flows
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_invalid_geometry_is_never_accepted():
    bad = {"type": "Polygon", "coordinates": [[[4.0, 36.7], [4.1, 36.8], [4.1, 36.7], [4.0, 36.8], [4.0, 36.7]]]}
    fresh()
    with TestClient(app) as c:
        assert c.post("/api/v1/feasibility/preliminary", json={"incident_geometry": bad}).status_code == 422
        assert c.post("/api/v1/coverage/plan", json={"incident_geometry": bad, "depot_id": DEP}).status_code == 422
        assert c.post("/api/v1/missions", json={"incident_geometry": bad, "depot_id": DEP}).status_code == 422
        c.post("/api/v1/scenarios", json={"scenario_id": "G"}).raise_for_status()
        r = c.post("/api/v1/scenarios/G/events", json={"event_type": "INCIDENT_FOOTPRINT_CHANGE",
                                                       "payload": {"incident_id": INC, "geometry": bad}})
        assert r.status_code == 422 and r.json()["code"] == "EVENT_INVALID"
    fresh()


FRONTEND_DIR = ROOT / "frontend"     # the team's FORESTGUARD UI (M12), merged from origin/main (PR #2)


def test_no_frontend_code_in_repository():
    """The drone backend stays backend-only: no frontend file outside the team UI (frontend/) and the
    demo viewer (demo/), and the backend app serves no pages."""
    found = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and Path(dirpath, d) not in (DEMO_DIR, FRONTEND_DIR)]
        for f in filenames:
            if Path(f).suffix.lower() in FRONTEND_EXT or f == "package.json":
                found.append(os.path.join(dirpath, f))
    assert found == []
    src = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "backend/app").rglob("*.py"))
    for token in ("StaticFiles", "Jinja2Templates", "HTMLResponse"):
        assert token not in src



def test_backend_does_not_depend_on_the_demo_viewer():
    """The demo lives in demo/ and wraps the unchanged backend; the backend never imports or serves it."""
    src = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "backend/app").rglob("*.py"))
    assert "serve_demo" not in src and "demo/static" not in src
    assert "frontend/" not in src and "import frontend" not in src   # nor on the team UI
    with TestClient(app) as c:
        assert c.get("/demo/").status_code == 404          # the backend app serves no demo pages
    exts = {p.suffix.lower() for p in DEMO_DIR.rglob("*") if p.is_file()} if DEMO_DIR.exists() else set()
    assert exts <= {".py", ".md", ".html", ".css", ".js", ".otf"}   # .otf: fonts added by the team (PR #2)


def test_openapi_documents_every_route():
    spec = app.openapi()
    paths = set(spec["paths"])
    expected = {"/api/v1/health", "/api/v1/depots", "/api/v1/feasibility/preliminary", "/api/v1/feasibility/route",
                "/api/v1/depots/{depot_id}/reachability", "/api/v1/coverage/plan", "/api/v1/coverage/compare",
                "/api/v1/missions", "/api/v1/missions/{mission_id}/start", "/api/v1/missions/{mission_id}/replay",
                "/api/v1/scenarios", "/api/v1/scenarios/{scenario_id}/events",
                "/api/v1/scenarios/{scenario_id}/replay", "/api/v1/scenarios/dependency-graph"}
    assert expected <= paths and all(p.startswith("/api/v1/") for p in paths)
    assert "simulation" in spec["info"]["description"].lower()
    committed = ROOT / "docs/api/openapi.json"
    assert json.loads(committed.read_text(encoding="utf-8")) == json.loads(json.dumps(spec)), \
        "docs/api/openapi.json is out of date: regenerate it with scripts/export_openapi.py"
