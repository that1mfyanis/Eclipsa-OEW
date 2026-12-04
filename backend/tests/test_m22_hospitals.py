"""M22 hospital ingestion and discovery: attribute states are explicit (VERIFIED needs a source and a
time), REAL and SYNTHETIC records never mix, duplicates are flagged not merged, and facility and
emergency-entrance exposure are reported separately."""

import json
from datetime import timedelta

import pytest

from app.modules.medical import synthetic as syn
from app.modules.medical.config import MedicalResponseConfig
from app.modules.medical.contracts import AttrStatus, HospitalExposureStatus as HX, RecordClass
from app.modules.medical.discovery import discover, effective_record, freshness
from app.modules.medical.hospitals import (HospitalDataError, HospitalDatasets, HospitalRegistry, internal_id,
                                           parse_hospital_geojson)
from app.modules.medical.roads import load_network_geojson
from m22_fixtures import MIN, T0, lonlat, synthetic_forecast, view

STEPS = [(30, (-300, -250, 700, 250), (-400, -350, 1100, 350)),
         (60, (-300, -250, 1100, 350), (-500, -400, 2100, 500))]


def fc(features, cls="REAL", source="test-registry"):
    return {"type": "FeatureCollection", "metadata": {"data_classification": cls, "source": source},
            "features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": lonlat(*xy)},
                          "properties": p} for p, xy in features]}


@pytest.fixture(scope="module")
def records():
    cls, recs, rep = parse_hospital_geojson(syn.hospitals_geojson())
    assert cls == RecordClass.SYNTHETIC and rep["parsed"] == 5 and rep["rejected"] == 0
    return {r.hospital_id: r for r in recs}


def test_attribute_states_are_explicit(records):
    w = records["SYN-H-WEST"]
    assert w.emergency_department.status == AttrStatus.VERIFIED and w.emergency_department.value is True
    assert w.emergency_department.source == syn.VERIFIER and w.emergency_department.as_of == T0 - 60 * MIN
    assert w.operational_status.value == "OPERATIONAL" and w.operational_status.status == AttrStatus.VERIFIED
    assert w.capacity_status.status == AttrStatus.NOT_PROVIDED and w.capacity_status.value is None
    assert w.emergency_entrance.status == AttrStatus.VERIFIED and set(w.emergency_entrance.value) == {"lon", "lat"}
    assert w.geometry["type"] == "Polygon" and w.record_classification == RecordClass.SYNTHETIC
    ne = records["SYN-H-NORTHEAST"]
    assert ne.operational_status.status == AttrStatus.NOT_VERIFIED and ne.operational_status.value == "OPERATIONAL"
    assert ne.operational_status.source == syn.SOURCE and ne.operational_status.as_of == T0 - timedelta(days=1)
    s = records["SYN-C-SOUTH"]
    assert s.emergency_department.status == AttrStatus.NOT_PROVIDED
    assert s.facility_type.status == AttrStatus.NOT_VERIFIED and s.ambulance_station.status == AttrStatus.NOT_PROVIDED


def test_verified_claims_need_a_source_and_a_time_and_values_are_checked():
    cls, recs, rep = parse_hospital_geojson(fc([
        ({"hospital_id": "A", "operational_status": {"value": "OPERATIONAL", "status": "VERIFIED"}}, (0, 0)),
        ({"hospital_id": "B", "capacity_status": "HALF"}, (100, 0)),
        ({"hospital_id": "C", "operational_status": {"status": "UNKNOWN"}}, (200, 0)),
        ({"name": "no id"}, (300, 0)),
        ({"hospital_id": "E", "emergency_entrance": {"value": {"lon": 999, "lat": 0}, "status": "NOT_VERIFIED"}},
         (400, 0)),
    ]))
    assert [r.hospital_id for r in recs] == ["C"] and recs[0].operational_status.status == AttrStatus.UNKNOWN
    assert rep["rejected"] == 4
    assert any("OPERATIONAL_STATUS_VERIFIED_WITHOUT_SOURCE_AND_TIME" in e for e in rep["errors"])
    assert any("CAPACITY_STATUS_VALUE_INVALID:HALF" in e for e in rep["errors"])
    assert any("RECORD_ID_MISSING_OR_INVALID" in e for e in rep["errors"])
    assert any("EMERGENCY_ENTRANCE_OUT_OF_RANGE" in e for e in rep["errors"])
    with pytest.raises(HospitalDataError, match="METADATA_DATA_CLASSIFICATION_REQUIRED"):
        parse_hospital_geojson({"type": "FeatureCollection", "features": []})


