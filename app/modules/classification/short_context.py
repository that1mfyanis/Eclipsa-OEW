"""Causal short-history features for retrospective thermal detection replay.

This module never consumes labels. A completed time window without recorded
thermal detections is not a verified clear-sky observation.
"""
from pathlib import Path
import argparse
import hashlib
import json

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

EARTH_RADIUS_M = 6371008.8
SHORT_FEATURES = [
    "sc_age_h", "sc_active_6h", "sc_active_0_24h", "sc_active_24_48h",
    "sc_active_48_72h", "sc_active_bins_72h", "sc_persistence_fraction",
    "sc_last_detection_h",
]
CONTEXT_COLUMNS = ["id", "lat", "lon", "as_of", "dataset", "scenario_id", "revision"]
AUDIT_COLUMNS = ["split", "label"]
LABELS = ["Stationary thermal source", "Presumed vegetation fire"]


def validate_context(frame):
    missing = set(CONTEXT_COLUMNS) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing context columns: {sorted(missing)}")
    data = frame[CONTEXT_COLUMNS].copy()
    if data.isna().any().any():
        raise ValueError("Context contains missing required fields")
    if not data["id"].is_unique or data["id"].astype(str).str.strip().eq("").any():
        raise ValueError("Detection IDs must be nonempty and globally unique")
    if not data["dataset"].isin(["archive", "organizer"]).all():
        raise ValueError("Unknown dataset")
    if not data["as_of"].map(lambda x: pd.Timestamp(x).tzinfo is not None).all():
        raise ValueError("as_of must carry an explicit timezone")
    data["as_of"] = pd.to_datetime(data["as_of"], utc=True, format="mixed", errors="raise")
    for col, bound in [("lat", 90), ("lon", 180)]:
        data[col] = pd.to_numeric(data[col], errors="raise")
        if not data[col].between(-bound, bound).all():
            raise ValueError(f"Invalid WGS84 {col}")
    return data


def spherical_coordinates(lat, lon):
    lat, lon = np.radians(np.asarray(lat, dtype=float)), np.radians(np.asarray(lon, dtype=float))
    return np.column_stack((np.cos(lat)*np.cos(lon), np.cos(lat)*np.sin(lon), np.sin(lat)))


def compute_episode_features(episode, episode_start, radius_m=1000.0):
    """Compute features from strictly earlier detections in one isolated episode."""
    if not np.isfinite(radius_m) or not 0 < radius_m <= np.pi * EARTH_RADIUS_M:
        raise ValueError("Radius must be positive and within half Earth's circumference")
    episode = episode.sort_values(["as_of", "id"], kind="stable")
    if episode.empty:
        return pd.DataFrame(columns=["id", *SHORT_FEATURES])
    episode_start = pd.Timestamp(episode_start)
    if episode_start.tzinfo is None:
        raise ValueError("Episode start must be timezone-aware")
    times = episode["as_of"].to_numpy(dtype="datetime64[ns]").astype(np.int64)
    ages = (times - episode_start.value) / 3.6e12
    if (ages < 0).any():
        raise ValueError("Observation precedes episode start")
    coords = spherical_coordinates(episode["lat"], episode["lon"])
    tree = cKDTree(coords)
    chord = 2 * np.sin(radius_m / (2 * EARTH_RADIUS_M))
    values = np.full((len(episode), len(SHORT_FEATURES)), np.nan, dtype=np.float32)
    values[:, 0] = np.minimum(ages, 72)
    for start in range(0, len(episode), 256):
        end = min(start+256, len(episode))
        for j, neighbours in enumerate(tree.query_ball_point(coords[start:end], chord, workers=2)):
            i = start+j
            lag = (times[i] - times[np.asarray(neighbours, dtype=np.int64)]) / 3.6e12
            lag = lag[(lag > 0) & (lag <= 72)]
            age = ages[i]
            if age >= 6:
                values[i, 1] = float(np.any(lag <= 6))
            completed = []
            for col, (lo, hi) in enumerate(((0,24), (24,48), (48,72)), 2):
                if age >= hi:
                    active = float(np.any((lag > lo) & (lag <= hi)))
                    values[i, col] = active
                    completed.append(active)
            if completed:
                values[i, 5] = sum(completed)
                values[i, 6] = np.mean(completed)
            if lag.size:
                values[i, 7] = lag.min()
    out = pd.DataFrame(values, columns=SHORT_FEATURES)
    out.insert(0, "id", episode["id"].to_numpy())
    return out


