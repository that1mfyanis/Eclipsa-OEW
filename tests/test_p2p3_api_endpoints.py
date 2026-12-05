"""Audit 10: P2/P3 endpoints that had no test through the API (no network: weather is SYNTHETIC and supplied)."""

from fastapi.testclient import TestClient

from p2p3.api import create_app

POLY = {"type": "Polygon", "coordinates": [[[4.334, 36.738], [4.336, 36.738], [4.336, 36.740], [4.334, 36.740], [4.334, 36.738]]]}
WEATHER = [{
    "latitude": 36.739, "longitude": 4.335, "timestamp": "2026-12-04T10:00:00Z",
    "wind_speed_kmh": 25, "wind_direction_from_deg": 270, "temperature_c": 32,
    "relative_humidity_pct": 20, "precipitation_mm": 0, "source": "test", "classification": "SYNTHETIC",
}]


def _client(settings):
    client = TestClient(create_app(settings))
    incident = {"id": "API-SIM", "observed_at": "2026-12-04T10:00:00Z", "source": "test", "observed_geometry": POLY}
    assert client.post("/api/v1/incidents", json=incident).status_code == 201
    return client


def test_zone_crud_and_export(settings):
    client = _client(settings)
    zone = {"id": "Z-TEST", "name": "Test reserve", "category": "FOREST_RESERVE", "criticality": "HIGH",
            "geometry": {"type": "Polygon", "coordinates": [[[4.30, 36.70], [4.31, 36.70], [4.31, 36.71], [4.30, 36.71], [4.30, 36.70]]]}}
    assert client.post("/api/v1/zones", json={"zone": zone}).status_code == 201
    assert client.get("/api/v1/zones/Z-TEST").json()["name"] == "Test reserve"
    assert "Z-TEST" in {z["id"] for z in client.get("/api/v1/zones").json()}
    export = client.get("/api/v1/zones/export").json()
    assert export["type"] == "FeatureCollection"
    assert client.patch("/api/v1/zones/Z-TEST", json={"name": "Renamed"}).json()["name"] == "Renamed"
    assert client.delete("/api/v1/zones/Z-TEST").status_code == 204
    assert client.get("/api/v1/zones/Z-TEST").status_code == 404


def test_simulation_projections_compare_and_threats(settings):
    client = _client(settings)
    run = client.post("/api/v1/simulations", json={
        "incident_id": "API-SIM", "weather": WEATHER, "default_fuel": "GRASSLAND",
        "dryness_index": 0.8, "hypothetical_base_ros_m_min": 3,
    })
    assert run.status_code == 200
    projections = client.get("/api/v1/simulations/API-SIM/projections").json()
    assert {(p["scenario"], p["horizon_minutes"]) for p in projections} >= {("BASELINE", 60), ("BASELINE", 360)}
    assert all(p["provenance"] == "SIMULATED" for p in projections)
    # the fields the cockpit's P2 forecast layer reads (frontend/services/p3Api.ts P2Projection)
    assert {"id", "run_id", "incident_id", "scenario", "timestamp", "horizon_minutes", "provenance", "geometry"} <= set(projections[0])
    assert client.get("/api/v1/simulations/API-SIM/compare").status_code == 200
    near = {"id": "Z-NEAR", "name": "Downwind reserve", "category": "FOREST_RESERVE", "criticality": "HIGH",
            "geometry": {"type": "Polygon", "coordinates": [[[4.337, 36.738], [4.340, 36.738], [4.340, 36.740], [4.337, 36.740], [4.337, 36.738]]]}}
    assert client.post("/api/v1/zones", json={"zone": near}).status_code == 201
    assessed = client.post("/api/v1/threats/API-SIM/assess")
    assert assessed.status_code == 200
    latest = client.get("/api/v1/threats/API-SIM").json()
    assert "Z-NEAR" in {t["protected_zone_id"] for t in assessed.json()}
    assert "Z-NEAR" in {t["protected_zone_id"] for t in latest}


def test_projections_unknown_incident_is_not_a_500(settings):
    client = TestClient(create_app(settings))
    res = client.get("/api/v1/simulations/NOPE/projections")
    assert res.status_code in (200, 404)
    if res.status_code == 200:
        assert res.json() == []


def test_alert_resolve_reopen_history_and_config(settings):
    client = _client(settings)
    client.post("/api/v1/testing/incidents/API-SIM/inject", json={
        "timestamp": "2026-12-04T10:00:00Z", "frp_mw": 10, "footprint_area_m2": 100,
    })
    alerts = client.get("/api/v1/alerts").json()
    assert alerts, "the injected snapshot raises at least one alert"
    alert_id = alerts[0]["id"]
    resolved = client.post(f"/api/v1/alerts/{alert_id}/resolve")
    assert resolved.status_code == 200
    reopened = client.post(f"/api/v1/alerts/{alert_id}/reopen")
    assert reopened.status_code == 200
    events = [e["event_type"] for e in client.get(f"/api/v1/alerts/{alert_id}/history").json()]
    assert len(events) >= 3
    config = client.get("/api/v1/config")
    assert config.status_code == 200
    assert isinstance(config.json(), dict)


def test_observed_footprint_update_and_assess_state(settings):
    client = _client(settings)
    bigger = {"type": "Polygon", "coordinates": [[[4.333, 36.737], [4.337, 36.737], [4.337, 36.741], [4.333, 36.741], [4.333, 36.737]]]}
    res = client.put("/api/v1/incidents/API-SIM/observed-footprint",
                     json={"geometry": bigger, "observed_at": "2026-12-04T11:00:00Z"})
    assert res.status_code == 200
    stored = client.get("/api/v1/incidents/API-SIM").json()
    assert stored["observed_geometry"]["coordinates"][0][0] == [4.333, 36.737]
    # out-of-range coordinates are refused on update as on creation (a swap of valid lon/lat cannot be detected without an AOI)
    flipped = {"type": "Polygon", "coordinates": [[[200, 36], [201, 36], [201, 37], [200, 37], [200, 36]]]}
    assert client.put("/api/v1/incidents/API-SIM/observed-footprint", json={"geometry": flipped, "observed_at": "2026-12-04T11:30:00Z"}).status_code in (400, 422)
    state = client.post("/api/v1/incidents/API-SIM/assess-state", json={
        "timestamp": "2026-12-04T11:00:00Z", "frp_mw": 5, "footprint_area_m2": 200, "dangerous_wind_kmh": 70,
    })
    assert state.status_code == 200
    assert client.post("/api/v1/incidents/NOPE/assess-state", json={"timestamp": "2026-12-04T11:00:00Z"}).status_code == 404
