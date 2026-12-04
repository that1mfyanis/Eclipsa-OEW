"""Read-only access to the selected M0 baseline (snapshot B, schema m0.1).

Converts organizer units to internal SI units exactly once, at this boundary.
Depot operational state (availability, battery, gust limit) is null in the
baseline and stays ``None`` (UNKNOWN) here.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import pyarrow.parquet as pq

from app.core.contracts import DataClassification, Depot, Provenance, UAVProfile
from app.core.units import kmh_to_ms, min_to_s

from .verify_m0 import DEFAULT_BUNDLE, EXPECTED_MANIFEST_SHA256, ROOT

SYNTHETIC_INCIDENTS = ROOT / "data/synthetic/incident_polygons.geojson"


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


@lru_cache(maxsize=4)
def load_baseline(bundle: str = str(DEFAULT_BUNDLE)) -> Baseline:
    return Baseline(Path(bundle))


def load_synthetic_incidents(path: Path = SYNTHETIC_INCIDENTS) -> dict[str, dict]:
    fc = json.loads(Path(path).read_text(encoding="utf-8"))
    return {f["id"]: f for f in fc["features"]}
