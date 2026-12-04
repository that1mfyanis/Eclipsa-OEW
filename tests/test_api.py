from datetime import UTC, datetime

from fastapi.testclient import TestClient

from p2p3.api import create_app


def test_health_incident_zone_and_alert_api(settings):
    client = TestClient(create_app(settings))
    assert client.get("/health").status_code == 200
    incident = {
        "id": "API-1", "observed_at": "2026-12-04T10:00:00Z", "source": "test",
        "observed_geometry": {"type": "Polygon", "coordinates": [[[4.0, 36.0], [4.01, 36.0], [4.01, 36.01], [4.0, 36.01], [4.0, 36.0]]]},
    }
    assert client.post("/api/v1/incidents", json=incident).status_code == 201
    assert client.get("/api/v1/incidents/API-1").status_code == 200
    first = client.post("/api/v1/testing/incidents/API-1/inject", json={
        "timestamp": "2026-12-04T10:00:00Z", "frp_mw": 10, "footprint_area_m2": 100,
    })
    assert first.status_code == 200
    alerts = client.get("/api/v1/alerts").json()
    alert_id = alerts[0]["id"]
    ack = client.post(f"/api/v1/alerts/{alert_id}/acknowledge", json={"operator": "api-user"})
    assert ack.status_code == 200
    assert ack.json()["acknowledged"] is True
    assert client.get("/api/v1/alerts/metrics").json()["total_acknowledged_alerts"] == 1


def test_api_rejects_wrong_coordinate_order(settings):
    client = TestClient(create_app(settings))
    response = client.post("/api/v1/incidents", json={
        "id": "BAD", "observed_at": "2026-12-04T10:00:00Z",
        "observed_geometry": {"type": "Polygon", "coordinates": [[[200, 36], [201, 36], [201, 37], [200, 37], [200, 36]]]},
    })
    assert response.status_code == 422

