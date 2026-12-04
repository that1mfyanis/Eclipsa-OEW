"""Geodesy helpers. Inputs/outputs are EPSG:4326 (lon, lat); metric work uses a
local azimuthal-equidistant projection or the WGS84 ellipsoid, never degrees as metres."""

from __future__ import annotations

import math

import numpy as np
import shapely
from pyproj import Geod, Transformer

GEOD = Geod(ellps="WGS84")


def geodesic(lon1: float, lat1: float, lon2: float, lat2: float) -> tuple[float, float]:
    """Return (distance_m, initial course in radians clockwise from true north, [0, 2π))."""
    az, _, dist = GEOD.inv(lon1, lat1, lon2, lat2)
    return float(dist), math.radians(az % 360.0)


def destination(lon: float, lat: float, course_rad: float, dist_m: float) -> tuple[float, float]:
    lon2, lat2, _ = GEOD.fwd(lon, lat, math.degrees(course_rad), dist_m)
    return float(lon2), float(lat2)


class LocalMetric:
    """Azimuthal-equidistant projection centred on (lon0, lat0), units metres."""

    def __init__(self, lon0: float, lat0: float):
        self.lon0, self.lat0 = lon0, lat0
        self.crs = f"+proj=aeqd +lat_0={lat0:.8f} +lon_0={lon0:.8f} +datum=WGS84 +units=m +no_defs"
        self._fwd = Transformer.from_crs("EPSG:4326", self.crs, always_xy=True)
        self._inv = Transformer.from_crs(self.crs, "EPSG:4326", always_xy=True)

    def to_metric(self, geom):
        return shapely.transform(geom, lambda c: np.column_stack(self._fwd.transform(c[:, 0], c[:, 1])))

    def to_lonlat(self, geom):
        return shapely.transform(geom, lambda c: np.column_stack(self._inv.transform(c[:, 0], c[:, 1])))

    def to_metric_xy(self, lon: float, lat: float) -> tuple[float, float]:
        x, y = self._fwd.transform(lon, lat)
        return float(x), float(y)

    def point_to_lonlat(self, x: float, y: float) -> tuple[float, float]:
        lon, lat = self._inv.transform(x, y)
        return float(lon), float(lat)
