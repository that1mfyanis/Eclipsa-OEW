from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from p2p3.api import create_app
from p2p3.intelligence.data import DatasetRepository
from p2p3.intelligence.fire_risk.contracts import RiskAssessmentRequest, ScenarioRequest
from p2p3.intelligence.recovery.contracts import (
    CoverageRequest,
    RecoveryAssessmentRequest,
    ResourceOptimizationRequest,
    SeveritySectorInput,
    VegetationObservationInput,
    VegetationRecoveryRequest,
)
from p2p3.intelligence.rescue_priority.contracts import (
    OperatorObservation,
    OperatorReviewRequest,
    PriorityEvaluateRequest,
    ResourceOptimizeRequest,
    ResourceSimulateRequest,
)
from p2p3.intelligence.smoke.contracts import SmokeAssessmentRequest
from p2p3.intelligence.temporal_intelligence.contracts import (
    DetectionInput,
    TemporalRefreshRequest,
)
from p2p3.schemas import IncidentCreate, ProtectedZoneInput

ENVELOPE_KEYS = {
    "module",
    "incident_id",
    "snapshot_id",
    "authoritative_run_id",
    "scenario_id",
    "scenario_scope",
    "generated_at",
    "observation_time",
    "model_version",
    "data_sources",
    "quality_flags",
    "assumptions",
    "uncertainty",
    "provenance",
}


def _incident_polygon() -> dict:
    return {
        "type": "Polygon",
        "coordinates": [
            [[4.299, 36.699], [4.301, 36.699], [4.301, 36.701], [4.299, 36.701], [4.299, 36.699]]
        ],
    }


def _nearby_zone(zone_id: str = "ZONE-1", *, population: int | None = 1200) -> ProtectedZoneInput:
    return ProtectedZoneInput(
        id=zone_id,
        name="Test Village",
        category="village",
        geometry={
            "type": "Polygon",
            "coordinates": [
                [[4.302, 36.699], [4.306, 36.699], [4.306, 36.703], [4.302, 36.703], [4.302, 36.699]]
            ],
        },
        criticality="HIGH",
        population_estimate=population,
        source="test",
    )


