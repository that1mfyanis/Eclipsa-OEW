"""Read-only access to the selected M0 baseline (snapshot B, schema m0.1).

Converts organizer units to internal SI units exactly once, at this boundary.
Depot operational state (availability, battery, gust limit) is null in the
baseline and stays ``None`` (UNKNOWN) here.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from functools import cached_property, lru_cache
from pathlib import Path

import pyarrow.parquet as pq

from app.core.contracts import DataClassification, Depot, Provenance, UAVProfile
from app.core.units import kmh_to_ms, min_to_s

from .verify_m0 import DEFAULT_BUNDLE, EXPECTED_MANIFEST_SHA256, ROOT

SYNTHETIC_INCIDENTS = ROOT / "data/synthetic/incident_polygons.geojson"

# Columns served as M0 stored them. ``as_of``, ``generated_at`` and ``model_version`` are the same on
# every row and come from the manifest instead.
DETECTION_COLUMNS = ["id", "lat", "lon", "acquired_at", "frp_mw", "confidence_raw", "confidence_level",
                     "satellite", "sensor", "daynight", "scan_m", "track_m", "synthetic", "scenario_id",
                     "revision", "source", "provenance", "quality_flags", "raw"]
EVENT_COLUMNS = ["id", "title", "categories", "sources", "closed", "scenario_id", "revision", "source",
                 "provenance", "quality_flags"]


def _parse_ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


class Baseline:
    def __init__(self, bundle: Path = DEFAULT_BUNDLE):
        self.bundle = Path(bundle)
        mpath = self.bundle / "manifest.json"
        self.manifest_sha256 = hashlib.sha256(mpath.read_bytes()).hexdigest()
        if self.manifest_sha256 != EXPECTED_MANIFEST_SHA256:
            raise ValueError("baseline manifest does not match the selected snapshot B")
        self.manifest = json.loads(mpath.read_text(encoding="utf-8"))
        self.as_of = _parse_ts(self.manifest["as_of"])
        self.revision_id = f"{self.manifest['scenario_id']}:{self.manifest['revision']}"

    def provenance(self, artifact: str, **detail) -> Provenance:
        return Provenance(source=f"m0-baseline-B:{artifact}",
                          detail={"manifest_sha256": self.manifest_sha256,
                                  "artifact_sha256": self.manifest["output_sha256"].get(artifact), **detail})

    def depots(self) -> list[Depot]:
        rows = json.loads((self.bundle / "depots.json").read_text(encoding="utf-8"))
        out = []
        for r in rows:
            prov = self.provenance("depots.json", row=r["provenance"]["row"])
            profile = UAVProfile(
                model=r["uav_model"],
                max_battery_s=min_to_s(r["max_battery_min"]),
                cruise_airspeed_ms=kmh_to_ms(r["cruise_airspeed_kmh"]),
                sensor_swath_m=r["sensor_swath_m"],
                max_sustained_wind_ms=kmh_to_ms(r["max_safe_wind_kmh"]),
                max_gust_ms=None if r.get("gust_limit_kmh") is None else kmh_to_ms(r["gust_limit_kmh"]),
                return_reserve_fraction=r["mandatory_rtb_reserve_pct"] / 100.0,
                provenance=prov,
            )
            out.append(Depot(depot_id=r["id"], name=r["name"], lon=r["lon"], lat=r["lat"], profile=profile,
                             available=r.get("available"), battery_pct=r.get("battery_pct"),
                             data_classification=DataClassification.SYNTHETIC, provenance=prov))
        return sorted(out, key=lambda d: d.depot_id)

    def weather_rows(self) -> list[dict]:
        cols = ["grid_id", "lat", "lon", "valid_at", "wind_speed_kmh", "wind_from_deg", "provenance"]
        return pq.read_table(self.bundle / "weather.parquet", columns=cols).to_pylist()

    def zones(self) -> dict:
        return json.loads((self.bundle / "zones.geojson").read_text(encoding="utf-8"))

    @cached_property
    def detections(self) -> list[dict]:
        """The FIRMS detections as M0 stored them, newest first (ties by id). Unknown values stay None."""
        rows = pq.read_table(self.bundle / "detections.parquet", columns=DETECTION_COLUMNS).to_pylist()
        rows.sort(key=lambda r: r["id"])
        rows.sort(key=lambda r: r["acquired_at"], reverse=True)
        return rows

    @cached_property
    def detections_by_id(self) -> dict[str, dict]:
        return {r["id"]: r for r in self.detections}

    @cached_property
    def events(self) -> list[dict]:
        """The EONET events with their geometries (``event_geometries.geojson``), newest first.

        ``latest_valid_at`` is the latest ``valid_at`` of the event's geometries, or None."""
        rows = pq.read_table(self.bundle / "events.parquet", columns=EVENT_COLUMNS).to_pylist()
        fc = json.loads((self.bundle / "event_geometries.geojson").read_text(encoding="utf-8"))
        geoms: dict[str, list[dict]] = {}
        for f in fc["features"]:
            p = f.get("properties") or {}
            valid_at = p.get("valid_at")
            geoms.setdefault(p.get("event_id"), []).append({
                "geometry": f["geometry"], "geometry_index": p.get("geometry_index"),
                "valid_at": _parse_ts(valid_at) if valid_at else None,
                "quality_flags": p.get("quality_flags") or []})
        for r in rows:
            g = sorted(geoms.get(r["id"], []), key=lambda x: x["geometry_index"] or 0)
            r["geometries"] = g
            r["latest_valid_at"] = max((x["valid_at"] for x in g if x["valid_at"]), default=None)
        rows.sort(key=lambda r: r["id"])
        rows.sort(key=lambda r: r["latest_valid_at"].timestamp() if r["latest_valid_at"] else float("-inf"),
                  reverse=True)
        return rows

    @cached_property
    def quality_report(self) -> dict:
        return json.loads((self.bundle / "quality_report.json").read_text(encoding="utf-8"))

    def quarantine_records(self, collection: str, kind: str) -> list[dict]:
        """Records M0 set aside for one collection: ``duplicates`` or ``rejected`` (with reasons)."""
        path = self.bundle / "quarantine" / f"{collection}_{kind}.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    @cached_property
    def quarantine_counts(self) -> dict[str, dict[str, int]]:
        out: dict[str, dict[str, int]] = {}
        for p in sorted((self.bundle / "quarantine").glob("*.jsonl")):
            collection, _, kind = p.stem.rpartition("_")
            out.setdefault(collection, {})[kind] = sum(
                1 for line in p.read_text(encoding="utf-8").splitlines() if line.strip())
        return out

    @cached_property
    def artifact_check(self) -> dict:
        """Hash every artifact the manifest lists and compare with the manifest (read-only, once)."""
        expected = self.manifest.get("output_sha256") or {}
        missing, mismatched = [], []
        for name, sha in sorted(expected.items()):
            p = self.bundle / name
            if not p.is_file():
                missing.append(name)
            elif hashlib.sha256(p.read_bytes()).hexdigest() != sha:
                mismatched.append(name)
        return {"checked": len(expected), "missing": missing, "mismatched": mismatched}


@lru_cache(maxsize=4)
def load_baseline(bundle: str = str(DEFAULT_BUNDLE)) -> Baseline:
    return Baseline(Path(bundle))


def load_synthetic_incidents(path: Path = SYNTHETIC_INCIDENTS) -> dict[str, dict]:
    fc = json.loads(Path(path).read_text(encoding="utf-8"))
    return {f["id"]: f for f in fc["features"]}
