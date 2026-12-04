"""Terrain (real DEM) snapshots, optional geofence keep-out, and the terrain examples.

* ``POST /api/v1/terrain/snapshots`` fetches a DEM grid once from the Open-Meteo elevation
  API (network; only coordinates are sent) or imports saved raw responses (no network).
* ``POST /api/v1/terrain/snapshots/bundled/{name}`` imports a snapshot file shipped in
  ``data/external/`` (no network), e.g. ``dem_kabylie_0p02``.
* Pass ``feasibility_config.terrain = {snapshot_id, ceiling_amsl_m, ...}`` to the
  feasibility, coverage, mission and scenario endpoints to check and plan around terrain.
  ``feasibility_config.geofences_as_keep_out = true`` adds the organizer geofences as
  no-fly zones (an ASSUMPTION; off by default).
* Snapshots live in process memory, like the weather snapshots.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field
from shapely.geometry import mapping

from app.modules.terrain import dem
from app.modules.terrain import obstacles as obs

from .errors import ApiError

router = APIRouter(prefix="/api/v1", tags=["terrain & obstacles (simulation only)"])

ROOT = Path(__file__).resolve().parents[3]
BUNDLED_DIR = ROOT / "data" / "external"
EXAMPLES_FILE = ROOT / "data" / "synthetic" / "terrain_examples.json"
FETCHER: Optional[dem.Fetcher] = None         # tests may install a fake; None = real HTTP (paced)
ELEVATION_URL = dem.DEFAULT_URL


class TerrainSnapshotRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bbox: tuple[float, float, float, float] = Field(description="[min_lon, min_lat, max_lon, max_lat]")
    spacing_deg: float = Field(ge=0.002, le=0.1, description="grid step in degrees (0.02 ≈ 2 km)")
    responses: Optional[list[dict[str, Any]]] = Field(
        default=None, description="raw elevation responses, one per batch of 100 grid nodes: import without network")


def _err(exc: dem.TerrainError):
    raise ApiError(exc.status, exc.code, exc.message, exc.details)


def _get(snapshot_id: str) -> dem.TerrainSnapshot:
    s = obs.SNAPSHOTS.get(snapshot_id)
    if s is None:
        raise ApiError(404, "TERRAIN_SNAPSHOT_NOT_FOUND", f"unknown terrain snapshot {snapshot_id}",
                       {"snapshot_id": snapshot_id})
    return s


@router.post("/terrain/snapshots")
def create_snapshot(req: TerrainSnapshotRequest):
    try:
        snap = dem.build_terrain_snapshot(req.bbox, req.spacing_deg, responses=req.responses,
                                          fetcher=FETCHER, url=ELEVATION_URL)
    except dem.TerrainError as exc:
        _err(exc)
    obs.register(snap)
    return snap.summary()


@router.post("/terrain/snapshots/bundled/{name}")
def load_bundled(name: str):
    if not re.fullmatch(r"[a-z0-9_]{1,64}", name):
        raise ApiError(422, "INVALID_NAME", "name must match [a-z0-9_]{1,64}")
    path = BUNDLED_DIR / f"{name}.json"
    if not path.is_file():
        raise ApiError(404, "BUNDLED_TERRAIN_NOT_FOUND", f"no bundled terrain file {name}.json",
                       {"available": sorted(p.stem for p in BUNDLED_DIR.glob("dem_*.json"))})
    d = json.loads(path.read_text(encoding="utf-8"))
    try:
        snap = dem.build_terrain_snapshot(tuple(d["bbox"]), d["spacing_deg"], responses=d["responses"])
    except dem.TerrainError as exc:
        _err(exc)
    if d.get("snapshot_id") and d["snapshot_id"] != snap.snapshot_id:
        raise ApiError(422, "BUNDLED_TERRAIN_HASH_MISMATCH", "file content does not match its snapshot_id",
                       {"expected": d["snapshot_id"], "actual": snap.snapshot_id})
    obs.register(snap)
    return {**snap.summary(), "file": f"data/external/{name}.json", "fetched_at_original": d.get("fetched_at")}


@router.get("/terrain/snapshots")
def list_snapshots():
    return [s.summary() for s in obs.SNAPSHOTS.values()]


@router.get("/terrain/snapshots/{snapshot_id}")
def get_snapshot(snapshot_id: str, include_grid: bool = False, include_raw: bool = False):
    s = _get(snapshot_id)
    out = s.summary()
    if include_grid:
        out["elevations_m"] = s.elevations_m
    if include_raw:
        out["responses"] = dem.raw_responses(s)
    return out


@router.get("/terrain/snapshots/{snapshot_id}/elevation")
def elevation(snapshot_id: str, lon: float, lat: float):
    s = _get(snapshot_id)
    z = s.elevation_at(lon, lat)
    return {"snapshot_id": snapshot_id, "lon": lon, "lat": lat, "elevation_m": z,
            "data_classification": "ESTIMATED" if z is not None else None,
            "reason": None if z is not None else "OUTSIDE_SNAPSHOT_OR_MISSING_NODE"}


@router.get("/terrain/snapshots/{snapshot_id}/keep-out")
def keep_out(snapshot_id: str, ceiling_amsl_m: float = Query(gt=0), height_agl_m: float = Query(default=120.0, gt=0)):
    """Terrain keep-out polygon for a ceiling: ground above ``ceiling − height_agl`` (and missing
    nodes), each node widened to its bilinear neighbourhood. GeoJSON, EPSG:4326."""
    s = _get(snapshot_id)
    thr = ceiling_amsl_m - height_agl_m
    g = obs._terrain_keep_out(s, thr)
    return {"type": "Feature", "geometry": mapping(g) if not g.is_empty else None,
            "properties": {"snapshot_id": snapshot_id, "ceiling_amsl_m": ceiling_amsl_m,
                           "height_agl_m": height_agl_m, "ground_threshold_m": thr,
                           "data_classification": "SIMULATED",
                           "quality_flags": ["TERRAIN_FOLLOWING_FLIGHT_SYNTHETIC_ASSUMPTIONS",
                                             "KEEP_OUT_FROM_DEM_GRID_NODES"]}}


@router.get("/geofences")
def geofences():
    """The organizer geofences (protected zones for early warning). They are NOT no-fly
    zones in the data; ``geofences_as_keep_out`` treats them as such only on request."""
    feats = [{"type": "Feature", "geometry": g["geometry"],
              "properties": {k: g.get(k) for k in ("zone_id", "name", "priority", "category")}}
             for g in obs.geofences()]
    return {"type": "FeatureCollection", "features": feats,
            "note": "Protected zones from the organizer data. Used as keep-out only when "
                    "feasibility_config.geofences_as_keep_out is true (assumption)."}


@router.get("/terrain/examples")
def examples():
    """Example coverage requests on real terrain (fire placements and flight limits are SYNTHETIC)."""
    if not EXAMPLES_FILE.is_file():
        raise ApiError(404, "EXAMPLES_NOT_FOUND", "data/synthetic/terrain_examples.json is missing")
    return json.loads(EXAMPLES_FILE.read_text(encoding="utf-8"))
