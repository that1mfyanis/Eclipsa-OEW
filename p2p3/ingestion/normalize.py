"""Field normalization and validation. Readers supply parsed CSV/JSON values."""

import math
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from shapely.geometry import Polygon, mapping
from shapely.geometry.polygon import orient


@dataclass
class Result:
    record: dict = field(default_factory=dict)
    issues: set[str] = field(default_factory=set)
    errors: set[str] = field(default_factory=set)
    geometries: list[dict] = field(default_factory=list)
    bad_geometries: list[dict] = field(default_factory=list)


def clean_text(value):
    if isinstance(value, str):
        return value.strip() or None
    return None


def number(value):
    if isinstance(value, bool):
        return None
    try:
        n = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return n if math.isfinite(n) else None


def missing(value):
    return value is None or isinstance(value, str) and not value.strip()


def timestamp(value):
    """Accept second epochs, or ISO-like dates with an explicit time of day."""
    s = str(value).strip()
    try:
        if re.fullmatch(r"[+-]?\d+", s):
            return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(seconds=int(s))
        if not re.fullmatch(
            r"\d{4}([-/])\d{2}\1\d{2}[ T]\d{2}:\d{2}"
            r"(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)?", s
        ):
            return None
        dt = datetime.fromisoformat(s.replace("/", "-"))
        return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)
    except (ValueError, OverflowError):
        return None


def iso(dt):
    return dt.isoformat().replace("+00:00", "Z") if dt is not None else None


def identity(row, key, out):
    value = clean_text(row.get(key))
    if value is None:
        out.errors.add("missing_id")
    return value


def position(lat, lon):
    lat, lon = number(lat), number(lon)
    if lat is None or lon is None or abs(lat) > 90 or abs(lon) > 180:
        raise ValueError("invalid_coordinates")
    return lat, lon


def check_position(row, out, lat_key, lon_key, bbox):
    try:
        lat, lon = position(row.get(lat_key), row.get(lon_key))
    except ValueError:
        out.errors.add("invalid_coordinates")
        return
    out.record.update(lat=lat, lon=lon)
    west, south, east, north = bbox
    if not (west <= lon <= east and south <= lat <= north):
        out.issues.add("outside_aoi_bbox")


# Canonical platform names encode a known platform/instrument pairing.
PLATFORMS = {
    "MODIS_TERRA": ("MODIS_TERRA", "TERRA"),
    "MODIS_AQUA": ("MODIS_AQUA", "AQUA"),
    "VIIRS_SNPP": ("VIIRS_SNPP", "SNPP", "S_NPP", "SUOMI_NPP"),
    "VIIRS_NOAA20": ("VIIRS_NOAA20", "NOAA20", "NOAA_20", "JPSS_1"),
}
ALIASES = {alias: name for name, aliases in PLATFORMS.items() for alias in aliases}
LEVELS = {"l": "low", "low": "low", "n": "nominal", "nominal": "nominal",
          "h": "high", "high": "high"}


def confidence(raw, sensor, issues):
    if missing(raw):
        issues.add("missing_confidence")
        return None
    level = LEVELS.get(str(raw).strip().lower())
    n = number(raw)
    if level is None and (n is None or not 0 <= n <= 100):
        issues.add("invalid_confidence")
    elif sensor is None:
        issues.add("confidence_sensor_unknown")
    elif sensor == "VIIRS" and level is not None:
        return level
    elif sensor == "MODIS" and n is not None:
        return "low" if n < 30 else "nominal" if n < 80 else "high"
    else:
        issues.add("confidence_sensor_mismatch")
    return None


def detection(row, bbox):
    out = Result()
    rid = identity(row, "detection_id", out)
    check_position(row, out, "latitude", "longitude", bbox)
    dt = timestamp(row.get("acq_time"))
    if dt is None:
        out.errors.add("invalid_timestamp")
    raw_sat = clean_text(row.get("satellite"))
    sat = ALIASES.get(re.sub(r"[-\s]+", "_", (raw_sat or "").upper()))
    if sat is None:
        out.issues.add("unknown_satellite" if raw_sat else "missing_satellite")
    sensor = sat.split("_")[0] if sat else None
    raw_frp = row.get("frp_mw")
    frp = number(raw_frp)
    if frp is None:
        out.issues.add("missing_frp" if missing(raw_frp) else "invalid_frp")
    elif frp < 0:
        frp = None
        out.issues.add("negative_frp")
    dn = (clean_text(row.get("daynight")) or "").upper()
    if dn not in {"D", "N"}:
        out.issues.add("unknown_daynight" if dn else "missing_daynight")
        dn = None
    raw_conf = row.get("confidence")
    out.record.update(id=rid, acquired_at=dt, frp_mw=frp,
                      confidence_raw=raw_conf if not missing(raw_conf) else None,
                      confidence_level=confidence(raw_conf, sensor, out.issues),
                      satellite=sat, sensor=sensor, daynight=dn, scan_m=None, track_m=None,
                      raw=row, synthetic=False)
    return out


