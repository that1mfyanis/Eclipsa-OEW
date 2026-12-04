"""Score a replay snapshot and export candidate thermal footprints as GeoJSON."""

import argparse
from collections import Counter
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from ..ingestion.export import write_json
from ..ingestion.normalize import iso, timestamp
from .collect import ROOT
from .incident_clusters import ClusterConfig, cluster_candidates
from .incident_geometry import estimate_footprint


def incident_collection(rows, as_of, model, *, config=ClusterConfig(), alpha_radius_m=1000.,
                        generated_at=None):
    """Run model scoring, clustering, and boundary estimation on one replay snapshot."""
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must include a timezone")
    as_of = as_of.astimezone(UTC)
    start = as_of - timedelta(hours=config.lookback_h)
    if not np.isfinite(alpha_radius_m) or alpha_radius_m <= 0:
        raise ValueError("alpha_radius_m must be finite and positive")
    rows = sorted((r for r in rows if start <= r["as_of"] <= as_of),
                  key=lambda r: (r["as_of"], r["id"]))
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Detection IDs must be unique within a snapshot")
    contexts = {(r.get("dataset"), r.get("scenario_id", "baseline"), r.get("revision", 0)) for r in rows}
    if len(contexts) > 1:
        raise ValueError("Use one dataset, scenario and revision per snapshot")
    dataset, scenario_id, revision = next(iter(contexts), (None, "baseline", 0))
    scores = np.asarray(model.score(pd.DataFrame(rows)), dtype=float) if rows else np.empty(0)
    threshold = float(model.threshold)
    if scores.shape != (len(rows),) or not np.all(np.isfinite(scores) & (scores >= 0) & (scores <= 1)):
        raise ValueError("Classifier must return one finite class-1 score in [0,1] per detection")
    if not 0 <= threshold <= 1:
        raise ValueError("Vegetation threshold must be in [0,1]")
    candidates = [dict(row, acquired_at=row["as_of"], vegetation_score=float(score))
                  for row, score in zip(rows, scores, strict=True) if score >= threshold]
    groups = cluster_candidates(candidates, as_of, config)
    now = generated_at or datetime.now(UTC)
    metadata = dict(dataset=dataset, scenario_id=scenario_id, revision=revision, as_of=iso(as_of),
                    generated_at=iso(now.astimezone(UTC)), model_version=model.version)
    features = []
    for group in groups:
        geometry, details = estimate_footprint(group.detections, alpha_radius_m=alpha_radius_m)
        members = group.detections
        times = [r["acquired_at"] for r in members]
        flags = set(details["quality_flags"]) | {"FIRMS_WEAK_LABEL_MODEL", "ESTIMATED_HOTSPOT_EXTENT"}
        if group.status == "isolated":
            flags.add("ISOLATED_CANDIDATE")
        source_counts = Counter(r["source"] for r in members if r.get("source"))
        properties = dict(metadata, incident_id=group.id, timestamp=iso(max(times)),
                          first_seen=iso(min(times)), last_seen=iso(max(times)),
                          detection_ids=[r["id"] for r in members], detection_count=len(members),
                          candidate_class="presumed_vegetation_fire", cluster_status=group.status,
                          core_count=group.core_count, max_vegetation_score=max(
                              r["vegetation_score"] for r in members),
                          mean_vegetation_score=float(np.mean([r["vegetation_score"] for r in members])),
                          vegetation_threshold=threshold, provenance=dict(
                              input_sources=dict(sorted(source_counts.items())),
                              training_target="NASA FIRMS inferred vegetation vs static land",
                              clustering=config.algorithm),
                          **{**details, "quality_flags": sorted(flags)})
        features.append(dict(type="Feature", id=group.id, geometry=geometry, properties=properties))
    return dict(type="FeatureCollection", features=features,
                metadata=dict(metadata, window_start=iso(start), input_count=len(rows),
                              candidate_count=len(candidates), incident_count=len(features),
                              vegetation_threshold=threshold, clustering=asdict(config),
                              alpha_radius_m=alpha_radius_m))


def read_snapshot(path, dataset, scenario_id, revision, as_of, lookback_h):
    filters = [("dataset", "=", dataset), ("scenario_id", "=", scenario_id), ("revision", "=", revision)]
    if as_of is None:
        times = pq.read_table(path, columns=["as_of"], filters=filters)["as_of"]
        as_of = max(times.to_pylist(), default=None)
        if as_of is None:
            raise ValueError("No observations in the selected dataset, scenario and revision")
    filters.extend([("as_of", ">=", as_of - timedelta(hours=lookback_h)), ("as_of", "<=", as_of)])
    return pq.read_table(path, filters=filters).to_pylist(), as_of


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", type=Path, default=ROOT/"data/derived/thermal/all_features.parquet")
    parser.add_argument("--model", type=Path, default=ROOT/"data/ml/improved_v2")
    parser.add_argument("--dataset", choices=("organizer", "archive"), default="organizer")
    parser.add_argument("--scenario-id", default="baseline")
    parser.add_argument("--revision", type=int, default=0)
    parser.add_argument("--as-of", help="UTC timestamp. Defaults to the latest observation in the dataset.")
    parser.add_argument("--lookback-hours", type=float, default=ClusterConfig().lookback_h)
    parser.add_argument("--algorithm", choices=("st_dbscan", "dbscan"), default=ClusterConfig().algorithm)
    parser.add_argument("--radius-m", type=float, default=ClusterConfig().radius_m)
    parser.add_argument("--max-radius-m", type=float, default=ClusterConfig().max_radius_m)
    parser.add_argument("--max-gap-min", type=float, default=ClusterConfig().max_gap_min)
    parser.add_argument("--max-span-hours", type=float, default=ClusterConfig().max_span_h)
    parser.add_argument("--min-points", type=int, default=ClusterConfig().min_points)
    parser.add_argument("--alpha-radius-m", type=float, default=1000.)
    parser.add_argument("--output", type=Path, default=ROOT/"data/ml/improved_v2/organizer_incidents.geojson")
    args = parser.parse_args()
    if args.as_of is not None and timestamp(args.as_of) is None:
        parser.error("--as-of must be a valid timestamp")
    if args.features.resolve() == args.output.resolve():
        parser.error("--output must differ from --features")
    config = replace(ClusterConfig(), algorithm=args.algorithm, lookback_h=args.lookback_hours,
                     radius_m=args.radius_m, max_radius_m=args.max_radius_m, max_gap_min=args.max_gap_min,
                     max_span_h=args.max_span_hours, min_points=args.min_points)
    rows, as_of = read_snapshot(args.features, args.dataset, args.scenario_id, args.revision,
                                timestamp(args.as_of), config.lookback_h)
    from .supervised import load_model

    model = load_model(args.model)
    result = incident_collection(rows, as_of, model, config=config, alpha_radius_m=args.alpha_radius_m)
    result["metadata"].update(dataset=args.dataset, scenario_id=args.scenario_id, revision=args.revision)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=args.output.parent, delete=False) as stream:
        output = Path(stream.name)
    try:
        write_json(output, result)
        output.replace(args.output)
    finally:
        output.unlink(missing_ok=True)
    print(f"{len(result['features'])} potential incidents from "
          f"{result['metadata']['candidate_count']} candidate detections → {args.output}")


if __name__ == "__main__":
    main()
