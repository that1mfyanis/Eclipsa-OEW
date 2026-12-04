"""Opt-in end-to-end test using live NASA FIRMS and Open-Meteo APIs.

Run with:
    RUN_REAL_API_TESTS=1 FIRMS_MAP_KEY=... pytest -m real_api -s

This test is intentionally excluded from ordinary deterministic runs.
"""

from __future__ import annotations

import csv
import io
import os
import urllib.request
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from p2p3.api import create_app
from p2p3.config import Settings, SpreadSettings
from p2p3.spatial import buffer_point_wgs84, geojson_from_geometry, haversine_m


pytestmark = pytest.mark.real_api


def _firms_time(row: dict[str, str]) -> datetime:
    time = row["acq_time"].strip().zfill(4)
    return datetime.strptime(row["acq_date"] + time, "%Y-%m-%d%H%M").replace(tzinfo=UTC)


def _live_firms_pair(map_key: str) -> tuple[dict[str, object], dict[str, object]]:
    # Algeria study rectangle; request the two most recent available days.
    url = (
        "https://firms.modaps.eosdis.nasa.gov/api/area/csv/"
        f"{map_key}/VIIRS_SNPP_NRT/-9,18,12,38/2"
    )
    request = urllib.request.Request(url, headers={"User-Agent": "Eclipsa-P2P3-real-test/0.1"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = response.read().decode("utf-8-sig")
    except Exception as exc:
        pytest.fail(f"NASA FIRMS request failed ({type(exc).__name__}); map key intentionally hidden", pytrace=False)
    rows: list[dict[str, object]] = []
    reader = csv.DictReader(io.StringIO(body))
    required = {"latitude", "longitude", "frp", "acq_date", "acq_time"}
    if not reader.fieldnames or not required.issubset(reader.fieldnames):
        pytest.fail("NASA FIRMS response is not the expected CSV; verify FIRMS_MAP_KEY and quota", pytrace=False)
    for raw in reader:
        try:
            row = {
                "latitude": float(raw["latitude"]),
                "longitude": float(raw["longitude"]),
                "frp_mw": float(raw["frp"]),
                "timestamp": _firms_time(raw),
                "satellite": raw.get("satellite"),
                "confidence": raw.get("confidence"),
            }
            if row["frp_mw"] >= 0:
                rows.append(row)
        except (KeyError, TypeError, ValueError):
            continue
    rows.sort(key=lambda item: item["timestamp"])
    best = None
    for index, earlier in enumerate(rows):
        if earlier["frp_mw"] <= 0:
            continue
        for later in rows[index + 1 :]:
            elapsed = (later["timestamp"] - earlier["timestamp"]).total_seconds()
            if not 0 < elapsed <= 24 * 3600:
                continue
            distance = haversine_m(
                earlier["longitude"], earlier["latitude"], later["longitude"], later["latitude"]
            )
            ratio = later["frp_mw"] / earlier["frp_mw"]
            if distance <= 15_000 and ratio >= 1.5:
                candidate = (ratio, -distance, earlier, later)
                if best is None or candidate[:2] > best[:2]:
                    best = candidate
    if best is None:
        pytest.skip(
            f"FIRMS returned {len(rows)} valid Algeria detections but no nearby later detection with >=50% FRP growth"
        )
    return best[2], best[3]


def _json(response, expected: int = 200):
    assert response.status_code == expected, response.text
    return response.json()


def test_live_firms_open_meteo_p2_p3_flow(tmp_path):
    if os.getenv("RUN_REAL_API_TESTS") != "1":
        pytest.skip("Set RUN_REAL_API_TESTS=1 to enable live external API calls")
    map_key = os.getenv("FIRMS_MAP_KEY")
    if not map_key:
        pytest.skip("FIRMS_MAP_KEY is required for NASA FIRMS Area API")

    earlier, later = _live_firms_pair(map_key)
    settings = Settings(database_path=tmp_path / "real-api.sqlite3")
    settings.http_timeout_seconds = 60
    settings.spread = SpreadSettings(cell_size_m=200, step_minutes=10, max_horizon_minutes=360)
    client = TestClient(create_app(settings))

    incident_id = "LIVE-FIRMS-" + earlier["timestamp"].strftime("%Y%m%d%H%M")
    footprint = geojson_from_geometry(
        buffer_point_wgs84(earlier["longitude"], earlier["latitude"], 300)
    )
    incident = _json(client.post("/api/v1/incidents", json={
        "id": incident_id,
        "observed_geometry": footprint,
        "observed_at": earlier["timestamp"].isoformat(),
        "source": "NASA_FIRMS_VIIRS_SNPP_NRT",
        # A 300 m buffer around a thermal point is a test estimate, not an observed perimeter.
        "provenance": "SYNTHETIC",
    }), 201)

    # A custom operator safety zone is allowed by P2 and guarantees a known ETI=0 assertion.
    zone_geometry = geojson_from_geometry(
        buffer_point_wgs84(earlier["longitude"], earlier["latitude"], 1_000)
    )
    _json(client.post("/api/v1/zones", json={"zone": {
        "id": "LIVE-SAFETY-ZONE",
        "name": "Live test safety perimeter",
        "category": "CUSTOM_OPERATOR_ZONE",
        "geometry": zone_geometry,
        "criticality": "CRITICAL",
        "population_estimate": None,
        "source": "real-api-integration-test",
    }}), 201)

    now = datetime.now(UTC).replace(microsecond=0)
    weather = _json(client.get(
        f"/api/v1/weather/incidents/{incident_id}",
        params={"at": now.isoformat(), "classification": "CURRENT_OBSERVATION", "radius_km": 5},
    ))
    terrain = _json(client.get(f"/api/v1/terrain/incidents/{incident_id}"))
    assert len(weather) == 9
    assert all(item["source"] == "open-meteo-current-model" for item in weather)
    assert terrain["source"] == "open-meteo-copernicus-dem-glo90"

    simulation = _json(client.post("/api/v1/simulations", json={
        "incident_id": incident_id,
        "weather": weather,
        "terrain": [terrain],
        "default_fuel": "UNKNOWN",
        "dryness_index": 0.6,
        "scenarios": ["OPTIMISTIC", "BASELINE", "PESSIMISTIC"],
        "hypothetical_base_ros_m_min": 1.5,
    }))
    assert len(simulation["milestones"]) == 9
    assert all(item["provenance"] == "SIMULATED" for item in simulation["milestones"])

    threats = _json(client.post(
        f"/api/v1/threats/{incident_id}/assess", params={"run_id": simulation["run_id"]}
    ))
    safety_threats = [item for item in threats if item["protected_zone_id"] == "LIVE-SAFETY-ZONE"]
    assert len(safety_threats) == 3
    assert all(item["intersects_observed"] and item["eti_minutes"] == 0 for item in safety_threats)

    first = _json(client.post(f"/api/v1/incidents/{incident_id}/assess-state", json={
        "timestamp": earlier["timestamp"].isoformat(),
        "frp_mw": earlier["frp_mw"],
        "footprint_area_m2": incident["observed_area_m2"],
        "minimum_eti_minutes": 0,
        "threatened_zone_ids": ["LIVE-SAFETY-ZONE"],
        "source": "NASA_FIRMS_VIIRS_SNPP_NRT",
        "measurements": {"satellite": earlier["satellite"], "confidence": earlier["confidence"]},
    }))
    assert first["state"] in {"NEW", "ZONE_THREATENED"}
    assert any("NEW" in alert["dedup_key"] for alert in first["alerts"])

    second = _json(client.post(f"/api/v1/incidents/{incident_id}/assess-state", json={
        "timestamp": later["timestamp"].isoformat(),
        "frp_mw": later["frp_mw"],
        "footprint_area_m2": incident["observed_area_m2"],
        "minimum_eti_minutes": 0,
        "threatened_zone_ids": ["LIVE-SAFETY-ZONE"],
        "source": "NASA_FIRMS_VIIRS_SNPP_NRT",
        "measurements": {
            "satellite": later["satellite"], "confidence": later["confidence"],
            "distance_from_previous_m": haversine_m(
                earlier["longitude"], earlier["latitude"], later["longitude"], later["latitude"]
            ),
        },
    }))
    assert second["state"] == "ESCALATED"
    assert any("ESCALATED" in alert["dedup_key"] for alert in second["alerts"])

    repeated_payload = {
        "timestamp": (later["timestamp"] + timedelta(seconds=1)).isoformat(),
        "frp_mw": later["frp_mw"],
        "footprint_area_m2": incident["observed_area_m2"],
        "minimum_eti_minutes": 0,
        "threatened_zone_ids": ["LIVE-SAFETY-ZONE"],
        "source": "repeat-evaluation-test",
    }
    repeated = _json(client.post(f"/api/v1/incidents/{incident_id}/assess-state", json=repeated_payload))
    assert repeated["alerts"] and all(item["action"] == "SUPPRESSED" for item in repeated["alerts"])

    alert_id = second["alerts"][0]["alert_id"]
    acknowledged = _json(client.post(
        f"/api/v1/alerts/{alert_id}/acknowledge", json={"operator": "real-api-tester"}
    ))
    assert acknowledged["acknowledged"] is True
    metrics = _json(client.get("/api/v1/alerts/metrics"))
    assert metrics["total_generated_alerts"] >= 3
    assert metrics["total_suppressed_repetitions"] >= 1

    print({
        "incident_id": incident_id,
        "firms_frp_mw": [earlier["frp_mw"], later["frp_mw"]],
        "simulation_run_id": simulation["run_id"],
        "threat_eti_minutes": 0,
        "alert_metrics": metrics,
    })