def reconstruct(frame, radius_m=1000.0, episode_hours=96, progress=False):
    """Isolate datasets/scenarios/revisions; reset archival context every 96h.

    Organizer replay is one continuous episode per scenario/revision, beginning
    at its first recorded acquisition. All lookbacks are capped at 72h.
    """
    if not isinstance(episode_hours, int) or episode_hours < 72:
        raise ValueError("episode_hours must be an integer >=72")
    data = validate_context(frame)
    if data.empty:
        return pd.DataFrame(columns=["id", *SHORT_FEATURES])
    parts = []
    count = 0
    for (domain, _, _), stream in data.groupby(["dataset", "scenario_id", "revision"], sort=True):
        if domain == "archive":
            groups = stream.groupby(stream["as_of"].dt.floor(f"{episode_hours}h"), sort=True)
        else:
            groups = [(stream["as_of"].min(), stream)]
        for start, episode in groups:
            parts.append(compute_episode_features(episode, start, radius_m))
            count += 1
            if progress and count % 20 == 0:
                print(f"Processed {count} episodes", flush=True)
    out = pd.concat(parts, ignore_index=True)
    if len(out) != len(data) or not out["id"].is_unique:
        raise ValueError("Invalid feature cardinality")
    return data[["id"]].merge(out, on="id", how="left", validate="one_to_one", sort=False)


def compatibility_report(frame, features):
    audit = frame[["id", "dataset", "split", "label", "as_of"]].merge(
        features, on="id", how="left", validate="one_to_one")
    if len(audit) != len(features):
        raise ValueError("Feature IDs do not match input")
    t = pd.to_datetime(audit["as_of"], utc=True, format="mixed")
    # No validation/test labels are inspected for feature selection.
    train = audit[(audit["dataset"] == "archive") & t.dt.year.eq(2023) & audit["label"].isin(LABELS)]
    inference = audit[audit["dataset"] == "organizer"]
    report = pd.DataFrame({
        "train_available_pct": train[SHORT_FEATURES].notna().mean()*100,
        "organizer_available_pct": inference[SHORT_FEATURES].notna().mean()*100,
        "train_median": train[SHORT_FEATURES].median(),
        "organizer_median": inference[SHORT_FEATURES].median(),
    })
    by_class = train.groupby("label")[SHORT_FEATURES].median().T
    return report, by_class, {"training_rows": len(train), "organizer_rows": len(inference)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/derived/thermal/all_features.parquet"))
    parser.add_argument("--output", type=Path, default=Path("data/derived/thermal/short_context_features.parquet"))
    parser.add_argument("--radius-m", type=float, default=1000.0)
    parser.add_argument("--episode-hours", type=int, default=96)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Input and output must differ")
    columns = CONTEXT_COLUMNS + AUDIT_COLUMNS
    if args.input.suffix.lower() == ".csv":
        frame = pd.read_csv(args.input, usecols=columns, low_memory=False)
    else:
        frame = pd.read_parquet(args.input, columns=columns)
    out = reconstruct(frame, radius_m=args.radius_m, episode_hours=args.episode_hours, progress=True)
    report, by_class, counts = compatibility_report(frame, out)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.suffix.lower() == ".csv":
        out.to_csv(args.output, index=False)
    else:
        out.to_parquet(args.output, index=False, compression="zstd")
    report.to_csv(args.output.with_name("short_context_compatibility.csv"))
    by_class.to_csv(args.output.with_name("short_context_class_medians.csv"))
    with args.input.open("rb") as f:
        source_hash = hashlib.file_digest(f, "sha256").hexdigest()
    args.output.with_name("short_context_report.json").write_text(json.dumps({
        "input_sha256": source_hash, "rows": len(out), "columns": len(out.columns),
        "radius_m": args.radius_m, "episode_hours": args.episode_hours,
        **counts, "time_semantics": "UTC acquisition/event-time replay; reception time unknown",
        "episode_origin": "archive UTC epoch-aligned; organizer first acquisition per stream",
        "limitations": ["No coverage masks", "Acquisition frequency mismatch remains",
                        "No training or final test evaluation performed"]
    }, indent=2), encoding="utf-8")
    print("FEATURE SHAPE:", out.shape)
    print(report.round(3).to_string())
    print("\nCLASS MEDIANS")
    print(by_class.round(3).to_string())


if __name__ == "__main__":
    main()
