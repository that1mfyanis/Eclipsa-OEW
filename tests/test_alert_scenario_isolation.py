"""P3 alert comparison and deduplication are isolated by scenario identity."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from p2p3.api import create_app
from p2p3.database import SCHEMA_SQL, Database
from p2p3.schemas import IncidentSnapshot


BASE = datetime(2026, 12, 4, 10, tzinfo=UTC)


def snapshot(minute: int, scenario_id: str, frp_mw: float = 10) -> IncidentSnapshot:
    return IncidentSnapshot(
        scenario_id=scenario_id,
        timestamp=BASE + timedelta(minutes=minute),
        frp_mw=frp_mw,
        footprint_area_m2=100,
        source="scenario-isolation-test",
    )


def test_alert_comparison_suppression_and_incident_state_are_scenario_isolated(service, incident):
    baseline = service.alerts.evaluate("INC-1", snapshot(0, "baseline"))
    alternate = service.alerts.evaluate("INC-1", snapshot(0, "cockpit-m11"))

    assert baseline["alerts"][0]["action"] == "CREATED"
    assert alternate["alerts"][0]["action"] == "CREATED"
    assert baseline["alerts"][0]["alert_id"] != alternate["alerts"][0]["alert_id"]
    assert baseline["alerts"][0]["dedup_key"].startswith("baseline|INC-1|")
    assert alternate["alerts"][0]["dedup_key"].startswith("cockpit-m11|INC-1|")

    assert service.alerts.evaluate("INC-1", snapshot(1, "baseline"))["alerts"][0]["action"] == "SUPPRESSED"
    assert service.alerts.evaluate("INC-1", snapshot(1, "cockpit-m11"))["alerts"][0]["action"] == "SUPPRESSED"
    assert {a["scenario_id"] for a in service.alerts.list()} == {"baseline", "cockpit-m11"}
    assert {a["scenario_id"] for a in service.alerts.list(scenario_id="cockpit-m11")} == {"cockpit-m11"}

    before = service.get_incident("INC-1")["current_state"]
    scenario_escalation = service.alerts.evaluate("INC-1", snapshot(2, "cockpit-m11", frp_mw=30))
    assert scenario_escalation["state"] == "ESCALATED"
    assert service.get_incident("INC-1")["current_state"] == before


def test_v1_database_migration_preserves_alert_history_and_adds_baseline_scenario(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    legacy_schema = SCHEMA_SQL.replace(
        "    scenario_id TEXT NOT NULL DEFAULT 'baseline',\n    timestamp TEXT NOT NULL,",
        "    timestamp TEXT NOT NULL,",
        1,
    ).replace(
        "    UNIQUE(scenario_id, incident_id, timestamp)",
        "    UNIQUE(incident_id, timestamp)",
        1,
    ).replace(
        "    scenario_id TEXT NOT NULL DEFAULT 'baseline',\n    incident_id TEXT NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,",
        "    incident_id TEXT NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,",
        1,
    ).replace(
        "incident_snapshots(scenario_id, incident_id, timestamp DESC)",
        "incident_snapshots(incident_id, timestamp DESC)",
        1,
    )
    with sqlite3.connect(path) as conn:
        conn.executescript(legacy_schema)
        conn.execute(
            "INSERT INTO incidents VALUES (?,?,?,?,?,'NEW',?,?)",
            ("INC-1", '{}', BASE.isoformat(), "legacy", "OBSERVED", BASE.isoformat(), BASE.isoformat()),
        )
        conn.execute(
            """INSERT INTO incident_snapshots
               (incident_id,timestamp,threatened_zone_ids_json,source,measurements_json)
               VALUES (?,?,?,?,?)""",
            ("INC-1", BASE.isoformat(), "[]", "legacy", "{}"),
        )
        conn.execute(
            """INSERT INTO alerts
               (id,dedup_key,condition_key,incident_id,alert_type,severity,state,lifecycle,score,
                factors_json,explanation,triggering_measurements_json,created_at,updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            ("A-1", "INC-1|NEW|-|INFO", "INC-1|NEW|-", "INC-1", "NEW", "INFO", "NEW", "ACTIVE", 0,
             "{}", "legacy", "{}", BASE.isoformat(), BASE.isoformat()),
        )
        conn.execute(
            "INSERT INTO suppressions(alert_id,dedup_key,reason,evaluation_json,suppressed_at) VALUES (?,?,?,?,?)",
            ("A-1", "INC-1|NEW|-|INFO", "legacy", "{}", BASE.isoformat()),
        )

    database = Database(path)
    database.initialize()
    alert = database.one("SELECT * FROM alerts WHERE id='A-1'")
    snap = database.one("SELECT * FROM incident_snapshots WHERE incident_id='INC-1'")
    suppression = database.one("SELECT * FROM suppressions WHERE alert_id='A-1'")
    assert alert["scenario_id"] == "baseline"
    assert alert["condition_key"] == "baseline|INC-1|NEW|-"
    assert alert["dedup_key"] == suppression["dedup_key"] == "baseline|INC-1|NEW|-|INFO"
    assert snap["scenario_id"] == "baseline"
    assert database.health()["schema_version"] == 2

    # A second startup is a no-op and retains the rebuilt index and all history.
    database.initialize()
    indexes = {
        row["name"]
        for row in database.all("PRAGMA index_list('incident_snapshots')")
    }
    assert "idx_snapshot_incident_time" in indexes
    assert database.one("SELECT COUNT(*) AS count FROM alerts")["count"] == 1
    assert database.one("SELECT COUNT(*) AS count FROM incident_snapshots")["count"] == 1


def test_alert_api_defaults_to_baseline_and_filters_scenarios(settings):
    client = TestClient(create_app(settings))
    incident = {
        "id": "API-SCENARIO-1",
        "observed_at": BASE.isoformat(),
        "source": "scenario-api-test",
        "observed_geometry": {
            "type": "Polygon",
            "coordinates": [[[4, 36], [4.01, 36], [4.01, 36.01], [4, 36.01], [4, 36]]],
        },
    }
    assert client.post("/api/v1/incidents", json=incident).status_code == 201
    for scenario_id in ("baseline", "cockpit-m11"):
        response = client.post(
            "/api/v1/testing/incidents/API-SCENARIO-1/inject",
            json=snapshot(0, scenario_id).model_dump(mode="json"),
        )
        assert response.status_code == 200

    assert {item["scenario_id"] for item in client.get("/api/v1/alerts").json()} == {"baseline"}
    scenario_response = client.get("/api/v1/alerts", params={"scenario_id": "cockpit-m11"})
    assert scenario_response.status_code == 200
    assert {item["scenario_id"] for item in scenario_response.json()} == {"cockpit-m11"}
