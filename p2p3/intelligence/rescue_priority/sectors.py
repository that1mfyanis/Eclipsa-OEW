from __future__ import annotations

import json
from typing import Any

from shapely.geometry import mapping, shape

from ...spatial import geometry_from_geojson
from ..geo import area_km2, distance_to_geometry_m, geometry_centroid


HOSPITAL_TOKENS = ("hospital", "clinic", "health", "medical")
SCHOOL_TOKENS = ("school", "college", "university", "education")
RESIDENTIAL_TOKENS = ("city", "town", "village", "settlement", "urban", "residential")
INDUSTRIAL_TOKENS = ("industrial", "power", "electric", "substation", "factory", "refinery", "utility", "water")
PROTECTED_TOKENS = ("protected", "reserve", "forest", "biosphere", "wetland", "park", "habitat")
CRITICAL_TOKENS = ("hospital", "power", "water", "bridge", "airport", "telecom", "emergency")


def sector_type_for_zone(zone: dict[str, Any]) -> str:
    text = f"{zone.get('category') or ''} {zone.get('name') or ''}".lower()
    if any(token in text for token in HOSPITAL_TOKENS):
        return "HOSPITAL"
    if any(token in text for token in SCHOOL_TOKENS):
        return "SCHOOL"
    if any(token in text for token in RESIDENTIAL_TOKENS):
        return "RESIDENTIAL"
    if any(token in text for token in INDUSTRIAL_TOKENS):
        return "CRITICAL_INFRASTRUCTURE"
    if any(token in text for token in PROTECTED_TOKENS):
        return "PROTECTED_ECOSYSTEM"
    return "OTHER_ASSET"


def is_critical_infrastructure(zone: dict[str, Any]) -> bool:
    text = f"{zone.get('category') or ''} {zone.get('name') or ''}".lower()
    return any(token in text for token in CRITICAL_TOKENS)


SCENARIO_PREFERENCE = ("PESSIMISTIC", "BASELINE", "OPTIMISTIC")


def _latest_threats(service, incident_id: str) -> tuple[dict[str, dict[str, Any]], list[str]]:
    flags: list[str] = []
    latest_run = service.database.one(
        "SELECT id FROM simulation_runs WHERE incident_id=? AND status='COMPLETED' "
        "ORDER BY completed_at DESC LIMIT 1",
        (incident_id,),
    )
    if latest_run:
        rows = service.database.all(
            "SELECT * FROM threat_assessments WHERE incident_id=? AND run_id=? "
            "ORDER BY assessed_at DESC",
            (incident_id, latest_run["id"]),
        )
    else:
        rows = service.database.all(
            "SELECT * FROM threat_assessments WHERE incident_id=? ORDER BY assessed_at DESC",
            (incident_id,),
        )
    values: dict[str, dict[str, Any]] = {}
    for row in rows:
        zone_id = row["protected_zone_id"]
        eti = row["eti_minutes"]
        if eti is None:
            continue
        current = values.get(zone_id)
        if current is None or eti < current["eti_minutes"]:
            values[zone_id] = {
                "eti_minutes": int(eti),
                "eti_status": row["eti_status"],
                "threat_level": row["threat_level"],
                "scenario": row["scenario"],
                "assessed_at": row["assessed_at"],
            }
    if not rows:
        flags.append("no_threat_assessment_available")
    return values, flags


def _forecast_footprints(service, incident_id: str) -> tuple[list[dict[str, Any]], str | None]:
    projections = service.projections(incident_id, milestones_only=True)
    footprints: dict[int, dict[str, Any]] = {}
    run_id = None

    def preference(scenario: str) -> int:
        try:
            return SCENARIO_PREFERENCE.index(scenario)
        except ValueError:
            return len(SCENARIO_PREFERENCE)

    for projection in projections:
        horizon = int(projection["horizon_minutes"])
        run_id = projection["run_id"]
        existing = footprints.get(horizon)
        scenario = str(projection.get("scenario") or "")
        if existing is not None and preference(scenario) >= preference(existing["scenario"]):
            continue
        try:
            geometry = geometry_from_geojson(projection["geometry"])
        except Exception:
            continue
        footprints[horizon] = {
            "horizon_minutes": horizon,
            "scenario": scenario,
            "geometry": geometry,
        }
    return [footprints[key] for key in sorted(footprints)], run_id


