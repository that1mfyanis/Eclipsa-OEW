from datetime import UTC, datetime

from p2p3.datasets import DatasetImporter
from p2p3.schemas import IncidentCreate, ProtectedZoneInput, SimulationRequest, WeatherRecord

from .test_propagation import request


def test_zone_crud_export_and_observed_eti(service, incident):
    service.zones.create(ProtectedZoneInput(
        id="ZONE-HIT", name="Hospital", category="HOSPITAL", criticality="CRITICAL",
        geometry={"type": "Polygon", "coordinates": [[[4.2995, 36.6995], [4.3005, 36.6995], [4.3005, 36.7005], [4.2995, 36.7005], [4.2995, 36.6995]]]},
        population_estimate=None, source="test",
    ))
    run = service.run_simulation(request())
    assessments = service.threats.assess("INC-1", run["run_id"])
    hit = [item for item in assessments if item.protected_zone_id == "ZONE-HIT"]
    assert len(hit) == 3
    assert all(item.intersects_observed and item.eti_minutes == 0 for item in hit)
    assert service.zones.export_geojson()["type"] == "FeatureCollection"
    updated = service.zones.update("ZONE-HIT", {"name": "Renamed Hospital"})
    assert updated["name"] == "Renamed Hospital"


def test_outside_horizon(service, incident):
    service.zones.create(ProtectedZoneInput(
        id="ZONE-FAR", name="Far reserve", category="FOREST_RESERVE", criticality="HIGH",
        geometry={"type": "Polygon", "coordinates": [[[5.0, 37.0], [5.01, 37.0], [5.01, 37.01], [5.0, 37.01], [5.0, 37.0]]]},
        source="test",
    ))
    run = service.run_simulation(request())
    assessments = service.threats.assess("INC-1", run["run_id"])
    far = [item for item in assessments if item.protected_zone_id == "ZONE-FAR"]
    assert all(item.eti_status == "OUTSIDE_HORIZON" and item.eti_minutes is None for item in far)


def test_gf01_gf02_eti_is_seeded_and_returned_with_simulation(service):
    importer = DatasetImporter(service.database, "data/raw")
    first_import = importer.import_geofences()
    second_import = importer.import_geofences()
    assert first_import["imported"] == 4
    assert second_import["imported"] == 0
    assert set(second_import["skipped_existing"]) == {"GF-01", "GF-02", "GF-03", "GF-04"}

    service.create_incident(IncidentCreate(
        id="GF-ETI-REGRESSION",
        observed_at=datetime(2026, 12, 4, 10, tzinfo=UTC),
        provenance="SYNTHETIC",
        source="GF ETI regression",
        observed_geometry={"type": "Polygon", "coordinates": [[
            [4.334, 36.738], [4.336, 36.738], [4.336, 36.740],
            [4.334, 36.740], [4.334, 36.738],
        ]]},
    ))
    result = service.run_simulation(SimulationRequest(
        incident_id="GF-ETI-REGRESSION",
        weather=[WeatherRecord(
            latitude=36.739, longitude=4.335,
            timestamp=datetime(2026, 12, 4, 10, tzinfo=UTC),
            wind_speed_kmh=25, wind_direction_from_deg=270,
            temperature_c=32, relative_humidity_pct=20, precipitation_mm=0,
            source="regression", classification="SYNTHETIC",
        )],
        default_fuel="GRASSLAND",
        dryness_index=0.8,
        hypothetical_base_ros_m_min=3,
    ))

    assert {"GF-01", "GF-02"}.issubset(result["eti_by_zone"])
    for zone_id in ("GF-01", "GF-02"):
        assert set(result["eti_by_zone"][zone_id]) == {"OPTIMISTIC", "BASELINE", "PESSIMISTIC"}
        assert all(value["status"] == "IMPACT" for value in result["eti_by_zone"][zone_id].values())
        assert all(value["eti_minutes"] is not None for value in result["eti_by_zone"][zone_id].values())
    assert (
        result["eti_by_zone"]["GF-02"]["BASELINE"]["eti_minutes"]
        <= result["eti_by_zone"]["GF-01"]["BASELINE"]["eti_minutes"]
    )

