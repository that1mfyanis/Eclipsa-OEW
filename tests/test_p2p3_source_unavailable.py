"""Audit 9: an unreachable Open-Meteo is a clear 503, not an Internal Server Error.

The network is mocked: ``urllib.request.urlopen`` raises a connection reset, as it did on
the live server (a reset is an OSError, not a URLError, so it used to escape as a 500).
"""

import urllib.request

from fastapi.testclient import TestClient

from p2p3.api import create_app


def _reset(*_args, **_kwargs):
    raise ConnectionResetError(10054, "connection reset by peer (mocked)")


def test_terrain_point_unreachable_is_503(settings, monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", _reset)
    client = TestClient(create_app(settings))
    res = client.get("/api/v1/terrain/point", params={"latitude": 36.71, "longitude": 4.13})
    assert res.status_code == 503
    body = res.json()
    assert body["code"] == "SOURCE_UNAVAILABLE"
    assert body["source"] == "open-meteo"
    assert "elevation request failed" in body["detail"]


def test_weather_point_unreachable_is_503(settings, monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", _reset)
    client = TestClient(create_app(settings))
    res = client.get("/api/v1/weather/point", params={
        "latitude": 36.71, "longitude": 4.13, "at": "2026-12-04T10:00:00Z", "classification": "FORECAST",
    })
    assert res.status_code == 503
    assert res.json()["code"] == "SOURCE_UNAVAILABLE"


def test_terrain_at_incident_unreachable_is_503(settings, monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", _reset)
    client = TestClient(create_app(settings))
    incident = {
        "id": "NET-1", "observed_at": "2026-12-04T10:00:00Z", "source": "test",
        "observed_geometry": {"type": "Polygon", "coordinates": [[[4.0, 36.0], [4.01, 36.0], [4.01, 36.01], [4.0, 36.01], [4.0, 36.0]]]},
    }
    assert client.post("/api/v1/incidents", json=incident).status_code == 201
    assert client.get("/api/v1/terrain/incidents/NET-1").status_code == 503
