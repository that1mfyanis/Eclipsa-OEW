from __future__ import annotations

from typing import Any


DEFAULT_COUNTS = {
    "FIREFIGHTING_TEAM": 3,
    "FIRE_TRUCK": 4,
    "AMBULANCE": 3,
    "UAV": 2,
    "WATER_TANKER": 2,
    "CIVIL_PROTECTION": 2,
}


RESOURCE_PROFILE = {
    "FIREFIGHTING_TEAM": {"speed_kmh": 50, "readiness": 0.9, "capabilities": ["fire_suppression", "evacuation_support"]},
    "FIRE_TRUCK": {"speed_kmh": 55, "readiness": 0.85, "capabilities": ["fire_suppression", "water_delivery"]},
    "AMBULANCE": {"speed_kmh": 70, "readiness": 0.9, "capabilities": ["medical", "evacuation_support"]},
    "UAV": {"speed_kmh": 65, "readiness": 0.9, "capabilities": ["aerial_reconnaissance", "thermal_imaging"]},
    "WATER_TANKER": {"speed_kmh": 45, "readiness": 0.8, "capabilities": ["water_delivery", "fire_suppression_support"]},
    "CIVIL_PROTECTION": {"speed_kmh": 50, "readiness": 0.85, "capabilities": ["evacuation_support", "coordination"]},
}


def _offset(lon: float, lat: float, index: int, radius_km: float = 1.5) -> tuple[float, float]:
    import math

    angle = (index * 137.5) % 360.0
    distance_deg = radius_km / 111.0
    return (
        lon + distance_deg * math.cos(math.radians(angle)) / max(0.2, math.cos(math.radians(lat))),
        lat + distance_deg * math.sin(math.radians(angle)),
    )


def build_default_inventory(service, incidents: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """Explicitly synthetic demonstration inventory.

    Real operational inventories are not available in the workspace, so the
    command module must not pretend these resources exist.  Every record is
    labelled synthetic and the response says so.
    """
    flags = [
        "synthetic_resource_inventory_used",
        "resource_locations_are_demonstration_only_not_actual_availability",
    ]
    resources: list[dict[str, Any]] = []
    depots, depot_flags = service.datasets.depots()
    flags.extend(depot_flags)
    centres = [
        incident.get("centre")
        for incident in incidents
        if incident.get("centre")
    ]
    if not centres:
        centres = [{"lon": 4.0, "lat": 36.7}]

    uav_index = 0
    for depot in depots:
        if uav_index >= DEFAULT_COUNTS["UAV"]:
            break
        lon, lat = depot.get("lon"), depot.get("lat")
        if not isinstance(lon, (int, float)) or not isinstance(lat, (int, float)):
            continue
        uav_index += 1
        resources.append(
            _resource(
                "UAV",
                uav_index,
                float(lon),
                float(lat),
                note=f"Synthetic availability at depot {depot.get('id')}; depot data does not confirm readiness.",
            )
        )
    for index in range(uav_index, DEFAULT_COUNTS["UAV"]):
        centre = centres[index % len(centres)]
        lon, lat = _offset(centre["lon"], centre["lat"], index)
        resources.append(
            _resource(
                "UAV",
                index + 1,
                lon,
                lat,
                note="Synthetic UAV at a demonstration staging location.",
            )
        )

    for resource_type in ("FIREFIGHTING_TEAM", "FIRE_TRUCK", "AMBULANCE", "WATER_TANKER", "CIVIL_PROTECTION"):
        for index in range(DEFAULT_COUNTS[resource_type]):
            centre = centres[index % len(centres)]
            lon, lat = _offset(centre["lon"], centre["lat"], index + 3)
            resources.append(
                _resource(
                    resource_type,
                    index + 1,
                    lon,
                    lat,
                    note="Synthetic demonstration resource; not an actual deployment order.",
                )
            )
    return resources, flags


def _resource(resource_type: str, index: int, lon: float, lat: float, *, note: str) -> dict[str, Any]:
    profile = RESOURCE_PROFILE[resource_type]
    return {
        "resource_id": f"SYN-{resource_type}-{index:02d}",
        "resource_type": resource_type,
        "lon": lon,
        "lat": lat,
        "available": True,
        "readiness": profile["readiness"],
        "operational_capacity": 1,
        "current_assignment": None,
        "estimated_release_time": None,
        "speed_kmh": profile["speed_kmh"],
        "capabilities": list(profile["capabilities"]),
        "notes": note,
        "synthetic": True,
    }


def normalise_inventory(values: list[Any] | None) -> list[dict[str, Any]]:
    if not values:
        return []
    resources = []
    for value in values:
        record = value.model_dump(mode="json") if hasattr(value, "model_dump") else dict(value)
        record.setdefault("available", True)
        record.setdefault("readiness", 0.8)
        record.setdefault("operational_capacity", 1)
        record.setdefault("speed_kmh", 50)
        record.setdefault("capabilities", [])
        record.setdefault("synthetic", False)
        resources.append(record)
    return resources


def inventory_summary(resources: list[dict[str, Any]]) -> dict[str, Any]:
    by_type: dict[str, dict[str, Any]] = {}
    for resource in resources:
        resource_type = str(resource.get("resource_type") or "UNKNOWN")
        bucket = by_type.setdefault(
            resource_type,
            {"total": 0, "available": 0, "synthetic": True},
        )
        bucket["total"] += 1
        if resource.get("available", True):
            bucket["available"] += 1
        if not resource.get("synthetic"):
            bucket["synthetic"] = False
    return {
        "total_resources": len(resources),
        "available_resources": sum(1 for resource in resources if resource.get("available", True)),
        "all_synthetic": all(resource.get("synthetic") for resource in resources) if resources else None,
        "by_type": by_type,
    }
