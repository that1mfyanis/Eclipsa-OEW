import unittest

from shapely import Point
from shapely.geometry import shape

from backend.app.modules.classification.incident_geometry import estimate_footprint


def hotspot(lon, lat=36, **attrs):
    return {"lon": lon, "lat": lat, **attrs}


class IncidentGeometryTests(unittest.TestCase):
    def test_uses_metric_alpha_shape_with_extent_in_lonlat(self):
        rows = [hotspot(4), hotspot(4.003), hotspot(4.001, 36.003)]
        geojson, meta = estimate_footprint(rows, alpha_radius_m=500)
        geometry = shape(geojson)
        self.assertEqual(meta["method"], "alpha_shape")
        self.assertGreater(meta["area_m2"], 40_000)
        self.assertLess(meta["area_m2"], 50_000)
        self.assertEqual(geometry.geom_type, "Polygon")
        self.assertTrue(geometry.is_valid)
        self.assertTrue(geometry.exterior.is_ccw)
        self.assertAlmostEqual(geometry.bounds[0], 4)
        self.assertAlmostEqual(geometry.bounds[3], 36.003)
        self.assertTrue(all(geometry.covers(Point(row["lon"], row["lat"])) for row in rows))

    def test_sparse_singleton_preserves_measured_pixel_area(self):
        geojson, meta = estimate_footprint([hotspot(4, sensor="VIIRS", scan_m=500, track_m=600)])
        self.assertEqual(meta["method"], "pixel_union")
        self.assertEqual(meta["pixel_dimensions"], {"measured": 1})
        self.assertIn("TOO_FEW_DISTINCT_POINTS", meta["quality_flags"])
        self.assertAlmostEqual(meta["area_m2"], 300_000, delta=900)
        self.assertTrue(shape(geojson).covers(Point(4, 36)))

    def test_missing_scan_track_uses_explicit_assumption_and_no_gap_fill(self):
        rows = [hotspot(4, sensor="VIIRS"), hotspot(4.03), hotspot(4.06, scan_m=800)]
        geojson, meta = estimate_footprint(rows, alpha_radius_m=500, unknown_pixel_m=600)
        geometry = shape(geojson)
        self.assertEqual(geometry.geom_type, "MultiPolygon")
        self.assertEqual(len(geometry.geoms), 3)
        self.assertEqual(meta["pixel_dimensions"], {"nominal": 1, "assumed": 1, "partial_assumed": 1})
        self.assertIn("UNKNOWN_SENSOR_PIXEL_ASSUMED", meta["quality_flags"])
        self.assertFalse(geometry.covers(Point(4.015, 36)))

    def test_preserves_outlying_cluster_member_alongside_alpha_shape(self):
        rows = [hotspot(4), hotspot(4.003), hotspot(4.001, 36.003), hotspot(4.03, sensor="MODIS")]
        geojson, meta = estimate_footprint(rows, alpha_radius_m=500)
        self.assertEqual(meta["method"], "alpha_shape_with_pixel_buffers")
        self.assertIn("ALPHA_OMITTED_CENTRES", meta["quality_flags"])
        self.assertEqual(meta["pixel_dimensions"], {"nominal": 1})
        geometry = shape(geojson)
        self.assertEqual(len(geometry.geoms), 2)
        self.assertTrue(geometry.covers(Point(4.03, 36)))
        other = shape(estimate_footprint(list(reversed(rows)), alpha_radius_m=500)[0])
        self.assertTrue(geometry.equals_exact(other, tolerance=1e-10))

    def test_antimeridian_cut_keeps_short_edges(self):
        geojson, meta = estimate_footprint([hotspot(179.999, scan_m=1000, track_m=1000)])
        geometry = shape(geojson)
        self.assertEqual(geometry.geom_type, "MultiPolygon")
        self.assertTrue(geometry.is_valid)
        self.assertAlmostEqual(meta["area_m2"], 1_000_000, delta=3_000)
        for part in geometry.geoms:
            west, _, east, _ = part.bounds
            self.assertLess(east - west, 0.02)

    def test_bad_coordinates_fail(self):
        for rows in ([], [hotspot(float("nan"))], [hotspot(200)]):
            with self.assertRaises(ValueError):
                estimate_footprint(rows)
