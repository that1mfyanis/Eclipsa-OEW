"""Geospatial helpers shared by the intelligence modules.

All public geometries are WGS84 lon/lat.  Physical measurements are computed
in a local azimuthal-equidistant metric projection as required by the project
contract.  The helpers avoid NumPy/SciPy so the modules run in the existing
minimal backend environment.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Iterable, Sequence

from shapely import transform as shapely_transform
from shapely.geometry import MultiPoint, Point, Polygon, box, mapping, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from ..spatial import bearing_deg, geometry_from_geojson, haversine_m, local_transformers


def metric_transformers(lon: float, lat: float):
    return local_transformers(Point(lon, lat))


def to_metric(geometry: BaseGeometry, forward) -> BaseGeometry:
    return shapely_transform(geometry, forward, interleaved=False)


def to_wgs84(geometry: BaseGeometry, inverse) -> BaseGeometry:
    return shapely_transform(geometry, inverse, interleaved=False)


def geometry_centroid(geometry: BaseGeometry) -> tuple[float, float]:
    centroid = geometry.centroid
    return centroid.x, centroid.y


def wgs84_polygon_cell(lon: float, lat: float, size_m: float) -> BaseGeometry:
    """Square cell of ``size_m`` metres centred on a WGS84 point."""
    forward, inverse = metric_transformers(lon, lat)
    x, y = forward(lon, lat)
    half = size_m / 2.0
    metric = box(x - half, y - half, x + half, y + half)
    return to_wgs84(metric, inverse)


def bbox_metric_bounds(bbox: Sequence[float]) -> tuple[float, float, float, float]:
    lon_min, lat_min, lon_max, lat_max = bbox
    center_lon = (lon_min + lon_max) / 2
    center_lat = (lat_min + lat_max) / 2
    forward, inverse = metric_transformers(center_lon, center_lat)
    corners = [
        forward(lon_min, lat_min),
        forward(lon_min, lat_max),
        forward(lon_max, lat_min),
        forward(lon_max, lat_max),
    ]
    xs = [point[0] for point in corners]
    ys = [point[1] for point in corners]
    return min(xs), min(ys), max(xs), max(ys), inverse


def generate_grid_cells(
    bbox: Sequence[float],
    cell_size_m: float,
    *,
    max_cells: int = 5000,
) -> list[dict[str, Any]]:
    """Regular projected grid clipped to a WGS84 bounding box.

    The grid is deliberately described as a regular projected grid rather than
    an H3 mesh.  Each cell stores its WGS84 Polygon, centre and metric area.
    """
    lon_min, lat_min, lon_max, lat_max = bbox
    if not (-180 <= lon_min < lon_max <= 180 and -90 <= lat_min < lat_max <= 90):
        raise ValueError("bbox must be [west, south, east, north] in WGS84")
    if cell_size_m <= 0:
        raise ValueError("cell_size_m must be positive")
    minx, miny, maxx, maxy, inverse = bbox_metric_bounds(bbox)
    columns = max(1, math.ceil((maxx - minx) / cell_size_m))
    rows = max(1, math.ceil((maxy - miny) / cell_size_m))
    if columns * rows > max_cells:
        raise ValueError(
            f"Requested grid has {columns * rows} cells; reduce the bbox or increase cell_size_m "
            f"(limit {max_cells})."
        )
    cells: list[dict[str, Any]] = []
    for row in range(rows):
        for column in range(columns):
            x0 = minx + column * cell_size_m
            y0 = miny + row * cell_size_m
            metric = box(x0, y0, x0 + cell_size_m, y0 + cell_size_m)
            wgs = to_wgs84(metric, inverse)
            centre = wgs.centroid
            cell_id = f"RC-{column:04d}-{row:04d}"
            cells.append(
                {
                    "cell_id": cell_id,
                    "row": row,
                    "column": column,
                    "centre_lon": centre.x,
                    "centre_lat": centre.y,
                    "geometry": mapping(wgs),
                    "area_km2": metric.area / 1_000_000.0,
                    "metric_geometry": metric,
                }
            )
    return cells


def point_buffer(geometry: BaseGeometry, radius_m: float) -> BaseGeometry:
    lon, lat = geometry_centroid(geometry)
    forward, inverse = metric_transformers(lon, lat)
    metric = to_metric(geometry, forward)
    return to_wgs84(metric.buffer(radius_m), inverse)


def buffer_points_union(points: Iterable[tuple[float, float]], radius_m: float, *, anchor: tuple[float, float]) -> BaseGeometry:
    forward, inverse = metric_transformers(*anchor)
    buffers = []
    for lon, lat in points:
        x, y = forward(lon, lat)
        buffers.append(Point(x, y).buffer(radius_m, quad_segs=8))
    if not buffers:
        raise ValueError("At least one point is required")
    return to_wgs84(unary_union(buffers), inverse)


def convex_hull_or_buffer(points: Iterable[tuple[float, float]], radius_m: float = 250.0) -> BaseGeometry:
    values = list(points)
    if not values:
        raise ValueError("At least one point is required")
    if len(values) == 1:
        lon, lat = values[0]
        return point_buffer(Point(lon, lat), radius_m)
    hull = MultiPoint(values).convex_hull
    if hull.geom_type == "Point":
        lon, lat = values[0]
        return point_buffer(Point(lon, lat), radius_m)
    if len(values) <= 250:
        # A pixel-union is more faithful than a hull; the small radius avoids
        # claiming a measured perimeter.
        return buffer_points_union(values, radius_m, anchor=(values[0][0], values[0][1]))
    # Large snapshots use a buffered hull for bounded runtime; this is labelled
    # as an approximate thermal envelope, never a measured perimeter.
    lon, lat = values[0]
    forward, inverse = metric_transformers(lon, lat)
    metric_hull = to_metric(hull, forward)
    return to_wgs84(metric_hull.buffer(radius_m, quad_segs=8), inverse)


def area_km2(geometry: BaseGeometry) -> float:
    lon, lat = geometry_centroid(geometry)
    forward, inverse = metric_transformers(lon, lat)
    metric = to_metric(geometry, forward)
    return float(metric.area / 1_000_000.0)


def metric_distance_m(a_lon: float, a_lat: float, b_lon: float, b_lat: float) -> float:
    # Haversine is accurate enough for the small distances used by the MVP and
    # avoids constructing a projection for every pair.
    return haversine_m(a_lon, a_lat, b_lon, b_lat)


def distance_to_geometry_m(geometry: BaseGeometry, lon: float, lat: float) -> float:
    """Metric distance from a WGS84 point to a WGS84 geometry."""
    forward, _ = metric_transformers(lon, lat)
    metric = to_metric(geometry, forward)
    x, y = forward(lon, lat)
    return float(Point(x, y).distance(metric))


def intersection_over_union(a: BaseGeometry, b: BaseGeometry, *, anchor: tuple[float, float] | None = None) -> float:
    if a.is_empty or b.is_empty:
        return 0.0
    lon, lat = anchor or geometry_centroid(a)
    forward, inverse = metric_transformers(lon, lat)
    am = to_metric(a, forward)
    bm = to_metric(b, forward)
    intersection = am.intersection(bm).area
    union = am.union(bm).area
    return float(intersection / union) if union > 0 else 0.0


def buffer_wgs84(geometry: BaseGeometry, distance_m: float) -> BaseGeometry:
    lon, lat = geometry_centroid(geometry)
    forward, inverse = metric_transformers(lon, lat)
    return to_wgs84(to_metric(geometry, forward).buffer(distance_m), inverse)


def ellipse_metric(cx: float, cy: float, major_m: float, minor_m: float, bearing: float, *, segments: int = 24) -> Polygon:
    major = max(1.0, major_m)
    minor = max(1.0, minor_m)
    angle = math.radians(bearing)
    points = []
    for index in range(segments):
        theta = 2 * math.pi * index / segments
        x = major * math.cos(theta)
        y = minor * math.sin(theta)
        rotated_x = x * math.sin(angle) + y * math.cos(angle)
        rotated_y = x * math.cos(angle) - y * math.sin(angle)
        points.append((cx + rotated_x, cy + rotated_y))
    return Polygon(points)


def ellipse_wgs84(
    source_lon: float,
    source_lat: float,
    downwind_m: float,
    crosswind_m: float,
    travel_bearing: float,
    *,
    offset_m: float = 0.0,
):
    forward, inverse = metric_transformers(source_lon, source_lat)
    sx, sy = forward(source_lon, source_lat)
    angle = math.radians(travel_bearing)
    cx = sx + offset_m * math.sin(angle)
    cy = sy + offset_m * math.cos(angle)
    return to_wgs84(ellipse_metric(cx, cy, downwind_m, crosswind_m, travel_bearing), inverse)


def point_in_geometry(lon: float, lat: float, geometry: BaseGeometry) -> bool:
    return geometry.contains(Point(lon, lat)) or geometry.touches(Point(lon, lat))


def direction_between(a_lon: float, a_lat: float, b_lon: float, b_lat: float) -> float:
    forward, _ = metric_transformers(a_lon, a_lat)
    ax, ay = forward(a_lon, a_lat)
    bx, by = forward(b_lon, b_lat)
    return bearing_deg(bx - ax, by - ay)


def grid_key(lon: float, lat: float, cell_size_m: float = 2000.0) -> str:
    """Stable local metric grid key used for unique-active-cell counts."""
    forward, _ = metric_transformers(lon, lat)
    x, y = forward(lon, lat)
    return f"{math.floor(x / cell_size_m)}:{math.floor(y / cell_size_m)}"


def cluster_points(
    points: list[dict[str, Any]],
    *,
    radius_m: float = 2000.0,
    min_points: int = 3,
) -> list[list[dict[str, Any]]]:
    """Deterministic density clustering in a local metric frame.

    This is a small, dependency-free spatial clustering step used to build
    per-acquisition snapshots.  It does not replace the existing ST-DBSCAN
    incident clustering; it only groups detections inside one incident window.
    """
    if not points:
        return []
    lon0 = sum(float(point["lon"]) for point in points) / len(points)
    lat0 = sum(float(point["lat"]) for point in points) / len(points)
    forward, _ = metric_transformers(lon0, lat0)
    projected = [forward(float(point["lon"]), float(point["lat"])) for point in points]
    parent = list(range(len(points)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    for index, (x, y) in enumerate(projected):
        buckets[(int(x // radius_m), int(y // radius_m))].append(index)
    limit = radius_m * radius_m
    for index, (x, y) in enumerate(projected):
        cell_x, cell_y = int(x // radius_m), int(y // radius_m)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for other in buckets.get((cell_x + dx, cell_y + dy), ()):  # neighbour cells only
                    if other <= index:
                        continue
                    ox, oy = projected[other]
                    if (x - ox) ** 2 + (y - oy) ** 2 <= limit:
                        union(index, other)
    groups: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for index, point in enumerate(points):
        groups[find(index)].append(point)
    clusters = list(groups.values())
    # Keep small clusters only if they are the only content; isolated points
    # are retained as singleton snapshots rather than discarded as noise.
    kept = [cluster for cluster in clusters if len(cluster) >= min_points]
    if not kept:
        kept = [max(clusters, key=len)]
    return sorted(kept, key=lambda cluster: (-len(cluster), min(point["detection_id"] for point in cluster)))


def shape_from_geojson(value: dict[str, Any]) -> BaseGeometry:
    return geometry_from_geojson(value, allowed={"Polygon", "MultiPolygon"})


def as_geometry(value: Any) -> BaseGeometry:
    if isinstance(value, BaseGeometry):
        return value
    return shape(value)


def geojson(geometry: BaseGeometry) -> dict[str, Any]:
    return mapping(geometry)
