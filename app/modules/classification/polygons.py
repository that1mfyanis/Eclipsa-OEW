"""Return regularized alpha-shape boundaries for a snapshot of classified detections."""

import argparse
import csv
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.spatial import Delaunay, QhullError
from shapely import Point, Polygon, orient_polygons, union_all
from shapely.geometry import mapping

from ..ingestion.export import write_json
from ..ingestion.normalize import iso, timestamp
from .behaviour import offsets
from .clustering import snapshot_clusters
from .labels import CLASSES


def alpha_boundary(points, radius_m):
    """Triangulate in local meters; emit rings using the original WGS84 vertices."""
    if not np.isfinite(radius_m) or radius_m <= 0:
        raise ValueError("alpha_radius_m must be finite and positive")
    lonlat = np.unique(np.asarray(points, dtype=float).reshape(-1, 2), axis=0)
    if not np.isfinite(lonlat).all() or (np.abs(lonlat) > [180, 90]).any():
        raise ValueError("Invalid longitude or latitude")
    if len(lonlat) < 3:
        return None, "TOO_FEW_DISTINCT_POINTS"
    lon, lat = lonlat.T
    xy = offsets(lat, lon, lat.mean(), lon.mean())
    try:
        triangles = Delaunay(xy).simplices
    except QhullError:
        return None, "DEGENERATE_POINTS"
    vertices = xy[triangles]
    ab, ac = vertices[:, 1] - vertices[:, 0], vertices[:, 2] - vertices[:, 0]
    # R = a*b*c/(4*area). Only faces with a qualifying circumcircle contribute area.
    cross = np.abs(ab[:, 0]*ac[:, 1] - ab[:, 1]*ac[:, 0])
    product = (np.linalg.norm(ab, axis=1)*np.linalg.norm(ac, axis=1)
               * np.linalg.norm(ab-ac, axis=1))
    kept = triangles[(cross > 0) & (product <= 2*radius_m*cross)]
    if not len(kept):
        return None, "NO_TRIANGLES_AT_RADIUS"
    # Longitude/latitude and the regional east/north plane differ by an affine
    # transform in the Algerian study area. Their selected planar faces coincide.
    area = union_all([Polygon(lonlat[tri]) for tri in kept])
    return orient_polygons(area.normalize()), "OK"


def recent(rows, as_of):
    start = as_of - timedelta(hours=6)
    return [r for r in rows if start <= r["as_of"] <= as_of]


def footprint_output(rows, as_of, predicted_labels=None, *, model_version=None, alpha_radius_m=1000.):
    """One dataset/scenario per call. None requests an explicitly unclassified preview."""
    if not np.isfinite(alpha_radius_m) or alpha_radius_m <= 0:
        raise ValueError("alpha_radius_m must be finite and positive")
    window = recent(rows, as_of)
    by_id = {r["id"]: r for r in window}
    if len(by_id) != len(window) or len({(r.get("dataset"), r.get("scenario_id"), r.get("revision"))
                                        for r in window}) > 1:
        raise ValueError("Expected unique IDs in one dataset, scenario and revision")
    preview = predicted_labels is None
    if not preview and (not model_version or any(predicted_labels.get(k) not in CLASSES for k in by_id)):
        raise ValueError("Every snapshot detection needs a three-class prediction and a model version")
    classes = defaultdict(list)
    for r in window:
        label = None if preview else predicted_labels[r["id"]]
        classes[label].append(dict(id=r["id"], lat=r["lat"], lon=r["lon"], acquired_at=r["as_of"]))
    result = []
    for label, points in sorted(classes.items()):
        groups = defaultdict(list)
        for assignment in snapshot_clusters(points, as_of):
            rid = assignment["detection_id"]
            groups[assignment["cluster_id"] or rid].append(rid)
        for group, ids in sorted(groups.items()):
            coords = [(by_id[k]["lon"], by_id[k]["lat"]) for k in ids]
            area, status = alpha_boundary(coords, alpha_radius_m)
            excluded = [k for k, p in zip(ids, coords) if area is None or not area.covers(Point(p))]
            result.append(dict(type="Feature", id=group, geometry=mapping(area) if area is not None else None,
                properties=dict(predicted_label=label, geometry_status=status, as_of=iso(as_of),
                                alpha_radius_m=alpha_radius_m, detection_ids=ids,
                                outside_polygon_ids=excluded, dataset=by_id[group].get("dataset"),
                                scenario_id=by_id[group].get("scenario_id"), revision=by_id[group].get("revision"),
                                model_version=model_version, output_kind="observation_preview" if preview
                                else "classified_detection_extent")))
    return {"type":"FeatureCollection", "features":result}


def predict_snapshot(rows, as_of, classify, *, feature_names, model_version, alpha_radius_m=1000.):
    """classify receives predictor-only dictionaries and returns class names in row order."""
    from .__main__ import CATEGORIES, NUMERIC
    names = list(feature_names)
    if not names or len(names) != len(set(names)) or set(names)-set(CATEGORIES+NUMERIC):
        raise ValueError("Expected a unique allowlisted predictor set")
    window = recent(rows, as_of)
    x = [{name:r[name] for name in names} for r in window]
    predictions = classify(x) if x else []
    labels = dict(zip((r["id"] for r in window), predictions, strict=True))
    return footprint_output(window, as_of, labels, model_version=model_version, alpha_radius_m=alpha_radius_m)


def predict_catboost_snapshot(model, rows, as_of, *, model_version, alpha_radius_m=1000.):
    """Run a fitted three-class CatBoostClassifier and return the classified GeoJSON."""
    from .__main__ import CATEGORIES
    if set(model.classes_) != set(CLASSES):
        raise ValueError("The fitted classifier must use the three named fire/heat classes")
    names = list(model.feature_names_)

    def classify(records):
        matrix = [[r[k] if r[k] is not None else ("__MISSING__" if k in CATEGORIES else np.nan)
                   for k in names] for r in records]
        return np.asarray(model.predict(matrix, prediction_type="Class")).reshape(len(records)).tolist()

    return predict_snapshot(rows, as_of, classify, feature_names=names, model_version=model_version,
                            alpha_radius_m=alpha_radius_m)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("features", type=Path, help="Combined all_features.parquet")
    parser.add_argument("--dataset", choices=["archive", "organizer"], required=True)
    parser.add_argument("--as-of", required=True, type=timestamp)
    parser.add_argument("--alpha-radius-m", type=float, default=1000.)
    parser.add_argument("--predictions", type=Path, help="CSV with dataset,id,predicted_label")
    parser.add_argument("--model-version")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.as_of is None or bool(args.predictions) != bool(args.model_version):
        parser.error("Supply a valid UTC timestamp and pair predictions with their model version")
    keys = ["dataset", "id", "lat", "lon", "as_of", "scenario_id", "revision"]
    rows = pq.read_table(args.features, columns=keys, filters=[
        ("dataset", "=", args.dataset), ("as_of", "<=", args.as_of),
        ("as_of", ">=", args.as_of-timedelta(hours=6))]).to_pylist()
    labels = None
    if args.predictions:
        labels = {}
        with args.predictions.open(encoding="utf-8-sig", newline="") as stream:
            for r in csv.DictReader(stream):
                if r["dataset"] == args.dataset:
                    if r["id"] in labels or r["predicted_label"] not in CLASSES:
                        raise ValueError(f"Invalid prediction for {r['id']}")
                    labels[r["id"]] = r["predicted_label"]
    write_json(args.output, footprint_output(rows, args.as_of, labels, model_version=args.model_version,
                                            alpha_radius_m=args.alpha_radius_m))


if __name__ == "__main__":
    main()
