"""Serialize the dataset and publish complete generations under a writer lock."""

import csv
import json
import os
import platform
import shutil
from contextlib import contextmanager
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq

from .contracts import DEFAULT_BBOX, FILES, SCHEMAS, VERSION
from .normalize import iso
from .pipeline import assemble, discover, encode, json_default, read_sources, sha


CSV_EXPORTS = {"detections.csv", "weather.csv"}


def csv_cell(value):
    if isinstance(value, datetime):
        return iso(value)
    if isinstance(value, (dict, list, bool)):
        return encode(value)
    return value


def write_csv(path, columns, records):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows([csv_cell(row[col]) for col in columns] for row in records)


ASSUMPTIONS = {
    "clock": "Baseline replay revision 0. as_of and generated_at use the last accepted dataset timestamp"
             " as a logical build clock, or null for an undated snapshot. No wall-clock filtering.",
    "timestamps": "Naive times are UTC. Integer epochs are Unix seconds. Raw timestamps are immutable.",
    "aoi": "Inclusive W,S,E,N review rectangle in degrees, not an administrative boundary.",
    "confidence": "Only known sensor-compatible levels are normalized; mismatches and unknowns are null.",
    "frp": "Missing, negative or nonfinite FRP is unknown. No imputation.",
    "geometry": "EPSG:4326. Swap zone vertices once; EONET is lon,lat. Validate closed simple polygon"
                " topology including holes and normalize winding. No shape repairs.",
    "duplicates": "Parsed-field exact duplicates reference their first source row, including invalid rows."
                  " For a remaining repeated ID or (grid_id, valid_at), keep the first valid source row."
                  " Persist both sides of each key collision. No averaging.",
    "weather": "Wind input convention is configurable. Output is meteorological FROM. Slope and dryness"
               " are organizer proxies. Variable slope is flagged across valid samples at each location.",
    "unknowns": "No measured pixels, inferred satellite, imputed operational state, DEM, gusts, aspect,"
                " fuel class, forecast provenance or population. Absent event closure/sources stay null.",
    "provenance": "Organizer dataset records are baseline inputs. synthetic=false means no scenario injection."
                  " Profile and detection IDs do not establish operational specifications or labels.",
    "quality": "Raw field issues include duplicate and rejected records. Flags overlap. Static snapshot"
               " diagnostics describe the full file. Nearest distances are spherical inter-grid distances.",
}


