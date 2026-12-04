"""Compare incident grouping against the original algorithm and stated fixture assignments."""

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from itertools import combinations
from math import cos, degrees, radians
from pathlib import Path

import pyarrow.parquet as pq
from scipy.spatial.distance import pdist

from backend.app.modules.classification.behaviour import EARTH, arc, xyz
from backend.app.modules.classification.clustering import snapshot_clusters
from backend.app.modules.classification.incident_clusters import ClusterConfig, cluster_candidates
from backend.app.modules.ingestion.export import write_json

LEGACY = {"lookback_h": 6, "radius_m": 1500, "max_gap_min": 90, "min_points": 3}
SPATIAL = ClusterConfig(algorithm="dbscan", radius_m=1500)
DEFAULT = ClusterConfig()
UNBOUNDED = ClusterConfig(max_span_h=None)


def legacy_members(rows, at):
    grouped = defaultdict(list)
    by_id = {r["id"]:r for r in rows}
    for item in snapshot_clusters(rows, at, **LEGACY):
        rid = item["detection_id"]
        grouped[item["cluster_id"] or rid].append(by_id[rid])
    return list(grouped.values())


def memberships(rows, at):
    yield "legacy_st_dbscan", legacy_members(rows, at)
    for name, config in [("spatial_dbscan", SPATIAL), ("adaptive_st_dbscan", DEFAULT),
                         ("adaptive_st_dbscan_without_span_cap", UNBOUNDED)]:
        yield name, [g.detections for g in cluster_candidates(rows, at, config)]


def fixture(specs):
    at = datetime(2024, 8, 12, 13, tzinfo=UTC)
    rows = []
    for idx, (label, east, north, minute, sensor) in enumerate(specs):
        rows.append(dict(id=str(idx), incident=label, sensor=sensor,
                         lat=36+degrees(north/EARTH), lon=4+degrees(east/(EARTH*cos(radians(36)))),
                         acquired_at=at+timedelta(minutes=minute)))
    return rows, at


def synthetic():
    dense = [(0, 0), (50, 0), (40, 45)]
    examples = {
        "nearby_concurrent_viirs_incidents": [
            (label, base+x, y, 0, "VIIRS") for label,base in [("left", 0), ("right", 1400)]
            for x,y in dense],
        "same_site_different_episodes": [
            (label, x, y, start, "VIIRS") for label,start in [("early", -120), ("late", 0)]
            for x,y in dense],
        "single_fire_coarse_pixels": [
            ("one", x, y, 0, "MODIS") for x,y in [(0, 0), (1640, 100), (3300, 0)]],
        # This fixture exposes the false-split cost of an operational span cap.
        "single_fire_across_five_hours": [
            ("long", x, y, minute, "VIIRS") for minute in range(-300, 1, 60) for x,y in dense],
        "isolated_valid_observation": [
            ("dense", x, y, 0, "VIIRS") for x,y in dense] + [("single", 15000, 0, 0, "VIIRS")],
    }
    output = {}
    for name, specs in examples.items():
        rows, at = fixture(specs)
        actual = {frozenset([a["id"], b["id"]]) for a, b in combinations(rows, 2)
                  if a["incident"] == b["incident"]}
        output[name] = {}
        for algorithm, groups in memberships(rows, at):
            predicted = {frozenset([a["id"], b["id"]]) for g in groups for a,b in combinations(g,2)}
            tp, fp, fn = len(actual & predicted), len(predicted - actual), len(actual - predicted)
            output[name][algorithm] = dict(
                true_pairs=tp, false_merges=fp, false_splits=fn,
                pair_f1=2*tp/(2*tp+fp+fn), incident_groups=len(groups))
    return output


def replay_diagnostics(rows):
    latest = max(r["acquired_at"] for r in rows)
    earliest = min(r["acquired_at"] for r in rows)
    step = timedelta(hours=6)
    snapshots = []
    end = latest
    while end >= earliest:
        snapshots.append(end)
        end -= step
    results = {}
    for at in sorted(snapshots):
        window = [r for r in rows if at-step <= r["acquired_at"] <= at]
        for algorithm, groups in memberships(window, at):
            expected = sorted(r["id"] for r in window)
            if sorted(r["id"] for g in groups for r in g) != expected:
                raise RuntimeError(f"{algorithm} lost or duplicated a detection at {at}")
            run = results.setdefault(algorithm, dict(
                detections=0, incident_groups=0, isolated=0, groups_over_3h=0,
                max_span_minutes=0., largest_group_diameter_m=0.))
            run["detections"] += len(window)
            run["incident_groups"] += len(groups)
            run["isolated"] += sum(len(g) == 1 for g in groups)
            for group in groups:
                if len(group) < 2:
                    continue
                times = [r["acquired_at"] for r in group]
                span = (max(times)-min(times)).total_seconds()/60
                coords = xyz([r["lat"] for r in group],[r["lon"] for r in group])
                diameter = float(arc(pdist(coords).max()))
                run["groups_over_3h"] += span > 180
                run["max_span_minutes"] = max(run["max_span_minutes"], round(span, 2))
                run["largest_group_diameter_m"] = max(run["largest_group_diameter_m"], round(diameter, 1))
    return {"snapshots": len(snapshots), "size_distribution": dict(Counter(r.get("sensor") or "unknown"
            for r in rows)), "metrics": results}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--detections", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    columns = ["id","acquired_at","lat","lon","scan_m","track_m","sensor"]
    rows = pq.read_table(args.detections, columns=columns).to_pylist()
    report = dict(
        configs=dict(legacy_st_dbscan=LEGACY, spatial_dbscan=asdict(SPATIAL),
                     adaptive_st_dbscan=asdict(DEFAULT), adaptive_st_dbscan_without_span_cap=asdict(UNBOUNDED)),
        synthetic_fixtures=synthetic(),
        organizer_ungated=replay_diagnostics(rows),
        observations=(
            "Fixtures exercise declared groups and do not measure wildfire accuracy.",
            "Organizer diagnostics treat every detection as a clustering input and are not scored predictions.",
            "Replay uses consecutive six-hour UTC windows anchored to the newest organizer acquisition.",
            "A detection exactly on a window boundary can appear in each adjacent snapshot.",
            "Longest span and maximum diameter are diagnostics, not estimates of burned area.",
        ),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.output, report)


if __name__ == "__main__":
    main()
