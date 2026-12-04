"""P3: the suppression / deduplication metrics are exact counts, not lower bounds.

Added after the merge of the drone branch with origin/main: the scenario tests in
test_alerts.py check the metrics with ``>=`` only.
"""

from tests.test_alerts import add_zone, snap


def test_suppressed_and_generated_counts_are_exact(service, incident):
    first = service.alerts.evaluate("INC-1", snap(0))
    new_id = first["alerts"][0]["alert_id"]
    for minute in (1, 2, 3):                                    # unchanged repeats inside the cooldown
        r = service.alerts.evaluate("INC-1", snap(minute))
        assert [a["action"] for a in r["alerts"]] == ["SUPPRESSED"]
        assert r["alerts"][0]["alert_id"] == new_id             # same deduplicated alert, no new record
    m = service.alerts.metrics()
    assert m["total_generated_alerts"] == 1
    assert m["total_suppressed_repetitions"] == 3
    assert m["total_escalation_bypasses"] == 0 and m["total_acknowledged_alerts"] == 0

    add_zone(service, "ZONE-A")                                  # a new threatened zone is never suppressed
    z = service.alerts.evaluate("INC-1", snap(4, threatened_zone_ids=["ZONE-A"]))
    zone_alerts = [a for a in z["alerts"] if "ZONE-A" in a["dedup_key"]]
    assert len(zone_alerts) == 1 and zone_alerts[0]["action"] in ("CREATED", "ESCALATION_BYPASS")
    service.alerts.acknowledge(new_id, "operator-1")
    m = service.alerts.metrics()
    assert m["total_generated_alerts"] == 2
    assert m["total_suppressed_repetitions"] == 3
    assert m["total_acknowledged_alerts"] == 1

    events = [e["event_type"] for e in service.alerts.history(new_id)]
    assert events[0] == "CREATED" and events[-1] == "ACKNOWLEDGED"   # audit history kept in order
