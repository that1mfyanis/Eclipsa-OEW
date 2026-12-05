"""Audit 4A: the M0 baseline B is served read-only, as M0 stored it (unknown values stay null)."""

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.baseline.loader import Baseline
from app.modules.baseline.verify_m0 import DEFAULT_BUNDLE

pytestmark = pytest.mark.skipif(not (DEFAULT_BUNDLE / "detections.parquet").exists(),
                                reason="baseline B artifacts not present")

client = TestClient(app)
TIZI_BOX = (3.805, 36.465, 4.505, 36.965)       # W,S,E,N around the cockpit's default view


def _bbox(box):
    return ",".join(str(v) for v in box)


def _rows():
    return pq.read_table(DEFAULT_BUNDLE / "detections.parquet").to_pylist()


def _ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def test_status_reports_source_update_time_and_processing_counts():
    j = client.get("/api/v1/baseline").json()
    manifest = json.loads((DEFAULT_BUNDLE / "manifest.json").read_text(encoding="utf-8"))
    assert j["status"] == "LOADED" and j["manifest_verified"] is True
    assert j["artifacts"] == {"checked": len(manifest["output_sha256"]), "missing": [], "mismatched": []}
    assert j["as_of"] == manifest["as_of"] and j["generated_at"] == manifest["generated_at"]
    assert j["revision_id"] == "baseline:0" and j["schema_version"] == "m0.1"
    assert j["sources"]["detections"]["file"] == "firms_thermal_detections_15000.csv"
    assert j["counts"]["detections"] == {"raw": 15205, "accepted": 15000, "duplicates_removed": 200, "rejected": 5}
    assert j["quarantine"]["detections"] == {"duplicates": 200, "rejected": 5}
    assert j["quarantine"]["weather"] == {"duplicates": 227, "rejected": 0}
    assert j["aoi_bbox"] == manifest["config"]["aoi_bbox"]
    assert j["accepted_quality_flags"]["detections"]["outside_aoi_bbox"] == 804


def test_detections_default_page_is_newest_first_without_raw():
    j = client.get("/api/v1/baseline/detections").json()
    assert j["total"] == 15000 and j["limit"] == 200 and len(j["items"]) == 200
    times = [_ts(d["acquired_at"]) for d in j["items"]]
    assert times == sorted(times, reverse=True)
    assert all("raw" not in d for d in j["items"])
    assert j["source"]["file"] == "firms_thermal_detections_15000.csv"
    assert j["as_of"] == "2026-12-01T23:00:00Z" and j["revision_id"] == "baseline:0"


def test_bbox_and_time_filters_match_the_stored_rows():
    w, s, e, n = TIZI_BOX
    t0, t1 = datetime(2026, 11, 29, tzinfo=timezone.utc), datetime(2026, 11, 30, 12, tzinfo=timezone.utc)
    expected = sorted((r for r in _rows() if w <= r["lon"] <= e and s <= r["lat"] <= n
                       and t0 <= r["acquired_at"] <= t1), key=lambda r: r["id"])
    expected.sort(key=lambda r: r["acquired_at"], reverse=True)
    j = client.get("/api/v1/baseline/detections", params={
        "bbox": _bbox(TIZI_BOX), "start": "2026-11-29T00:00:00Z", "end": "2026-11-30T12:00:00Z",
        "limit": 1000}).json()
    assert j["total"] == len(expected) > 0
    assert [d["id"] for d in j["items"]] == [r["id"] for r in expected[:1000]]
    assert _ts(j["time_range"]["end"]) == expected[0]["acquired_at"]
    assert _ts(j["time_range"]["start"]) == expected[-1]["acquired_at"]
    assert j["filters"]["bbox"] == list(TIZI_BOX)


def test_naive_times_are_read_as_utc():
    a = client.get("/api/v1/baseline/detections", params={"start": "2026-11-30T00:00:00"}).json()
    b = client.get("/api/v1/baseline/detections", params={"start": "2026-11-30T00:00:00Z"}).json()
    assert a["total"] == b["total"] > 0


def test_pages_do_not_overlap_and_keep_the_total():
    p = {"bbox": _bbox(TIZI_BOX), "limit": 50}
    first = client.get("/api/v1/baseline/detections", params={**p, "offset": 0}).json()
    second = client.get("/api/v1/baseline/detections", params={**p, "offset": 50}).json()
    both = client.get("/api/v1/baseline/detections", params={**p, "limit": 100}).json()
    assert first["total"] == second["total"] == both["total"]
    assert [d["id"] for d in first["items"] + second["items"]] == [d["id"] for d in both["items"]]


