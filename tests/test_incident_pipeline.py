import unittest
from datetime import UTC, datetime, timedelta

from shapely import Point
from shapely.geometry import shape

from backend.app.modules.classification.incidents import incident_collection


class FixtureModel:
    threshold = .65
    version = "fixture"

    def score(self, frame):
        return frame["frp_mw"].to_numpy()/100


class IncidentPipelineTests(unittest.TestCase):
    def test_classification_to_valid_geometry_preserves_sparse_hotspots(self):
        at = datetime(2026,11,30,23,tzinfo=UTC)
        points = [
            ("a", 4, 36, 85, at),
            ("b", 4.001, 36.001, 80, at - timedelta(minutes=2)),
            ("c", 4.002, 36, 80, at - timedelta(minutes=3)),
            ("single", 4.10, 36, 90, at),
            ("stationary", 4.0005, 36, 1, at),
            ("future", 4.1, 36, 100, at + timedelta(seconds=1)),
        ]
        rows = [dict(id=rid, lon=lon, lat=lat, as_of=stamp, frp_mw=frp,
                     sensor="VIIRS", dataset="organizer", source="fixture.csv",
                     scenario_id="baseline", revision=0)
                for rid, lon, lat, frp, stamp in points]
        result = incident_collection(rows, at, FixtureModel(), generated_at=at)
        self.assertEqual(result, incident_collection(rows[::-1], at, FixtureModel(), generated_at=at))
        self.assertEqual(result["metadata"]["candidate_count"], 4)
        self.assertEqual(len(result["features"]), 2)
        by_id = {r["id"]:r for r in rows}
        for feature in result["features"]:
            geom = shape(feature["geometry"])
            p = feature["properties"]
            self.assertIn(geom.geom_type, {"Polygon", "MultiPolygon"})
            self.assertTrue(geom.is_valid)
            self.assertGreater(p["area_m2"], 0)
            self.assertEqual(p["model_version"], "fixture")
            for rid in p["detection_ids"]:
                r = by_id[rid]
                self.assertTrue(geom.covers(Point(r["lon"], r["lat"])))
        accounted = {rid for f in result["features"] for rid in f["properties"]["detection_ids"]}
        self.assertEqual(accounted, {"a", "b", "c", "single"})
