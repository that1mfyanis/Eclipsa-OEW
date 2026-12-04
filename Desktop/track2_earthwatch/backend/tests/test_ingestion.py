import csv
import hashlib
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pyarrow as pa
import pyarrow.parquet as pq
from shapely.geometry import shape

from backend.app.modules.ingestion import normalize as n
from backend.app.modules.ingestion.contracts import DEFAULT_BBOX, FILES, FIRMS, WEATHER, SCHEMAS
from backend.app.modules.ingestion.export import run
from backend.app.modules.ingestion.pipeline import clean_batch


ROOT = Path(__file__).resolve().parents[2]
DT = "2026-11-28T12:00:00Z"
D = dict(zip(FIRMS, ["a", "36", "4", DT, "0", "H", "Suomi-NPP", "n"], strict=True))
W = dict(zip(WEATHER, ["g", "36", "4", DT, "10", "360", "0", "0"], strict=True))
G = dict(type="Point", coordinates=[4, 36], date=DT)
E = dict(id="e", title="Event", categories=[dict(id="1", title="One"),
                                         dict(id="2", title="Two")], geometry=[G])
RING = [[36, 4], [37, 4], [37, 5], [36, 5], [36, 4]]
Z = dict(zone_id="z", name="Zone", category="Forest", priority="HIGH", polygon=RING)
A = dict(depot_id="d", name="Base", lat=36, lon=4, uav_model="Example", max_battery_min=55,
         cruise_airspeed_kmh=65, sensor_swath_m=450, max_safe_wind_kmh=42,
         mandatory_rtb_reserve_pct=20)


def detect(r):
    return n.detection(r, DEFAULT_BBOX)


