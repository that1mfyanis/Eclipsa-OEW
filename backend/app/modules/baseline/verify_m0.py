"""Read-only Stage 1 verification of the selected M0 baseline (snapshot B, schema m0.1).

Checks the bundle in ``data/clean`` (``Desktop/track2_earthwatch/data/clean`` in the
old nested layout, still used when present) against its own manifest and against
the immutable raw files. Never writes into the bundle or
the raw directory; never repairs or regenerates anything.

Run from ``backend/``::

    python -m app.modules.baseline.verify_m0 --report ../docs/stage1_m0_verification.json
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[4]
_LEGACY_BUNDLE = ROOT / "Desktop/track2_earthwatch/data/clean"
DEFAULT_BUNDLE = _LEGACY_BUNDLE if (_LEGACY_BUNDLE / "manifest.json").exists() else ROOT / "data/clean"
DEFAULT_RAW = ROOT / "data/raw"
EXPECTED_MANIFEST_SHA256 = "51f04a4042aed325ac5b2297ab68318b4749648f69f479150508bf08a094c608"
EMPTY_SHA256 = hashlib.sha256(b"").hexdigest()
# Arrow schemas of the M0 exporter: p2p3/ingestion since the flattened layout, the nested path before
M0_CONTRACTS = (ROOT / "p2p3/ingestion/contracts.py",
                ROOT / "Desktop/track2_earthwatch/backend/app/modules/ingestion/contracts.py")


def load_m0_schemas():
    """``SCHEMAS`` of the first M0 contracts file found, or None (the schema checks are then skipped)."""
    import importlib.util
    for path in M0_CONTRACTS:
        if path.exists():
            spec = importlib.util.spec_from_file_location("m0_contracts", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod.SCHEMAS
    return None

FIRMS_COLS = "detection_id latitude longitude acq_time frp_mw confidence satellite daynight".split()
WEATHER_COLS = ("grid_id lat lon timestamp wind_speed_kmh wind_bearing_deg "
                "terrain_slope_deg fuel_dryness_index").split()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Checks:
    def __init__(self):
        self.items: list[dict] = []

    def add(self, section, name, ok, detail=None):
        status = "PASS" if ok is True else ("FAIL" if ok is False else str(ok))
        self.items.append({"section": section, "check": name, "status": status,
                           "detail": detail})
        return ok

    def summary(self):
        return dict(Counter(i["status"] for i in self.items))


def read_csv_rows(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def parse_utc(text: str):
    """Independent re-implementation of the m0.1 timestamp policy (no epoch shift)."""
    s = text.strip()
    if re.fullmatch(r"[+-]?\d+", s):
        return datetime.fromtimestamp(int(s), tz=timezone.utc)
    s = s.replace("/", "-")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def ring_set(rings):
    return {tuple(p) for ring in rings for p in ring}


def verify(bundle: Path, raw_dir: Path, contracts_schemas=None) -> dict:
    c = Checks()
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    c.add("manifest", "manifest sha256 is the recorded baseline",
          sha256(manifest_path) == EXPECTED_MANIFEST_SHA256, sha256(manifest_path))
    c.add("manifest", "schema_version m0.1 / scenario baseline / revision 0",
          (manifest["schema_version"], manifest["scenario_id"], manifest["revision"]) == ("m0.1", "baseline", 0))

    # ---- 1. artifact integrity
    for name, digest in sorted(manifest["output_sha256"].items()):
        p = bundle / name
        c.add("artifacts", name, p.exists() and sha256(p) == digest,
              "missing" if not p.exists() else ("empty ledger" if digest == EMPTY_SHA256 else None))

    # ---- 2. raw inputs
    for key, src in manifest["sources"].items():
        p = raw_dir / src["file"]
        c.add("raw", f"{src['file']} sha256+bytes",
              p.exists() and sha256(p) == src["sha256"] and p.stat().st_size == src["bytes"])

    # ---- 3. reconciliation
    for name, n in manifest["counts"].items():
        c.add("reconciliation", name,
              n["accepted"] + n["rejected"] + n["duplicates_removed"] == n["raw"], n)

    meta_ok = lambda r: (r["scenario_id"] == "baseline" and r["revision"] == 0
                         and r["model_version"] == "m0.1")

    # ---- 4. detections
    det = pq.read_table(bundle / "detections.parquet")
    if contracts_schemas:
        c.add("schema", "detections.parquet == contracts.SCHEMAS['detections']",
              det.schema.equals(contracts_schemas["detections"]))
    c.add("schema", "detections acquired_at is tz=UTC", str(det.schema.field("acquired_at").type) == "timestamp[us, tz=UTC]")
    rows = det.to_pylist()
    raw_firms = read_csv_rows(raw_dir / manifest["sources"]["detections"]["file"])
    c.add("detections", "row count = manifest accepted", len(rows) == manifest["counts"]["detections"]["accepted"], len(rows))
    c.add("detections", "ids unique", len({r["id"] for r in rows}) == len(rows))
    c.add("detections", "lat/lon finite and in range",
          all(math.isfinite(r["lat"]) and -90 <= r["lat"] <= 90 and math.isfinite(r["lon"]) and -180 <= r["lon"] <= 180 for r in rows))
    raw_ok = prov_ok = time_ok = lat_ok = 0
    epoch_rows = 0
    for r in rows:
        src = raw_firms[r["provenance"]["row"] - 1]
        raw_ok += r["raw"] == {k: src[k] for k in FIRMS_COLS}
        prov_ok += r["provenance"]["file"] == manifest["sources"]["detections"]["file"] and r["provenance"]["collection"] == "detections"
        time_ok += r["acquired_at"] == parse_utc(src["acq_time"])
        epoch_rows += bool(re.fullmatch(r"\d+", src["acq_time"].strip()))
        lat_ok += r["lat"] == float(src["latitude"]) and r["lon"] == float(src["longitude"])
    n = len(rows)
    c.add("detections", "raw struct equals source CSV row (via provenance.row)", raw_ok == n, f"{raw_ok}/{n}")
    c.add("detections", "provenance file/collection", prov_ok == n)
    c.add("detections", "acquired_at = independent UTC parse of raw (epoch NOT shifted)", time_ok == n,
          f"{time_ok}/{n}; epoch rows {epoch_rows}")
    c.add("detections", "lat/lon unchanged from raw", lat_ok == n)
    frp = [r["frp_mw"] for r in rows]
    c.add("detections", "no negative or non-finite FRP; nulls not zero-filled",
          all(v is None or (math.isfinite(v) and v >= 0) for v in frp), f"null FRP {sum(v is None for v in frp)}")
    neg_raw = sum(1 for r in rows if r["raw"]["frp_mw"].strip() and float(r["raw"]["frp_mw"]) < 0)
    c.add("detections", "negative raw FRP -> null (not 0)",
          all(r["frp_mw"] is None for r in rows if r["raw"]["frp_mw"].strip() and float(r["raw"]["frp_mw"]) < 0), neg_raw)
    c.add("detections", "confidence_level in {low,nominal,high,null}",
          {r["confidence_level"] for r in rows} <= {None, "low", "nominal", "high"})
    c.add("detections", "sensor in {MODIS,VIIRS,null}", {r["sensor"] for r in rows} <= {None, "MODIS", "VIIRS"})
    c.add("detections", "daynight in {D,N,null}", {r["daynight"] for r in rows} <= {None, "D", "N"})
    c.add("detections", "scan_m/track_m all null (not measured)", all(r["scan_m"] is None and r["track_m"] is None for r in rows))
    c.add("detections", "synthetic all false", not any(r["synthetic"] for r in rows))
    c.add("detections", "metadata scenario/revision/model_version", all(meta_ok(r) for r in rows))
    # sensor/confidence compatibility recount
    mism = unk = 0
    for r in rows:
        conf = r["raw"]["confidence"].strip()
        if not conf:
            continue
        numeric = re.fullmatch(r"[+-]?\d+(\.\d+)?", conf) is not None
        categorical = conf.lower() in {"l", "n", "h", "low", "nominal", "high"}
        if r["sensor"] is None and (numeric or categorical):
            unk += 1
        elif (r["sensor"] == "MODIS" and categorical) or (r["sensor"] == "VIIRS" and numeric):
            mism += 1
    flags = Counter(f for r in rows for f in r["quality_flags"])
    c.add("detections", "confidence_sensor_mismatch recount = flags",
          mism == flags["confidence_sensor_mismatch"], {"recount": mism, "flags": flags["confidence_sensor_mismatch"]})
    c.add("detections", "confidence_sensor_unknown recount = flags",
          unk == flags["confidence_sensor_unknown"], {"recount": unk, "flags": flags["confidence_sensor_unknown"]})
    c.add("detections", "flag counts = quality_report accepted_quality_flags",
          dict(flags) == json.loads((bundle / "quality_report.json").read_text(encoding="utf-8"))["accepted_quality_flags"]["detections"])

    # ---- 5. events + geometries
    raw_events = json.loads((raw_dir / manifest["sources"]["events"]["file"]).read_text(encoding="utf-8-sig"))["events"]
    raw_by_id = {e["id"]: e for e in raw_events}
    ev = pq.read_table(bundle / "events.parquet")
    if contracts_schemas:
        c.add("schema", "events.parquet == contracts.SCHEMAS['events']", ev.schema.equals(contracts_schemas["events"]))
    ev_rows = ev.to_pylist()
    c.add("events", "row count / unique ids", len(ev_rows) == len({e["id"] for e in ev_rows}) == 5000)
    c.add("events", "categories preserved in order",
          all(e["categories"] == [{"id": x["id"], "title": x["title"]} for x in raw_by_id[e["id"]]["categories"]] for e in ev_rows))
    c.add("events", "sources/closed absent -> null", all(e["sources"] is None and e["closed"] is None for e in ev_rows))
    gj = json.loads((bundle / "event_geometries.geojson").read_text(encoding="utf-8"))
    feats = gj["features"]
    c.add("event_geometries", "FeatureCollection with 5000 features", gj["type"] == "FeatureCollection" and len(feats) == 5000)
    same_coords = valid = time_ok = 0
    for f in feats:
        p = f["properties"]
        rg = raw_by_id[p["event_id"]]["geometry"][p["geometry_index"]]
        g = f["geometry"]
        if g["type"] == "Point":
            same_coords += g["coordinates"] == rg["coordinates"]
        else:
            same_coords += ring_set(g["coordinates"]) == ring_set(rg["coordinates"])
        valid += shape(g).is_valid
        time_ok += parse_utc(p["valid_at"]) == parse_utc(rg["date"])
    c.add("event_geometries", "coordinates identical to raw [lon,lat] (NOT swapped)", same_coords == len(feats), f"{same_coords}/{len(feats)}")
    c.add("event_geometries", "all geometries valid", valid == len(feats))
    c.add("event_geometries", "valid_at = raw geometry date in UTC", time_ok == len(feats))
    c.add("event_geometries", "types", True, dict(Counter(f["geometry"]["type"] for f in feats)))

    # ---- 6. weather
    wt = pq.read_table(bundle / "weather.parquet")
    if contracts_schemas:
        c.add("schema", "weather.parquet == contracts.SCHEMAS['weather']", wt.schema.equals(contracts_schemas["weather"]))
    w = wt.to_pylist()
    raw_w = read_csv_rows(raw_dir / manifest["sources"]["weather"]["file"])
    c.add("weather", "row count = manifest accepted", len(w) == manifest["counts"]["weather"]["accepted"], len(w))
    c.add("weather", "(grid_id, valid_at) unique", len({(r["grid_id"], r["valid_at"]) for r in w}) == len(w))
    c.add("weather", "raw struct equals source row", all(r["raw"] == {k: raw_w[r["provenance"]["row"] - 1][k] for k in WEATHER_COLS} for r in w))
    c.add("weather", "valid_at = independent UTC parse (no shift)", all(r["valid_at"] == parse_utc(r["raw"]["timestamp"]) for r in w))
    c.add("weather", "wind_from_deg in [0,360) and = raw bearing mod 360 (FROM convention)",
          all(0 <= r["wind_from_deg"] < 360 and r["wind_from_deg"] == float(r["raw"]["wind_bearing_deg"]) % 360 for r in w))
    c.add("weather", "speed >= 0, slope [0,90], dryness [0,1]",
          all(r["wind_speed_kmh"] >= 0 and (r["slope_deg"] is None or 0 <= r["slope_deg"] <= 90)
              and (r["dryness"] is None or 0 <= r["dryness"] <= 1) for r in w))
    c.add("weather", "unknown fields null (gust, altitude, aspect, fuel_class, forecast_provenance)",
          all(r[k] is None for r in w for k in ("gust_kmh", "altitude_m", "aspect_deg", "fuel_class", "forecast_provenance")))
    c.add("weather", "metadata scenario/revision/model_version", all(meta_ok(r) for r in w))
    dups = [json.loads(line) for line in (bundle / "quarantine/weather_duplicates.jsonl").read_text(encoding="utf-8").splitlines()]
    kept = {(r["grid_id"], r["valid_at"]): r["provenance"]["row"] for r in w}
    first_kept = sum(
        d["reason"] == "duplicate_key"
        and kept.get((d["key"][0], parse_utc(d["key"][1]))) == d["first_row"]
        and {k: raw_w[d["first_row"] - 1][k] for k in WEATHER_COLS} == d["first_raw"]
        for d in dups)
    c.add("weather", "duplicate-key ledger: kept row is the first source row for every key",
          len(dups) == manifest["counts"]["weather"]["duplicates_removed"] and first_kept == len(dups),
          f"{first_kept}/{len(dups)}")
    c.add("weather", "duplicate-key rows: every dropped row is an epoch timestamp",
          all(re.fullmatch(r"\d+", d["raw"]["timestamp"]) for d in dups), sum(bool(re.fullmatch(r"\d+", d["raw"]["timestamp"])) for d in dups))

    # ---- 7. zones and depots
    assets = json.loads((raw_dir / manifest["sources"]["assets"]["file"]).read_text(encoding="utf-8-sig"))
    zones = json.loads((bundle / "zones.geojson").read_text(encoding="utf-8"))
    rz = {z["zone_id"]: z for z in assets["protected_geofences"]}
    c.add("zones", "4 features, ids match", sorted(f["id"] for f in zones["features"]) == sorted(rz))
    c.add("zones", "vertices = raw [lat,lon] swapped exactly once to [lon,lat]",
          all(ring_set(f["geometry"]["coordinates"]) == {(lon, lat) for lat, lon in rz[f["id"]]["polygon"]} for f in zones["features"]))
    c.add("zones", "all polygons valid", all(shape(f["geometry"]).is_valid for f in zones["features"]))
    c.add("zones", "population_estimate null", all(f["properties"].get("population_estimate") is None for f in zones["features"]))
    depots = json.loads((bundle / "depots.json").read_text(encoding="utf-8"))
    rd = {d["depot_id"]: d for d in assets["uav_depots"]}
    prof = ["lat", "lon", "uav_model", "max_battery_min", "cruise_airspeed_kmh", "sensor_swath_m",
            "max_safe_wind_kmh", "mandatory_rtb_reserve_pct"]
    c.add("depots", "2 depots, profile fields equal raw", len(depots) == 2 and all(
        all(d[k] == rd[d["id"]][k] for k in prof) for d in depots))
    c.add("depots", "available / battery_pct / gust_limit_kmh null (no invented state)",
          all(d["available"] is None and d["battery_pct"] is None and d["gust_limit_kmh"] is None for d in depots))

    # ---- 8. quarantine
    for name, expected in [("detections_rejected", manifest["counts"]["detections"]["rejected"]),
                           ("detections_duplicates", manifest["counts"]["detections"]["duplicates_removed"]),
                           ("weather_duplicates", manifest["counts"]["weather"]["duplicates_removed"])]:
        lines = (bundle / f"quarantine/{name}.jsonl").read_text(encoding="utf-8").splitlines()
        c.add("quarantine", f"{name}.jsonl has {expected} entries", len(lines) == expected, len(lines))

    return {
        "verifier": "app.modules.baseline.verify_m0",
        "baseline": {"bundle": str(bundle.relative_to(ROOT)).replace("\\", "/"),
                     "manifest_sha256": sha256(manifest_path), "schema_version": manifest["schema_version"]},
        "summary": c.summary(),
        "status": "PASS" if all(i["status"] == "PASS" for i in c.items) else "FAIL",
        "checks": c.items,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Verify the selected M0 baseline (read-only)")
    ap.add_argument("--bundle", type=Path, default=DEFAULT_BUNDLE)
    ap.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--report", type=Path, default=None)
    args = ap.parse_args(argv)
    schemas = None
    try:  # compare against the M0 exporter's Arrow schemas
        schemas = load_m0_schemas()
    except Exception as exc:  # pragma: no cover
        print(f"contracts not importable: {exc}")
    if schemas is None:
        print("WARNING: M0 contracts not found; the schema checks are skipped")
    report = verify(args.bundle, args.raw, schemas)
    text = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    if args.report:
        args.report.write_text(text, encoding="utf-8", newline="\n")
    for i in report["checks"]:
        if i["status"] != "PASS":
            print(i)
    print(report["summary"], report["status"])
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
