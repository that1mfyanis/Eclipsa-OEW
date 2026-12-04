from datetime import UTC, datetime

from p2p3.landcover import ConstantFuelProvider
from p2p3.schemas import SimulationRequest, WeatherRecord
from p2p3.spatial import area_m2, geometry_from_geojson


def request():
    return SimulationRequest(
        incident_id="INC-1",
        weather=[WeatherRecord(
            latitude=36.7, longitude=4.3, timestamp=datetime(2026, 12, 4, 10, tzinfo=UTC),
            wind_speed_kmh=30, wind_direction_from_deg=270, wind_gusts_kmh=40, temperature_c=32,
            relative_humidity_pct=20, precipitation_mm=0, source="test", classification="SYNTHETIC",
        )],
        dryness_index=0.8,
        default_fuel="GRASSLAND",
        hypothetical_base_ros_m_min=4,
    )


def test_projection_milestones_scenarios_and_provenance(service, incident):
    result = service.run_simulation(request())
    assert result["projection_count"] == 108
    assert len(result["milestones"]) == 9
    assert all(item["provenance"] == "SIMULATED" for item in result["milestones"])
    areas = {item["scenario"]: area_m2(geometry_from_geojson(item["geometry"])) for item in result["milestones"] if item["horizon_minutes"] == 360}
    assert areas["PESSIMISTIC"] > areas["BASELINE"] > areas["OPTIMISTIC"]


def test_water_is_a_propagation_barrier(service, incident):
    projections = service.propagation.run(request(), ConstantFuelProvider("WATER"))
    start_area = incident["observed_area_m2"]
    end_area = area_m2(geometry_from_geojson([p for p in projections if p.scenario == "BASELINE" and p.horizon_minutes == 360][0].geometry))
    assert end_area < start_area * 3

