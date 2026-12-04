"""Real terrain elevation (DEM) snapshots from the Open-Meteo elevation API.

``https://api.open-meteo.com/v1/elevation?latitude=..&longitude=..`` returns ground
elevation (m above sea level) from the Copernicus DEM GLO-90 (90 m) for up to 100
coordinates per request. A *snapshot* samples it on a regular lon/lat grid over a
bounding box, once, and is never refreshed in place: its id is the SHA-256 of the
request and the responses, so every result computed from it is reproducible.

* The grid values are a measured surface-model product (classified OBSERVED); a value
  at a point between grid nodes is bilinear interpolation (ESTIMATED). Copernicus is a
  surface model: it includes canopy and buildings.
* A null elevation stays missing; any interpolation touching it returns None.
* Only coordinates are sent; network access happens only on an explicit request.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from pydantic import BaseModel, Field

from app.core.contracts import DataClassification

DEFAULT_URL = "https://api.open-meteo.com/v1/elevation"
SOURCE = "open-meteo:elevation-api:copernicus-dem-glo-90"
BATCH = 100
MAX_POINTS = 6400

Fetcher = Callable[[str, dict, float], Any]


class TerrainError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Any = None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


class TerrainSnapshot(BaseModel):
    snapshot_id: str
    mode: str                                     # FETCHED | IMPORTED
    source: str = SOURCE
    source_url: str
    bbox: tuple[float, float, float, float]       # min_lon, min_lat, max_lon, max_lat (grid extent)
    spacing_deg: float
    nx: int
    ny: int
    elevations_m: list[list[Optional[float]]]     # [row j (south -> north)][col i (west -> east)]
    fetched_at: Optional[datetime] = None
    response_sha256: str
    missing_points: int
    min_elevation_m: Optional[float]
    max_elevation_m: Optional[float]
    data_classification: DataClassification = DataClassification.OBSERVED
    quality_flags: list[str] = Field(default_factory=lambda: [
        "DEM_COPERNICUS_GLO90_SURFACE_MODEL_INCLUDES_CANOPY_AND_BUILDINGS",
        "DEM_SAMPLED_ON_REGULAR_GRID", "POINT_VALUES_BILINEAR_INTERPOLATION_ESTIMATED"])

    def summary(self) -> dict:
        return self.model_dump(mode="json", exclude={"elevations_m"})

    # ------------------------------------------------------------------ lookup
    def node(self, i: int, j: int) -> tuple[float, float]:
        return self.bbox[0] + i * self.spacing_deg, self.bbox[1] + j * self.spacing_deg

    def elevation_at(self, lon: float, lat: float) -> Optional[float]:
        """Bilinear interpolation; None outside the grid or next to a missing node."""
        fx = (lon - self.bbox[0]) / self.spacing_deg
        fy = (lat - self.bbox[1]) / self.spacing_deg
        if fx < -1e-9 or fy < -1e-9 or fx > self.nx - 1 + 1e-9 or fy > self.ny - 1 + 1e-9:
            return None
        i = min(max(int(math.floor(fx)), 0), self.nx - 2)
        j = min(max(int(math.floor(fy)), 0), self.ny - 2)
        tx, ty = min(max(fx - i, 0.0), 1.0), min(max(fy - j, 0.0), 1.0)
        z = self.elevations_m
        c = (z[j][i], z[j][i + 1], z[j + 1][i], z[j + 1][i + 1])
        if any(v is None for v in c):
            return None
        return (c[0] * (1 - tx) * (1 - ty) + c[1] * tx * (1 - ty) + c[2] * (1 - tx) * ty + c[3] * tx * ty)


def grid_nodes(bbox, spacing: float) -> tuple[list[tuple[float, float]], int, int]:
    x0, y0, x1, y1 = bbox
    nx = int(math.floor((x1 - x0) / spacing + 1e-9)) + 1
    ny = int(math.floor((y1 - y0) / spacing + 1e-9)) + 1
    pts = [(round(x0 + i * spacing, 6), round(y0 + j * spacing, 6)) for j in range(ny) for i in range(nx)]
    return pts, nx, ny


def http_fetch(url: str, params: dict, timeout_s: float) -> Any:
    full = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(full, headers={"User-Agent": "oew-backend/0.1", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as exc:
        raise TerrainError(502, "ELEVATION_REQUEST_REJECTED", f"elevation API returned HTTP {exc.code}",
                           {"http_status": exc.code, "body": exc.read()[:300].decode("utf-8", "replace")})
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise TerrainError(502, "ELEVATION_UNAVAILABLE", f"elevation request failed: {exc}")


def paced(fetch: Fetcher, pause_s: float = 11.0, retries: int = 4, backoff_s: float = 20.0,
          sleep: Callable[[float], None] = time.sleep) -> Fetcher:
    """Wrap a fetcher: pause between requests (Open-Meteo counts every coordinate as one call; the
    free tier allows about 600 per minute, so 100 coordinates every 11 s) and retry HTTP 429/503."""
    state = {"first": True}

    def f(url, params, timeout_s):
        if not state["first"]:
            sleep(pause_s)
        state["first"] = False
        for attempt in range(retries + 1):
            try:
                return fetch(url, params, timeout_s)
            except TerrainError as exc:
                if (exc.details or {}).get("http_status") not in (429, 503) or attempt == retries:
                    raise
                sleep(backoff_s * (2 ** attempt))
    return f


def build_terrain_snapshot(bbox: tuple[float, float, float, float], spacing_deg: float, *,
                           responses: Optional[list] = None, fetcher: Optional[Fetcher] = None,
                           url: str = DEFAULT_URL, timeout_s: float = 30.0,
                           now: Optional[datetime] = None) -> TerrainSnapshot:
    """Fetch (``responses`` None) or import raw elevation responses (one per batch of 100 nodes)."""
    x0, y0, x1, y1 = bbox
    if not (-180 <= x0 < x1 <= 180 and -90 <= y0 < y1 <= 90):
        raise TerrainError(422, "INVALID_BBOX", "bbox must be [min_lon, min_lat, max_lon, max_lat]")
    if not (0.002 <= spacing_deg <= 0.1):
        raise TerrainError(422, "INVALID_SPACING", "spacing_deg must be in [0.002, 0.1]")
    pts, nx, ny = grid_nodes(bbox, spacing_deg)
    if nx < 2 or ny < 2:
        raise TerrainError(422, "INVALID_BBOX", "bbox must span at least two grid nodes in each direction")
    if len(pts) > MAX_POINTS:
        raise TerrainError(422, "TOO_MANY_POINTS", f"{len(pts)} grid nodes (max {MAX_POINTS}); "
                           "use a smaller bbox or a larger spacing", {"nodes": len(pts)})
    batches = [pts[k:k + BATCH] for k in range(0, len(pts), BATCH)]
    mode = "IMPORTED"
    if responses is None:
        f = fetcher or paced(http_fetch)
        responses = [f(url, {"latitude": ",".join(f"{la:.6f}" for _, la in b),
                             "longitude": ",".join(f"{lo:.6f}" for lo, _ in b)}, timeout_s) for b in batches]
        mode = "FETCHED"
    if not isinstance(responses, list) or len(responses) != len(batches):
        raise TerrainError(502 if mode == "FETCHED" else 422, "ELEVATION_RESPONSE_INVALID",
                           "one response per batch of 100 grid nodes is required, in order",
                           {"batches": len(batches)})
    values: list[Optional[float]] = []
    for b, r in zip(batches, responses):
        el = r.get("elevation") if isinstance(r, dict) else None
        if not isinstance(el, list) or len(el) != len(b):
            raise TerrainError(502 if mode == "FETCHED" else 422, "ELEVATION_RESPONSE_INVALID",
                               "elevation array missing or of the wrong length",
                               {"reason": r.get("reason") if isinstance(r, dict) else None})
        values += [None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v) for v in el]
    grid = [values[j * nx:(j + 1) * nx] for j in range(ny)]
    have = [v for v in values if v is not None]
    blob = json.dumps({"bbox": list(bbox), "spacing": spacing_deg, "responses": responses}, sort_keys=True).encode()
    sha = hashlib.sha256(blob).hexdigest()
    return TerrainSnapshot(snapshot_id=f"TR-{sha[:12]}", mode=mode, source_url=url,
                           bbox=(x0, y0, round(x0 + (nx - 1) * spacing_deg, 6), round(y0 + (ny - 1) * spacing_deg, 6)),
                           spacing_deg=spacing_deg, nx=nx, ny=ny, elevations_m=grid,
                           fetched_at=(now or datetime.now(timezone.utc)) if mode == "FETCHED" else None,
                           response_sha256=sha, missing_points=len(values) - len(have),
                           min_elevation_m=min(have) if have else None, max_elevation_m=max(have) if have else None)


def raw_responses(snap: TerrainSnapshot) -> list[dict]:
    """Responses equivalent to the ones the snapshot was built from (for re-import)."""
    flat = [v for row in snap.elevations_m for v in row]
    return [{"elevation": flat[k:k + BATCH]} for k in range(0, len(flat), BATCH)]
