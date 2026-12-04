"""Read-only validation of incident (survey-target) polygons.

The incident polygon is the simulated survey target. It is NOT a protected
zone. This module never repairs geometry: invalid shapes are reported, and a
repair is only *described* (``repair_proposal``) so a human can approve it.

Conventions
-----------
* Input is GeoJSON (RFC 7946): EPSG:4326, positions ``[longitude, latitude]``.
* Metric quantities (area, perimeter, extent) are computed in a local azimuthal
  equidistant projection centred on the geometry's representative point, so no
  degree value is ever treated as metres.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import shapely
from pyproj import Transformer
from shapely import get_num_coordinates
from shapely.geometry import shape
from shapely.validation import explain_validity, make_valid

VALIDATOR_VERSION = "incident-validation-0.1.0"

# Same review rectangle as the selected M0 baseline (snapshot B, schema m0.1).
DEFAULT_AOI_BBOX = (-9.0, 18.0, 12.0, 38.0)  # west, south, east, north (degrees)

# Above this extent a single local azimuthal-equidistant projection is no longer
# a comfortable metric approximation for survey planning.
MAX_LOCAL_EXTENT_M = 200_000.0

ALLOWED_TYPES = ("Polygon", "MultiPolygon")
WGS84_NAMES = {
    "EPSG:4326",
    "urn:ogc:def:crs:OGC:1.3:CRS84",
    "urn:ogc:def:crs:EPSG::4326",
    "OGC:CRS84",
}


def _in_bbox(lon: float, lat: float, bbox) -> bool:
    w, s, e, n = bbox
    return w <= lon <= e and s <= lat <= n


def _iter_rings(gtype: str, coords) -> list[tuple[str, list]]:
    """Return (label, ring) pairs from raw coordinates without using shapely."""
    rings: list[tuple[str, list]] = []
    polys = [coords] if gtype == "Polygon" else list(coords or [])
    for pi, poly in enumerate(polys):
        for ri, ring in enumerate(poly or []):
            label = f"part{pi}.{'exterior' if ri == 0 else f'hole{ri}'}"
            rings.append((label, ring))
    return rings


def _signed_area(ring) -> float:
    return 0.5 * sum(
        ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1]
        for i in range(len(ring) - 1)
    )


def _local_metric(geom):
    pt = geom.representative_point()
    proj = (
        f"+proj=aeqd +lat_0={pt.y:.8f} +lon_0={pt.x:.8f} "
        "+datum=WGS84 +units=m +no_defs"
    )
    fwd = Transformer.from_crs("EPSG:4326", proj, always_xy=True)
    return shapely.transform(geom, lambda c: np.column_stack(fwd.transform(c[:, 0], c[:, 1]))), proj


def validate_geometry(geometry: dict | None, aoi_bbox=DEFAULT_AOI_BBOX) -> dict[str, Any]:
    """Validate one GeoJSON geometry object. Returns a structured report."""
    errors: list[str] = []
    warnings: list[str] = []
    info: dict[str, Any] = {}

    if not isinstance(geometry, dict):
        return {"status": "INVALID", "errors": ["GEOMETRY_MISSING"], "warnings": [], "info": {}}

    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    info["type"] = gtype
    if gtype not in ALLOWED_TYPES:
        return {"status": "INVALID", "errors": [f"UNSUPPORTED_TYPE:{gtype}"], "warnings": [], "info": info}
    if not coords:
        return {"status": "INVALID", "errors": ["EMPTY_GEOMETRY"], "warnings": [], "info": info}

    # --- raw structural checks (before shapely, which silently closes rings) ---
    rings = _iter_rings(gtype, coords)
    positions = []
    for label, ring in rings:
        if not isinstance(ring, list) or len(ring) < 4:
            errors.append(f"RING_TOO_SHORT:{label}")
            continue
        bad = [p for p in ring if not (isinstance(p, (list, tuple)) and len(p) >= 2
                                       and all(isinstance(v, (int, float)) and math.isfinite(v) for v in p[:2]))]
        if bad:
            errors.append(f"NON_FINITE_OR_MALFORMED_POSITION:{label}")
            continue
        if len(ring[0]) > 2:
            warnings.append(f"EXTRA_DIMENSION_IGNORED:{label}")
        if list(ring[0][:2]) != list(ring[-1][:2]):
            errors.append(f"RING_NOT_CLOSED:{label}")
        is_ext = label.endswith("exterior")
        sa = _signed_area(ring)
        if (is_ext and sa < 0) or (not is_ext and sa > 0):
            warnings.append(f"WINDING_NOT_RFC7946:{label}")
        positions.extend(ring)

    if positions:
        lons = [p[0] for p in positions]
        lats = [p[1] for p in positions]
        if any(not -180 <= x <= 180 for x in lons) or any(not -90 <= y <= 90 for y in lats):
            errors.append("COORDINATE_OUT_OF_RANGE")
        info["bounds_lonlat"] = [min(lons), min(lats), max(lons), max(lats)]
        inside = sum(_in_bbox(x, y, aoi_bbox) for x, y in zip(lons, lats))
        swapped_inside = sum(_in_bbox(y, x, aoi_bbox) for x, y in zip(lons, lats))
        if inside == 0 and swapped_inside == len(positions):
            errors.append("PROBABLE_LATLON_SWAP")
        elif inside < len(positions):
            warnings.append(f"OUTSIDE_AOI_POSITIONS:{len(positions) - inside}")

    if errors:
        return {"status": "INVALID", "errors": sorted(set(errors)), "warnings": sorted(set(warnings)), "info": info}

    # --- topology (shapely) ---
    geom = shape(geometry)
    if geom.is_empty:
        return {"status": "INVALID", "errors": ["EMPTY_GEOMETRY"], "warnings": warnings, "info": info}
    parts = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
    info["components"] = len(parts)
    info["holes"] = sum(len(p.interiors) for p in parts)
    info["vertex_count"] = int(get_num_coordinates(geom))
    info["has_concavity"] = any(p.convex_hull.area - p.area > 1e-12 for p in parts)

    if not geom.is_valid:
        reason = explain_validity(geom)
        errors.append(f"INVALID_TOPOLOGY:{reason}")
        repaired = make_valid(geom)
        info["repair_proposal"] = {
            "method": "shapely.make_valid (NOT APPLIED; requires approval)",
            "result_type": repaired.geom_type,
            "note": "Repair changes the survey target and must be approved explicitly.",
        }
        return {"status": "INVALID", "errors": errors, "warnings": sorted(set(warnings)), "info": info}

    metric, proj = _local_metric(geom)
    minx, miny, maxx, maxy = metric.bounds
    extent = max(maxx - minx, maxy - miny)
    info["metric_crs"] = proj
    info["area_m2"] = round(metric.area, 1)
    info["perimeter_m"] = round(metric.length, 1)
    info["extent_m"] = round(extent, 1)
    info["metric_projection_suitable"] = extent <= MAX_LOCAL_EXTENT_M
    if extent > MAX_LOCAL_EXTENT_M:
        warnings.append("EXTENT_TOO_LARGE_FOR_SINGLE_LOCAL_PROJECTION")
    if metric.area <= 0:
        errors.append("ZERO_AREA")
    metric_parts = list(metric.geoms) if metric.geom_type == "MultiPolygon" else [metric]
    for i, p in enumerate(metric_parts):
        if p.area < 1.0:  # m²
            warnings.append(f"DEGENERATE_COMPONENT:{i}")

    status = "INVALID" if errors else "VALID"
    return {"status": status, "errors": errors, "warnings": sorted(set(warnings)), "info": info}


def validate_feature_collection(fc: dict, aoi_bbox=DEFAULT_AOI_BBOX) -> dict[str, Any]:
    """Validate an incident-polygon FeatureCollection. Never mutates its input."""
    collection_errors: list[str] = []
    if not isinstance(fc, dict) or fc.get("type") != "FeatureCollection":
        return {"validator_version": VALIDATOR_VERSION, "status": "INVALID",
                "collection_errors": ["NOT_A_FEATURE_COLLECTION"], "features": []}

    crs = fc.get("crs")
    if crs is not None:
        name = (crs.get("properties") or {}).get("name") if isinstance(crs, dict) else None
        if name not in WGS84_NAMES:
            collection_errors.append(f"UNSUPPORTED_CRS:{name}")

    seen: set = set()
    results = []
    for idx, feat in enumerate(fc.get("features") or []):
        props = (feat or {}).get("properties") or {}
        fid = (feat or {}).get("id", props.get("incident_id"))
        rep = validate_geometry((feat or {}).get("geometry"), aoi_bbox)
        if fid is None:
            rep["errors"].append("MISSING_ID")
            rep["status"] = "INVALID"
        elif fid in seen:
            rep["errors"].append("DUPLICATE_ID")
            rep["status"] = "INVALID"
        seen.add(fid)
        if props.get("data_classification") not in (None, "SYNTHETIC", "OBSERVED", "ESTIMATED", "FORECAST", "SIMULATED"):
            rep["warnings"].append("UNKNOWN_DATA_CLASSIFICATION")
        results.append({"index": idx, "id": fid, "test_case": props.get("test_case"), **rep})

    if not results:
        collection_errors.append("NO_FEATURES")
    valid = sum(r["status"] == "VALID" for r in results)
    status = "VALID" if not collection_errors and valid == len(results) else "INVALID"
    return {
        "validator_version": VALIDATOR_VERSION,
        "status": status,
        "aoi_bbox": list(aoi_bbox),
        "collection_errors": collection_errors,
        "summary": {"features": len(results), "valid": valid, "invalid": len(results) - valid},
        "features": results,
    }
