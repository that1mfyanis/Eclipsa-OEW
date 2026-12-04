from p2p3.schemas import ProtectedZoneInput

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

