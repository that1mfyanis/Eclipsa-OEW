"""SYNTHETIC M22 demo world (offline, deterministic).

One small fire, a road grid with explicit speeds, five facilities whose attributes carry explicit states,
and SYNTHETIC weather, fuel and terrain inputs for the P2 engine. Positions are written in metres around a
fixed anchor (x east, y north) and converted with the local metric projection. Nothing here describes a
real place, road, facility or fire; every record is labelled SYNTHETIC.

T0 equals the M0 baseline ``as_of`` used by M11 scenarios (2026-12-01T23:00Z).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any

from shapely.geometry import box, mapping

from app.core.geo import LocalMetric

ANCHOR = (2.90, 36.30)                     # about 100 km from every drone-registry incident
T0 = datetime(2026, 12, 1, 23, 0, tzinfo=timezone.utc)
INCIDENT_ID = "M22-SYN-FIRE-01"
NETWORK_ID = "m22-synthetic-grid"
SOURCE = "m22-synthetic-demo-world"
VERIFIER = "synthetic-scenario-verification"
FIRE_BOX_M = (-200.0, -150.0, 200.0, 150.0)

# road name, road class, speed (km/h, SYNTHETIC), vertices in metres
ROADS = [
    ("RN-A", "primary", 80.0, [(-8000, 0), (-4000, 0), (-1000, 0), (600, 0), (2000, 0), (5000, 0), (8000, 0)]),
    ("RN-N", "secondary", 60.0, [(-4000, 900), (-1000, 900), (600, 900), (2000, 900), (5000, 900)]),
    ("RN-S", "secondary", 60.0, [(-4000, -1500), (-1000, -1500), (600, -1500), (2000, -1500), (5000, -1500)]),
    ("RW-1", "secondary", 60.0, [(-4000, -8000), (-4000, -1500), (-4000, 0), (-4000, 900)]),
    ("RL-2", "tertiary", 40.0, [(-1000, -1500), (-1000, 0), (-1000, 900)]),
    ("RL-3", "tertiary", 40.0, [(600, -1500), (600, 0), (600, 900)]),
    ("RL-4", "tertiary", 40.0, [(2000, -1500), (2000, 0), (2000, 900)]),
    ("RE-5", "secondary", 60.0, [(5000, -1500), (5000, 0), (5000, 900), (5000, 6000)]),
]

PICKUP_XY = (2000.0, 0.0)                   # demo pickup point east of the fire (a road junction)


def _verified(value: Any, hours_before: float = 1.0) -> dict:
    return {"value": value, "status": "VERIFIED", "source": VERIFIER,
            "as_of": (T0 - timedelta(hours=hours_before)).isoformat()}


# id, name, location (m), footprint half-size (m) or None for a point, emergency entrance (m) or None, attributes
FACILITIES = [
    ("SYN-H-WEST", "SYN West General Hospital", (-8060, -70), 50.0, (-8000, 0), {
        "facility_type": "hospital", "emergency_department": _verified(True),
        "emergency_capabilities": ["trauma", "burns"], "operational_status": _verified("OPERATIONAL"),
        "ambulance_station": _verified(True), "address": "SYNTHETIC address 1"}),
    ("SYN-H-NORTHEAST", "SYN North-East Hospital", (5000, 6080), None, None, {
        "facility_type": "hospital", "emergency_department": _verified(True), "ambulance_station": _verified(True),
        "operational_status": "OPERATIONAL"}),             # dataset claim only: NOT_VERIFIED
    ("SYN-C-SOUTH", "SYN South Clinic", (-4000, -8100), None, None, {"facility_type": "clinic"}),
    ("SYN-HC-EAST", "SYN East Health Centre", (750, 100), None, (700, 40), {
        "facility_type": "health_centre", "emergency_department": _verified(True),
        "ambulance_station": _verified(True), "operational_status": _verified("OPERATIONAL")}),
    ("SYN-M-NORTH", "SYN North Maternity Clinic", (-1000, 1050), None, None, {
        "facility_type": "maternity_clinic", "emergency_department": _verified(False),
        "ambulance_station": _verified(False), "operational_status": _verified("OPERATIONAL")}),
]

WEATHER = {"wind_speed_kmh": 25.0, "wind_from_deg": 270.0, "temperature_c": 32.0, "relative_humidity_pct": 25.0,
           "precipitation_mm": 0.0}
FUEL_TYPE = "SHRUBLAND"
DRYNESS_INDEX = 0.6


@lru_cache(maxsize=1)
def metric() -> LocalMetric:
    return LocalMetric(*ANCHOR)


def lonlat(x: float, y: float) -> tuple[float, float]:
    lon, lat = metric().point_to_lonlat(float(x), float(y))
    return round(lon, 7), round(lat, 7)


def incident_geometry() -> dict:
    g = metric().to_lonlat(box(*FIRE_BOX_M))
    return {"type": "Polygon", "coordinates": [[[round(x, 7), round(y, 7)] for x, y in g.exterior.coords]]}


def road_network_geojson() -> dict:
    feats = []
    for name, cls, speed, pts in ROADS:
        for k in range(len(pts) - 1):
            a, b = lonlat(*pts[k]), lonlat(*pts[k + 1])
            feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": [list(a), list(b)]},
                          "properties": {"segment_id": f"{name}-{k + 1:02d}", "name": f"SYN {name}",
                                         "road_class": cls, "speed_kmh": speed,
                                         "speed_source": "SYNTHETIC_DEMO_VALUE", "surface": "asphalt",
                                         "last_updated": (T0 - timedelta(days=30)).isoformat()}})
    return {"type": "FeatureCollection", "features": feats,
            "metadata": {"data_classification": "SYNTHETIC", "network_id": NETWORK_ID, "source": SOURCE,
                         "attribution": "SYNTHETIC demo network (OEW M22); not a real road"}}


def hospitals_geojson() -> dict:
    feats = []
    for hid, name, (x, y), half, ent, attrs in FACILITIES:
        if half is None:
            geom = {"type": "Point", "coordinates": list(lonlat(x, y))}
        else:
            g = metric().to_lonlat(box(x - half, y - half, x + half, y + half))
            geom = mapping(g)
            geom = {"type": "Polygon", "coordinates": [[[round(a, 7), round(b, 7)] for a, b in geom["coordinates"][0]]]}
        props = {"hospital_id": hid, "source_record_id": hid, "name": name, **attrs,
                 "last_updated": (T0 - timedelta(days=1)).isoformat()}
        if ent is not None:
            elon, elat = lonlat(*ent)
            props["emergency_entrance"] = _verified({"lon": elon, "lat": elat})
        if any(isinstance(v, dict) and v.get("status") == "VERIFIED" for v in attrs.values()):
            props["last_verified_at"] = (T0 - timedelta(hours=1)).isoformat()
        feats.append({"type": "Feature", "geometry": geom, "properties": props})
    return {"type": "FeatureCollection", "features": feats,
            "metadata": {"data_classification": "SYNTHETIC", "dataset_id": "m22-synthetic-facilities",
                         "source": SOURCE, "as_of": (T0 - timedelta(days=1)).isoformat(),
                         "attribution": "SYNTHETIC facilities (OEW M22); not real hospitals"}}


def incident_record() -> dict[str, Any]:
    """The SYNTHETIC incident with its explicit SYNTHETIC forecast inputs."""
    rp_lon, rp_lat = lonlat(0, 0)
    w = {k: {"value": v, "valid_at": T0, "source": SOURCE, "classification": "SYNTHETIC"} for k, v in WEATHER.items()}
    return {"incident_id": INCIDENT_ID, "geometry": incident_geometry(), "observed_at": T0,
            "classification": "SYNTHETIC", "record_class": "SYNTHETIC", "source": SOURCE,
            "flags": ["SYNTHETIC_DEMO_INCIDENT"], "weather": w,
            "fuel_type": FUEL_TYPE, "fuel_source": SOURCE, "dryness_index": DRYNESS_INDEX, "dryness_source": SOURCE,
            "terrain": [{"latitude": rp_lat, "longitude": rp_lon, "elevation_m": 450.0, "slope_deg": 0.0,
                         "aspect_deg": None, "source": "SYNTHETIC_FLAT_TERRAIN", "sampled_at": T0.isoformat()}],
            "terrain_source": "SYNTHETIC_FLAT_TERRAIN"}


def pickup(pickup_id: str, ready_after_min: float) -> dict[str, Any]:
    lon, lat = lonlat(*PICKUP_XY)
    return {"pickup_id": pickup_id, "lon": lon, "lat": lat,
            "ready_at": (T0 + timedelta(minutes=ready_after_min)).isoformat(), "data_classification": "SYNTHETIC"}


def region_bbox(margin_deg: float = 0.2) -> list[float]:
    lon, lat = ANCHOR
    return [round(lon - margin_deg, 4), round(lat - margin_deg, 4), round(lon + margin_deg, 4), round(lat + margin_deg, 4)]
