from datetime import UTC, datetime, timedelta

from p2p3.schemas import IncidentSnapshot, ProtectedZoneInput, ThreatAssessment


BASE = datetime(2026, 12, 4, 10, tzinfo=UTC)


def snap(minutes, **values):
    defaults = dict(frp_mw=100, footprint_area_m2=1000, spread_rate_m_min=1, dangerous_wind_kmh=10,
                    minimum_eti_minutes=360, threatened_zone_ids=[], source="synthetic-test")
    defaults.update(values)
    return IncidentSnapshot(timestamp=BASE + timedelta(minutes=minutes), **defaults)


def add_zone(service, zone_id):
    service.zones.create(ProtectedZoneInput(
        id=zone_id, name=zone_id, category="HOSPITAL", criticality="CRITICAL",
        geometry={"type": "Polygon", "coordinates": [[[4.31, 36.71], [4.311, 36.71], [4.311, 36.711], [4.31, 36.711], [4.31, 36.71]]]},
        source="test",
    ))


def test_scenarios_a_to_e_and_alert_audit(service, incident):
    # A: first assessment creates NEW exactly once.
    first = service.alerts.evaluate("INC-1", snap(0))
    assert first["state"] == "NEW"
    assert first["alerts"][0]["action"] == "CREATED"
    repeated = service.alerts.evaluate("INC-1", snap(1))
    assert repeated["alerts"][0]["action"] == "SUPPRESSED"

    # B: FRP increase and C: footprint expansion are meaningful escalations.
    frp = service.alerts.evaluate("INC-1", snap(2, frp_mw=180))
    assert frp["state"] == "ESCALATED"
    footprint = service.alerts.evaluate("INC-1", snap(3, frp_mw=180, footprint_area_m2=1800))
    assert footprint["state"] == "ESCALATED"

    # D: new zone is independent; E suppression remains audited.
    add_zone(service, "ZONE-A")
    zone = service.alerts.evaluate("INC-1", snap(4, frp_mw=180, footprint_area_m2=1800, threatened_zone_ids=["ZONE-A"]))
    assert any("ZONE-A" in item["dedup_key"] for item in zone["alerts"])
    service.alerts.evaluate("INC-1", snap(5, frp_mw=180, footprint_area_m2=1800, threatened_zone_ids=["ZONE-A"]))
    metrics = service.alerts.metrics()
    assert metrics["total_generated_alerts"] >= 3
    assert metrics["total_suppressed_repetitions"] >= 2


def test_missing_population_is_distinct_from_zero_on_zone_alerts(service, incident):
    threats = []
    for zone, population in (("ZONE-A", None), ("ZONE-B", 0)):
        add_zone(service, zone)
        threats.append(ThreatAssessment(
            incident_id="INC-1", protected_zone_id=zone, intersects_observed=True,
            eti_minutes=0, eti_status="IMPACT", threat_level="CRITICAL",
            exposed_population=population, criticality="CRITICAL", scenario="BASELINE",
            explanation="Test footprint overlaps zone", assessed_at=BASE,
        ))
    snapshot = snap(0, threatened_zone_ids=["ZONE-A", "ZONE-B"], minimum_eti_minutes=0)
    created = service.alerts.evaluate("INC-1", snapshot, threats)
    service.alerts.evaluate("INC-1", snap(1, threatened_zone_ids=["ZONE-A", "ZONE-B"], minimum_eti_minutes=0), threats)
    alerts = [service.alerts.get(item["alert_id"]) for item in created["alerts"]]
    missing = {a["protected_zone_id"]: a["triggering_measurements"]["missing_score_inputs"] for a in alerts}
    assert "exposed_population/ZONE-A" in missing["ZONE-A"]
    assert "exposed_population/ZONE-A" in missing[None]
    assert "exposed_population/ZONE-B" not in missing["ZONE-B"]
    assert "exposed_population/ZONE-A" not in missing["ZONE-B"]


def test_scenario_f_critical_escalation_bypasses_cooldown(service, incident):
    service.settings.alerts.warning_score = 15
    service.settings.alerts.critical_score = 60
    service.alerts.evaluate("INC-1", snap(0))
    warning = service.alerts.evaluate("INC-1", snap(1, frp_mw=160))
    warning_alert = service.alerts.get(warning["alerts"][0]["alert_id"])
    assert warning_alert["severity"] == "WARNING"
    critical = service.alerts.evaluate("INC-1", snap(
        2, frp_mw=400, footprint_area_m2=2000, spread_rate_m_min=3,
        dangerous_wind_kmh=50, minimum_eti_minutes=0,
    ))
    assert critical["alerts"][0]["action"] == "ESCALATION_BYPASS"
    critical_alert = service.alerts.get(critical["alerts"][0]["alert_id"])
    assert critical_alert["severity"] == "CRITICAL"
    assert service.alerts.metrics()["total_escalation_bypasses"] >= 1


def test_scenarios_g_and_h_independent_zone_and_acknowledgement(service, incident):
    add_zone(service, "ZONE-A")
    add_zone(service, "ZONE-B")
    service.alerts.evaluate("INC-1", snap(0))
    first_zone = service.alerts.evaluate("INC-1", snap(1, threatened_zone_ids=["ZONE-A"]))
    second_zone = service.alerts.evaluate("INC-1", snap(2, threatened_zone_ids=["ZONE-A", "ZONE-B"]))
    first_id = [item["alert_id"] for item in first_zone["alerts"] if "ZONE-A" in item["dedup_key"]][0]
    second_id = [item["alert_id"] for item in second_zone["alerts"] if "ZONE-B" in item["dedup_key"]][0]
    assert first_id != second_id
    acknowledged = service.alerts.acknowledge(second_id, "operator-7")
    assert acknowledged["acknowledged"] is True
    assert acknowledged["lifecycle"] == "ACTIVE"
    assert any(event["event_type"] == "ACKNOWLEDGED" for event in service.alerts.history(second_id))
    resolved = service.alerts.resolve(second_id)
    assert resolved["lifecycle"] == "RESOLVED"
    assert service.alerts.reopen(second_id)["lifecycle"] == "ACTIVE"

