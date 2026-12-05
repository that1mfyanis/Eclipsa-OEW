"""Scenario save/load (JSON, verified replay) and before/after revision diff."""

import json

import pytest
from fastapi.testclient import TestClient

from app.api import missions, scenarios
from app.main import app
from app.modules.scenarios import persistence

B = "/api/v1/scenarios"
READY = [{"event_type": "DEPOT_AVAILABILITY_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "available": True}},
         {"event_type": "BATTERY_STATE_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "battery_pct": 100}}]
TARGETS = [{"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI"}]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("OEW_SCENARIO_DIR", str(tmp_path / "scenarios"))
    scenarios.get_store().scenarios.clear()
    missions.REGISTRY.clear()
    with TestClient(app) as c:
        yield c
    for s in missions.REGISTRY.values():
        s.cancel_runner()
    missions.REGISTRY.clear()
    scenarios.get_store().scenarios.clear()


def create(c, sid="S1", events=READY):
    r = c.post(B, json={"scenario_id": sid, "targets": TARGETS, "events": events})
    assert r.status_code == 200, r.text
    return r.json()


def forget(sid):
    scenarios.get_store().scenarios.pop(sid)


# ----------------------------------------------------------------------------- save / load
def test_export_import_round_trip_reproduces_every_revision(client):
    before = create(client)
    client.post(f"{B}/S1/events", json={"event_type": "WIND_VECTOR_CHANGE",
                                        "payload": {"wind_speed_ms": 6, "wind_from_deg": 200}}).raise_for_status()
    doc = client.get(f"{B}/S1/export").json()
    assert doc["format"] == "oew-scenario/1" and doc["data_classification"] == "SYNTHETIC"
    assert [r["revision_id"] for r in doc["revisions"]] == ["S1:0", "S1:1", "S1:2", "S1:3"]
    assert len(doc["events"]) == 3 and "simulation state of attached missions" in doc["not_saved"]
    revs = client.get(f"{B}/S1/revisions").json()
    current = client.get(f"{B}/S1").json()
    forget("S1")
    v = client.post(f"{B}/import", json=doc)
    assert v.status_code == 200, v.text
    v = v.json()
    assert v["origin"]["verified_revisions"] == 4 and v["origin"]["loaded_from"] == {"kind": "request_body"}
    assert v["outputs"] == current["outputs"] and v["current_revision"] == current["current_revision"]
    assert client.get(f"{B}/S1/revisions").json() == revs
    assert client.get(f"{B}/S1/export").json() == doc            # export is stable after a load
    assert client.post(f"{B}/S1/replay").json()["equivalent"] is True
    assert before["current_revision"]["revision_id"] == "S1:2"


def test_inline_target_traceability_survives_export_and_verified_import(client):
    geometry = client.get("/api/v1/incidents").json()[0]["geometry"]
    target = {
        "incident_id": "P1-CURRENT",
        "depot_id": "DEPOT-TIZI",
        "incident_geometry": geometry,
        "data_classification": "ESTIMATED",
        "provenance": "P1 operational footprint supplied by the cockpit",
    }
    created = client.post(B, json={"scenario_id": "P1-S", "targets": [target], "events": READY})
    assert created.status_code == 200, created.text
    doc = client.get(f"{B}/P1-S/export").json()
    assert doc["targets"][0]["geometry"] == geometry
    assert doc["targets"][0]["data_classification"] == "ESTIMATED"
    assert doc["targets"][0]["provenance"] == target["provenance"]
    forget("P1-S")
    loaded = client.post(f"{B}/import", json=doc)
    assert loaded.status_code == 200, loaded.text
    assert loaded.json()["targets"] == [target]
    assert client.get(f"{B}/P1-S/export").json() == doc


def test_save_list_load_from_file(client, tmp_path):
    create(client)
    r = client.post(f"{B}/S1/save").json()
    assert r["file"] == "S1.json" and r["revisions"] == 3 and len(r["sha256"]) == 64
    path = tmp_path / "scenarios" / "S1.json"
    assert json.loads(path.read_text(encoding="utf-8"))["scenario_id"] == "S1"
    again = client.post(f"{B}/S1/save")
    assert again.status_code == 409 and again.json()["code"] == "SCENARIO_FILE_EXISTS"
    assert client.post(f"{B}/S1/save", json={"overwrite": True}).json()["sha256"] == r["sha256"]  # deterministic
    assert client.get(f"{B}/saved").json() == [{"scenario_id": "S1", "file": "S1.json",
                                                "bytes": path.stat().st_size}]
    dup = client.post(f"{B}/saved/S1/load")
    assert dup.status_code == 409 and dup.json()["code"] == "SCENARIO_EXISTS"
    forget("S1")
    v = client.post(f"{B}/saved/S1/load").json()
    assert v["origin"]["loaded_from"] == {"kind": "file", "file": "S1.json", "sha256": r["sha256"]}
    assert v["current_revision"]["revision_id"] == "S1:2"
    assert client.post(f"{B}/saved/NOPE/load").json()["code"] == "SCENARIO_FILE_NOT_FOUND"


def test_tampered_or_foreign_documents_are_rejected_and_nothing_registered(client):
    create(client)
    doc = client.get(f"{B}/S1/export").json()
    forget("S1")
    bad = json.loads(json.dumps(doc))
    bad["events"][1]["payload"]["battery_pct"] = 50
    r = client.post(f"{B}/import", json=bad)
    assert r.status_code == 409 and r.json()["code"] == "SCENARIO_REPLAY_MISMATCH"
    assert r.json()["details"]["first_mismatch_index"] == 2
    assert client.get(f"{B}/S1").status_code == 404
    foreign = {**doc, "baseline_manifest_sha256": "0" * 64}
    assert client.post(f"{B}/import", json=foreign).json()["code"] == "BASELINE_MISMATCH"
    assert client.post(f"{B}/import", json={**doc, "format": "x"}).json()["code"] == "SCENARIO_FILE_INVALID"
    invalid_event = json.loads(json.dumps(doc))
    invalid_event["events"][0]["payload"]["depot_id"] = "NOPE"
    assert client.post(f"{B}/import", json=invalid_event).json()["code"] == "EVENT_INVALID"
    assert client.get(f"{B}/S1").status_code == 404
    assert client.post(f"{B}/import", json=doc).status_code == 200


def test_mission_targeted_events_and_recorded_effects_survive_a_load(client):
    create(client)
    mid = client.post(f"{B}/S1/missions", json={"incident_id": "INC-SYN-001",
                                                "depot_id": "DEPOT-TIZI"}).json()["mission"]["mission_id"]
    r = client.post(f"{B}/S1/events", json={"event_type": "BATTERY_STATE_CHANGE",
                                            "payload": {"mission_id": mid, "battery_pct": 30}}).json()
    effects = r["revision"]["mission_effects"]
    assert effects and effects[0]["mission_id"] == mid
    doc = client.get(f"{B}/S1/export").json()
    assert doc["known_missions"] == [mid]
    forget("S1")
    v = client.post(f"{B}/import", json=doc).json()
    assert v["origin"]["mission_state_restored"] is False and v["missions"] == []
    assert client.get(f"{B}/S1/revisions/S1:3").json()["revision"]["mission_effects"] == effects


@pytest.mark.parametrize("bad", ["../x", "a/b", "..", "", "x" * 65])
def test_saved_file_names_cannot_escape_the_directory(bad):
    with pytest.raises(persistence.PersistenceError) as e:
        persistence._path(bad)
    assert e.value.code == "INVALID_SCENARIO_ID"


# ----------------------------------------------------------------------------- diff
def test_default_diff_is_previous_to_current(client):
    create(client)
    d = client.get(f"{B}/S1/diff").json()
    assert (d["before_revision_id"], d["after_revision_id"], d["direction"]) == ("S1:1", "S1:2", "forward")
    assert [e["event_id"] for e in d["events_between"]] == ["EVT-0002"]
    assert d["inputs"] == [{"field": "depot_patches.DEPOT-TIZI", "change": "modified",
                            "before": {"available": True, "events": ["EVT-0001"]},
                            "after": {"available": True, "battery_pct": 100.0, "events": ["EVT-0001", "EVT-0002"]}}]
    m9 = next(r for r in d["outputs"] if r["key"] == "M9:coverage:INC-SYN-001:DEPOT-TIZI")
    assert m9["changed"] and m9["recomputed"] and "status" in m9["changed_fields"]
    assert m9["before"]["status"] == "UNKNOWN" and m9["after"]["status"] == "SIMULATION_FEASIBLE"
    assert d["summary"]["outputs_changed"] >= 1 and d["data_classification"] == "SIMULATED"


def test_diff_explicit_range_backward_and_errors(client):
    create(client)
    d = client.get(f"{B}/S1/diff", params={"before": "S1:0", "after": "S1:2"}).json()
    assert [e["sequence"] for e in d["events_between"]] == [1, 2]
    back = client.get(f"{B}/S1/diff", params={"before": "S1:2", "after": "S1:0"}).json()
    assert back["direction"] == "backward" and len(back["events_between"]) == 2
    same = client.get(f"{B}/S1/diff", params={"before": "S1:2", "after": "S1:2"}).json()
    assert same["inputs"] == [] and same["summary"]["outputs_changed"] == 0
    r0 = client.get(f"{B}/S1/diff", params={"after": "S1:0"})
    assert r0.status_code == 422 and r0.json()["code"] == "NO_PREVIOUS_REVISION"
    assert client.get(f"{B}/S1/diff", params={"before": "S1:9"}).json()["code"] == "REVISION_NOT_FOUND"


def test_hotspot_diff_changes_inputs_only_and_carries_outputs_over(client):
    create(client)
    client.post(f"{B}/S1/events", json={"event_type": "NEW_HOTSPOT",
                                        "payload": {"hotspot_id": "H1", "lon": 4.1, "lat": 36.7}}).raise_for_status()
    d = client.get(f"{B}/S1/diff").json()
    assert [(i["field"], i["change"]) for i in d["inputs"]] == [("hotspots", "added")]
    assert d["summary"] == {"input_changes": 1, "outputs_changed": 0, "outputs_recomputed_unchanged": 0,
                            "outputs_carried_over": 2}
