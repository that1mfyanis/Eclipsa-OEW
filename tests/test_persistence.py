from datetime import UTC, datetime, timedelta

from p2p3.schemas import IncidentSnapshot
from p2p3.service import P2P3Service


def test_scenario_i_restart_preserves_alert_and_dedup_state(service, settings, incident):
    base = datetime(2026, 12, 4, 10, tzinfo=UTC)
    snapshot = IncidentSnapshot(timestamp=base, frp_mw=10, footprint_area_m2=100, source="test")
    created = service.alerts.evaluate("INC-1", snapshot)
    alert_id = created["alerts"][0]["alert_id"]

    restarted = P2P3Service(settings)
    assert restarted.alerts.get(alert_id)["incident_id"] == "INC-1"
    repeated = restarted.alerts.evaluate(
        "INC-1", IncidentSnapshot(timestamp=base + timedelta(minutes=1), frp_mw=10, footprint_area_m2=100, source="test")
    )
    assert repeated["alerts"][0]["action"] == "SUPPRESSED"
    assert restarted.alerts.metrics()["total_suppressed_repetitions"] == 1


def test_database_declares_unique_dedup_key(service):
    indexes = service.database.all("PRAGMA index_list('alerts')")
    unique_names = [row["name"] for row in indexes if row["unique"]]
    assert unique_names
    columns = [service.database.all(f"PRAGMA index_info('{name}')") for name in unique_names]
    assert any([row["name"] for row in group] == ["dedup_key"] for group in columns)

