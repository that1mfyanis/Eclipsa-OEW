"""Build estimated incident footprints from hotspot centres in local metric coordinates."""

from math import atan2, degrees, floor, hypot, pi, sqrt

import numpy as np
from pyproj import CRS, Transformer
from scipy.spatial import Delaunay, QhullError
from shapely import Point, Polygon, box, orient_polygons, prepare, transform, union_all
from shapely.affinity import translate
from shapely.geometry import mapping

from .behaviour import PIXEL, xyz


def _alpha_shape(points, radius_m):
    distinct = np.unique(points, axis=0)
    if len(distinct) < 3:
        return Polygon(), "TOO_FEW_DISTINCT_POINTS"
    try:
        triangles = distinct[Delaunay(distinct).simplices]
    except QhullError:
        return Polygon(), "DEGENERATE_POINTS"

    ab = triangles[:, 1] - triangles[:, 0]
    ac = triangles[:, 2] - triangles[:, 0]
    # Circumradius is the product of side lengths divided by four times triangle area.
    cross = np.abs(ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0])
    product = np.linalg.norm(ab, axis=1) * np.linalg.norm(ac, axis=1) * np.linalg.norm(ab - ac, axis=1)
    faces = triangles[(cross > 0) & (product <= 2 * radius_m * cross)]
    if len(faces) == 0:
        return Polygon(), "NO_TRIANGLES_AT_RADIUS"
    return union_all([Polygon(triangle) for triangle in faces]), None


def _pixel_disc(point, row, unknown_pixel_m):
    dimensions = [row.get(key) for key in ("scan_m", "track_m")]
    measured = [v for v in dimensions if v is not None and np.isfinite(v) and v > 0]
    nominal = PIXEL.get(row.get("sensor"))
    if len(measured) == 2:
        scan, track = measured
        source = "measured"
    elif measured:
        scan, track = measured[0], nominal or unknown_pixel_m
        source = "partial_nominal" if nominal else "partial_assumed"
    else:
        scan = track = nominal or unknown_pixel_m
        source = "nominal" if nominal else "assumed"
    # A disc preserves the pixel area without assuming the satellite's scan orientation.
    return point.buffer(sqrt(scan * track / pi), quad_segs=12), source


def _geographic_geometry(footprint, inverse, centre_lon, anchors):
    def unwrapped(x, y):
        lon, lat = inverse.transform(x, y)
        # Preserve original alpha vertices through the projection round trip.
        for index, key in enumerate(zip(x, y, strict=True)):
            if key in anchors:
                lon[index], lat[index] = anchors[key]
        lon[lon - centre_lon > 180] -= 360
        lon[lon - centre_lon < -180] += 360
        return lon, lat

    geographic = transform(footprint, unwrapped, interleaved=False)
    west, _, east, _ = geographic.bounds
    if west < -180 or east > 180:
        parts = []
        for band in range(floor((west + 180) / 360), floor((east + 180) / 360) + 1):
            offset = 360 * band
            piece = geographic.intersection(box(-180 + offset, -90, 180 + offset, 90))
            if not piece.is_empty and piece.area > 0:
                # A cut exactly along a vertex can produce a geometry collection.
                polygons = piece.geoms if piece.geom_type == "GeometryCollection" else [piece]
                parts.extend(translate(part, xoff=-offset) for part in polygons if part.area > 0)
        geographic = union_all(parts)
    if geographic.geom_type not in {"Polygon", "MultiPolygon"} or not geographic.is_valid:
        raise ValueError("Incident footprint did not form a valid geographic polygon")
    return orient_polygons(geographic.normalize())


def estimate_footprint(rows, *, alpha_radius_m=1000.0, unknown_pixel_m=375.0):
    """Return a GeoJSON geometry and metric footprint metadata for a nonempty incident.

    Each row supplies WGS84 lon/lat, optional scan/track lengths in meters and optional
    sensor family. The alpha shape uses a circumradius in meters. Pixel discs fill in
    member detections omitted by triangulation, including singleton incidents.
    """
    if not all(np.isfinite(v) and v > 0 for v in (alpha_radius_m, unknown_pixel_m)):
        raise ValueError("Alpha radius and assumed pixel size must be finite and positive")
    rows = list(rows)
    coordinates = np.array([(row["lon"], row["lat"]) for row in rows], dtype=float)
    if not len(coordinates) or not np.isfinite(coordinates).all() or (abs(coordinates) > [180, 90]).any():
        raise ValueError("An incident requires at least one finite WGS84 coordinate pair")

    lon, lat = coordinates.T
    x, y, z = xyz(lat, lon).mean(axis=0)
    centre_lat, centre_lon = degrees(atan2(z, hypot(x, y))), degrees(atan2(y, x))
    geographic = CRS.from_epsg(4326)
    local = CRS.from_proj4(f"+proj=aeqd +lat_0={centre_lat} +lon_0={centre_lon} +ellps=WGS84 +units=m")
    forward = Transformer.from_crs(geographic, local, always_xy=True)
    inverse = Transformer.from_crs(local, geographic, always_xy=True)
    points = np.column_stack(forward.transform(lon.tolist(), lat.tolist()))
    if not np.isfinite(points).all():
        raise ValueError("Incident coordinates cannot be projected together")

    alpha, issue = _alpha_shape(points, alpha_radius_m)
    prepare(alpha)
    pixel_dimensions = {}
    discs = []
    for xy, row in zip(points, rows, strict=True):
        point = Point(xy)
        if not alpha.covers(point):
            disc, source = _pixel_disc(point, row, unknown_pixel_m)
            discs.append(disc)
            pixel_dimensions[source] = pixel_dimensions.get(source, 0) + 1
    footprint = union_all([alpha, *discs])
    flags = ["ESTIMATED_THERMAL_FOOTPRINT"]
    if issue:
        flags.append(issue)
    elif discs:
        flags.append("ALPHA_OMITTED_CENTRES")
    if pixel_dimensions.keys() & {"nominal", "partial_nominal"}:
        flags.append("NOMINAL_SENSOR_PIXEL")
    if pixel_dimensions.keys() & {"assumed", "partial_assumed"}:
        flags.append("UNKNOWN_SENSOR_PIXEL_ASSUMED")
    anchors = dict(zip(map(tuple, points), coordinates, strict=True))
    geometry = _geographic_geometry(footprint, inverse, centre_lon, anchors)
    method = "pixel_union" if issue else "alpha_shape_with_pixel_buffers" if discs else "alpha_shape"
    return mapping(geometry), {
        "method": method,
        "area_m2": float(footprint.area),
        "quality_flags": flags,
        "alpha_radius_m": alpha_radius_m,
        "unknown_pixel_m": unknown_pixel_m,
        "pixel_dimensions": pixel_dimensions,
        "projection": {"name": "WGS84 local azimuthal equidistant", "centre": [centre_lon, centre_lat]},
    }