def test_osm_and_healthsites_tags_stay_not_verified():
    cls, recs, rep = parse_hospital_geojson(fc([
        ({"@id": "node/1", "amenity": "hospital", "name": "X", "emergency": "yes",
          "healthcare:speciality": "trauma;burns", "operational_status": "operational"}, (0, 0)),
        ({"@id": "node/2", "amenity": "pharmacy"}, (500, 0)),
        ({"@id": "node/3", "healthcare": "clinic", "emergency": "no"}, (900, 0)),
    ], source="OpenStreetMap contributors (ODbL)"))
    assert rep["not_a_facility"] == 1 and len(recs) == 2
    h = recs[0] if recs[0].source_record_id == "node/1" else recs[1]
    assert h.hospital_id == internal_id("OpenStreetMap contributors (ODbL)", "node/1")
    assert h.emergency_department.value is True and h.emergency_department.status == AttrStatus.NOT_VERIFIED
    assert h.specialities.value == ["trauma", "burns"] and h.operational_status.value == "OPERATIONAL"
    assert h.operational_status.status == AttrStatus.NOT_VERIFIED and h.capacity_status.status == AttrStatus.NOT_PROVIDED


def test_ingest_is_idempotent_and_duplicates_are_flagged_not_merged():
    reg = HospitalRegistry(RecordClass.REAL)
    feats = [({"hospital_id": "H1", "source_record_id": "r1", "name": "Hopital Central"}, (0, 0)),
             ({"hospital_id": "H2", "source_record_id": "r2", "name": "Clinique"}, (20, 0)),
             ({"hospital_id": "H3", "source_record_id": "r3", "name": "Hôpital  central"}, (150, 0)),
             ({"hospital_id": "H4", "source_record_id": "r4", "name": "Other"}, (2000, 0))]
    _, recs, _ = parse_hospital_geojson(fc(feats))
    assert reg.ingest(recs, dataset_id="d1")["added"] == 4
    rev = reg.revision
    assert reg.ingest(recs, dataset_id="d1") == {"dataset_id": "d1", "added": 0, "updated": 0, "unchanged": 4}
    assert reg.revision == rev
    flags = {r.hospital_id: r.quality_flags for r in reg.records()}
    assert flags["H1"] == ["POSSIBLE_DUPLICATE_OF:H2", "POSSIBLE_DUPLICATE_OF:H3"]   # 20 m; same name 150 m
    assert flags["H4"] == [] and len(reg.records()) == 4                             # flagged, never merged
    _, other, _ = parse_hospital_geojson(fc([({"hospital_id": "H1", "source_record_id": "zzz"}, (0, 0))]))
    with pytest.raises(HospitalDataError, match="HOSPITAL_ID_COLLISION:H1"):
        reg.ingest(other, dataset_id="d2")
    _, syn_recs, _ = parse_hospital_geojson(fc([({"hospital_id": "S1"}, (0, 0))], cls="SYNTHETIC"))
    with pytest.raises(HospitalDataError, match="RECORD_CLASSIFICATION_DOES_NOT_MATCH_REGISTRY"):
        reg.ingest(syn_recs, dataset_id="d3")


