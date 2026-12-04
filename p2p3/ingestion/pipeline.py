"""Read immutable inputs, reconcile records, assemble quality and lineage information."""

import csv
import hashlib
import io
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import normalize as norm
from .contracts import FILES, FIRMS, SCHEMAS, WEATHER


def json_default(value):
    if isinstance(value, datetime):
        return norm.iso(value)
    raise TypeError(type(value).__name__)


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":"), default=json_default)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def discover(root):
    paths = {}
    for key, name in FILES.items():
        matches = [p for p in (root / name, root / "data/raw" / name) if p.is_file()]
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one {name} in {root} or its data/raw, found {len(matches)}")
        paths[key] = matches[0]
    return paths


def csv_records(data, columns):
    reader = csv.DictReader(io.StringIO(data, newline=""), strict=True)
    if sorted(reader.fieldnames or []) != sorted(columns):
        raise ValueError(f"Expected CSV header with exactly {columns}")
    return list(reader)


def array(doc, key):
    if not isinstance(doc, dict) or not isinstance(doc.get(key), list):
        raise ValueError(f"Expected JSON object containing array {key!r}")
    return doc[key]


def invalid_constant(value):
    raise ValueError(f"Non-standard JSON number {value}")


def read_sources(paths):
    rows, sources = {}, {}
    for key, path in paths.items():
        data = path.read_bytes()
        sources[key] = dict(file=path.name, bytes=len(data), sha256=sha(data))
        decoded = data.decode("utf-8-sig")
        if key in {"weather", "detections"}:
            rows[key] = csv_records(decoded, WEATHER if key == "weather" else FIRMS)
        else:
            doc = json.loads(decoded, parse_constant=invalid_constant)
            if key == "events":
                rows[key] = array(doc, "events")
                sources[key]["title"] = doc.get("title")
            else:
                rows["zones"] = array(doc, "protected_geofences")
                rows["depots"] = array(doc, "uav_depots")
    return rows, sources


@dataclass
class Batch:
    records: list = field(default_factory=list)
    features: list = field(default_factory=list)
    rejected: list = field(default_factory=list)
    duplicates: list = field(default_factory=list)
    bad_geometries: list = field(default_factory=list)
    raw_issues: Counter = field(default_factory=Counter)
    slopes: dict = field(default_factory=lambda: defaultdict(set))
    raw_count: int = 0

    def counts(self):
        counts = dict(raw=self.raw_count, accepted=len(self.records), rejected=len(self.rejected),
                      duplicates_removed=len(self.duplicates))
        if counts["raw"] != sum(counts[k] for k in ("accepted", "rejected", "duplicates_removed")):
            raise RuntimeError(f"Unreconciled batch: {counts}")
        return counts


def clean_batch(name, rows, source, normalize):
    batch = Batch(raw_count=len(rows))
    exact, winners = {}, {}
    for row_no, raw in enumerate(rows, 1):
        ref = dict(file=source, collection=name, row=row_no)
        if not isinstance(raw, dict):
            result = norm.Result(errors={"invalid_record"})
        elif None in raw or (name in {"weather", "detections"} and None in raw.values()):
            result = norm.Result(errors={"csv_field_count"})
        else:
            result = normalize(raw)
        batch.raw_issues.update(result.issues | result.errors)
        # A DictReader overflow column has key None; preserve its unnamed values in the ledger.
        if isinstance(raw, dict) and None in raw:
            raw = {("extra_csv_fields" if k is None else k): v for k, v in raw.items()}
        token = encode(raw)
        if token in exact:
            batch.duplicates.append(dict(provenance=ref, reason="exact_duplicate",
                                         first_row=exact[token], raw=raw))
            continue
        exact[token] = row_no
        if result.errors:
            batch.rejected.append(dict(provenance=ref, reasons=sorted(result.errors),
                                       quality_flags=sorted(result.issues), raw=raw,
                                       geometry_errors=result.bad_geometries))
            continue
        record = result.record
        if name == "weather":
            key = record["grid_id"], record["valid_at"]
            if record["slope_deg"] is not None:
                batch.slopes[record["lat"], record["lon"]].add(record["slope_deg"])
        else:
            key = record["id"]
        if key in winners:
            first = winners[key]
            first_row = first["provenance"]["row"]
            if "duplicate_key" not in first["quality_flags"]:
                first["quality_flags"].append("duplicate_key")
                first["quality_flags"].sort()
            batch.duplicates.append(dict(provenance=ref, reason="duplicate_key",
                                         key=key, first_row=first_row, first_raw=rows[first_row-1],
                                         raw=raw))
            continue
        record.update(provenance=ref, quality_flags=sorted(result.issues), source=source)
        winners[key] = record
        batch.features.extend(result.geometries)
        batch.bad_geometries.extend(dict(provenance=ref, **g) for g in result.bad_geometries)
    batch.records = [winners[key] for key in sorted(winners)]
    if name == "weather":
        for r in batch.records:
            if len(batch.slopes[r["lat"], r["lon"]]) > 1:
                r["quality_flags"] = sorted([*r["quality_flags"], "slope_varies_at_location"])
    batch.counts()
    return batch


