from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any

from shapely.geometry import mapping, shape
from shapely.ops import unary_union

from ...spatial import geometry_from_geojson
from ..contracts import clamp, iso, utc_now
from ..geo import area_km2, generate_grid_cells
from .contracts import RecoveryAssessmentRequest


SEVERITY_CLASSES = (
    (0.10, "UNBURNED_OR_MINIMAL_CHANGE"),
    (0.27, "LOW_SEVERITY"),
    (0.44, "MODERATE_LOW_SEVERITY"),
    (0.66, "MODERATE_HIGH_SEVERITY"),
    (float("inf"), "HIGH_SEVERITY"),
)
SEVERITY_ORDER = [name for _, name in SEVERITY_CLASSES] + ["UNKNOWN"]


def classify_dnbr(value: float | None) -> str:
    if value is None:
        return "UNKNOWN"
    for upper, label in SEVERITY_CLASSES:
        if value < upper:
            return label
    return "HIGH_SEVERITY"


def _synthetic_dnbr(seed: int, sector_id: str, lon: float, lat: float) -> float:
    digest = hashlib.sha1(f"{seed}|{sector_id}|{lon:.4f}|{lat:.4f}".encode("utf-8")).hexdigest()
    raw = int(digest[:10], 16) / 0xFFFFFFFF
    second = int(digest[10:20], 16) / 0xFFFFFFFF
    smoothed = (raw + second) / 2.0
    # A gentle spatial gradient keeps the demonstration plausible; it is not
    # derived from imagery and is always labelled SYNTHETIC_DEMONSTRATION.
    gradient = clamp((lat - 35.0) / 3.0) * 0.10 + clamp((lon - 2.0) / 6.0) * 0.08
    return clamp(0.02 + 0.72 * smoothed + gradient, 0.0, 1.2)


