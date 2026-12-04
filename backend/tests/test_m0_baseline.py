"""Stage 1: the selected M0 baseline (snapshot B) verifies read-only against its manifest and raw files."""

import hashlib
from pathlib import Path

import pytest

from app.modules.baseline.verify_m0 import DEFAULT_BUNDLE, DEFAULT_RAW, load_m0_schemas, parse_utc, verify

pytestmark = pytest.mark.skipif(not (DEFAULT_BUNDLE / "detections.parquet").exists(),
                                reason="baseline B artifacts not present")


def _snapshot(*dirs):
    return {p: hashlib.sha256(p.read_bytes()).hexdigest()
            for d in dirs for p in sorted(Path(d).rglob("*")) if p.is_file()}


def test_baseline_b_all_checks_pass_and_nothing_is_written():
    schemas = load_m0_schemas()        # p2p3/ingestion/contracts.py since the flattened layout
    assert schemas is not None, "M0 contracts not found: the schema checks would be skipped"
    before = _snapshot(DEFAULT_BUNDLE, DEFAULT_RAW)
    report = verify(DEFAULT_BUNDLE, DEFAULT_RAW, schemas)
    after = _snapshot(DEFAULT_BUNDLE, DEFAULT_RAW)
    failed = [c for c in report["checks"] if c["status"] != "PASS"]
    assert report["status"] == "PASS", failed
    assert sum(c["section"] == "schema" for c in report["checks"]) >= 3
    assert before == after


def test_epoch_is_not_shifted_under_m0_1_policy():
    assert parse_utc("1795856247").isoformat() == "2026-11-28T08:57:27+00:00"
    assert parse_utc("2026/11/30 19:13:05").isoformat() == "2026-11-30T19:13:05+00:00"
    assert parse_utc("2026-11-30T18:11:39+01:00").isoformat() == "2026-11-30T17:11:39+00:00"
