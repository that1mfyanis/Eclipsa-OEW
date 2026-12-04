"""Normalize external observations and independently published context."""

import csv
import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from zipfile import ZipFile

from openpyxl import load_workbook
from shapely.geometry import shape

from ..ingestion.normalize import confidence, number, position, timestamp


def read_archive(folder):
    records, issues, counts = [], [], {}
    seen = set()
    for path in sorted(folder.glob("*_Algeria.csv")):
        if path.name == "viirs-snpp_2021_Algeria.csv":
            continue
        tally = Counter()
        with path.open(encoding="utf-8-sig", newline="") as f:
            for line, raw in enumerate(csv.DictReader(f), 1):
                tally["raw"] += 1
                try:
                    lat, lon = position(raw["latitude"], raw["longitude"])
                    clock = raw["acq_time"].zfill(4)
                    dt = datetime.strptime(raw["acq_date"]+" "+clock, "%Y-%m-%d %H%M").replace(tzinfo=UTC)
                    sensor = raw["instrument"]
                    platform = {("VIIRS", "N"): "VIIRS_SNPP", ("MODIS", "Terra"): "MODIS_TERRA",
                                ("MODIS", "Aqua"): "MODIS_AQUA"}[sensor, raw["satellite"]]
                except (KeyError, ValueError) as exc:
                    issues.append(dict(file=path.name, row=line, reason=str(exc)))
                    tally["rejected"] += 1
                    continue
                # Only complete equal source payloads represent duplicates, including across files.
                digest = hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()
                if digest in seen:
                    tally["duplicate"] += 1
                    continue
                seen.add(digest)
                flags = set()
                frp = number(raw["frp"])
                if frp is None or frp < 0:
                    flags.add("invalid_or_missing_frp")
                    frp = None
                dn = raw["daynight"] if raw["daynight"] in {"D", "N"} else None
                # Only the standard versions in this collection carry the documented inferred type.
                std = (sensor, raw["version"]) in {("MODIS", "61.03"), ("VIIRS", "2")}
                kind = raw.get("type")
                label = {"0": "presumed_vegetation", "2": "static_land"}.get(kind) if std else None
                locator = hashlib.sha256(f"{path.name}:{line}".encode()).hexdigest()
                records.append(dict(id=locator, lat=lat, lon=lon, acquired_at=dt, sensor=sensor,
                                    satellite=platform, daynight=dn, frp_mw=frp,
                                    confidence_level=confidence(raw["confidence"], sensor, flags),
                                    scan_m=positive_km(raw.get("scan")), track_m=positive_km(raw.get("track")),
                                    quality_flags=sorted(flags), source=path.name, source_row=line,
                                    product_version=raw["version"], inferred_type=kind, weak_label=label))
                tally["accepted"] += 1
        counts[path.name] = dict(tally)
    return records, issues, counts


def positive_km(raw):
    value = number(raw)
    return value*1000 if value is not None and value > 0 else None


def read_humidity(folder):
    rows, counts = [], Counter()
    seen = set()
    for path in sorted(folder.glob("metar_*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as f:
            for line, raw in enumerate(csv.DictReader(f), 1):
                counts["raw"] += 1
                rh, dt = number(raw["relh"]), timestamp(raw["valid"])
                try:
                    lat, lon = position(raw["lat"], raw["lon"])
                except ValueError:
                    counts["invalid_location"] += 1
                    continue
                if rh is None or not 0 <= rh <= 100 or dt is None or not raw["station"]:
                    counts["missing_or_invalid"] += 1
                    continue
                key = raw["station"], dt
                if key in seen:
                    counts["duplicate_key"] += 1
                    continue
                seen.add(key)
                rows.append(dict(site=key[0], valid_at=dt, humidity_pct=rh, lat=lat, lon=lon,
                                 source=path.name, source_row=line))
                counts["accepted"] += 1
    return rows, dict(counts)


def read_flares(folder):
    path = folder/"flare_sites_2023.xlsx"
    if not path.exists():
        return []
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        cells = workbook["All flare detections"].values
        cols = next(cells)
        sites = {}
        for line, values in enumerate(cells, 2):
            r = dict(zip(cols, values))
            if r["country"] == "Algeria" and r["type"] == "flare":
                lat, lon = position(r["lat"], r["lon"])
                sites.setdefault((lat, lon), dict(lat=lat, lon=lon, source=path.name, source_row=line))
        return list(sites.values())
    finally:
        workbook.close()


def fire_history(folder):
    features = []
    for path in sorted(folder.glob("EMSR533_*_vector.zip")):
        with ZipFile(path) as z:
            name, = [p for p in z.namelist() if "observedEventA" in p and p.endswith(".json")]
            layer = json.loads(z.read(name))
            if layer.get("crs", {}).get("properties", {}).get("name", "CRS84").split(":")[-1] != "CRS84":
                raise ValueError("Expected longitude,latitude CEMS layer")
            for i, f in enumerate(layer["features"]):
                if f["properties"]["notation"] != "Burnt area":
                    continue
                geom = shape(f["geometry"])
                if geom.is_empty or not geom.is_valid:
                    continue
                features.append(dict(type="Feature", geometry=f["geometry"], properties=dict(
                    source=path.name, member=name, source_index=i, activation="EMSR533",
                    valid_at="2021-08-16T00:00:00Z", available_at="2021-08-17T00:00:00Z")))
    return features
