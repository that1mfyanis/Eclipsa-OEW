from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from pyproj import CRS, Transformer
from shapely import make_valid, transform as shapely_transform
from shapely.geometry import Point, mapping, shape
from shapely.geometry.base import BaseGeometry


def geometry_from_geojson(value: dict[str, Any] | Any, *, allowed: set[str] | None = None) -> BaseGeometry:
    data = value.model_dump() if hasattr(value, "model_dump") else value
    geom = shape(data)
    if geom.is_empty:
        raise ValueError("Geometry must not be empty")
    if not geom.is_valid:
        geom = make_valid(geom)
    if geom.is_empty or not geom.is_valid:
        raise ValueError("Geometry is invalid and could not be repaired")
    if allowed and geom.geom_type not in allowed:
        raise ValueError(f"Expected geometry type in {sorted(allowed)}, got {geom.geom_type}")
    minx, miny, maxx, maxy = geom.bounds
    if minx < -180 or maxx > 180 or miny < -90 or maxy > 90:
        raise ValueError("Geometry coordinates must be WGS84 [longitude, latitude]")
    return geom


def geojson_from_geometry(geom: BaseGeometry) -> dict[str, Any]:
    return mapping(geom)


def local_transformers(geom: BaseGeometry) -> tuple[Callable[..., Any], Callable[..., Any]]:
    center = geom.centroid
    local = CRS.from_proj4(
        f"+proj=aeqd +lat_0={center.y:.10f} +lon_0={center.x:.10f} +datum=WGS84 +units=m +no_defs"
    )
    forward = Transformer.from_crs("EPSG:4326", local, always_xy=True).transform
    inverse = Transformer.from_crs(local, "EPSG:4326", always_xy=True).transform
    return forward, inverse


def to_local(geom: BaseGeometry, reference: BaseGeometry | None = None) -> tuple[BaseGeometry, Callable[..., Any]]:
    forward, inverse = local_transformers(reference or geom)
    return shapely_transform(geom, forward, interleaved=False), inverse


def area_m2(geom: BaseGeometry) -> float:
    projected, _ = to_local(geom)
    return float(projected.area)


def buffer_point_wgs84(longitude: float, latitude: float, distance_m: float) -> BaseGeometry:
    point = Point(longitude, latitude)
    forward, inverse = local_transformers(point)
    projected = shapely_transform(point, forward, interleaved=False)
    return shapely_transform(projected.buffer(distance_m), inverse, interleaved=False)


def bearing_deg(dx: float, dy: float) -> float:
    """Clockwise bearing from north for a metric vector."""
    return math.degrees(math.atan2(dx, dy)) % 360.0


def angular_alignment(a_deg: float, b_deg: float) -> float:
    """Cosine alignment in [-1, 1]."""
    delta = math.radians((a_deg - b_deg + 180.0) % 360.0 - 180.0)
    return math.cos(delta)


def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    radius = 6_371_008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))

