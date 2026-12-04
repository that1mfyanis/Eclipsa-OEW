"""Build the offline M1 feature and weak-label snapshot."""

import argparse
import csv
import json
from collections import Counter
from contextlib import ExitStack
from datetime import date
from hashlib import sha256
from importlib.metadata import version
from math import cos, floor, pi, radians, sin
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq

from ..ingestion.export import write_json
from .behaviour import Neighbourhood, StationarySourceAnomalyDetector, behaviour, resolution
from .clustering import snapshot_clusters
from .collect import RAW, ROOT, SOURCES
from .providers import (AgriculturalCalendarProvider, DatedGeometry, FlareInventory, GeoProvider,
                        RegionalCalendar, StationSeries, VEGETATION, WorldCover, humidity_change)
from .sources import fire_history, read_archive, read_flares, read_humidity

VERSION = "thermal_features_v1"
CATEGORIES = ["sensor", "satellite", "confidence_level", "daynight", "land_cover", "previous_land_cover",
              "calendar_activity"]
NUMERIC = """frp_mw scan_m track_m hot_days_30d hot_days_7d hours_since_nearby_detection
season_sin season_cos solar_hour_sin solar_hour_cos history_span_days observed_days_30d recurrence_fraction
last_hot_days_ago detections_6h density_6h_km2 acquisition_times_6h satellites_6h continuity_hours
new_cells new_cell_fraction previous_point_count current_point_count centroid_shift_m
displacement_bearing_deg area_change_m2 area_change_m2_h frp_change_mw
comparison_gap_h stationary_baseline_days envelope_radius_m centroid_distance_m frp_baseline_mw
frp_robust_z centroid_departure_m anomaly_score tree_fraction_9 crop_fraction_9 humidity_pct
humidity_change_24h_pp humidity_age_h humidity_distance_m
wind_speed_kmh wind_from_deg slope_deg dryness grid_age_h grid_distance_m flare_distance_m
prior_burn_distance_m industrial_distance_m eonet_distance_m""".split()
FEATURE_SCHEMA = pa.schema([
    ("id", pa.string()), ("as_of", pa.timestamp("us", "UTC")), ("lat", pa.float64()), ("lon", pa.float64()),
    ("source", pa.string()), ("source_row", pa.int64()), ("split", pa.string()),
    ("scenario_id", pa.string()), ("revision", pa.int64()), ("model_version", pa.string()),
    ("quality_flags", pa.list_(pa.string())), ("review_status", pa.string()),
    ("anomaly_reasons", pa.list_(pa.string())), ("humidity_site", pa.string()), ("grid_site", pa.string()),
    ("prior_burn_source", pa.string()), ("eonet_source", pa.string()), ("industrial_source", pa.string()),
    *((k, pa.string()) for k in CATEGORIES), *((k, pa.float64()) for k in NUMERIC)])


def load_json(path):
    return json.loads(path.read_bytes())


def optional_geo(path):
    return load_json(path)["features"] if path.exists() else []


def eonet_features(clean, external):
    # Per-event publication times are absent in M0; only explicitly sourced receipts unlock rows.
    receipts = external/"eonet_availability.json"
    if not receipts.exists():
        return []
    available = load_json(receipts)
    wildfires = {r["id"] for r in pq.read_table(clean/"events.parquet").to_pylist()
                 if any(c["id"] == "wildfires" for c in r["categories"])}
    result = []
    for f in load_json(clean/"event_geometries.geojson")["features"]:
        p = f["properties"]
        receipt = available.get(f"{p['event_id']}/{p['geometry_index']}")
        if p["event_id"] in wildfires and receipt and receipt.get("source"):
            result.append(dict(f, properties={**p, "available_at": receipt["available_at"],
                                              "source": receipt["source"]}))
    return result


def split_for(row):
    # Disjoint 1-degree spatial blocks and disjoint periods, with margins at block/time edges.
    lat, lon = row["lat"], row["lon"]
    margins = [min(lat % 1, 1-lat % 1)*111, min(lon % 1, 1-lon % 1)*111*cos(radians(lat))]
    if min(margins) < 3:
        return "buffer"
    block = f"{floor(lat)},{floor(lon)}".encode()
    fold = int.from_bytes(sha256(block).digest()[:4], "big") % 10
    d = row["acquired_at"].date()
    if fold < 6 and d.year == 2023:
        return "train"
    if 6 <= fold <= 7 and date(2024, 2, 1) <= d < date(2024, 7, 1):
        return "validation"
    if fold >= 8 and date(2024, 8, 1) <= d < date(2025, 1, 1):
        return "test"
    return "context_only"


def hashed(path):
    with path.open("rb") as f:
        from hashlib import file_digest
        return file_digest(f, "sha256").hexdigest()


def write_rows(path, rows, schema=None):
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), path, compression="zstd")


