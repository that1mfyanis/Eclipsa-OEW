"""Stage 2 tests: incident polygon validation and the synthetic polygon fixture."""

import copy
import json
from pathlib import Path

import pytest

from app.modules.incidents.synthetic import build_feature_collection, dumps
from app.modules.incidents.validation import validate_feature_collection, validate_geometry

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "data/raw/geofences_and_uav_depots.json"
FIXTURE = ROOT / "data/synthetic/incident_polygons.geojson"

SQUARE = [[4.10, 36.70], [4.12, 36.70], [4.12, 36.72], [4.10, 36.72], [4.10, 36.70]]


def poly(*rings):
    return {"type": "Polygon", "coordinates": list(rings)}


# ---------------------------------------------------------------- validator
def test_valid_simple_polygon_has_metric_area():
    r = validate_geometry(poly(SQUARE))
    assert r["status"] == "VALID"
    # ~1.79 km (lon) x ~2.22 km (lat) at 36.7N -> about 3.97 km²
    assert 3.8e6 < r["info"]["area_m2"] < 4.1e6
    assert r["info"]["metric_projection_suitable"] is True


def test_open_ring_rejected_not_repaired():
    r = validate_geometry(poly(SQUARE[:-1]))
    assert r["status"] == "INVALID"
    assert any(e.startswith("RING_NOT_CLOSED") for e in r["errors"])


def test_self_intersection_reported_with_unapplied_repair_proposal():
    bowtie = [[4.10, 36.70], [4.12, 36.72], [4.12, 36.70], [4.10, 36.72], [4.10, 36.70]]
    r = validate_geometry(poly(bowtie))
    assert r["status"] == "INVALID"
    assert any(e.startswith("INVALID_TOPOLOGY") for e in r["errors"])
    assert "NOT APPLIED" in r["info"]["repair_proposal"]["method"]


def test_hole_counted_and_area_excluded():
    hole = [[4.105, 36.705], [4.105, 36.710], [4.110, 36.710], [4.110, 36.705], [4.105, 36.705]]
    full = validate_geometry(poly(SQUARE))["info"]["area_m2"]
    r = validate_geometry(poly(SQUARE, hole))
    assert r["status"] == "VALID" and r["info"]["holes"] == 1
    assert r["info"]["area_m2"] < full


def test_multipolygon_components():
    other = [[[x + 0.05, y] for x, y in SQUARE]]
    r = validate_geometry({"type": "MultiPolygon", "coordinates": [[SQUARE], other]})
    assert r["status"] == "VALID" and r["info"]["components"] == 2


@pytest.mark.parametrize("geom,code", [
    (None, "GEOMETRY_MISSING"),
    ({"type": "Polygon", "coordinates": []}, "EMPTY_GEOMETRY"),
    ({"type": "Point", "coordinates": [4.1, 36.7]}, "UNSUPPORTED_TYPE:Point"),
])
def test_missing_empty_and_wrong_type(geom, code):
    r = validate_geometry(geom)
    assert r["status"] == "INVALID" and code in r["errors"]


def test_latlon_swap_detected():
    swapped = [[y, x] for x, y in SQUARE]
    r = validate_geometry(poly(swapped))
    assert r["status"] == "INVALID" and "PROBABLE_LATLON_SWAP" in r["errors"]


def test_non_finite_and_out_of_range():
    bad = copy.deepcopy(SQUARE)
    bad[1] = [float("nan"), 36.7]
    assert validate_geometry(poly(bad))["status"] == "INVALID"
    far = [[x + 200, y] for x, y in SQUARE]
    assert "COORDINATE_OUT_OF_RANGE" in validate_geometry(poly(far))["errors"]


def test_clockwise_exterior_is_warning_only():
    r = validate_geometry(poly(list(reversed(SQUARE))))
    assert r["status"] == "VALID"
    assert any(w.startswith("WINDING_NOT_RFC7946") for w in r["warnings"])


def test_unsupported_crs_and_duplicate_ids():
    feat = {"type": "Feature", "id": "A", "geometry": poly(SQUARE), "properties": {}}
    fc = {"type": "FeatureCollection", "features": [feat, copy.deepcopy(feat)],
          "crs": {"type": "name", "properties": {"name": "EPSG:32631"}}}
    r = validate_feature_collection(fc)
    assert r["status"] == "INVALID"
    assert "UNSUPPORTED_CRS:EPSG:32631" in r["collection_errors"]
    assert "DUPLICATE_ID" in r["features"][1]["errors"]


def test_validator_does_not_mutate_input():
    fc = {"type": "FeatureCollection",
          "features": [{"type": "Feature", "id": "A", "geometry": poly(SQUARE[:-1]), "properties": {}}]}
    before = json.dumps(fc, sort_keys=True)
    validate_feature_collection(fc)
    assert json.dumps(fc, sort_keys=True) == before


# ---------------------------------------------------------------- synthetic fixture
def test_generator_is_deterministic():
    assert dumps(build_feature_collection(ASSETS)) == dumps(build_feature_collection(ASSETS))


def test_committed_fixture_matches_generator():
    assert FIXTURE.read_text(encoding="utf-8") == dumps(build_feature_collection(ASSETS))


def test_fixture_all_valid_and_labelled_synthetic():
    fc = json.loads(FIXTURE.read_text(encoding="utf-8"))
    report = validate_feature_collection(fc)
    assert report["status"] == "VALID"
    assert report["summary"]["features"] >= 15
    for f in fc["features"]:
        p = f["properties"]
        assert p["data_classification"] == "SYNTHETIC" and p["synthetic"] is True
        assert p["design_intent_is_not_a_feasibility_result"] is True
        assert f["id"].startswith("INC-SYN-")


def test_fixture_covers_required_geometry_cases():
    report = validate_feature_collection(json.loads(FIXTURE.read_text(encoding="utf-8")))
    infos = [f["info"] for f in report["features"]]
    assert any(i["type"] == "MultiPolygon" for i in infos)
    assert any(i["holes"] >= 1 for i in infos)
    assert any(i["holes"] >= 3 for i in infos)
    assert any(i["has_concavity"] for i in infos)
    assert any(i["area_m2"] < 450 * 450 for i in infos)  # narrower than one swath
    assert any(i["area_m2"] > 40e6 for i in infos)        # large partial-coverage case


def test_fixture_is_not_a_protected_zone():
    fc = json.loads(FIXTURE.read_text(encoding="utf-8"))
    zone_ids = {z["zone_id"] for z in json.loads(ASSETS.read_text(encoding="utf-8-sig"))["protected_geofences"]}
    assert not zone_ids & {f["id"] for f in fc["features"]}