def test_real_and_synthetic_registries_stay_apart(tmp_path):
    ds = HospitalDatasets()
    ds.ingest_geojson(syn.hospitals_geojson(), dataset_id="m22-synthetic-facilities")
    p = tmp_path / "real.geojson"
    p.write_text(json.dumps(fc([({"hospital_id": "R1"}, (0, 0))])), encoding="utf-8")
    assert ds.ingest_file(p)["added"] == 1
    assert [r.hospital_id for r in ds.registry(RecordClass.REAL).records()] == ["R1"]
    assert "R1" not in {r.hospital_id for r in ds.registry(RecordClass.SYNTHETIC).records()}
    assert ds.real.records()[0].source == "test-registry"                  # the file's declared source
    assert ds.real.quality_report()["datasets"][0]["dataset_id"] == "real"   # file stem when no dataset_id
    q = ds.synthetic.quality_report()
    assert q["records"] == 5 and q["attribute_status"]["capacity_status"]["NOT_PROVIDED"] == 5
    assert "never means it is operating" in q["note"]


def test_discovery_reports_facility_and_entrance_exposure_separately(records):
    net = load_network_geojson(syn.road_network_geojson())
    cands = discover(list(records.values()), view(synthetic_forecast(STEPS)), net, MedicalResponseConfig(), T0)
    by = {c.hospital.hospital_id: c for c in cands}
    assert [c.distance_to_perimeter_m for c in cands] == sorted(c.distance_to_perimeter_m for c in cands)
    e = by["SYN-HC-EAST"]
    assert e.exposure_status == HX.FORECAST_EXPOSED
    assert e.entrance_exposure.first_forecast_exposure_at == T0 + 30 * MIN       # entrance (700, 40)
    assert e.facility_exposure.first_forecast_exposure_at == T0 + 60 * MIN       # building (750, 100)
    assert e.access_point.kind == "EMERGENCY_ENTRANCE" and e.access_point.node_id is not None
    w = by["SYN-H-WEST"]
    assert w.exposure_status == HX.NOT_EXPOSED_IN_MODELED_FORECAST and w.freshness == "FRESH"
    assert w.access_point.kind == "EMERGENCY_ENTRANCE" and w.access_point.snap_distance_m == pytest.approx(0, abs=1)
    ne = by["SYN-H-NORTHEAST"]
    assert ne.access_point.kind == "FACILITY_LOCATION" and ne.access_point.snap_distance_m == pytest.approx(80, abs=1)
    assert "EMERGENCY_ENTRANCE_NOT_PROVIDED_FACILITY_LOCATION_USED" in ne.access_point.reasons
    assert ne.freshness == "FRESH"                     # record verified 1 h before T0 (other attributes)
    s = by["SYN-C-SOUTH"]
    assert s.freshness == "UNKNOWN" and "FACILITY_STATUS_FRESHNESS_UNKNOWN" in s.reasons
    near = discover(list(records.values()), view(synthetic_forecast(STEPS)), net,
                    MedicalResponseConfig(search_radius_m=5000), T0)
    assert {c.hospital.hospital_id for c in near} == {"SYN-HC-EAST", "SYN-M-NORTH"}
    none = discover(list(records.values()), view(synthetic_forecast(STEPS)), None, MedicalResponseConfig(), T0)
    assert all(c.access_point.node_id is None and "NO_ROAD_NETWORK" in c.access_point.reasons for c in none)


def test_freshness_and_scenario_overrides(records):
    w = records["SYN-H-WEST"]
    assert freshness(w, T0, 86400) == "FRESH" and freshness(w, T0 + timedelta(days=2), 86400) == "STALE"
    closed = effective_record(w, {"SYN-H-WEST": {"operational_status": {
        "value": "CLOSED", "status": AttrStatus.VERIFIED, "source": "scenario-event:EVT-1", "as_of": T0}}})
    assert closed.operational_status.value == "CLOSED" and closed.operational_status.as_of == T0
    assert closed.quality_flags == ["SCENARIO_OVERRIDE:operational_status:scenario-event:EVT-1"]
    assert w.operational_status.value == "OPERATIONAL"                    # the dataset record is not modified