def generate_sectors(service, incident_id: str, *, search_radius_km: float = 10.0) -> dict[str, Any]:
    row = service.database.one("SELECT * FROM incidents WHERE id=?", (incident_id,))
    if not row:
        raise KeyError(f"Incident not found: {incident_id}")
    incident_geometry = geometry_from_geojson(json.loads(row["observed_geometry_json"]))
    centre_lon, centre_lat = geometry_centroid(incident_geometry)
    threats, threat_flags = _latest_threats(service, incident_id)
    footprints, run_id = _forecast_footprints(service, incident_id)
    zones = service.zones.list()
    flags: list[str] = list(threat_flags)
    if not footprints:
        flags.append("no_p2_forecast_available_for_sector_eti")
    if not zones:
        flags.append("no_protected_zone_registry_available")

    sectors: list[dict[str, Any]] = []
    for zone in zones:
        try:
            zone_geometry = shape(zone["geometry"])
        except Exception:
            flags.append(f"invalid_zone_geometry:{zone.get('id')}")
            continue
        distance = distance_to_geometry_m(zone_geometry, centre_lon, centre_lat)
        intersects_observed = incident_geometry.intersects(zone_geometry)
        forecast_horizon = None
        forecast_scenario = None
        for footprint in footprints:
            if footprint["geometry"].intersects(zone_geometry):
                forecast_horizon = footprint["horizon_minutes"]
                forecast_scenario = footprint["scenario"]
                break
        threat = threats.get(zone["id"])
        eti_candidates = []
        if intersects_observed:
            eti_candidates.append(0)
        if forecast_horizon is not None:
            eti_candidates.append(forecast_horizon)
        if threat:
            eti_candidates.append(threat["eti_minutes"])
        eti = min(eti_candidates) if eti_candidates else None
        threatened = (
            intersects_observed
            or forecast_horizon is not None
            or threat is not None
            or (
                distance <= search_radius_km * 1000.0
                and str(zone.get("criticality", "")).upper() in {"HIGH", "CRITICAL"}
            )
        )
        if not threatened:
            continue
        sector_type = sector_type_for_zone(zone)
        basis = []
        if intersects_observed:
            basis.append("OBSERVED_INCIDENT_FOOTPRINT_INTERSECTION")
        if forecast_horizon is not None:
            basis.append(
                f"P2_FORECAST_INTERSECTION_{forecast_horizon}MIN_{forecast_scenario or 'UNKNOWN'}"
            )
        if threat is not None:
            basis.append(f"THREAT_ASSESSMENT_{threat['scenario']}")
        if not basis:
            basis.append("PROXIMITY_TO_HIGH_CRITICALITY_ASSET")
        population = zone.get("population_estimate")
        sectors.append(
            {
                "sector_id": f"RS-{incident_id}-{zone['id']}",
                "incident_id": incident_id,
                "zone_id": zone["id"],
                "name": zone["name"],
                "category": zone["category"],
                "sector_type": sector_type,
                "geometry": mapping(zone_geometry),
                "centre": {"lon": zone_geometry.centroid.x, "lat": zone_geometry.centroid.y},
                "area_km2": round(area_km2(zone_geometry), 4),
                "population_estimate": population,
                "population_counted": population is not None,
                "population_known": population is not None,
                "criticality": zone.get("criticality"),
                "distance_to_incident_km": round(distance / 1000.0, 3),
                "eti_minutes": eti,
                "eti_source": (
                    "OBSERVED_INTERSECTION"
                    if intersects_observed
                    else "P2_FORECAST_INTERSECTION"
                    if forecast_horizon is not None
                    else "THREAT_ASSESSMENT"
                    if threat is not None
                    else "UNKNOWN"
                ),
                "eti_status": threat["eti_status"] if threat else ("OCCURRING" if intersects_observed else "UNKNOWN"),
                "threat_basis": basis,
                "threat_level": threat["threat_level"] if threat else None,
                "vulnerable_facility": sector_type in {"HOSPITAL", "SCHOOL"},
                "critical_infrastructure": is_critical_infrastructure(zone),
                "forecast_run_id": run_id,
                "forecast_scenario": forecast_scenario,
                "population_note": (
                    "Population from protected-zone registry."
                    if population is not None
                    else "Population unknown; not interpreted as zero exposure."
                ),
            }
        )
    if not sectors:
        sectors.append(
            {
                "sector_id": f"RS-{incident_id}-PERIMETER",
                "incident_id": incident_id,
                "zone_id": None,
                "name": f"Incident {incident_id} perimeter sector",
                "category": "INCIDENT_PERIMETER",
                "sector_type": "FOREST_SECTOR",
                "geometry": json.loads(row["observed_geometry_json"]),
                "centre": {"lon": centre_lon, "lat": centre_lat},
                "area_km2": round(area_km2(incident_geometry), 4),
                "population_estimate": None,
                "population_counted": False,
                "population_known": False,
                "criticality": "INFO",
                "distance_to_incident_km": 0.0,
                "eti_minutes": 0,
                "eti_source": "OBSERVED_INTERSECTION",
                "eti_status": "OCCURRING",
                "threat_basis": ["OBSERVED_INCIDENT_FOOTPRINT"],
                "threat_level": None,
                "vulnerable_facility": False,
                "critical_infrastructure": False,
                "forecast_run_id": run_id,
                "population_note": "No mapped threatened asset was found; incident perimeter sector only.",
            }
        )
        flags.append("perimeter_sector_created_without_threatened_assets")
    return {
        "incident_id": incident_id,
        "incident_geometry": json.loads(row["observed_geometry_json"]),
        "centre": {"lon": centre_lon, "lat": centre_lat},
        "forecast_run_id": run_id,
        "forecast_footprints_available": [item["horizon_minutes"] for item in footprints],
        "sectors": sectors,
        "quality_flags": flags,
    }


def deduplicate_population(sectors: list[dict[str, Any]]) -> list[str]:
    """Count a shared zone's population once across simultaneous incidents.

    Sectors remain in the ranking because the same asset may be threatened by
    several incidents, but population totals only use the primary sector.  The
    primary sector is the one with the earliest estimated impact, then the
    closest distance.
    """
    grouped: dict[str, list[dict[str, Any]]] = {}
    for sector in sectors:
        if sector.get("zone_id") and sector.get("population_estimate") is not None:
            grouped.setdefault(sector["zone_id"], []).append(sector)

    def rank(sector: dict[str, Any]) -> tuple[float, float]:
        eti = sector.get("eti_minutes")
        return (
            float(eti) if eti is not None else float("inf"),
            float(sector.get("distance_to_incident_km") or 0.0),
        )

    flags: list[str] = []
    for zone_id, entries in grouped.items():
        if len(entries) <= 1:
            continue
        entries.sort(key=rank)
        primary = entries[0]
        for secondary in entries[1:]:
            secondary["population_counted"] = False
            secondary["deduplicated_against_sector_id"] = primary["sector_id"]
            secondary["population_note"] = (
                "Population already counted for this shared asset under "
                f"{primary['sector_id']} ({primary['incident_id']}); not added again."
            )
        flags.append(f"shared_zone_population_counted_once:{zone_id}")
    return flags
