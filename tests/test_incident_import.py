"""Audit 4B: P1 footprints become P3 incidents, run through P2 spread and threats, then P3 alerts."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from fastapi.testclient import TestClient

from p2p3.api import create_app
from p2p3.datasets import DatasetImporter
from p2p3.incident_import import (
    FOOTPRINTS_PATH,
    MAX_WEATHER_AGE_S,
    SNAPSHOT_SOURCE,
    _incident_source,
    import_incident_footprints,
)
from p2p3.schemas import IncidentCreate, IncidentSnapshot, ProtectedZoneInput

OBS_END = datetime(2026, 11, 30, 23, 0, tzinfo=UTC)
OBS_START = OBS_END - timedelta(hours=1)

WEATHER_SCHEMA = pa.schema([
    ("grid_id", pa.string()), ("lat", pa.float64()), ("lon", pa.float64()),
    ("valid_at", pa.timestamp("us", tz="UTC")), ("wind_speed_kmh", pa.float64()), ("wind_from_deg", pa.float64()),
    ("dryness", pa.float64()), ("gust_kmh", pa.float64()), ("source", pa.string()),
    ("scenario_id", pa.string()), ("revision", pa.int64()),
])
DETECTION_SCHEMA = pa.schema([
    ("id", pa.string()), ("as_of", pa.timestamp("us", tz="UTC")), ("frp_mw", pa.float64()), ("cluster_id", pa.string()),
])


def _square(lon, lat, size):
    return {"type": "Polygon", "coordinates": [[[lon, lat], [lon + size, lat], [lon + size, lat + size],
                                                [lon, lat + size], [lon, lat]]]}


def _feature(incident_id, geometry, decision="VEGETATION_FIRE_CANDIDATE"):
    return {"type": "Feature", "geometry": geometry, "properties": {
        "incident_id": incident_id, "scenario_id": "baseline", "revision": 0, "footprint_type": "operational",
        "incident_decision": decision, "observation_start": OBS_START.isoformat(),
        "observation_end": OBS_END.isoformat(), "observations": 3, "area_km2": 0.2, "alpha_radius_m": 900.0}}


def _weather(path, rows):
    pq.write_table(pa.Table.from_pylist([{
        "dryness": 0.7, "gust_kmh": None, "source": "grid.csv", "scenario_id": "baseline", "revision": 0, **row,
    } for row in rows], schema=WEATHER_SCHEMA), path)
    return path


def _zone(service, zone_id, geometry, criticality="CRITICAL"):
    service.zones.create(ProtectedZoneInput(id=zone_id, name=f"Zone {zone_id}", category="HOSPITAL",
                                            criticality=criticality, geometry=geometry, source="test"))


@pytest.fixture
def files(tmp_path):
    footprints = tmp_path / "footprints.geojson"
    footprints.write_text(json.dumps({"type": "FeatureCollection", "features": [
        _feature("FIRE-A", _square(4.300, 36.700, 0.005)),
        _feature("STAT-B", _square(4.400, 36.700, 0.005), decision="STATIONARY_SOURCE_CANDIDATE"),
        _feature("FIRE-C", _square(1.000, 30.000, 0.005)),      # no weather anywhere near
    ]}), encoding="utf-8")
    weather = _weather(tmp_path / "weather.parquet", [
        # Grid point G1, about 1 km from FIRE-A: stale, usable and future records.
        {"grid_id": "G1", "lat": 36.71, "lon": 4.31, "valid_at": OBS_END - timedelta(seconds=MAX_WEATHER_AGE_S + 3600),
         "wind_speed_kmh": 10.0, "wind_from_deg": 270.0},
        {"grid_id": "G1", "lat": 36.71, "lon": 4.31, "valid_at": OBS_END - timedelta(hours=1),
         "wind_speed_kmh": 22.0, "wind_from_deg": 250.0},
        {"grid_id": "G1", "lat": 36.71, "lon": 4.31, "valid_at": OBS_END + timedelta(hours=1),
         "wind_speed_kmh": 55.0, "wind_from_deg": 200.0},
        # Grid point G2, about 26 km away: fresher, but farther.
        {"grid_id": "G2", "lat": 36.71, "lon": 4.60, "valid_at": OBS_END - timedelta(minutes=30),
         "wind_speed_kmh": 33.0, "wind_from_deg": 90.0},
    ])
    detections = tmp_path / "detections.parquet"
    pq.write_table(pa.Table.from_pylist([
        {"id": "d1", "as_of": OBS_START + timedelta(minutes=10), "frp_mw": 10.0, "cluster_id": "FIRE-A"},
        {"id": "d2", "as_of": OBS_START + timedelta(minutes=30), "frp_mw": None, "cluster_id": "FIRE-A"},
        {"id": "d3", "as_of": OBS_START + timedelta(minutes=50), "frp_mw": 30.0, "cluster_id": "FIRE-A"},
        {"id": "d4", "as_of": OBS_START - timedelta(hours=1), "frp_mw": 500.0, "cluster_id": "FIRE-A"},
        {"id": "d5", "as_of": OBS_START + timedelta(minutes=20), "frp_mw": 99.0, "cluster_id": "STAT-B"},
    ], schema=DETECTION_SCHEMA), detections)
    return footprints, weather, detections


@pytest.fixture
def zoned(service):
    _zone(service, "Z-OVER", _square(4.304, 36.703, 0.006))            # overlaps FIRE-A
    _zone(service, "Z-C", _square(1.004, 30.004, 0.006), "HIGH")      # overlaps FIRE-C
    _zone(service, "Z-FAR", _square(6.000, 36.000, 0.006))
    return service


def _counts(service):
    return {t: service.database.one(f"SELECT COUNT(*) n FROM {t}")["n"]
            for t in ("incidents", "incident_snapshots", "alerts", "suppressions", "simulation_runs")}


def test_fire_candidates_become_incidents_with_spread_threats_and_alerts(zoned, files):
    service = zoned
    result = import_incident_footprints(service, *files)
    assert [r["incident_id"] for r in result["imported"]] == ["FIRE-A", "FIRE-C"]
    assert result["skipped_not_fire"] == ["STAT-B"] and result["errors"] == []

    incident = service.get_incident("FIRE-A")
    assert incident["provenance"] == "OBSERVED" and "not a verified burn perimeter" in incident["source"]
    assert datetime.fromisoformat(incident["observed_at"]) == OBS_END

    alerts = {(a["alert_type"], a["protected_zone_id"]): a for a in service.alerts.list("FIRE-A")}
    assert set(alerts) == {("NEW", None), ("ZONE_THREATENED", "Z-OVER")}
    assert "ETI is 0 minutes" in alerts[("ZONE_THREATENED", "Z-OVER")]["explanation"]

    snap = service.database.one("SELECT * FROM incident_snapshots WHERE incident_id='FIRE-A'")
    m = json.loads(snap["measurements_json"])
    assert snap["source"] == SNAPSHOT_SOURCE and snap["frp_mw"] is None
    assert snap["dangerous_wind_kmh"] == 22.0 and snap["minimum_eti_minutes"] == 0
    assert json.loads(snap["threatened_zone_ids_json"]) == ["Z-OVER"]
    # The nearest grid point's latest record not after the observation: neither stale, future nor farther.
    assert m["weather"]["grid_id"] == "G1" and m["weather"]["wind_speed_kmh"] == 22.0
    assert m["weather"]["valid_at"] == (OBS_END - timedelta(hours=1)).isoformat()
    assert m["weather"]["classification"] == "SYNTHETIC" and m["weather"]["dryness_used"] == 0.7
    assert m["spread"]["run_id"] and m["footprint"]["verified_perimeter"] is False
    assert m["frp_window"] == {"start": OBS_START.isoformat(), "end": OBS_END.isoformat(), "detections": 3,
                               "frp_known": 2, "frp_max_mw": 30.0, "frp_sum_mw": 40.0,
                               "note": "every detection in the window, all sensors and passes together"}
    assert {t["protected_zone_id"] for t in service.threats.latest("FIRE-A")} == {"Z-OVER", "Z-C", "Z-FAR"}


def test_without_usable_weather_only_overlaps_count_and_the_reason_is_kept(zoned, files):
    service = zoned
    import_incident_footprints(service, *files)
    snap = service.database.one("SELECT * FROM incident_snapshots WHERE incident_id='FIRE-C'")
    m = json.loads(snap["measurements_json"])
    assert "no weather record within 75 km" in m["weather"]["unavailable"]
    assert m["spread"] is None and snap["dangerous_wind_kmh"] is None
    assert json.loads(snap["threatened_zone_ids_json"]) == ["Z-C"] and snap["minimum_eti_minutes"] == 0
    assert service.database.one("SELECT COUNT(*) n FROM simulation_runs WHERE incident_id='FIRE-C'")["n"] == 0
    types = sorted((a["alert_type"], a["protected_zone_id"] or "-") for a in service.alerts.list("FIRE-C"))
    assert types == [("NEW", "-"), ("ZONE_THREATENED", "Z-C")]


def test_a_second_import_changes_nothing(zoned, files):
    service = zoned
    import_incident_footprints(service, *files)
    before = _counts(service)
    again = import_incident_footprints(service, *files)
    assert again["imported"] == [] and again["skipped_existing"] == ["FIRE-A", "FIRE-C"]
    assert _counts(service) == before


def test_an_interrupted_import_is_completed_and_an_operator_incident_is_left_alone(zoned, files):
    service = zoned
    footprints, weather, detections = files
    props = json.loads(footprints.read_text(encoding="utf-8"))["features"][0]["properties"]
    service.create_incident(IncidentCreate(id="FIRE-A", observed_geometry=_square(4.300, 36.700, 0.005),
                                           observed_at=OBS_END, source=_incident_source(props, footprints)))
    service.create_incident(IncidentCreate(id="FIRE-C", observed_geometry=_square(1.000, 30.000, 0.005),
                                           observed_at=OBS_END, source="operator"))
    result = import_incident_footprints(service, footprints, weather, detections)
    assert [r["incident_id"] for r in result["imported"]] == ["FIRE-A"]
    assert result["skipped_existing"] == ["FIRE-C"]
    assert service.alerts.list("FIRE-C") == []
    assert len([a for a in service.alerts.list("FIRE-A") if a["alert_type"] == "NEW"]) == 1


def test_each_alert_reports_its_suppressed_repetitions(settings, service, incident):
    snapshot = IncidentSnapshot(timestamp=datetime(2026, 12, 4, 10, tzinfo=UTC), frp_mw=50, source="synthetic-test")
    service.alerts.evaluate("INC-1", snapshot)
    first = service.alerts.list("INC-1")[0]
    assert first["suppressed_repetitions"] == 0 and first["last_suppressed_at"] is None
    for minutes in (1, 2):
        service.alerts.evaluate("INC-1", snapshot.model_copy(update={"timestamp": snapshot.timestamp + timedelta(minutes=minutes)}))
    body = TestClient(create_app(settings)).get(f"/api/v1/alerts/{first['id']}").json()
    assert body["suppressed_repetitions"] == 2 and body["last_suppressed_at"] is not None
    assert TestClient(create_app(settings)).get("/api/v1/alerts/metrics").json()["total_suppressed_repetitions"] == 2


@pytest.mark.skipif(not FOOTPRINTS_PATH.exists() or not Path("data/raw/geofences_and_uav_depots.json").exists(),
                    reason="committed footprints or organizer geofences not present")
def test_committed_footprints_overlap_the_organizer_zones(service, tmp_path):
    # Real data, without P2 (an empty weather file): only the observed overlaps are checked.
    DatasetImporter(service.database, "data/raw").import_geofences()
    empty = _weather(tmp_path / "empty.parquet", [])
    result = import_incident_footprints(service, FOOTPRINTS_PATH, empty, None)
    zones = {r["incident_id"]: r["threatened_zone_ids"] for r in result["imported"]}
    assert zones == {"CLUSTER-0001": ["GF-01", "GF-02"], "CLUSTER-0007": ["GF-03"], "CLUSTER-0008": []}
    assert result["skipped_not_fire"] == [] and result["errors"] == []