def write_json(path, obj):
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(obj, stream, default=json_default, indent=2, sort_keys=True,
                  ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def write_bundle(stage, batches, report, sources, bbox, convention, as_of):
    shared = dict(scenario_id="baseline", revision=0, as_of=as_of, generated_at=as_of,
                  model_version=VERSION)
    ledger = stage / "quarantine"
    ledger.mkdir()
    for name, batch in batches.items():
        for r in batch.records:
            r.update(shared)
        for suffix, records in [("rejected", batch.rejected), ("duplicates", batch.duplicates)]:
            with (ledger / f"{name}_{suffix}.jsonl").open("w", encoding="utf-8", newline="\n") as f:
                for r in records:
                    f.write(encode(r) + "\n")
        if name in SCHEMAS:
            table = pa.Table.from_pylist(batch.records, schema=SCHEMAS[name])
            pq.write_table(table, stage / f"{name}.parquet", compression="snappy", version="2.6")
            if f"{name}.csv" in CSV_EXPORTS:
                write_csv(stage / f"{name}.csv", table.column_names, batch.records)
    events = batches["events"]
    with (ledger / "event_geometries_rejected.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for r in events.bad_geometries:
            f.write(encode(r) + "\n")
    parents = {r["id"]: r for r in events.records}
    for feature in events.features:
        props = feature["properties"]
        parent = parents[props["event_id"]]
        props.update(shared, source=parent["source"], provenance=parent["provenance"],
                     quality_flags=parent["quality_flags"])
    features = sorted(events.features, key=lambda f: (f["properties"]["event_id"],
                                                       f["properties"]["geometry_index"]))
    write_json(stage / "event_geometries.geojson", dict(type="FeatureCollection", features=features))
    zones = [dict(type="Feature", id=r["id"], geometry=r["geometry"],
                  properties={k: v for k, v in r.items() if k != "geometry"})
             for r in batches["zones"].records]
    write_json(stage / "zones.geojson", dict(type="FeatureCollection", features=zones))
    write_json(stage / "depots.json", batches["depots"].records)
    counts = report["counts"]
    file_counts = {FILES[k]: counts[k] for k in ("detections", "events", "weather")}
    file_counts[FILES["assets"]] = {k: counts["zones"][k] + counts["depots"][k]
                                    for k in counts["zones"]}
    report.update(schema_version=VERSION, file_counts=file_counts)
    write_json(stage / "quality_report.json", report)
    hashes = {p.relative_to(stage).as_posix(): sha(p.read_bytes())
              for p in sorted(stage.rglob("*")) if p.is_file()}
    manifest = dict(schema_version=VERSION, mode="DATASET", scenario_id="baseline", revision=0,
                    as_of=iso(as_of), generated_at=iso(as_of), sources=sources,
                    config=dict(aoi_bbox=list(bbox), wind_input_convention=convention),
                    assumptions=ASSUMPTIONS, counts=counts, file_counts=file_counts,
                    time_range=report["time_range"], output_sha256=hashes,
                    runtime={"python": platform.python_version(), **{
                        lib: version(lib) for lib in ("pyarrow", "shapely", "numpy", "tzdata")}})
    write_json(stage / "manifest.json", manifest)
    return manifest


@contextmanager
def publish_lock(path):
    # Keep the lock inode between runs. The OS releases it if a process exits.
    with path.open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def check_owned(directory, inventory):
    """Permit an empty destination or a prior M0 export, including a reports-only checkout."""
    if not directory.is_dir() or directory.is_symlink():
        raise ValueError(f"Unsafe export directory: {directory}")
    contents = list(directory.rglob("*"))
    if not contents:
        return
    if not (directory / "manifest.json").is_file():
        raise ValueError(f"Destination contains files without an M0 manifest: {directory}")
    prior = json.loads((directory / "manifest.json").read_text("utf-8"))
    prior_inventory = set(prior.get("output_sha256", {}))
    # Existing M0 bundles predate the two companion CSV files.
    if prior.get("schema_version") != VERSION or prior_inventory not in (inventory, inventory - CSV_EXPORTS):
        raise ValueError(f"Destination is not a recognized M0 bundle: {directory}")
    for path in contents:
        rel = path.relative_to(directory).as_posix()
        if path.is_symlink() or rel not in prior_inventory | {"manifest.json", "quarantine"}:
            raise ValueError(f"Unexpected path in export directory: {path}")
        if rel in prior_inventory and sha(path.read_bytes()) != prior["output_sha256"][rel]:
            raise ValueError(f"Existing export has local changes: {path}")


def run(input_dir, output_dir, bbox=DEFAULT_BBOX, convention="from"):
    paths = discover(Path(input_dir).resolve())
    target = Path(output_dir).absolute()
    if target.is_symlink() or any(p.resolve().is_relative_to(target.resolve()) for p in paths.values()):
        raise ValueError("Output must be a dedicated directory separate from raw inputs")
    if convention not in {"from", "to"}:
        raise ValueError("Wind input convention must be from or to")
    west, south, east, north = bbox
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("Invalid AOI bbox")
    rows, sources = read_sources(paths)
    batches, report, as_of = assemble(rows, bbox, convention)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=f".{target.name}.stage-", dir=target.parent) as tmp:
        stage = Path(tmp) / "bundle"
        stage.mkdir()
        manifest = write_bundle(stage, batches, report, sources, bbox, convention, as_of)
        inventory = set(manifest["output_sha256"])
        backup = target.with_name(f".{target.name}.previous")
        with publish_lock(target.with_name(f".{target.name}.lock")):
            if backup.exists():
                check_owned(backup, inventory)
                if not target.exists():
                    backup.rename(target)
                else:
                    check_owned(target, inventory)
                    shutil.rmtree(backup)
            if target.exists():
                check_owned(target, inventory)
                manifest_path = target / "manifest.json"
                if (manifest_path.is_file() and manifest_path.read_bytes() == (stage / "manifest.json").read_bytes()
                        and all((target / name).is_file() for name in inventory)):
                    return manifest
                target.rename(backup)
            try:
                stage.rename(target)
            except OSError:
                if backup.exists():
                    backup.rename(target)
                raise
            if backup.exists():
                shutil.rmtree(backup)
    return manifest
