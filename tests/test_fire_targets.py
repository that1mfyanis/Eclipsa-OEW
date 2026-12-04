import csv
import hashlib
import json
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq
import numpy as np
from shapely.geometry import shape

from backend.app.modules.classification.labels import CLASSES
from backend.app.modules.classification.polygons import (
    alpha_boundary, footprint_output, predict_catboost_snapshot, predict_snapshot)
from backend.app.modules.classification.wildfire_matches import match_wildfires
from backend.tools.export_thermal_features import export


class TargetTests(unittest.TestCase):
    def test_wildfire_match_needs_inside_perimeter_and_incident_date(self):
        at = datetime(2021,8,10,tzinfo=UTC)
        row = dict(id="match",lon=4,lat=36,acquired_at=at,weak_label="presumed_vegetation")
        feature = dict(geometry={"type":"Polygon","coordinates":[[[3,35],[5,35],[5,37],[3,37],[3,35]]]},
                       properties=dict(activation="event",source="map.zip",member="burn.json",source_index=1,
                                       incident_start="2021-08-09T00:00Z",
                                       incident_end_exclusive="2021-08-16T00:00Z"))
        rows = [row, dict(row,id="later",acquired_at=at+timedelta(days=6)),
                dict(row,id="outside",lon=6), dict(row,id="static",weak_label="static_land")]
        matches = list(match_wildfires(rows,[feature]))
        self.assertEqual([(m["id"],m["label"],m["label_grade"]) for m in matches],
                         [("match","REAL FIRE","INCIDENT_MATCH")])

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bundle = self.root/"bundle"
        self.bundle.mkdir()
        archive = [dict(id=i, split="train", source="firms.csv", source_row=n, frp_mw=10.)
                   for n,i in enumerate(["a","b","c","e"],1)]
        inputs = {
            "archive_features":archive,
            "organizer_features":[dict(archive[0],split="inference")],
            "weak_labels":[dict(id=r["id"],weak_target=t) for r,t in zip(
                archive, ["static_land","presumed_vegetation","presumed_vegetation",None])]}
        hashes = {}
        for name,rows in inputs.items():
            path = self.bundle/(name+".parquet")
            pq.write_table(pa.Table.from_pylist(rows), path)
            hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        (self.bundle/"report.json").write_text(json.dumps({"inputs":{"stride":1},"output_sha256":hashes}))
    def test_firms_labels_match_in_csv_and_parquet(self):
        export(self.bundle)
        path = self.root/"all_features.parquet"
        table = pq.read_table(path)
        with (self.root/"all_features.csv").open(encoding="utf-8",newline="") as stream:
            csv_labels = [r["label"] for r in csv.DictReader(stream)]
        self.assertEqual([c for c in table.column_names if "label" in c], ["label"])
        self.assertEqual(csv_labels,table["label"].to_pylist())
        self.assertEqual(csv_labels,["Stationary thermal source","Presumed vegetation fire",
                                     "Presumed vegetation fire","Unlabeled","Unlabeled"])


class BoundaryTests(unittest.TestCase):
    def test_catboost_class_vector_and_missing_values(self):
        class FittedInterface:
            classes_ = CLASSES
            feature_names_ = ["sensor","frp_mw"]

            def predict(model, matrix, prediction_type):
                self.assertEqual(prediction_type,"Class")
                self.assertEqual(matrix[0][0],"__MISSING__")
                self.assertTrue(np.isnan(matrix[0][1]))
                return np.array([[CLASSES[1]]])

        at = datetime(2026,11,30,tzinfo=UTC)
        rows = [dict(id="a",as_of=at,lat=36,lon=4,sensor=None,frp_mw=None)]
        result = predict_catboost_snapshot(FittedInterface(),rows,at,model_version="test")
        self.assertEqual(result["features"][0]["properties"]["predicted_label"],CLASSES[1])

    def test_geometry_radius_degenerate_and_separate_components(self):
        tri = [(4.,36.),(4.001,36.),(4.,36.001)]
        for pts in ([tri[0]]*3,tri[:2],[(4,36),(4.001,36),(4.002,36)]):
            self.assertIsNone(alpha_boundary(pts,1000)[0])
        self.assertIsNone(alpha_boundary(tri,1)[0])
        with self.assertRaises(ValueError):
            alpha_boundary(tri,0)
        area, reason = alpha_boundary([*tri, *((x+.05,y) for x,y in tri)],100)
        self.assertEqual(reason,"OK")
        self.assertEqual(area.geom_type,"MultiPolygon")
        self.assertTrue(area.is_valid)
        for part in area.geoms:
            ring=list(part.exterior.coords)
            self.assertEqual(ring[0],ring[-1])
            self.assertTrue(part.exterior.is_ccw)

    def test_prediction_output_excludes_future_and_does_not_merge_classes(self):
        at = datetime(2026,11,30,tzinfo=UTC)
        pts = [(4.0,36.),(4.001,36.),(4.,36.001),(4.,36.),(4.1,36.)]
        rows = [dict(id=str(i),as_of=at,lon=x,lat=y,frp_mw=float(i),label="private",
                     dataset="organizer",scenario_id="baseline",revision=0) for i,(x,y) in enumerate(pts)]
        rows[-1]["as_of"] += timedelta(hours=1)
        def classify(matrix):
            self.assertEqual(matrix,[{"frp_mw":float(i)} for i in range(4)])
            return [CLASSES[0]]*3 + [CLASSES[2]]
        out = predict_snapshot(rows,at,classify,feature_names=["frp_mw"],model_version="fixture")
        self.assertEqual(len(out["features"]),2)
        fire,static = out["features"]
        self.assertTrue(shape(fire["geometry"]).is_valid)
        self.assertEqual(shape(fire["geometry"]).bounds,(4,36,4.001,36.001))
        self.assertEqual(static["properties"]["predicted_label"],CLASSES[2])
        self.assertIsNone(static["geometry"])
        self.assertEqual(static["properties"]["outside_polygon_ids"],["3"])
        with self.assertRaisesRegex(ValueError,"prediction"):
            footprint_output(rows,at,{"0":"REAL FIRE"}, model_version="fixture")
        preview=footprint_output(rows,at)
        self.assertIsNone(preview["features"][0]["properties"]["predicted_label"])
        with self.assertRaisesRegex(ValueError,"allowlisted"):
            predict_snapshot(rows,at,classify,feature_names=["label"],model_version="fixture")