def export_model_splits(stage, features, labels):
    targets = {r["id"]: int(r["weak_target"] == "presumed_vegetation") for r in labels if r["weak_target"]}
    train = [r for r in features if r["split"] == "train" and r["id"] in targets]
    predictors = [k for k in CATEGORIES+NUMERIC if len({r[k] for r in train if r[k] is not None}) > 1]
    counts = {}
    for split in ("train", "validation", "test"):
        subset = [r for r in features if r["split"] == split and r["id"] in targets]
        counts[split] = {k: sum(r[k] is not None for r in subset) for k in CATEGORIES+NUMERIC}
        with (stage/f"weak_{split}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["target", *predictors])
            for r in subset:
                writer.writerow([targets[r["id"]], *[
                    "__MISSING__" if k in CATEGORIES and r[k] is None else r[k] for k in predictors]])
    return counts, predictors


def build(clean, external, output, stride=1):
    if stride < 1:
        raise ValueError("archive stride must be positive")
    # An immutable content-addressed build also keeps prior datasets intact on a failed run.
    input_files = [p for p in external.glob("*") if p.is_file() and
                   (p.name in SOURCES or p.name in {"industrial.geojson", "calendar.geojson",
                                                    "eonet_availability.json", "observation_days.parquet"})]
    manifest = load_json(clean/"manifest.json")
    for name in ("detections.parquet", "weather.parquet", "events.parquet", "event_geometries.geojson"):
        if hashed(clean/name) != manifest["output_sha256"][name]:
            raise ValueError(f"M0 manifest mismatch: {name}")
    hashes = {p.name: hashed(p) for p in sorted(input_files)}
    code = {p.name: hashed(p) for p in sorted(Path(__file__).parent.glob("*.py"))}
    inputs = dict(external=hashes, m0_manifest=hashed(clean/"manifest.json"), stride=stride, code=code,
                  runtime={k:version(k) for k in ("pyarrow","numpy","scipy","shapely","tifffile","openpyxl")})
    key = sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()[:16]
    output.mkdir(parents=True, exist_ok=True)
    dest = output/key
    if dest.exists():
        prior = load_json(dest/"report.json")
        if prior["inputs"] != inputs or any(hashed(dest/k) != v for k, v in prior["output_sha256"].items()):
            raise ValueError(f"Modified feature bundle: {dest}")
        return dest
    det = pq.read_table(clean/"detections.parquet", columns=[
        "id","lat","lon","acquired_at","sensor","satellite","daynight","confidence_level","frp_mw",
        "scan_m","track_m","source","quality_flags","provenance"]).to_pylist()
    for r in det:
        r["source_row"] = r["provenance"]["row"]
    archive, rejected, audit = read_archive(external)
    rh, humidity_audit = read_humidity(external)
    sites, burns = read_flares(external), fire_history(external)
    grid = pq.read_table(clean/"weather.parquet", columns=[
        "lat","lon","valid_at","grid_id","wind_speed_kmh","wind_from_deg","slope_deg","dryness"]).to_pylist()
    for r in grid:
        r["site"] = r["grid_id"]
    report = dict(inputs=inputs, source_urls={n:SOURCES[n] for n in hashes if n in SOURCES},
                  archive_audit=audit, humidity_audit=humidity_audit, flare_sites=len(sites),
                  historical_burn_polygons=len(burns), model_version=VERSION, scenario_id="baseline", revision=0,
                  archive_weak_labels=dict(Counter(r["weak_label"] or "unlabeled" for r in archive)),
                  missing_downloads=sorted(set(SOURCES)-hashes.keys()), datasets={},
                  categorical_predictors=CATEGORIES, numeric_predictors=NUMERIC)
    with TemporaryDirectory(dir=output) as tmp, ExitStack() as stack:
        stage = Path(tmp)/key
        stage.mkdir()
        for name, data in [("firms_history", archive), ("humidity", rh), ("flare_sites", sites)]:
            if data:
                write_rows(stage/f"{name}.parquet", data)
        write_json(stage/"archive_rejections.json", rejected)
        write_json(stage/"historical_burns.geojson", dict(type="FeatureCollection", features=burns))
        cover = WorldCover(sorted(external.glob("ESA_WorldCover_10m_2021_v200_*_Map.tif")), stack)
        humidity = StationSeries(rh, ["humidity_pct"], "humidity", 50000, 3, delay_s=3600)
        weather = StationSeries(grid, ["wind_speed_kmh","wind_from_deg","slope_deg","dryness"], "grid", 100000, 6)
        empty_weather = StationSeries([], weather.fields, "grid", 100000, 6)
        flares = FlareInventory(sites)
        disaster = DatedGeometry(burns)
        industrial = DatedGeometry(optional_geo(external/"industrial.geojson"))
        events = DatedGeometry(eonet_features(clean, external))
        calendar: AgriculturalCalendarProvider = RegionalCalendar(optional_geo(external/"calendar.geojson"))
        detector = StationarySourceAnomalyDetector()
        opportunities = {}
        mask_file = external/"observation_days.parquet"
        if mask_file.exists():
            for mask in pq.read_table(mask_file).to_pylist():
                if mask["radius_m"] == 1000 and mask["source"] and mask["usable"] is True:
                    opportunities.setdefault((mask["domain"], mask["id"]), []).append(
                        ((mask["day"]-date(1970,1,1)).days, mask["available_at"]))
        labels = []
        for domain, rows in [("archive", archive), ("organizer", det)]:
            if not rows:
                report["datasets"][domain] = {"feature_rows": 0}
                continue
            idx = Neighbourhood(rows)
            start = min(r["acquired_at"] for r in rows)
            providers: list[GeoProvider] = [cover, humidity, flares, weather if domain=="organizer" else empty_weather]
            features = []
            for r in sorted(rows, key=lambda r: (r["acquired_at"], r["id"])):
                if domain == "archive" and int(r["id"][:16],16) % stride:
                    continue
                lat, lon, at = r["lat"], r["lon"], r["acquired_at"]
                f = {k:r[k] for k in ("id","lat","lon","source","source_row","sensor","satellite",
                                       "frp_mw","scan_m","track_m","daynight","confidence_level")}
                f.update(as_of=at, model_version=VERSION, scenario_id="baseline", revision=0,
                         quality_flags=[v for v in r["quality_flags"] if v != "duplicate_key"],
                         history_span_days=min(30.,(at-start).total_seconds()/86400),
                         split=split_for(r) if domain=="archive" else "inference")
                for provider in providers:
                    f.update(provider.sample(lat, lon, at))
                f["humidity_change_24h_pp"] = humidity_change(humidity, lat, lon, at, f)
                annual = 2*pi*(at.timetuple().tm_yday-1)/((date(at.year+1,1,1)-date(at.year,1,1)).days)
                solar = 2*pi*((at.hour+at.minute/60+at.second/3600)/24 + lon/360)
                f.update(season_sin=sin(annual), season_cos=cos(annual),
                         solar_hour_sin=sin(solar), solar_hour_cos=cos(solar))
                for prefix, index, days in [("prior_burn",disaster,None), ("industrial",industrial,None),
                                            ("eonet",events if domain=="organizer" else None,7)]:
                    hits = index.nearby(lat, lon, at, 25000, days) if index else []
                    f[prefix+"_distance_m"] = hits[0][0] if hits else None
                    f[prefix+"_source"] = hits[0][1]["source"] if hits else None
                masks = opportunities.get((domain, r["id"]), [])
                days = {day for day, issued in masks if issued and issued <= at}
                f.update(behaviour(idx, r, detector, f["land_cover"] in VEGETATION, days or None))
                prev_lat, prev_lon = f.pop("previous_centroid_lat"), f.pop("previous_centroid_lon")
                f["previous_land_cover"] = cover.cover(prev_lat, prev_lon, at) if prev_lat is not None else None
                f["calendar_activity"] = calendar.season(lat, lon, at)
                f["review_status"] = review(f)
                features.append(f)
                if domain == "archive":
                    labels.append(dict(id=r["id"], split=f["split"], weak_target=r["weak_label"],
                                       grade="FIRMS_INFERRED" if r["weak_label"] else None,
                                       source=r["source"], source_row=r["source_row"]))
            write_rows(stage/f"{domain}_features.parquet", features, FEATURE_SCHEMA)
            report["datasets"][domain] = dict(feature_rows=len(features), input_rows=len(rows),
                start=start.isoformat(), end=max(r["acquired_at"] for r in rows).isoformat(),
                non_null={k:sum(r.get(k) is not None for r in features) for k in CATEGORIES+NUMERIC},
                reviews=dict(Counter(r["review_status"] for r in features)))
            if domain == "archive":
                report["split_feature_coverage"], report["training_columns"] = export_model_splits(
                    stage, features, labels)
        if labels:
            write_rows(stage/"weak_labels.parquet", labels)
        report["split_label_counts"] = {s:dict(Counter(r["weak_target"] or "unlabeled"
            for r in labels if r["split"]==s)) for s in sorted({r["split"] for r in labels})}
        if det:
            write_rows(stage/"latest_neighbourhood_clusters.parquet", snapshot_clusters(det, max(
                r["acquired_at"] for r in det)))
        report["output_sha256"] = {p.name: hashed(p) for p in sorted(stage.iterdir())}
        write_json(stage/"report.json", report)
        try:
            stage.rename(dest)
        except FileExistsError:
            if load_json(dest/"report.json") != load_json(stage/"report.json"):
                raise
    return dest


def review(f):
    if (f["previous_land_cover"] == "cropland" and f["land_cover"] in VEGETATION
            and (f["previous_point_count"] or 0) >= 2 and (f["current_point_count"] or 0) >= 2
            and f["new_cells"] and (f["centroid_shift_m"] or 0) > (resolution(f) or float("inf"))):
        return "REASSESS_CROPLAND_ESCAPE"
    if f["anomaly_score"]:
        return "REASSESS_STATIONARY_SOURCE"
    return "UNKNOWN"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--clean", type=Path, default=ROOT/"data/clean")
    cli.add_argument("--external", type=Path, default=RAW)
    cli.add_argument("--output", type=Path, default=ROOT/"data/derived/thermal")
    cli.add_argument("--archive-stride", type=int, default=1, help="Use one of N hash buckets; default covers every row")
    args = cli.parse_args()
    print(build(args.clean, args.external, args.output, args.archive_stride), flush=True)
