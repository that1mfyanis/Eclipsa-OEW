"""Register P1 incident footprints in P3 and run P2 and P3 on them (audit section 4B).

The brief defines an incident as a cluster of linked thermal detections with an estimated boundary
polygon, distinct from a ground-verified burn perimeter. The repository's only such polygons are the
ThermoSense operational footprints: clusters of the M0 FIRMS detections (baseline B) drawn as alpha
shapes over their last observation window. Only VEGETATION_FIRE_CANDIDATE footprints are imported;
stationary heat sources are not fires.

For each incident not yet in P3:

1. P3 incident with the footprint. Provenance OBSERVED (built from observations, not simulated); the
   ``source`` text says that it is an estimated footprint, not a verified perimeter.
2. P2 spread (1, 3 and 6 h; optimistic, baseline, pessimistic) with the M0 weather: the nearest grid
   point within 75 km, at the latest hour not after the footprint's last observation and at most 3 h
   before it (the drone API's weather limits). Future weather is never used.
3. P2 threat assessment against the protected zones: an overlap with the footprint gives ETI 0.
4. P3 snapshot and alert evaluation. A zone counts as threatened when P2 finds an IMPACT in any of the
   three scenarios, which is how P3 already picks a zone's threat (the earliest IMPACT). Incident FRP
   stays null: the specification defines no incident FRP aggregate, so the window's FRP figures are
   kept in ``measurements`` instead.

Without usable weather there is no spread run. The footprint's overlaps are then checked directly
(ETI 0) and the snapshot records why.

An incident that already has a snapshot is never touched again. ThermoSense cluster ids are not stable
across runs (no incident tracking yet), so a new footprint revision cannot be matched to an existing
incident. An incident created by an earlier import that stopped before its snapshot is completed.
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from .schemas import (
    GeometryProvenance,
    IncidentCreate,
    IncidentSnapshot,
    SimulationRequest,
    WeatherClassification,
    WeatherRecord,
)
from .service import P2P3Service
from .spatial import geometry_from_geojson, haversine_m

LOGGER = logging.getLogger("p2p3.incident_import")

_INCIDENTS_DIR = Path("data/ml/recovery/thermosense_amse/short_history/incidents")
FOOTPRINTS_PATH = _INCIDENTS_DIR / "footprints/operational_fire_footprints.geojson"
CLUSTERED_DETECTIONS_PATH = _INCIDENTS_DIR / "clustered_detections.parquet"
WEATHER_PATH = Path("data/clean/weather.parquet")

FIRE_DECISION = "VEGETATION_FIRE_CANDIDATE"
# The drone API's limits for usable weather (backend/app/modules/feasibility/config.py).
MAX_WEATHER_DISTANCE_M = 75_000.0
MAX_WEATHER_AGE_S = 3 * 3600.0
SNAPSHOT_SOURCE = "p1-footprint-import"
SOURCE_PREFIX = "ThermoSense"
THREAT_RULE = ("A zone is threatened when P2 finds an IMPACT within 6 h in any scenario (optimistic, "
               "baseline or pessimistic). An overlap with the footprint gives ETI 0.")
_WEATHER_COLUMNS = ["grid_id", "lat", "lon", "valid_at", "wind_speed_kmh", "wind_from_deg", "dryness",
                    "gust_kmh", "source", "scenario_id", "revision"]


def import_incident_footprints(
    service: P2P3Service,
    footprints_path: str | Path = FOOTPRINTS_PATH,
    weather_path: str | Path = WEATHER_PATH,
    detections_path: str | Path | None = CLUSTERED_DETECTIONS_PATH,
) -> dict[str, Any]:
    """Import every fire-candidate footprint that P3 does not hold yet; returns what was done."""
    footprints_path = Path(footprints_path)
    raw = footprints_path.read_bytes()
    collection = json.loads(raw)
    sha256 = hashlib.sha256(raw).hexdigest()
    weather = pq.read_table(Path(weather_path), columns=_WEATHER_COLUMNS).to_pylist()
    detections = None
    if detections_path is not None and Path(detections_path).exists():
        detections = pq.read_table(Path(detections_path), columns=["id", "as_of", "frp_mw", "cluster_id"]).to_pylist()

    result: dict[str, Any] = {"source": footprints_path.name, "source_sha256": sha256, "imported": [],
                              "skipped_existing": [], "skipped_not_fire": [], "errors": []}
    for feature in collection.get("features") or []:
        props = feature.get("properties") or {}
        incident_id = props.get("incident_id")
        if not incident_id:
            result["errors"].append({"incident_id": None, "error": "feature without incident_id"})
            continue
        if props.get("incident_decision") != FIRE_DECISION:
            result["skipped_not_fire"].append(incident_id)
            continue
        source = _incident_source(props, footprints_path)
        existing = service.database.one("SELECT source FROM incidents WHERE id=?", (incident_id,))
        if existing is not None:
            has_snapshot = service.database.one(
                "SELECT 1 FROM incident_snapshots WHERE incident_id=? LIMIT 1", (incident_id,))
            if has_snapshot is not None or existing["source"] != source:
                result["skipped_existing"].append(incident_id)
                continue
        try:
            result["imported"].append(_import_one(
                service, feature, props, source, sha256, footprints_path.name, weather, detections,
                create=existing is None))
        except (KeyError, ValueError) as exc:
            result["errors"].append({"incident_id": incident_id, "error": str(exc)})
    return result


def _incident_source(props: dict[str, Any], path: Path) -> str:
    return (f"{SOURCE_PREFIX} {props.get('footprint_type', 'operational')} footprint, revision "
            f"{props.get('revision')} ({path.name}); estimated from FIRMS detections, not a verified burn perimeter")


def _import_one(
    service: P2P3Service, feature: dict[str, Any], props: dict[str, Any], source: str, sha256: str,
    file_name: str, weather: list[dict[str, Any]], detections: list[dict[str, Any]] | None, *, create: bool,
) -> dict[str, Any]:
    incident_id = props["incident_id"]
    observed_at = _utc(props["observation_end"])
    if create:
        service.create_incident(IncidentCreate(
            id=incident_id, observed_geometry=feature["geometry"], observed_at=observed_at,
            source=source, provenance=GeometryProvenance.OBSERVED,
        ))
    incident = service.get_incident(incident_id)
    footprint = geometry_from_geojson(incident["observed_geometry"])
    centroid = footprint.centroid

    pick, weather_reason = _pick_weather(weather, centroid.x, centroid.y, observed_at)
    weather_info: dict[str, Any]
    spread: dict[str, Any] | None = None
    if pick is not None:
        row, distance_m, age_s = pick
        record = _weather_record(row)
        dryness = row["dryness"] if row["dryness"] is not None and 0 <= row["dryness"] <= 1 else None
        request = SimulationRequest(incident_id=incident_id, weather=[record],
                                    **({"dryness_index": dryness} if dryness is not None else {}))
        simulation = service.run_simulation(request)
        impact = [t for t in simulation["threats"] if t["eti_status"] == "IMPACT"]
        zone_ids = sorted({t["protected_zone_id"] for t in impact})
        minimum_eti = min((t["eti_minutes"] for t in impact if t["eti_minutes"] is not None), default=None)
        weather_info = {
            "grid_id": row["grid_id"], "latitude": row["lat"], "longitude": row["lon"],
            "valid_at": row["valid_at"].isoformat(), "distance_m": round(distance_m, 1), "age_s": round(age_s, 1),
            "wind_speed_kmh": row["wind_speed_kmh"], "wind_from_deg": row["wind_from_deg"],
            "gust_kmh": row["gust_kmh"], "dryness": row["dryness"], "dryness_used": request.dryness_index,
            "source": record.source, "classification": str(record.classification),
        }
        spread = {"run_id": simulation["run_id"], "scenarios": [str(s) for s in request.scenarios],
                  "default_fuel": request.default_fuel, "horizons_minutes": [60, 180, 360]}
        wind_kmh = row["wind_speed_kmh"]
    else:
        # No spread run: only what the footprint already overlaps is known (ETI 0).
        zones = service.zones.list()
        zone_ids = sorted(z["id"] for z in zones if footprint.intersects(geometry_from_geojson(z["geometry"])))
        minimum_eti = 0 if zone_ids else None
        weather_info = {"unavailable": weather_reason}
        wind_kmh = None

    snapshot = IncidentSnapshot(
        timestamp=observed_at,
        frp_mw=None,
        footprint_area_m2=incident["observed_area_m2"],
        spread_rate_m_min=None,
        dangerous_wind_kmh=wind_kmh,
        minimum_eti_minutes=minimum_eti,
        threatened_zone_ids=zone_ids,
        source=SNAPSHOT_SOURCE,
        measurements={
            "footprint": {
                "file": file_name, "sha256": sha256, "revision": props.get("revision"),
                "scenario_id": props.get("scenario_id"), "footprint_type": props.get("footprint_type"),
                "incident_decision": props.get("incident_decision"),
                "observation_start": props.get("observation_start"), "observation_end": props.get("observation_end"),
                "observations": props.get("observations"), "area_km2": props.get("area_km2"),
                "method": "alpha shape", "alpha_radius_m": props.get("alpha_radius_m"),
                "verified_perimeter": False,
            },
            "frp_window": _frp_window(detections, incident_id, props),
            "weather": weather_info,
            "spread": spread,
            "threat_rule": THREAT_RULE if spread is not None else
            "No spread run (no usable weather): only zones that the footprint overlaps (ETI 0).",
        },
    )
    evaluation = service.evaluate_alerts(incident_id, snapshot)
    LOGGER.info("Imported incident %s: state %s, threatened zones %s", incident_id, evaluation["state"], zone_ids)
    return {"incident_id": incident_id, "state": evaluation["state"], "threatened_zone_ids": zone_ids,
            "minimum_eti_minutes": minimum_eti, "weather": weather_info, "spread_run_id": spread and spread["run_id"],
            "alerts": evaluation["alerts"]}


def _pick_weather(
    rows: list[dict[str, Any]], lon: float, lat: float, observed_at: datetime,
) -> tuple[tuple[dict[str, Any], float, float] | None, str | None]:
    """The nearest grid point within the distance limit, then its latest record not after ``observed_at``."""
    best: tuple[dict[str, Any], float, float] | None = None
    for row in rows:
        valid_at = row["valid_at"]
        if valid_at is None or valid_at > observed_at:
            continue
        age_s = (observed_at - valid_at).total_seconds()
        if age_s > MAX_WEATHER_AGE_S or row["wind_speed_kmh"] is None or row["wind_from_deg"] is None:
            continue
        distance_m = haversine_m(lon, lat, row["lon"], row["lat"])
        if distance_m > MAX_WEATHER_DISTANCE_M:
            continue
        if best is None or (distance_m, age_s) < (best[1], best[2]):
            best = (row, distance_m, age_s)
    if best is None:
        return None, (f"no weather record within {MAX_WEATHER_DISTANCE_M / 1000:.0f} km and "
                      f"{MAX_WEATHER_AGE_S / 3600:.0f} h before the last observation")
    return best, None


def _weather_record(row: dict[str, Any]) -> WeatherRecord:
    missing = ["temperature_c", "relative_humidity_pct", "precipitation_mm"]
    if row["gust_kmh"] is None:
        missing.insert(0, "wind_gusts_kmh")
    return WeatherRecord(
        latitude=row["lat"], longitude=row["lon"], timestamp=row["valid_at"],
        wind_speed_kmh=row["wind_speed_kmh"], wind_direction_from_deg=row["wind_from_deg"] % 360.0,
        wind_gusts_kmh=row["gust_kmh"],
        source=f"{row['source']} (M0 {row['scenario_id']} revision {row['revision']}, grid {row['grid_id']})",
        # P2's own loader for this organizer grid classifies it SYNTHETIC (p2p3/datasets.py).
        classification=WeatherClassification.SYNTHETIC,
        missing_fields=missing,
    )


def _frp_window(detections: list[dict[str, Any]] | None, incident_id: str, props: dict[str, Any]) -> dict[str, Any] | None:
    """FRP of the cluster's detections inside the footprint's observation window, as stored (unknown stays unknown)."""
    if detections is None or not props.get("observation_start") or not props.get("observation_end"):
        return None
    start, end = _utc(props["observation_start"]), _utc(props["observation_end"])
    rows = [d for d in detections if d["cluster_id"] == incident_id and d["as_of"] is not None and start <= d["as_of"] <= end]
    known = [d["frp_mw"] for d in rows if d["frp_mw"] is not None]
    return {
        "start": start.isoformat(), "end": end.isoformat(), "detections": len(rows), "frp_known": len(known),
        "frp_max_mw": max(known) if known else None,
        "frp_sum_mw": round(sum(known), 2) if known else None,
        "note": "every detection in the window, all sensors and passes together",
    }


def _utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError(f"timestamp without timezone: {value}")
    return parsed