def test_unknown_values_stay_null_and_flags_are_kept():
    stored = {r["id"]: r for r in _rows()}
    unknown_frp = [i for i, r in stored.items() if r["frp_mw"] is None]
    assert len(unknown_frp) == 235
    for det_id in unknown_frp[:20]:
        d = client.get(f"/api/v1/baseline/detections/{det_id}").json()["detection"]
        assert d["frp_mw"] is None
        assert d["quality_flags"] == stored[det_id]["quality_flags"]
        assert {"missing_frp", "negative_frp"} & set(d["quality_flags"])
    no_conf = next(i for i, r in stored.items() if r["confidence_level"] is None)
    assert client.get(f"/api/v1/baseline/detections/{no_conf}").json()["detection"]["confidence_level"] is None


def test_detail_returns_the_source_row_and_its_provenance():
    det = client.get("/api/v1/baseline/detections", params={"limit": 1}).json()["items"][0]
    d = client.get(f"/api/v1/baseline/detections/{det['id']}").json()["detection"]
    assert d["raw"]["detection_id"] == det["id"]
    assert d["provenance"]["file"] == "firms_thermal_detections_15000.csv" and d["provenance"]["row"] >= 1
    r = client.get("/api/v1/baseline/detections/NOT-A-DETECTION")
    assert r.status_code == 404 and r.json()["code"] == "DETECTION_NOT_FOUND"


@pytest.mark.parametrize("bad", ["1,2,3", "a,b,c,d", "10,0,5,1", "0,95,1,96", "nan,0,1,1"])
def test_invalid_bbox_is_rejected(bad):
    r = client.get("/api/v1/baseline/detections", params={"bbox": bad})
    assert r.status_code == 422 and r.json()["code"] == "INVALID_BBOX"


def test_reversed_time_range_is_rejected():
    r = client.get("/api/v1/baseline/detections",
                   params={"start": "2026-11-30T00:00:00Z", "end": "2026-11-29T00:00:00Z"})
    assert r.status_code == 422 and r.json()["code"] == "INVALID_TIME_RANGE"


def test_quarantine_records_carry_their_reasons():
    rej = client.get("/api/v1/baseline/quarantine/detections").json()
    assert rej["kind"] == "rejected" and rej["total"] == 5
    assert all(rec["reasons"] for rec in rej["items"])
    dup = client.get("/api/v1/baseline/quarantine/detections", params={"kind": "duplicates"}).json()
    assert dup["total"] == 200 and all(rec["reason"] for rec in dup["items"][:100])
    assert client.get("/api/v1/baseline/quarantine/detections", params={"kind": "other"}).status_code == 422
    r = client.get("/api/v1/baseline/quarantine/not-a-collection")
    assert r.status_code == 404 and r.json()["code"] == "UNKNOWN_COLLECTION"


def test_events_keep_geometry_and_null_sources():
    j = client.get("/api/v1/baseline/events", params={"limit": 5}).json()
    assert j["total"] == 5000
    for ev in j["items"]:
        assert ev["geometries"] and ev["geometries"][0]["geometry"]["type"] in ("Point", "Polygon")
        assert ev["sources"] is None
    fires = client.get("/api/v1/baseline/events", params={"category": "wildfires", "limit": 1000}).json()
    assert fires["total"] == 1288
    assert all(any(c["id"] == "wildfires" for c in ev["categories"]) for ev in fires["items"])


def test_event_bbox_filter_keeps_only_events_that_touch_the_box():
    j = client.get("/api/v1/baseline/events", params={"bbox": _bbox(TIZI_BOX), "limit": 1000}).json()
    w, s, e, n = TIZI_BOX
    for ev in j["items"]:
        pts = []
        for g in ev["geometries"]:
            c = g["geometry"]["coordinates"]
            pts += [c] if g["geometry"]["type"] == "Point" else [p for ring in c for p in ring]
        assert min(p[0] for p in pts) <= e and max(p[0] for p in pts) >= w
        assert min(p[1] for p in pts) <= n and max(p[1] for p in pts) >= s


def test_quality_report_is_served_as_stored():
    j = client.get("/api/v1/baseline/quality").json()
    stored = json.loads((DEFAULT_BUNDLE / "quality_report.json").read_text(encoding="utf-8"))
    assert j["report"] == stored and j["artifact"] == "quality_report.json"


def test_endpoints_write_nothing():
    def snap():
        return {p: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(Path(DEFAULT_BUNDLE).rglob("*")) if p.is_file()}
    before = snap()
    for url in ("/api/v1/baseline", "/api/v1/baseline/quality", "/api/v1/baseline/detections",
                "/api/v1/baseline/events", "/api/v1/baseline/quarantine/weather?kind=duplicates"):
        assert client.get(url).status_code == 200
    assert snap() == before


def test_a_changed_artifact_is_reported(tmp_path):
    copy = tmp_path / "clean"
    shutil.copytree(DEFAULT_BUNDLE, copy)
    with open(copy / "detections.csv", "ab") as fh:
        fh.write(b"\n")
    (copy / "zones.geojson").unlink()
    check = Baseline(copy).artifact_check
    assert check["mismatched"] == ["detections.csv"] and check["missing"] == ["zones.geojson"]
