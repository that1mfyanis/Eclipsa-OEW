"""Drone operations: return to base, launch windows, multi-sortie coverage (simulation only).
No network: baseline B, the bundled real DEM file and synthetic elevation grids only."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api import missions, scenarios
from app.main import app
from app.modules.terrain import dem
from app.modules.terrain import obstacles as obs

OV = {"available": True, "battery_pct": 100, "source": "test:synthetic"}


@pytest.fixture()
def client():
    missions.REGISTRY.clear()
    obs.SNAPSHOTS.clear()
    obs._model.cache_clear()
    with TestClient(app) as c:
        yield c
    for s in missions.REGISTRY.values():
        s.cancel_runner()
    missions.REGISTRY.clear()
    obs.SNAPSHOTS.clear()
    obs._model.cache_clear()
    scenarios.get_store().scenarios.clear()


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("tests must not reach the network")
    monkeypatch.setattr(dem, "http_fetch", refuse)


def flying_mission(c, steps=800, body=None):
    body = body or {"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI", "overrides": OV}
    m = c.post("/api/v1/missions", json=body)
    assert m.status_code == 200, m.text
    mid = m.json()["mission"]["mission_id"]
    c.post(f"/api/v1/missions/{mid}/start").raise_for_status()
    c.post(f"/api/v1/missions/{mid}/step", json={"steps": steps}).raise_for_status()
    return mid


# ------------------------------------------------------------------ return to base
def test_return_to_base_hands_over_to_a_return_only_successor(client):
    mid = flying_mission(client)
    before = client.get(f"/api/v1/missions/{mid}").json()["latest"]
    assert before["state"] == "SURVEY"
    r = client.post(f"/api/v1/missions/{mid}/return-to-base")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["accepted"] and j["outcome"] == "RETURN_TO_BASE" and j["decision"] == "SIMULATED_GO"
    assert j["feasibility"]["status"] == "SIMULATION_FEASIBLE" and j["feasibility"]["stage"] == "FINAL"
    assert j["battery_pct"] == pytest.approx(before["battery_pct"])
    assert "NOT_A_FLIGHT_COMMAND" in j["quality_flags"]
    parent = client.get(f"/api/v1/missions/{mid}").json()
    assert parent["state"] == "ABORTED" and any(c.startswith("RETURN_TO_BASE:") for c in parent["latest"]["reason_codes"])
    succ = client.post(f"/api/v1/missions/{j['successor_mission_id']}/run").json()
    assert succ["state"] == "COMPLETED"
    assert succ["mission"]["parent_mission_id"] == mid
    assert {s["kind"] for s in succ["mission"]["route"]["segments"]} == {"RETURN"}
    # coverage kept, never re-counted, nothing added on the way home
    assert succ["latest"]["covered_area_m2"] == pytest.approx(j["preserved_covered_area_m2"])
    assert succ["latest"]["covered_area_m2"] == pytest.approx(before["covered_area_m2"], rel=1e-9)
    assert succ["latest"]["battery_pct"] < before["battery_pct"]


def test_return_to_base_needs_an_airborne_mission(client):
    m = client.post("/api/v1/missions", json={"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI",
                                               "overrides": OV}).json()
    r = client.post(f"/api/v1/missions/{m['mission']['mission_id']}/return-to-base")
    assert r.status_code == 409 and r.json()["code"] == "MISSION_NOT_AIRBORNE"
    assert client.post("/api/v1/missions/MSN-nope/return-to-base").status_code == 404


def test_return_to_base_never_invents_a_route(client):
    """All ground above the ceiling: no modeled return exists, so nothing changes."""
    mid = flying_mission(client)
    pts, nx, ny = dem.grid_nodes((3.9, 36.6, 4.3, 36.85), 0.05)
    snap = dem.build_terrain_snapshot((3.9, 36.6, 4.3, 36.85), 0.05,
                                      responses=[{"elevation": [3000.0] * len(pts)}])
    obs.register(snap)
    cfg = {"terrain": {"snapshot_id": snap.snapshot_id, "ceiling_amsl_m": 1000}}
    r = client.post(f"/api/v1/missions/{mid}/return-to-base", json={"feasibility_config": cfg}).json()
    assert r["accepted"] is False and r["outcome"] == "NO_MODELED_RETURN_FEASIBLE"
    assert "TERRAIN_ABOVE_CEILING" in r["reason_codes"] and r["successor_mission_id"] is None
    assert client.get(f"/api/v1/missions/{mid}").json()["state"] == "SURVEY"


def test_return_to_base_keeps_the_terrain_rules_of_the_mission(client):
    client.post("/api/v1/terrain/snapshots/bundled/dem_kabylie_0p02").raise_for_status()
    ex = {e["id"]: e for e in client.get("/api/v1/terrain/examples").json()["examples"]}["EX-T3"]["request"]
    body = {**{k: v for k, v in ex.items() if k != "overrides"}, "overrides": ex["overrides"]["DEPOT-TIZI"]}
    mid = flying_mission(client, steps=1200, body=body)
    j = client.post(f"/api/v1/missions/{mid}/return-to-base").json()
    assert j["accepted"], j
    t = j["feasibility"]["obstacles"]["terrain"]
    assert t["ceiling_amsl_m"] == 700 and not t["segments_above_ceiling"]
    assert "FEASIBILITY_CONFIG_REBUILT_FROM_MISSION_RECORD" in j["quality_flags"]
    tl = client.post(f"/api/v1/missions/{j['successor_mission_id']}/run").json()
    assert tl["state"] == "COMPLETED"


# ------------------------------------------------------------------ launch windows
def test_launch_windows_on_the_baseline_stay_honest(client):
    r = client.post("/api/v1/feasibility/launch-windows", json={
        "incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI", "overrides": OV, "horizon_h": 6, "step_min": 60})
    assert r.status_code == 200, r.text
    j = r.json()
    w = j["windows"]
    assert len(w) == 7 and j["outcome"] == "GO_WINDOW_FOUND"
    assert j["first_go_launch_at"].startswith("2026-12-01T23:00")
    # no grid value after the baseline as_of: windows past the 3 h age limit cannot be judged
    assert [x["status"] for x in w[:4]] == ["SIMULATION_FEASIBLE"] * 4
    assert all(x["status"] == "UNKNOWN" and "WEATHER_STALE" in x["reason_codes"] for x in w[4:])
    assert "BASELINE_GRID_HAS_NO_VALUES_AFTER_ITS_AS_OF" in j["quality_flags"]


def test_launch_windows_without_launch_state_are_unknown(client):
    j = client.post("/api/v1/feasibility/launch-windows", json={
        "incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI", "horizon_h": 1, "step_min": 60}).json()
    assert j["outcome"] == "NO_GO_WINDOW_INPUTS_UNKNOWN" and j["first_go_launch_at"] is None
    r = client.post("/api/v1/feasibility/launch-windows", json={
        "incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI", "horizon_h": 48, "step_min": 10})
    assert r.status_code == 422 and r.json()["code"] == "TOO_MANY_WINDOWS"


# ------------------------------------------------------------------ multi-sortie
def test_sorties_complete_a_fire_one_battery_cannot_cover(client):
    one = client.post("/api/v1/coverage/plan", json={"incident_id": "INC-SYN-004", "depot_id": "DEPOT-TIZI",
                                                     "overrides": {"DEPOT-TIZI": OV}}).json()["selected"]
    assert one["partial"] and one["coverage_fraction"] < 0.9
    j = client.post("/api/v1/coverage/sorties", json={"incident_id": "INC-SYN-004", "depot_id": "DEPOT-TIZI",
                                                       "overrides": OV, "turnaround_min": 20}).json()
    assert j["outcome"] == "FULL_COVERAGE" and j["coverage_fraction"] == 1.0
    s = j["sorties"]
    assert j["sorties_flown"] == len(s) >= 2 and all(x["status"] == "SIMULATION_FEASIBLE" and x["flown"] for x in s)
    cum = [x["cumulative_coverage_fraction"] for x in s]
    assert cum == sorted(cum) and cum[0] == pytest.approx(one["coverage_fraction"]) and cum[-1] == 1.0
    assert all(x["added_covered_area_m2"] > 0 for x in s)
    assert s[1]["battery_pct_at_launch"] == 100 and s[1]["launch_offset_s"] == pytest.approx(
        s[0]["duration_s"] + 1200)
    assert j["total_elapsed_s"] == pytest.approx(sum(x["duration_s"] for x in s) + 1200 * (len(s) - 1))
    assert {"COVERAGE_MEMORY_ACROSS_SORTIES", "SYNTHETIC_TURNAROUND_AND_BATTERY"} <= set(j["quality_flags"])


def test_sorties_use_sectors_when_lines_are_too_long(client):
    j = client.post("/api/v1/coverage/sorties", json={"incident_id": "INC-SYN-007", "depot_id": "DEPOT-TIZI",
                                                       "overrides": OV, "max_sorties": 2,
                                                       "include_routes": False}).json()
    assert j["outcome"] == "PARTIAL_AFTER_MAX_SORTIES" and j["sorties_flown"] == 2
    assert "SECTOR_DECOMPOSITION" in j["quality_flags"] and j["sorties"][1]["sector_size_m"] is not None
    assert 0 < j["coverage_fraction"] < 0.1 and j["uncovered_geometry"] is not None


def test_sorties_stop_honestly(client):
    # no launch state given: availability / battery stay UNKNOWN, nothing is flown
    j = client.post("/api/v1/coverage/sorties", json={"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI",
                                                       "include_routes": False}).json()
    assert j["outcome"] == "STOPPED" and j["stop_reason"] == "SORTIE_1_UNKNOWN" and j["sorties_flown"] == 0
    assert j["coverage_fraction"] == 0.0 and j["covered_geometry"] is None
    # a hard limit (over budget even at full battery) outranks the unknown launch state
    h = client.post("/api/v1/coverage/sorties", json={"incident_id": "INC-SYN-003", "depot_id": "DEPOT-TIZI",
                                                       "include_routes": False}).json()
    assert h["stop_reason"] == "SORTIE_1_SIMULATION_INFEASIBLE"
    assert "EXCEEDS_BUDGET_EVEN_AT_FULL_BATTERY" in h["sorties"][0]["reason_codes"]
    # weather sampled at each launch: later sorties have no grid value to judge them
    k = client.post("/api/v1/coverage/sorties", json={"incident_id": "INC-SYN-003", "depot_id": "DEPOT-TIZI",
                                                       "overrides": OV, "weather_policy": "AT_LAUNCH_TIME",
                                                       "include_routes": False}).json()
    assert k["outcome"] == "STOPPED" and k["stop_reason"].endswith("_UNKNOWN") and k["sorties_flown"] >= 1
    assert "WEATHER_SAMPLED_AT_EACH_SORTIE_LAUNCH" in k["quality_flags"]