def fixture(folder, detections=(D,), events=(E,), weather=(W,), zones=(Z,), depots=(A,)):
    folder.mkdir(parents=True, exist_ok=True)
    for key, fields, rows in [("detections", FIRMS, detections), ("weather", WEATHER, weather)]:
        with (folder / FILES[key]).open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fields)
            writer.writeheader()
            writer.writerows(rows)
    (folder / FILES["events"]).write_text(json.dumps(dict(title="Test", events=events)), "utf-8")
    (folder / FILES["assets"]).write_text(json.dumps(dict(protected_geofences=zones,
                                                         uav_depots=depots)), "utf-8")


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class FieldTests(unittest.TestCase):
    def test_utc_formats(self):
        dt = n.timestamp(DT)
        self.assertEqual(n.iso(dt), DT)
        for value in [int(dt.timestamp()), str(int(dt.timestamp())), "2026/11/28 12:00:00",
                      "2026-11-28 12:00", "2026-11-28T13:00:00+01:00"]:
            with self.subTest(value=value):
                self.assertEqual(n.timestamp(value), dt)
        self.assertEqual(n.iso(n.timestamp("1970-01-01T00:00:00.123456Z")),
                         "1970-01-01T00:00:00.123456Z")
        for value in ("BAD_TS", None, "2026-02-31 10:00", "2026-01-01", "1e20",
                      "1795856247000", "2026-11-28T00:00:00+00:91"):
            self.assertIsNone(n.timestamp(value))

    def test_frp_and_raw_preservation(self):
        for raw, flag in [("", "missing_frp"), ("-1", "negative_frp"), ("NaN", "invalid_frp"),
                          ("Infinity", "invalid_frp"), ("bad", "invalid_frp")]:
            out = detect(dict(D, frp_mw=raw))
            self.assertFalse(out.errors)
            self.assertIsNone(out.record["frp_mw"])
            self.assertIn(flag, out.issues)
            self.assertEqual(out.record["raw"]["frp_mw"], raw)
        r = detect(D).record
        self.assertEqual(r["frp_mw"], 0)
        self.assertEqual(r["daynight"], "N")
        self.assertEqual(r["satellite"], "VIIRS_SNPP")
        self.assertIsNone(r["scan_m"])
        self.assertIsNone(r["track_m"])

    def test_confidence_by_sensor(self):
        for raw, expected in [(0, "low"), (29, "low"), (30, "nominal"),
                              (79, "nominal"), (80, "high"), (100, "high")]:
            self.assertEqual(n.confidence(str(raw), "MODIS", set()), expected)
        for raw in ("l", "LOW", "N", "nominal", "h", " high "):
            self.assertEqual(n.confidence(raw, "VIIRS", set()), n.LEVELS[raw.strip().lower()])
        for raw, sensor, flag in [("n", "MODIS", "confidence_sensor_mismatch"),
                                  ("55", "VIIRS", "confidence_sensor_mismatch"),
                                  ("55", None, "confidence_sensor_unknown"),
                                  ("", "VIIRS", "missing_confidence"),
                                  ("101", "MODIS", "invalid_confidence")]:
            issues = set()
            self.assertIsNone(n.confidence(raw, sensor, issues))
            self.assertEqual(issues, {flag})
        out = detect(dict(D, satellite="mystery", daynight="dusk"))
        self.assertIsNone(out.record["sensor"])
        self.assertIsNone(out.record["satellite"])
        self.assertIsNone(out.record["daynight"])

    def test_coordinates_id_and_aoi(self):
        for lat, lon in [("NaN", "0"), ("91", "3"), ("5", "-181"), ("", "4")]:
            self.assertIn("invalid_coordinates", detect(dict(D, latitude=lat, longitude=lon)).errors)
        outside = detect(dict(D, latitude="90", longitude="-180"))
        self.assertFalse(outside.errors)
        self.assertIn("outside_aoi_bbox", outside.issues)
        self.assertIn("missing_id", detect(dict(D, detection_id=" ")).errors)

    def test_weather_ranges_and_bearing(self):
        for field, values in {"wind_bearing_deg": ["-1", "361", ""], "wind_speed_kmh": ["-1", "inf"],
                              "terrain_slope_deg": ["91"], "fuel_dryness_index": ["1.1"]}.items():
            for value in values:
                self.assertIn(f"invalid_{field}", n.weather(dict(W, **{field: value}),
                                                           DEFAULT_BBOX, "from").errors)
        for bearing, conv, expected in [("360", "from", 0), ("270", "to", 90)]:
            r = n.weather(dict(W, wind_bearing_deg=bearing, terrain_slope_deg=""), DEFAULT_BBOX, conv)
            self.assertFalse(r.errors)
            self.assertEqual(r.record["wind_from_deg"], expected)
            self.assertIsNone(r.record["slope_deg"])
            self.assertEqual(r.record["dryness"], 0)

    def test_geometry_order_and_topology(self):
        xy = [[lon, lat] for lat, lon in RING]
        for poly in [n.zone(Z).record["geometry"], n.geometry("Polygon", [xy])]:
            self.assertEqual(shape(poly).bounds, (4, 36, 5, 37))
            self.assertTrue(shape(poly).exterior.is_ccw)
        hole = [[4.1, 36.1], [4.1, 36.5], [4.5, 36.5], [4.1, 36.1]]
        poly = shape(n.geometry("Polygon", [xy, hole]))
        self.assertTrue(poly.is_valid)
        self.assertEqual(len(poly.interiors), 1)
        for ring in [xy[:-1], [xy[i] for i in (0, 2, 1, 3, 0)], [[2, 95]]*4, []]:
            with self.assertRaises(ValueError):
                n.geometry("Polygon", [ring])
        self.assertTrue(n.depot(dict(A, mandatory_rtb_reserve_pct=101), DEFAULT_BBOX).errors)
        self.assertIsNone(n.depot(A, DEFAULT_BBOX).record["battery_pct"])

    def test_exact_and_conflicting_ids(self):
        bad = dict(D, detection_id="bad", acq_time="?")
        rows = [bad, bad, D, dict(D, frp_mw="10"), D, dict(D, detection_id="other")]
        b = clean_batch("detections", rows, FILES["detections"], detect)
        self.assertEqual(b.counts(), dict(raw=6, accepted=2, rejected=1, duplicates_removed=3))
        self.assertEqual(b.raw_issues["invalid_timestamp"], 2)
        self.assertEqual([r["id"] for r in b.records], ["a", "other"])
        self.assertEqual(b.records[0]["frp_mw"], 0)
        conflict = b.duplicates[1]
        self.assertEqual((conflict["first_row"], conflict["provenance"]["row"]), (3, 4))
        self.assertEqual((conflict["first_raw"], conflict["raw"]), (D, rows[3]))


class BundleTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "data/raw"
        self.dst = self.root / "out"

    def test_nested_reconciliation_and_conflict_ledger(self):
        bad = dict(G, date="?", coordinates=[300, 36])
        multi = dict(E, geometry=[bad, G, dict(G, date="2026-11-29 19:00")])
        fixture(self.src, events=[multi, multi, dict(E, id="bad", geometry=[bad])],
                weather=[W, dict(W, timestamp="2026/11/28 12:00", terrain_slope_deg="4")])
        m = run(self.root, self.dst)
        self.assertEqual(m["counts"]["event_geometries"], dict(raw=7, accepted=2, rejected=2,
                                                               duplicates_removed=3))
        geom = load(self.dst / "event_geometries.geojson")["features"]
        self.assertEqual([f["properties"]["geometry_index"] for f in geom], [1, 2])
        self.assertEqual(geom[0]["geometry"]["coordinates"], [4, 36])
        event = pq.read_table(self.dst / "events.parquet").to_pylist()[0]
        self.assertEqual(event["categories"], E["categories"])
        self.assertIsNone(event["sources"])
        self.assertIsNone(event["closed"])
        bad_item = load(self.dst / "quarantine/event_geometries_rejected.jsonl")
        self.assertEqual(set(bad_item["reasons"]), {"invalid_geometry_date", "invalid_coordinates"})
        self.assertEqual(bad_item["raw"], bad)
        conflict = load(self.dst / "quarantine/weather_duplicates.jsonl")
        self.assertEqual(conflict["first_raw"]["terrain_slope_deg"], "0")
        row = pq.read_table(self.dst / "weather.parquet").to_pylist()[0]
        self.assertEqual(row["slope_deg"], 0)
        self.assertCountEqual(row["quality_flags"], ["duplicate_key", "slope_varies_at_location"])

    def test_invalid_inputs_and_ambiguous_discovery_preserve_output(self):
        fixture(self.src)
        run(self.src, self.dst)
        before = digest(self.dst / "manifest.json")
        raw_event = self.src / FILES["events"]
        (self.root / raw_event.name).write_bytes(raw_event.read_bytes())
        with self.assertRaisesRegex(ValueError, "exactly one"):
            run(self.root, self.dst)
        with self.assertRaisesRegex(ValueError, "separate from raw"):
            run(self.src, self.src)
        raw_event.write_text('{"events":{}}', "utf-8")
        with self.assertRaisesRegex(ValueError, "array"):
            run(self.src, self.dst)
        self.assertEqual(before, digest(self.dst / "manifest.json"))

    def test_empty_typed_exports(self):
        fixture(self.src, [], [], [], [], [])
        m = run(self.root, self.dst)
        self.assertIsNone(m["as_of"])
        for key, schema in SCHEMAS.items():
            table = pq.read_table(self.dst / f"{key}.parquet")
            self.assertEqual(table.num_rows, 0)
            self.assertEqual(table.schema, schema)
            if key in {"detections", "weather"}:
                with (self.dst / f"{key}.csv").open(encoding="utf-8", newline="") as f:
                    self.assertEqual(list(csv.reader(f)), [schema.names])

    def test_malformed_rows_and_asset_quarantine(self):
        fixture(self.src, events=[None], zones=[dict(Z, polygon=RING[:-1])],
                depots=[dict(A, lat=300), dict(A, sensor_swath_m=0)])
        with (self.src / FILES["detections"]).open("a", newline="") as stream:
            csv.writer(stream).writerows([["short"], [*D.values(), "surplus"]])
        m = run(self.root, self.dst)
        for key, count in [("detections", 2), ("events", 1), ("zones", 1), ("depots", 2)]:
            self.assertEqual(m["counts"][key]["rejected"], count)
        broken = [json.loads(line) for line in
                  (self.dst / "quarantine/detections_rejected.jsonl").read_bytes().splitlines()]
        self.assertEqual(broken[1]["raw"]["extra_csv_fields"], ["surplus"])
        self.assertTrue(all(r["reasons"] == ["csv_field_count"] for r in broken))

    def test_does_not_overwrite_unrelated_output(self):
        fixture(self.src)
        self.dst.mkdir()
        unrelated = self.dst / "field-notes.txt"
        unrelated.write_text("keep", "utf-8")
        with self.assertRaisesRegex(ValueError, "without an M0 manifest"):
            run(self.src, self.dst)
        self.assertEqual(unrelated.read_text("utf-8"), "keep")

    def test_changed_config_and_failed_publish(self):
        fixture(self.src)
        run(self.src, self.dst)
        prior = digest(self.dst / "manifest.json")
        orig = Path.rename

        def fail_stage(path, target):
            if path.name == "bundle":
                raise OSError("simulated publication failure")
            return orig(path, target)

        with patch.object(Path, "rename", fail_stage), self.assertRaises(OSError):
            run(self.src, self.dst, convention="to")
        self.assertEqual(digest(self.dst / "manifest.json"), prior)
        run(self.src, self.dst, convention="to")
        winds = pq.read_table(self.dst / "weather.parquet")
        self.assertEqual(winds["wind_from_deg"].to_pylist(), [180.0])
        self.assertNotEqual(digest(self.dst / "manifest.json"), prior)

    def test_supplied_files_end_to_end_via_cli(self):
        def source_path(name):
            return ROOT / name if (ROOT / name).is_file() else ROOT / "data/raw" / name

        before = {k: digest(source_path(v)) for k, v in FILES.items()}
        cmd = [sys.executable, "-m", "app.modules.ingestion", "--input", str(ROOT),
               "--output", str(self.dst)]
        subprocess.run(cmd, cwd=ROOT / "backend", check=True, capture_output=True)
        m = load(self.dst / "manifest.json")
        q = load(self.dst / "quality_report.json")
        manifest_digest = digest(self.dst / "manifest.json")
        lineage = {}
        for key, schema in SCHEMAS.items():
            table = pq.read_table(self.dst / f"{key}.parquet")
            table.validate(full=True)
            self.assertEqual(table.schema, schema)
            self.assertEqual(table.num_rows, q["counts"][key]["accepted"])
            lineage[key] = [r["row"] for r in table["provenance"].to_pylist()]
            if key in {"detections", "weather"}:
                with (self.dst / f"{key}.csv").open(encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    self.assertEqual(reader.fieldnames, table.column_names)
                    for cells, record in zip(reader, table.to_pylist(), strict=True):
                        for field in schema:
                            value = record[field.name]
                            cell = cells[field.name]
                            if value is None:
                                self.assertEqual(cell, "")
                            elif pa.types.is_timestamp(field.type):
                                self.assertEqual(cell, n.iso(value))
                            elif pa.types.is_string(field.type):
                                self.assertEqual(cell, value)
                            else:
                                self.assertEqual(json.loads(cell), value)
            if key == "detections":
                self.assertEqual(table.schema.field("acquired_at").type, pa.timestamp("us", tz="UTC"))
                ids = table["id"].to_pylist()
                self.assertEqual(ids, sorted(set(ids)))
                self.assertEqual(q["accepted_null_counts"][key]["frp_mw"], table["frp_mw"].null_count)
                self.assertTrue(all(v is None or math.isfinite(v) and v >= 0 for v in table["frp_mw"].to_pylist()))
            if key == "weather":
                keys = list(zip(table["grid_id"].to_pylist(), table["valid_at"].to_pylist()))
                self.assertEqual(keys, sorted(set(keys)))
        with source_path(FILES["detections"]).open(newline="") as f:
            raw = list(csv.DictReader(f))
        self.assertEqual(q["counts"]["detections"]["raw"], len(raw))
        self.assertEqual(q["raw_field_issues"]["detections"]["missing_frp"],
                         sum(r["frp_mw"] == "" for r in raw))
        self.assertEqual(q["duplicate_reasons"]["detections"]["exact_duplicate"],
                         len(raw) - len({tuple(r.items()) for r in raw}))
        for dataset, ledger in q["counts"].items():
            self.assertEqual(ledger["raw"], ledger["accepted"]+ledger["rejected"]+ledger["duplicates_removed"])
        for name in ("event_geometries", "zones"):
            features = load(self.dst / f"{name}.geojson")["features"]
            self.assertEqual(len(features), q["counts"][name]["accepted"])
            self.assertTrue(all(shape(f["geometry"]).is_valid for f in features))
            if name == "zones":
                lineage[name] = [f["properties"]["provenance"]["row"] for f in features]
        depots = load(self.dst / "depots.json")
        self.assertEqual(len(depots), q["counts"]["depots"]["accepted"])
        lineage["depots"] = [d["provenance"]["row"] for d in depots]
        for key, row_numbers in lineage.items():
            for suffix in ("duplicates", "rejected"):
                ledger = self.dst / "quarantine" / f"{key}_{suffix}.jsonl"
                row_numbers.extend(json.loads(line)["provenance"]["row"]
                                   for line in ledger.read_bytes().splitlines())
            self.assertEqual(sorted(row_numbers), list(range(1, q["counts"][key]["raw"]+1)))
        self.assertEqual(before, {k: v["sha256"] for k, v in m["sources"].items()})
        self.assertEqual(m["output_sha256"], {
            p.relative_to(self.dst).as_posix(): digest(p) for p in self.dst.rglob("*")
            if p.is_file() and p.name != "manifest.json"})
        subprocess.run(cmd, cwd=ROOT / "backend", check=True, capture_output=True)
        self.assertEqual(manifest_digest, digest(self.dst / "manifest.json"))
        self.assertEqual(before, {k: digest(source_path(v)) for k, v in FILES.items()})


if __name__ == "__main__":
    unittest.main()