def build_burn_severity(
    *,
    service,
    incident_geometry,
    request: RecoveryAssessmentRequest,
) -> dict[str, Any]:
    zones = service.zones.list()
    sectors: list[dict[str, Any]] = []
    data_mode = request.data_mode
    flags: list[str] = ["severity_thresholds_preliminary_not_regionally_calibrated"]
    if data_mode == "IMPORTED_DNBR":
        if not request.sectors:
            raise ValueError("IMPORTED_DNBR mode requires at least one sector with a dNBR value")
        for index, item in enumerate(request.sectors):
            geometry = geometry_from_geojson(item.geometry, allowed={"Polygon", "MultiPolygon"})
            sector_id = item.sector_id or f"DV-{index:04d}"
            sector_area = area_km2(geometry)
            sectors.append(
                {
                    "sector_id": sector_id,
                    "geometry": mapping(geometry),
                    "area_km2": round(sector_area, 4),
                    "dnbr": item.dnbr,
                    "severity": classify_dnbr(item.dnbr),
                    "nbr_pre_fire": item.nbr_pre_fire,
                    "nbr_post_fire": item.nbr_post_fire,
                    "source": item.source,
                    "synthetic": False,
                    "quality_flags": item.quality_flags,
                }
            )
        flags.append("imported_dnbr_values_not_recomputed_from_imagery")
    else:
        bbox = list(incident_geometry.bounds)
        cells = generate_grid_cells(bbox, request.sector_size_m, max_cells=6000)
        for cell in cells:
            cell_geometry = shape(cell["geometry"])
            clipped = cell_geometry.intersection(incident_geometry)
            if clipped.is_empty or clipped.geom_type not in {"Polygon", "MultiPolygon"}:
                continue
            clipped_area = area_km2(clipped)
            if clipped_area < (cell["area_km2"] * 0.03):
                continue
            dnbr = _synthetic_dnbr(request.seed, cell["cell_id"], cell["centre_lon"], cell["centre_lat"])
            sectors.append(
                {
                    "sector_id": f"SYN-{cell['cell_id']}",
                    "geometry": mapping(clipped),
                    "area_km2": round(clipped_area, 4),
                    "dnbr": round(dnbr, 4),
                    "severity": classify_dnbr(dnbr),
                    "source": "synthetic-demonstration-raster",
                    "synthetic": True,
                    "quality_flags": ["synthetic_severity_not_satellite_observed"],
                }
            )
        flags.extend(
            [
                "synthetic_demonstration_severity",
                "not_satellite_confirmed_burn_severity",
                "not_verified_burned_area",
            ]
        )
    distribution = {name: {"sector_count": 0, "area_km2": 0.0} for name in SEVERITY_ORDER}
    burned_area = 0.0
    burned_forest = 0.0
    burned_agriculture = 0.0
    protected_habitats: dict[str, dict[str, Any]] = {}
    zone_geometries = []
    for zone in zones:
        try:
            zone_geometries.append((zone, geometry_from_geojson(zone["geometry"])))
        except Exception:
            continue
    for sector in sectors:
        geometry = shape(sector["geometry"])
        severity = sector["severity"]
        distribution[severity]["sector_count"] += 1
        distribution[severity]["area_km2"] += sector["area_km2"]
        if isinstance(sector["dnbr"], (int, float)) and sector["dnbr"] >= 0.10:
            burned_area += sector["area_km2"]
            for zone, zone_geometry in zone_geometries:
                if not geometry.intersects(zone_geometry):
                    continue
                overlap = area_km2(geometry.intersection(zone_geometry))
                category = str(zone.get("category") or "").lower()
                if "forest" in category or "reserve" in category or "biosphere" in category:
                    burned_forest += overlap
                    protected_habitats[zone["id"]] = {
                        "zone_id": zone["id"],
                        "name": zone["name"],
                        "category": zone["category"],
                        "burned_overlap_km2": round(overlap, 4),
                    }
                if any(token in category for token in ("agri", "crop", "farm")):
                    burned_agriculture += overlap
    for bucket in distribution.values():
        bucket["area_km2"] = round(bucket["area_km2"], 4)
    total_area = sum(sector["area_km2"] for sector in sectors)
    dnbr_values = [sector["dnbr"] for sector in sectors if isinstance(sector["dnbr"], (int, float))]
    summary = {
        "data_mode": data_mode,
        "synthetic": data_mode == "SYNTHETIC_DEMONSTRATION",
        "sector_count": len(sectors),
        "total_assessed_area_km2": round(total_area, 4),
        "estimated_burned_area_km2": round(burned_area, 4),
        "burned_forest_area_km2": round(burned_forest, 4),
        "burned_agricultural_area_km2": round(burned_agriculture, 4),
        "severity_distribution": distribution,
        "mean_dnbr": round(sum(dnbr_values) / len(dnbr_values), 4) if dnbr_values else None,
        "max_dnbr": max(dnbr_values) if dnbr_values else None,
        "min_dnbr": min(dnbr_values) if dnbr_values else None,
        "affected_protected_habitats": list(protected_habitats.values()),
        "remaining_vegetation_patches": None,
        "areas_requiring_field_verification": sum(
            1 for sector in sectors if sector["severity"] in {"UNKNOWN", "MODERATE_LOW_SEVERITY"}
        ),
        "quality_flags": flags,
        "statement": (
            "Synthetic demonstration severity values; not satellite confirmed and not a verified burned area."
            if data_mode == "SYNTHETIC_DEMONSTRATION"
            else "Imported dNBR values classified with preliminary thresholds; field validation is required."
        ),
        "pre_fire_date": request.pre_fire_date.isoformat() if request.pre_fire_date else None,
        "post_fire_date": request.post_fire_date.isoformat() if request.post_fire_date else None,
    }
    return {"summary": summary, "sectors": sectors, "quality_flags": flags}


def severity_feature_collection(payload: dict[str, Any]) -> dict[str, Any]:
    features = []
    for sector in payload["sectors"]:
        features.append(
            {
                "type": "Feature",
                "id": sector["sector_id"],
                "geometry": sector["geometry"],
                "properties": {
                    key: value
                    for key, value in sector.items()
                    if key not in {"geometry", "factors"}
                },
            }
        )
    return {
        "type": "FeatureCollection",
        "features": features,
        "metadata": payload["summary"],
    }