def _detections() -> list[DetectionInput]:
    base = datetime(2026, 12, 4, 10, tzinfo=UTC)
    return [
        DetectionInput(
            detection_id=f"D{index:02d}",
            lat=36.7 + (index % 4) * 0.0004,
            lon=4.3 + (index // 4) * 0.0004,
            acquired_at=base + timedelta(minutes=15 * index),
            frp_mw=10 + index,
            confidence="high",
        )
        for index in range(12)
    ]


def _assert_envelope(payload: dict) -> None:
    missing = ENVELOPE_KEYS - set(payload)
    assert not missing, f"missing envelope keys: {sorted(missing)}"
    assert payload["uncertainty"].get("calibrated_probability") is not True


# --------------------------------------------------------------------------
# Temporal intelligence
# --------------------------------------------------------------------------
def test_temporal_refresh_builds_tracks_and_refuses_to_fabricate_extinction(service, incident):
    as_of = datetime(2026, 12, 4, 13, tzinfo=UTC)
    payload = service.temporal.refresh_incident(
        "INC-1",
        TemporalRefreshRequest(incident_id="INC-1", as_of=as_of, detections=_detections()),
    )
    _assert_envelope(payload)
    assert payload["incident_id"] == "INC-1"
    assert payload["evolution_state"] not in {None, ""}
    assert payload["tracks"]
    assert all(track["persistent_track_id"] for track in payload["tracks"])
    assert payload["snapshot_id"]

    history = service.temporal.history("INC-1")
    assert history["snapshots"]
    assert "not verified burned" in history["disclaimer"].lower()

    empty = service.temporal.refresh_incident(
        "INC-1",
        TemporalRefreshRequest(incident_id="INC-1", as_of=as_of, detections=[]),
    )
    assert empty["evolution_state"] == "INSUFFICIENT_OBSERVATIONS"
    assert "no_detections_available" in empty["quality_flags"]
    # Absence of detections is not extinction.
    assert empty["tracks"] == []


# --------------------------------------------------------------------------
# Fire-risk intelligence
# --------------------------------------------------------------------------
def test_fire_risk_is_a_relative_index_and_missing_components_are_not_zero(service, incident):
    service.zones.create(_nearby_zone())
    payload = service.fire_risk.assess(
        RiskAssessmentRequest(bbox=[4.29, 36.69, 4.31, 36.71], cell_size_m=500, max_cells=2000)
    )
    _assert_envelope(payload)
    assert payload["uncertainty"]["calibrated_probability"] is False
    assert payload["uncertainty"]["probability_percentage_available"] is False
    assert "relative_susceptibility_index_not_probability" in payload["quality_flags"]
    assert "missing_components_not_zero_risk" in payload["quality_flags"]
    assert payload["grid_type"] == "REGULAR_PROJECTED_GRID_WGS84_OUTPUT"
    assert payload["summary"]["cell_count"] > 0

    assessment = service.fire_risk.get_assessment(payload["assessment_id"])
    fuel_missing = [
        cell for cell in assessment["cells"] if "fuel_availability" in cell["missing_components"]
    ]
    assert fuel_missing
    assert all(cell["components"]["fuel_availability"] is None for cell in fuel_missing)

    mapped = service.fire_risk.as_map(payload["assessment_id"])
    assert mapped["type"] == "FeatureCollection"
    assert mapped["features"]

    cell_id = assessment["cells"][0]["cell_id"]
    scenario = service.risk_scenarios.prepare(
        cell_id, ScenarioRequest(horizons_minutes=[60], default_fuel="GRASSLAND")
    )
    _assert_envelope(scenario)
    assert scenario["scenario_scope"] == "HYPOTHETICAL_PREVENTIVE_SCENARIO"
    assert scenario["hypothetical_incident_id"].startswith("HYP-")
    assert scenario["authoritative_run_id"]
    assert scenario["horizon_predictions"]
    hypothetical = service.get_incident(scenario["hypothetical_incident_id"])
    assert hypothetical["provenance"] == "SYNTHETIC"


# --------------------------------------------------------------------------
# SmokeSense intelligence
# --------------------------------------------------------------------------
def test_smoke_assessment_is_relative_and_never_reports_aqi(service, incident):
    service.zones.create(_nearby_zone())
    at = datetime(2026, 12, 4, 13, tzinfo=UTC)
    payload = service.smoke.assess(
        "INC-1",
        SmokeAssessmentRequest(
            at=at,
            wind_speed_kmh=25,
            wind_direction_from_deg=270,
            horizons_minutes=[30, 60],
        ),
    )
    _assert_envelope(payload)
    assert payload["uncertainty"]["aqi_available"] is False
    assert "relative_smoke_exposure_index_not_aqi" in payload["quality_flags"]
    assert "no_quantitative_pollutant_concentration" in payload["quality_flags"]
    assert payload["plumes"]
    for plume in payload["plumes"]:
        assert plume["geometry"]["type"] in {"Polygon", "MultiPolygon"}
    assert payload["health_exposure_summary"]["relative_exposure_not_aqi"] is True

    mapped = service.smoke.plumes(payload["assessment_id"])
    assert mapped["type"] == "FeatureCollection"

    air = service.smoke.air_quality_map()
    assert air["type"] == "FeatureCollection"
    assert air["features"]
    assert air["metadata"]["aqi_available"] is False

    service.smoke.datasets = DatasetRepository(weather_path="var/does-not-exist-weather.csv")
    with pytest.raises(ValueError, match="wind"):
        service.smoke.assess("INC-1", SmokeAssessmentRequest(at=at))


# --------------------------------------------------------------------------
# EcoRecovery intelligence
# --------------------------------------------------------------------------
def test_recovery_synthetic_mode_is_labelled_and_imported_dnbr_is_used(service, incident):
    synthetic = service.recovery.assess("INC-1", RecoveryAssessmentRequest())
    _assert_envelope(synthetic)
    assert synthetic["data_mode"] == "SYNTHETIC_DEMONSTRATION"
    assert "synthetic_demonstration_mode" in synthetic["quality_flags"]
    assert synthetic["uncertainty"]["synthetic_severity"] is True
    assert synthetic["uncertainty"]["verified_burned_area"] is False
    assert synthetic["burn_severity"]["sector_count"] > 0

    imported = service.recovery.assess(
        "INC-1",
        RecoveryAssessmentRequest(
            data_mode="IMPORTED_DNBR",
            sectors=[SeveritySectorInput(geometry=_incident_polygon(), dnbr=0.75)],
        ),
    )
    assert imported["data_mode"] == "IMPORTED_DNBR"
    assert "synthetic_demonstration_mode" not in imported["quality_flags"]
    assert imported["burn_severity"]["summary"]["estimated_burned_area_km2"] > 0

    with pytest.raises(ValidationError):
        RecoveryAssessmentRequest(data_mode="IMPORTED_DNBR", sectors=[])

    severity = service.recovery.burn_severity("INC-1", imported["assessment_id"])
    assert severity["type"] == "FeatureCollection"
    assert severity["features"]


def test_recovery_vegetation_requires_imported_observations(service, incident):
    missing = service.recovery.vegetation_recovery("INC-1")
    assert missing["status"] == "INSUFFICIENT_OBSERVATIONS"

    base = datetime(2026, 6, 1, tzinfo=UTC)
    payload = service.recovery.save_vegetation(
        "INC-1",
        VegetationRecoveryRequest(
            pre_fire=VegetationObservationInput(observed_at=base, ndvi=0.7),
            post_fire=VegetationObservationInput(observed_at=base + timedelta(days=30), ndvi=0.2),
            observations=[
                VegetationObservationInput(observed_at=base + timedelta(days=90), ndvi=0.35),
                VegetationObservationInput(observed_at=base + timedelta(days=180), ndvi=0.5),
            ],
        ),
    )
    _assert_envelope(payload)
    assert payload["summary"]["observation_count"] == 2
    assert payload["summary"]["ndvi_denominator"] == pytest.approx(0.5)
    assert payload["summary"]["latest_recovery_index"] == pytest.approx(0.6)
    assert "imported_observations_only_no_synthetic_default" in payload["quality_flags"]


def test_recovery_coverage_optimization_and_prevention(service, incident):
    service.zones.create(_nearby_zone())
    service.fire_risk.assess(
        RiskAssessmentRequest(bbox=[4.29, 36.69, 4.31, 36.71], cell_size_m=500, max_cells=2000)
    )
    coverage = service.recovery.coverage(
        CoverageRequest(incident_id="INC-1", response_minutes=[15, 30])
    )
    _assert_envelope(coverage)
    assert "uav_direct_range_ignores_terrain_battery_and_go_no_go_constraints" in coverage["quality_flags"]
    assert coverage["coverage_summary"]["thresholds"]

    optimization = service.recovery.optimize(ResourceOptimizationRequest(budget=2))
    _assert_envelope(optimization)
    assert "optimization_is_greedy_maximal_coverage_mvp" in optimization["quality_flags"]
    assert optimization["plan_id"]

    cause = service.recovery.cause_investigation("INC-1")
    _assert_envelope(cause)
    assert cause["incident_id"] == "INC-1"

    recurrence = service.recovery.recurrence(
        bbox=[4.0, 36.0, 4.6, 37.0], cell_size_m=5000
    )
    _assert_envelope(recurrence)
    assert recurrence["type"] == "FeatureCollection"

    prevention = service.recovery.prevention(
        bbox=[4.0, 36.0, 4.6, 37.0], cell_size_m=5000
    )
    _assert_envelope(prevention)
    assert prevention["scenario_scope"] == "HISTORICAL_PREVENTION_ANALYSIS"


# --------------------------------------------------------------------------
# RescuePriority intelligence
# --------------------------------------------------------------------------
def test_rescue_priority_is_human_in_the_loop_and_flags_unknown_population(service, incident):
    service.zones.create(_nearby_zone(population=None))
    payload = service.rescue_priority.evaluate(
        PriorityEvaluateRequest(
            incident_ids=["INC-1"],
            operator_observations=[
                OperatorObservation(incident_id="INC-1", verified_trapped_people=2)
            ],
        )
    )
    _assert_envelope(payload)
    incident_payload = payload["incidents"][0]
    assert incident_payload["priority_tier"] == "P0"
    assert incident_payload["priority_tier"] in {"P0", "P1", "P2", "P3"}
    assert incident_payload["population"]["known_total_estimate"] is None
    assert incident_payload["population"]["population_unknown_sector_count"] == 1
    assert "population_unknown_for_threatened_sectors_not_zero_exposure" in incident_payload["quality_flags"]
    assert "human_operator_decision_required" in payload["quality_flags"]
    assert incident_payload["explanation"]["human_decision_required"] is True

    sectors = service.rescue_priority.sectors(payload["evaluate_id"])
    assert sectors["type"] == "FeatureCollection"
    assert sectors["features"]
    assert all(feature["properties"]["human_decision_required"] for feature in sectors["features"])


def test_rescue_priority_deduplicates_shared_zone_population(service, incident):
    service.zones.create(_nearby_zone())
    base = datetime(2026, 12, 4, 10, tzinfo=UTC)
    service.create_incident(
        IncidentCreate(
            id="INC-2",
            observed_at=base,
            source="test",
            observed_geometry={
                "type": "Polygon",
                "coordinates": [
                    [[4.295, 36.695], [4.297, 36.695], [4.297, 36.697], [4.295, 36.697], [4.295, 36.695]]
                ],
            },
        )
    )
    payload = service.rescue_priority.evaluate(
        PriorityEvaluateRequest(incident_ids=["INC-1", "INC-2"])
    )
    shared = [sector for sector in payload["sectors"] if sector.get("zone_id") == "ZONE-1"]
    assert len(shared) == 2
    counted = [sector for sector in shared if sector["population_counted"]]
    assert len(counted) == 1
    assert any(sector.get("deduplicated_against_sector_id") for sector in shared)
    assert payload["summary"]["deduplicated_zone_count"] == 1
    assert payload["summary"]["known_population_at_risk_estimate"] == 1200


def test_rescue_priority_resource_plan_and_override_review(service, incident):
    service.zones.create(_nearby_zone())
    evaluation = service.rescue_priority.evaluate(
        PriorityEvaluateRequest(incident_ids=["INC-1"])
    )
    plan = service.rescue_priority.optimize(
        ResourceOptimizeRequest(evaluate_id=evaluation["evaluate_id"], reserve_fraction=0.20)
    )
    assert plan["inventory_source"] == "SYNTHETIC_DEMONSTRATION"
    assert plan["summary"]["inventory"]["all_synthetic"] is True
    assert plan["summary"]["lives_saved_estimate"] is None
    assert plan["assignments"]
    for assignment in plan["assignments"]:
        assert assignment["route_risk"] == "UNKNOWN_NO_ROAD_NETWORK"
        assert assignment["synthetic_resource"] is True
    assert plan["unmet_needs"] is not None

    assignments = service.rescue_priority.assignments(evaluation["evaluate_id"])
    assert assignments["plan_id"] == plan["plan_id"]
    unmet = service.rescue_priority.unmet_needs(evaluation["evaluate_id"])
    assert unmet["total_unmet_count"] == plan["summary"]["unmet_count"]

    simulation = service.rescue_priority.simulate(
        ResourceSimulateRequest(
            evaluate_id=evaluation["evaluate_id"],
            unavailable_resource_ids=["SYN-FIRE_TRUCK-01"],
        )
    )
    _assert_envelope(simulation)
    assert simulation["comparison"]["statement"].startswith("What-if comparison")
    assert simulation["baseline"]["plan_id"] != simulation["scenario"]["plan_id"]

    review = service.rescue_priority.operator_review(
        OperatorReviewRequest(
            evaluate_id=evaluation["evaluate_id"],
            decision="ACCEPT",
            operator="commander",
            justification="Reviewed with the duty officer; planning only.",
        )
    )
    assert review["review_id"]
    history = service.rescue_priority.history()
    assert history["evaluations"]
    assert history["operator_reviews"]


# --------------------------------------------------------------------------
# API integration
# --------------------------------------------------------------------------
def test_intelligence_api_end_to_end(settings):
    client = TestClient(create_app(settings))
    assert (
        client.post(
            "/api/v1/incidents",
            json={
                "id": "API-INTEL",
                "observed_at": "2026-12-04T10:00:00Z",
                "source": "test",
                "observed_geometry": _incident_polygon(),
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/zones",
            json={
                "zone": {
                    "id": "API-ZONE",
                    "name": "API Village",
                    "category": "village",
                    "criticality": "HIGH",
                    "population_estimate": 500,
                    "source": "test",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [[4.302, 36.699], [4.306, 36.699], [4.306, 36.703], [4.302, 36.703], [4.302, 36.699]]
                        ],
                    },
                }
            },
        ).status_code
        == 201
    )

    temporal = client.post(
        "/api/v1/operations/temporal-tracks/refresh",
        json={
            "incident_id": "API-INTEL",
            "as_of": "2026-12-04T13:00:00Z",
            "detections": [
                {
                    "detection_id": f"API-D{index}",
                    "lat": 36.7 + (index % 4) * 0.0004,
                    "lon": 4.3 + (index // 4) * 0.0004,
                    "acquired_at": f"2026-12-04T{10 + index // 4:02d}:{(index % 4) * 15:02d}:00Z",
                    "frp_mw": 10 + index,
                }
                for index in range(12)
            ],
        },
    )
    assert temporal.status_code == 200, temporal.text
    assert temporal.json()["refreshed"] == 1
    assert client.get("/api/v1/operations/incidents/API-INTEL/temporal-intelligence").status_code == 200

    risk = client.post(
        "/api/v1/risk/assessments",
        json={"bbox": [4.29, 36.69, 4.31, 36.71], "cell_size_m": 500, "max_cells": 2000},
    )
    assert risk.status_code == 200, risk.text
    assessment_id = risk.json()["assessment_id"]
    assert client.get("/api/v1/risk/map", params={"assessment_id": assessment_id}).status_code == 200
    assert client.get("/api/v1/risk/assessments").status_code == 200

    smoke = client.post(
        "/api/v1/operations/incidents/API-INTEL/smoke-assessments",
        json={"wind_speed_kmh": 25, "wind_direction_from_deg": 270, "horizons_minutes": [30, 60]},
    )
    assert smoke.status_code == 200, smoke.text
    assert client.get("/api/v1/air-quality/map").status_code == 200
    smoke_id = smoke.json()["assessment_id"]
    assert client.get(f"/api/v1/operations/smoke-assessments/{smoke_id}").status_code == 200

    recovery = client.post("/api/v1/recovery/incidents/API-INTEL/assess", json={})
    assert recovery.status_code == 200, recovery.text
    assert client.get("/api/v1/recovery/incidents/API-INTEL/burn-severity").status_code == 200

    priority = client.post("/api/v1/command/priorities/evaluate", json={})
    assert priority.status_code == 200, priority.text
    assert client.get("/api/v1/command/priorities/incidents").status_code == 200
    assert client.get("/api/v1/command/priorities/sectors").status_code == 200

    plan = client.post("/api/v1/command/resources/optimize", json={"reserve_fraction": 0.2})
    assert plan.status_code == 200, plan.text
    assert client.get("/api/v1/command/resources/assignments").status_code == 200
    assert client.get("/api/v1/command/resources/unmet-needs").status_code == 200
    simulation = client.post(
        "/api/v1/command/resources/simulate",
        json={"unavailable_resource_ids": ["SYN-FIRE_TRUCK-01"]},
    )
    assert simulation.status_code == 200, simulation.text
    evaluate_id = priority.json()["evaluate_id"]
    review = client.post(
        "/api/v1/command/resources/operator-review",
        json={
            "evaluate_id": evaluate_id,
            "decision": "ACCEPT",
            "operator": "api-user",
            "justification": "API integration test of the advisory review record.",
        },
    )
    assert review.status_code == 200, review.text
    assert client.get("/api/v1/command/priorities/history").status_code == 200