def weather(row, bbox, convention):
    out = Result()
    grid = identity(row, "grid_id", out)
    check_position(row, out, "lat", "lon", bbox)
    dt = timestamp(row.get("timestamp"))
    if dt is None:
        out.errors.add("invalid_timestamp")
    out.record.update(grid_id=grid, valid_at=dt, raw=row, gust_kmh=None,
                      altitude_m=None, aspect_deg=None, fuel_class=None, forecast_provenance=None)
    for src, dest, upper, optional in [
        ("wind_speed_kmh", "wind_speed_kmh", math.inf, False),
        ("wind_bearing_deg", "wind_from_deg", 360, False),
        ("terrain_slope_deg", "slope_deg", 90, True),
        ("fuel_dryness_index", "dryness", 1, True),
    ]:
        v = number(row.get(src))
        if missing(row.get(src)) and optional:
            out.issues.add(f"missing_{src}")
        elif v is None or not 0 <= v <= upper:
            out.errors.add(f"invalid_{src}")
        elif dest == "wind_from_deg":
            v = (v + (180 if convention == "to" else 0)) % 360
        out.record[dest] = v
    return out


def geo_point(pair, swap):
    if not isinstance(pair, list) or len(pair) != 2 or any(
        isinstance(n, bool) or not isinstance(n, (float, int)) for n in pair
    ):
        raise ValueError("invalid_position")
    lat, lon = position(*pair) if swap else position(pair[1], pair[0])
    return [lon, lat]


def geometry(kind, coords, swap=False):
    if kind == "Point":
        return {"type": kind, "coordinates": geo_point(coords, swap)}
    if kind != "Polygon":
        raise ValueError("unsupported_geometry_type")
    if not isinstance(coords, list) or not coords:
        raise ValueError("invalid_polygon")
    rings = []
    for ring in coords:
        if not isinstance(ring, list) or len(ring) < 4:
            raise ValueError("invalid_ring")
        points = [geo_point(pair, swap) for pair in ring]
        if points[0] != points[-1]:
            raise ValueError("unclosed_ring")
        rings.append(points)
    poly = Polygon(rings[0], rings[1:])
    if poly.is_empty or not poly.is_valid or poly.area == 0:
        raise ValueError("invalid_polygon")
    return mapping(orient(poly, sign=1))


def event(row):
    out = Result()
    eid = identity(row, "id", out)
    cats = row.get("categories")
    if not isinstance(cats, list) or any(
        not isinstance(c, dict) or not clean_text(c.get("id")) or not clean_text(c.get("title"))
        for c in cats
    ):
        out.errors.add("invalid_categories")
    title = clean_text(row.get("title"))
    if title is None:
        out.errors.add("missing_title")
    geoms = row.get("geometry")
    for i, g in enumerate(geoms if isinstance(geoms, list) else []):
        reasons = []
        item = g if isinstance(g, dict) else {}
        dt = timestamp(item.get("date"))
        if dt is None:
            reasons.append("invalid_geometry_date")
        try:
            geom = geometry(item.get("type"), item.get("coordinates"))
        except ValueError as exc:
            reasons.append(str(exc))
        if reasons:
            out.bad_geometries.append(dict(geometry_index=i, reasons=reasons, raw=g))
        else:
            out.geometries.append(dict(type="Feature", geometry=geom, properties=dict(
                event_id=eid, geometry_index=i, valid_at=iso(dt))))
    if not out.geometries:
        out.errors.add("no_valid_geometry")
    if out.bad_geometries:
        out.issues.add("invalid_geometry_items")
    closed = timestamp(row.get("closed"))
    if row.get("closed") is not None and closed is None:
        out.errors.add("invalid_closed_date")
    sources = row.get("sources")
    if sources is not None and (not isinstance(sources, list) or any(
        not isinstance(s, dict) or not clean_text(s.get("id")) or not clean_text(s.get("url"))
        for s in sources
    )):
        out.errors.add("invalid_sources")
    out.record.update(id=eid, title=title, categories=cats, sources=sources, closed=closed)
    return out


def zone(row):
    out = Result()
    out.record.update(id=identity(row, "zone_id", out), population_estimate=None)
    for key in ("name", "category", "priority"):
        out.record[key] = clean_text(row.get(key))
        if out.record[key] is None:
            out.errors.add(f"missing_{key}")
    try:
        out.record["geometry"] = geometry("Polygon", [row.get("polygon")], swap=True)
    except ValueError as exc:
        out.errors.add(str(exc))
    return out


def depot(row, bbox):
    out = Result()
    out.record.update(id=identity(row, "depot_id", out), available=None,
                      battery_pct=None, gust_limit_kmh=None)
    check_position(row, out, "lat", "lon", bbox)
    for key in ("name", "uav_model"):
        out.record[key] = clean_text(row.get(key))
        if out.record[key] is None:
            out.errors.add(f"missing_{key}")
    for key in ("max_battery_min", "cruise_airspeed_kmh", "sensor_swath_m",
                "max_safe_wind_kmh", "mandatory_rtb_reserve_pct"):
        v = number(row.get(key))
        if v is None or v < 0 or (key == "mandatory_rtb_reserve_pct" and v > 100) or (
            key in {"max_battery_min", "cruise_airspeed_kmh", "sensor_swath_m"} and v == 0
        ):
            out.errors.add(f"invalid_{key}")
        out.record[key] = v
    return out