def time_range(times):
    return {"start": norm.iso(min(times)), "end": norm.iso(max(times))} if times else {
        "start": None, "end": None}


def distance_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 2 * 6371.0088 * math.asin(math.sqrt(min(1, h)))


def weather_grid_report(batch, as_of):
    latest = {}
    for r in batch.records:
        loc = r["lat"], r["lon"]
        latest[loc] = max(r["valid_at"], latest.get(loc, r["valid_at"]))
    return [dict(lat=loc[0], lon=loc[1], latest_valid_at=norm.iso(latest[loc]),
                 age_at_snapshot_s=(as_of-latest[loc]).total_seconds(),
                 nearest_other_grid_location_km=round(min(distance_km(loc, other)
                     for other in latest if other != loc), 3) if len(latest) > 1 else None,
                 distinct_slope_values=len(batch.slopes.get(loc, ())))
            for loc in sorted(latest)]


def assemble(rows, bbox, convention):
    batches = {}
    for name, loader in [
        ("detections", lambda r: norm.detection(r, bbox)), ("events", norm.event),
        ("weather", lambda r: norm.weather(r, bbox, convention)), ("zones", norm.zone),
        ("depots", lambda r: norm.depot(r, bbox)),
    ]:
        src = FILES.get(name, FILES["assets"])
        batches[name] = clean_batch(name, rows[name], src, loader)
    events = batches["events"]
    times = {
        "detections": [r["acquired_at"] for r in batches["detections"].records],
        "weather": [r["valid_at"] for r in batches["weather"].records],
        "event_geometries": [norm.timestamp(f["properties"]["valid_at"]) for f in events.features],
    }
    all_times = [t for group in times.values() for t in group]
    as_of = max(all_times, default=None)
    report = dict(
        counts={k: b.counts() for k, b in batches.items()},
        raw_field_issues={k: dict(b.raw_issues) for k, b in batches.items()},
        accepted_quality_flags={k: dict(Counter(f for r in b.records for f in r["quality_flags"]))
                                for k, b in batches.items()},
        duplicate_reasons={k: dict(Counter(r["reason"] for r in b.duplicates))
                           for k, b in batches.items()},
        time_ranges={k: time_range(ts) for k, ts in times.items()},
        time_range=time_range(all_times),
        weather_locations=weather_grid_report(batches["weather"], as_of),
        event_geometry_types=dict(Counter(f["geometry"]["type"] for f in events.features)),
        event_categories=dict(Counter(c["id"] for r in events.records for c in r["categories"])),
    )
    nullable = {k: [f.name for f in schema if f.nullable and f.name not in {"as_of", "generated_at"}]
                for k, schema in SCHEMAS.items()}
    nullable.update(zones=["population_estimate"], depots=["available", "battery_pct", "gust_limit_kmh"])
    report["accepted_null_counts"] = {
        k: {col: sum(r[col] is None for r in batches[k].records) for col in columns}
        for k, columns in nullable.items()
    }
    # A geometry under a removed/rejected parent inherits that disposition.
    def n_items(r):
        return len(r["geometry"]) if isinstance(r, dict) and isinstance(r.get("geometry"), list) else 0

    report["counts"]["event_geometries"] = dict(
        raw=sum(map(n_items, rows["events"])), accepted=len(events.features),
        rejected=sum(n_items(r["raw"]) for r in events.rejected) + len(events.bad_geometries),
        duplicates_removed=sum(n_items(r["raw"]) for r in events.duplicates))
    geom = report["counts"]["event_geometries"]
    if geom["raw"] != geom["accepted"] + geom["rejected"] + geom["duplicates_removed"]:
        raise RuntimeError("Unreconciled EONET geometries")
    return batches, report, as_of
