from __future__ import annotations

import http.client
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from .database import Database
from .schemas import TerrainRecord, utc_now


class TerrainUnavailable(RuntimeError):
    pass


class OpenMeteoTerrainClient:
    def __init__(
        self,
        database: Database,
        elevation_url: str,
        *,
        timeout_seconds: float = 15,
        opener: Callable[[str, float], dict[str, Any]] | None = None,
        stencil_spacing_m: float = 90.0,
    ):
        self.database = database
        self.elevation_url = elevation_url
        self.timeout_seconds = timeout_seconds
        self.opener = opener or self._open_json
        self.stencil_spacing_m = stencil_spacing_m

    @staticmethod
    def _open_json(url: str, timeout: float) -> dict[str, Any]:
        request = urllib.request.Request(url, headers={"User-Agent": "Eclipsa-P2P3/0.1"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        # Audit 9: any network failure (reset, TLS, bad status line) is the source being unavailable, not a 500.
        except (OSError, http.client.HTTPException, json.JSONDecodeError) as exc:
            raise TerrainUnavailable(f"Open-Meteo elevation request failed: {exc}") from exc

    def get(self, latitude: float, longitude: float) -> TerrainRecord:
        key = f"{latitude:.5f}|{longitude:.5f}|{self.stencil_spacing_m:.0f}"
        cached = self.database.one("SELECT record_json FROM terrain_cache WHERE cache_key=?", (key,))
        if cached:
            return TerrainRecord.model_validate_json(cached["record_json"])
        points = elevation_stencil(latitude, longitude, self.stencil_spacing_m)
        params = {
            "latitude": ",".join(f"{lat:.7f}" for lat, _ in points),
            "longitude": ",".join(f"{lon:.7f}" for _, lon in points),
        }
        payload = self.opener(f"{self.elevation_url}?{urllib.parse.urlencode(params)}", self.timeout_seconds)
        elevations = payload.get("elevation")
        if not isinstance(elevations, list) or len(elevations) != 9 or any(value is None for value in elevations):
            raise TerrainUnavailable("Elevation API did not return a complete 3x3 DEM stencil")
        slope, aspect = slope_aspect([float(value) for value in elevations], self.stencil_spacing_m)
        record = TerrainRecord(
            latitude=latitude,
            longitude=longitude,
            elevation_m=float(elevations[4]),
            slope_deg=slope,
            aspect_deg=aspect,
            source="open-meteo-copernicus-dem-glo90",
            sampled_at=utc_now(),
        )
        with self.database.transaction() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO terrain_cache(cache_key,latitude,longitude,record_json,cached_at) VALUES (?,?,?,?,?)",
                (key, latitude, longitude, record.model_dump_json(), utc_now().isoformat()),
            )
        return record


def elevation_stencil(latitude: float, longitude: float, spacing_m: float) -> list[tuple[float, float]]:
    dlat = spacing_m / 111_320.0
    dlon = spacing_m / (111_320.0 * max(0.01, math.cos(math.radians(latitude))))
    return [(latitude + row * dlat, longitude + col * dlon) for row in (1, 0, -1) for col in (-1, 0, 1)]


def slope_aspect(elevations: list[float], spacing_m: float) -> tuple[float, float | None]:
    """Horn 3x3 gradient. Aspect is downslope, clockwise from north."""
    if len(elevations) != 9:
        raise ValueError("Exactly nine elevations are required")
    z1, z2, z3, z4, _, z6, z7, z8, z9 = elevations
    dzdx = ((z3 + 2 * z6 + z9) - (z1 + 2 * z4 + z7)) / (8 * spacing_m)
    dzdy_north = ((z1 + 2 * z2 + z3) - (z7 + 2 * z8 + z9)) / (8 * spacing_m)
    slope = math.degrees(math.atan(math.hypot(dzdx, dzdy_north)))
    if abs(dzdx) < 1e-12 and abs(dzdy_north) < 1e-12:
        return slope, None
    downslope_east = -dzdx
    downslope_north = -dzdy_north
    aspect = math.degrees(math.atan2(downslope_east, downslope_north)) % 360.0
    return slope, aspect

