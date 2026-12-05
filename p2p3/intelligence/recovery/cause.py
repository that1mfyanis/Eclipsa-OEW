from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from shapely.geometry import mapping, shape

from ...spatial import geometry_from_geojson
from ..contracts import envelope, iso, parse_datetime, utc_now
from ..data import filter_detections
from ..geo import (
    area_km2,
    bbox_metric_bounds,
    buffer_wgs84,
    distance_to_geometry_m,
    generate_grid_cells,
    geometry_centroid,
    metric_distance_m,
    metric_transformers,
)


AGRICULTURE_TOKENS = ("agri", "crop", "farm", "orchard", "olive", "vine", "pasture")
INDUSTRIAL_TOKENS = ("industrial", "power", "electric", "substation", "factory", "refinery", "quarry")
SETTLEMENT_TOKENS = ("city", "town", "village", "settlement", "urban", "residential")
VULNERABLE_TOKENS = ("hospital", "school", "clinic", "health", "elderly")
PROTECTED_TOKENS = ("protected", "reserve", "forest", "biosphere", "wetland", "national_park")


def _tokens(value: Any) -> str:
    return str(value or "").lower()


def _classify_zone(zone: dict[str, Any]) -> set[str]:
    text = _tokens(zone.get("category")) + " " + _tokens(zone.get("name"))
    classes: set[str] = set()
    if any(token in text for token in AGRICULTURE_TOKENS):
        classes.add("AGRICULTURE")
    if any(token in text for token in INDUSTRIAL_TOKENS):
        classes.add("INDUSTRIAL")
    if any(token in text for token in SETTLEMENT_TOKENS):
        classes.add("SETTLEMENT")
    if any(token in text for token in VULNERABLE_TOKENS):
        classes.add("VULNERABLE_FACILITY")
    if any(token in text for token in PROTECTED_TOKENS):
        classes.add("PROTECTED_OR_FOREST")
    return classes


def investigate_cause(service, incident_id: str) -> dict[str, Any]:
    row = service.database.one("SELECT * FROM incidents WHERE id=?", (incident_id,))
    if not row:
        raise KeyError(f"Incident not found: {incident_id}")
    incident_geometry = geometry_from_geojson(__import__("json").loads(row["observed_geometry_json"]))
    centre_lon, centre_lat = geometry_centroid(incident_geometry)
    observed_at = parse_datetime(row["observed_at"]) or utc_now()
    flags: list[str] = [
        "cause_hypotheses_are_geographical_correlations_not_determinations",
        "intentional_ignition_and_criminal_responsibility_not_assessed",
    ]
    evidence: list[dict[str, Any]] = []
    zones = service.zones.list()
    context_zones: list[dict[str, Any]] = []
    for zone in zones:
        try:
            geometry = shape(zone["geometry"])
        except Exception:
            continue
        distance = distance_to_geometry_m(geometry, centre_lon, centre_lat)
        if distance > 10_000:
            continue
        classes = _classify_zone(zone)
        context_zones.append(
            {
                "zone_id": zone["id"],
                "name": zone["name"],
                "category": zone["category"],
                "criticality": zone.get("criticality"),
                "population_estimate": zone.get("population_estimate"),
                "distance_km": round(distance / 1000.0, 3),
                "classes": sorted(classes),
            }
        )
        evidence.append(
            {
                "evidence_type": "NEARBY_PROTECTED_ZONE",
                "description": f"{zone['name']} ({zone['category']}) is {distance / 1000.0:.1f} km from the incident centre.",
                "zone_id": zone["id"],
                "distance_km": round(distance / 1000.0, 3),
            }
        )
    context_zones.sort(key=lambda item: item["distance_km"])

    detections, detection_flags = service.datasets.detections()
    flags.extend(detection_flags)
    window_start = observed_at - timedelta(hours=72)
    window_end = observed_at + timedelta(hours=12)
    local_detections = filter_detections(
        detections,
        bbox=(
            centre_lon - 0.15,
            centre_lat - 0.12,
            centre_lon + 0.15,
            centre_lat + 0.12,
        ),
        start=window_start,
        end=window_end,
    )
    origin_geometry = incident_geometry
    origin_basis = "OBSERVED_INCIDENT_FOOTPRINT_PROXY"
    if local_detections:
        earliest = min(local_detections, key=lambda item: (item.acquired_at, item.detection_id))
        origin_geometry = buffer_wgs84(Point(earliest.lon, earliest.lat), 500.0)
        origin_basis = "EARLIEST_NEARBY_THERMAL_DETECTION_BUFFERED_500M"
        evidence.append(
            {
                "evidence_type": "EARLIEST_THERMAL_DETECTION",
                "description": (
                    f"Earliest nearby detection {earliest.detection_id} at "
                    f"{earliest.acquired_at.isoformat()}, {earliest.frp_mw if earliest.has_frp else 'unknown'} MW."
                ),
                "detection_id": earliest.detection_id,
            }
        )
        flags.append("origin_area_is_an_estimate_not_a_verified_ignition_point")
    else:
        flags.append("no_thermal_detection_near_origin_area")
        evidence.append(
            {
                "evidence_type": "ORIGIN_AREA_PROXY",
                "description": "No nearby thermal detection was available; the observed incident footprint is used as a coarse origin-area proxy.",
            }
        )

    prior_detections = [
        detection
        for detection in detections
        if detection.acquired_at < observed_at - timedelta(hours=12)
        and metric_distance_m(centre_lon, centre_lat, detection.lon, detection.lat) <= 5_000
    ]
    prior_incidents = []
    for other in service.database.all("SELECT * FROM incidents WHERE id<>?", (incident_id,)):
        try:
            other_geometry = geometry_from_geojson(__import__("json").loads(other["observed_geometry_json"]))
        except Exception:
            continue
        other_centre = other_geometry.centroid
        distance = metric_distance_m(centre_lon, centre_lat, other_centre.x, other_centre.y)
        if distance <= 10_000:
            prior_incidents.append(
                {
                    "incident_id": other["id"],
                    "observed_at": other["observed_at"],
                    "distance_km": round(distance / 1000.0, 3),
                }
            )
    if prior_detections:
        distinct_days = len({detection.acquired_at.date() for detection in prior_detections})
        evidence.append(
            {
                "evidence_type": "HISTORICAL_THERMAL_RECURRENCE",
                "description": (
                    f"{len(prior_detections)} historical detection(s) within 5 km before this incident "
                    f"across {distinct_days} distinct day(s)."
                ),
                "detection_count": len(prior_detections),
                "distinct_days": distinct_days,
            }
        )
    if prior_incidents:
        evidence.append(
            {
                "evidence_type": "HISTORICAL_INCIDENT_RECURRENCE",
                "description": f"{len(prior_incidents)} other recorded incident(s) within 10 km.",
                "incident_ids": [item["incident_id"] for item in prior_incidents],
            }
        )
    if not prior_detections and not prior_incidents:
        evidence.append(
            {
                "evidence_type": "NO_HISTORICAL_RECURRENCE",
                "description": "No prior detections or incidents were found within the configured search radii.",
            }
        )

    weather, weather_flags = service.datasets.nearest_weather(centre_lon, centre_lat, observed_at)
    flags.extend(weather_flags)
    if weather:
        evidence.append(
            {
                "evidence_type": "PRE_FIRE_WEATHER_CONTEXT",
                "description": (
                    f"Nearest weather sample {weather.grid_id}: wind {weather.wind_speed_kmh} km/h from "
                    f"{weather.wind_from_deg}°, slope {weather.slope_deg}°, dryness {weather.dryness}."
                ),
                "valid_at": iso(weather.valid_at),
            }
        )

    agriculture = [zone for zone in context_zones if "AGRICULTURE" in zone["classes"]]
    industrial = [zone for zone in context_zones if "INDUSTRIAL" in zone["classes"]]
    vulnerable = [zone for zone in context_zones if "VULNERABLE_FACILITY" in zone["classes"]]
    settlements = [zone for zone in context_zones if "SETTLEMENT" in zone["classes"]]
    protected = [zone for zone in context_zones if "PROTECTED_OR_FOREST" in zone["classes"]]

    hypotheses: list[dict[str, Any]] = []
    if agriculture:
        nearest = min(agriculture, key=lambda item: item["distance_km"])
        recurrence_support = len(prior_detections) >= 3
        hypotheses.append(
            _hypothesis(
                "AGRICULTURAL_BURNING",
                "POSSIBLE_CONTRIBUTING_FACTOR",
                "MEDIUM" if recurrence_support and nearest["distance_km"] <= 3 else "LOW",
                [
                    f"Agricultural land ({nearest['name']}) is {nearest['distance_km']:.1f} km from the incident centre.",
                    (
                        f"{len(prior_detections)} prior thermal detection(s) within 5 km could be consistent with recurring agricultural thermal activity."
                        if recurrence_support
                        else "No strong recurrent thermal pattern was found near the agricultural land."
                    ),
                ],
                "This is a geographical correlation, not proof that agricultural burning caused the fire.",
            )
        )
    if industrial:
        nearest = min(industrial, key=lambda item: item["distance_km"])
        hypotheses.append(
            _hypothesis(
                "INDUSTRIAL_HEAT_ACTIVITY",
                "POSSIBLE_CONTRIBUTING_FACTOR",
                "MEDIUM" if nearest["distance_km"] <= 2 else "LOW",
                [
                    f"An industrial/energy facility ({nearest['name']}) is {nearest['distance_km']:.1f} km from the incident centre.",
                    "Proximity alone does not establish that the facility caused the ignition.",
                ],
                "Requires infrastructure inspection records and field evidence.",
            )
        )
    if len(prior_detections) >= 5 and len({item.acquired_at.date() for item in prior_detections}) >= 3:
        hypotheses.append(
            _hypothesis(
                "RECURRING_STATIONARY_THERMAL_SOURCE",
                "POSSIBLE_CONTRIBUTING_FACTOR",
                "MEDIUM",
                [
                    f"{len(prior_detections)} prior detections within 5 km over at least 3 distinct days.",
                    "A recurring thermal signal can also reflect a smouldering fire or repeated satellite false positives.",
                ],
                "Stationary-source classification requires temporal track analysis and field verification.",
            )
        )
    if settlements and not hypotheses:
        nearest = min(settlements, key=lambda item: item["distance_km"])
        hypotheses.append(
            _hypothesis(
                "ACCIDENTAL_HUMAN_IGNITION",
                "UNVERIFIED_HYPOTHESIS",
                "LOW",
                [
                    f"The nearest settlement ({nearest['name']}) is {nearest['distance_km']:.1f} km away.",
                    "Human-activity proximity is common around many fires and is not specific evidence of ignition cause.",
                ],
                "Human ignition cannot be inferred from proximity to a settlement alone.",
            )
        )
    if not hypotheses:
        hypotheses.append(
            _hypothesis(
                "UNKNOWN_CAUSE",
                "INSUFFICIENT_EVIDENCE",
                "UNKNOWN",
                ["No cause-specific evidence was available from the current datasets."],
                "Absence of evidence is not evidence of a natural cause.",
            )
        )
    for name in ("LIGHTNING_IGNITION", "ELECTRICAL_INFRASTRUCTURE_IGNITION"):
        hypotheses.append(
            {
                "hypothesis": name,
                "status": "NOT_ASSESSED_DATA_UNAVAILABLE",
                "confidence": "UNKNOWN",
                "supporting_evidence": [],
                "interpretation": "No lightning-detection or electrical-infrastructure dataset is available.",
                "geographical_correlation_only": True,
                "is_determination": False,
                "requires_investigator_verification": True,
            }
        )

    investigation_recommendations = [
        "Verify the origin area with field investigators before drawing conclusions.",
        "Collect documented ignition-cause records and lightning data where legally available.",
        "Inspect nearby infrastructure only if investigators identify a credible link.",
        "Do not record these hypotheses as confirmed causes in future training data.",
    ]
    if agriculture:
        investigation_recommendations.append(
            "Review agricultural-burning practices and permits around the nearest agricultural land."
        )

    generated = utc_now()
    return {
        **envelope(
            module="recovery_intelligence",
            generated_at=generated,
            incident_id=incident_id,
            observation_time=observed_at,
            data_sources=[
                str(service.datasets.detections_path),
                str(service.datasets.weather_path),
                "incidents table",
                "protected_zones table",
            ],
            quality_flags=flags,
            assumptions=[
                "Origin area is estimated from the earliest nearby thermal detection or, when unavailable, the observed incident footprint.",
                "Zone proximity is a geographical correlation and does not prove ignition cause.",
                "Lightning, electrical-infrastructure and documented-cause datasets are not available.",
                "No intentional ignition, criminal activity or responsibility is attributed to any person.",
            ],
            uncertainty={
                "kind": "investigative-hypothesis",
                "calibrated_probability": False,
                "statement": "Evidence-based hypotheses for human investigators; not a cause determination.",
            },
        ),
        "origin_area": {
            "geometry": mapping(origin_geometry),
            "area_km2": round(area_km2(origin_geometry), 4),
            "basis": origin_basis,
            "verified_ignition_point": False,
        },
        "context": {
            "nearby_zones": context_zones,
            "historical_detection_count_5km": len(prior_detections),
            "historical_incidents_10km": prior_incidents,
            "weather": None
            if weather is None
            else {
                "grid_id": weather.grid_id,
                "valid_at": iso(weather.valid_at),
                "wind_speed_kmh": weather.wind_speed_kmh,
                "wind_from_deg": weather.wind_from_deg,
                "slope_deg": weather.slope_deg,
                "dryness": weather.dryness,
            },
        },
        "evidence": evidence,
        "possible_cause_hypotheses": hypotheses,
        "investigation_recommendations": investigation_recommendations,
        "quality_flags": flags,
    }


def _hypothesis(
    name: str,
    status: str,
    confidence: str,
    supporting_evidence: list[str],
    interpretation: str,
) -> dict[str, Any]:
    return {
        "hypothesis": name,
        "status": status,
        "confidence": confidence,
        "supporting_evidence": supporting_evidence,
        "interpretation": interpretation,
        "geographical_correlation_only": True,
        "is_determination": False,
        "requires_investigator_verification": True,
    }


def recurrence_map(
    service,
    *,
    bbox: list[float] | None = None,
    cell_size_m: float = 20_000,
    max_cells: int = 4_000,
    incident_id: str | None = None,
) -> dict[str, Any]:
    detections, detection_flags = service.datasets.detections()
    incidents = service.database.all("SELECT * FROM incidents")
    flags = list(detection_flags)
    incident_centres: list[tuple[str, float, float]] = []
    for incident in incidents:
        try:
            geometry = geometry_from_geojson(__import__("json").loads(incident["observed_geometry_json"]))
        except Exception:
            continue
        centre = geometry.centroid
        incident_centres.append((incident["id"], centre.x, centre.y))
    if bbox is None:
        points = [(detection.lon, detection.lat) for detection in detections] + [
            (lon, lat) for _, lon, lat in incident_centres
        ]
        if not points:
            raise ValueError("No detections or incidents are available to build a recurrence map")
        west = min(point[0] for point in points) - 0.05
        south = min(point[1] for point in points) - 0.05
        east = max(point[0] for point in points) + 0.05
        north = max(point[1] for point in points) + 0.05
        bbox = [west, south, east, north]
    lon_min, lat_min, lon_max, lat_max = bbox
    if not (-180 <= lon_min < lon_max <= 180 and -90 <= lat_min < lat_max <= 90):
        raise ValueError("bbox must be [west, south, east, north] in WGS84")
    cells = generate_grid_cells(bbox, cell_size_m, max_cells=max_cells)
    minx, miny, maxx, maxy, _ = bbox_metric_bounds(bbox)
    centre_lon = (lon_min + lon_max) / 2
    centre_lat = (lat_min + lat_max) / 2
    forward, _ = metric_transformers(centre_lon, centre_lat)
    columns = max(cell["column"] for cell in cells) + 1
    rows = max(cell["row"] for cell in cells) + 1

    def cell_key(lon: float, lat: float) -> tuple[int, int] | None:
        x, y = forward(lon, lat)
        if x < minx or y < miny or x > maxx or y > maxy:
            return None
        column = min(columns - 1, max(0, int((x - minx) // cell_size_m)))
        row = min(rows - 1, max(0, int((y - miny) // cell_size_m)))
        return row, column

    buckets: dict[tuple[int, int], list[Any]] = defaultdict(list)
    for detection in detections:
        key = cell_key(detection.lon, detection.lat)
        if key is not None:
            buckets[key].append(detection)
    incident_buckets: dict[tuple[int, int], list[str]] = defaultdict(list)
    for incident_id_value, lon, lat in incident_centres:
        key = cell_key(lon, lat)
        if key is not None:
            incident_buckets[key].append(incident_id_value)

    features = []
    totals = {"LOW": 0, "MODERATE": 0, "HIGH": 0}
    month_totals: dict[int, int] = defaultdict(int)
    for cell in cells:
        key = (cell["row"], cell["column"])
        records = buckets.get(key, [])
        incident_ids = incident_buckets.get(key, [])
        if not records and not incident_ids:
            continue
        unique_days = len({record.acquired_at.date() for record in records})
        month_counts: dict[int, int] = defaultdict(int)
        daynight = {"D": 0, "N": 0, "UNKNOWN": 0}
        frp_values = []
        for record in records:
            month_counts[record.acquired_at.month] += 1
            month_totals[record.acquired_at.month] += 1
            daynight[record.daynight if record.daynight in {"D", "N"} else "UNKNOWN"] += 1
            if record.has_frp:
                frp_values.append(record.frp_mw)  # type: ignore[arg-type]
        count = len(records)
        if count >= 10 or len(incident_ids) >= 3:
            level = "HIGH"
        elif count >= 3 or len(incident_ids) >= 2:
            level = "MODERATE"
        elif count >= 1 or incident_ids:
            level = "LOW"
        else:
            continue
        totals[level] += 1
        recurrence_score = min(
            1.0,
            0.55 * min(1.0, count / 10.0)
            + 0.25 * min(1.0, len(incident_ids) / 3.0)
            + 0.20 * min(1.0, unique_days / 5.0),
        )
        features.append(
            {
                "type": "Feature",
                "id": f"REC-{cell['cell_id']}",
                "geometry": cell["geometry"],
                "properties": {
                    "cell_id": cell["cell_id"],
                    "detection_count": count,
                    "incident_count": len(incident_ids),
                    "incident_ids": sorted(incident_ids),
                    "unique_detection_days": unique_days,
                    "distinct_months": sorted(month_counts),
                    "month_counts": {str(month): value for month, value in sorted(month_counts.items())},
                    "daynight_counts": daynight,
                    "mean_frp_mw": round(sum(frp_values) / len(frp_values), 3) if frp_values else None,
                    "max_frp_mw": max(frp_values) if frp_values else None,
                    "recurrence_level": level,
                    "relative_recurrence_score": round(recurrence_score, 4),
                    "area_km2": round(cell["area_km2"], 4),
                    "centre": {"lon": cell["centre_lon"], "lat": cell["centre_lat"]},
                },
            }
        )
    if not features:
        flags.append("no_recurrence_detected_in_bbox")
    seasonal = [
        {"month": month, "detection_count": count}
        for month, count in sorted(month_totals.items())
    ]
    return {
        **envelope(
            module="recovery_intelligence",
            generated_at=utc_now(),
            scenario_scope="HISTORICAL_RECURRENCE_ANALYSIS",
            data_sources=[str(service.datasets.detections_path), "incidents table"],
            quality_flags=flags,
            assumptions=[
                "Recurrence is derived from historical thermal detections and recorded incidents, not from confirmed fire causes.",
                "Detection density is influenced by satellite overpass, cloud cover and sensor sensitivity.",
                "The grid is a regular projected grid, not an H3 mesh.",
            ],
            uncertainty={
                "kind": "historical-recurrence",
                "calibrated_probability": False,
                "statement": "Relative historical recurrence, not a future ignition probability.",
            },
        ),
        "bbox": bbox,
        "cell_size_m": cell_size_m,
        "grid_type": "REGULAR_PROJECTED_GRID_WGS84_OUTPUT",
        "cell_count_with_activity": len(features),
        "recurrence_level_counts": totals,
        "seasonal_pattern": seasonal,
        "type": "FeatureCollection",
        "features": features,
        "metadata": {
            "detections_considered": len(detections),
            "incidents_considered": len(incident_centres),
            "note": "Historical recurrence only; not a future ignition probability or confirmed cause pattern.",
        },
        "quality_flags": flags,
    }


def prevention_recommendations(
    service,
    *,
    bbox: list[float] | None = None,
    cell_size_m: float = 20_000,
    max_cells: int = 4_000,
    limit: int = 10,
) -> dict[str, Any]:
    recurrence = recurrence_map(
        service,
        bbox=bbox,
        cell_size_m=cell_size_m,
        max_cells=max_cells,
    )
    ranked = sorted(
        recurrence["features"],
        key=lambda feature: feature["properties"]["relative_recurrence_score"],
        reverse=True,
    )[:limit]
    zones = []
    for zone in service.zones.list():
        try:
            geometry = shape(zone["geometry"])
        except Exception:
            continue
        zones.append((zone, geometry))
    recommendations = []
    for feature in ranked:
        props = feature["properties"]
        centre = props["centre"]
        nearby = []
        for zone, geometry in zones:
            distance = distance_to_geometry_m(geometry, centre["lon"], centre["lat"])
            if distance <= 5_000:
                nearby.append(
                    {
                        "zone_id": zone["id"],
                        "name": zone["name"],
                        "category": zone["category"],
                        "criticality": zone.get("criticality"),
                        "classes": sorted(_classify_zone(zone)),
                        "distance_km": round(distance / 1000.0, 3),
                    }
                )
        nearby.sort(key=lambda item: item["distance_km"])
        classes = {token for item in nearby for token in item["classes"]}
        evidence_level = "HIGH" if props["detection_count"] >= 10 else "MEDIUM" if props["detection_count"] >= 3 else "LOW"
        common = {
            "cell_id": props["cell_id"],
            "supporting_evidence": [
                f"{props['detection_count']} historical detections across {props['unique_detection_days']} day(s) in this cell.",
                f"{props['incident_count']} recorded incident(s) within the cell.",
                f"Distinct detection months: {', '.join(str(month) for month in props['distinct_months']) or 'unknown'}.",
            ],
            "recurrence_level": props["recurrence_level"],
            "confidence_or_evidence_level": evidence_level,
            "nearby_zones": nearby,
        }
        if "SETTLEMENT" in classes or "VULNERABLE_FACILITY" in classes:
            recommendations.append(
                {
                    **common,
                    "recommendation_id": f"PREV-COMM-{props['cell_id']}",
                    "suggested_intervention": "Increase community awareness and seasonal monitoring near the recurrent fire cell.",
                    "responsible_authority": "Civil Protection and local forest authority",
                    "monitoring_indicator": "Monthly detection count and community-reported fire starts in this cell.",
                    "review_date": (date.today() + timedelta(days=90)).isoformat(),
                }
            )
        if "AGRICULTURE" in classes and props["detection_count"] >= 2:
            recommendations.append(
                {
                    **common,
                    "recommendation_id": f"PREV-AGRI-{props['cell_id']}",
                    "suggested_intervention": "Review agricultural-burning practices and permitted burning periods with the agriculture authority.",
                    "responsible_authority": "Agriculture authority with Civil Protection",
                    "monitoring_indicator": "Seasonal agricultural-burning reports and detection counts during harvest months.",
                    "review_date": (date.today() + timedelta(days=120)).isoformat(),
                }
            )
        if "INDUSTRIAL" in classes and props["detection_count"] >= 3:
            recommendations.append(
                {
                    **common,
                    "recommendation_id": f"PREV-INFRA-{props['cell_id']}",
                    "suggested_intervention": "Inspect relevant industrial or electrical infrastructure only if investigators identify a credible link.",
                    "responsible_authority": "Infrastructure operator and Civil Protection",
                    "monitoring_indicator": "Documented infrastructure incidents and recurring thermal detections near the facility.",
                    "review_date": (date.today() + timedelta(days=180)).isoformat(),
                }
            )
        if "PROTECTED_OR_FOREST" in classes or not nearby:
            recommendations.append(
                {
                    **common,
                    "recommendation_id": f"PREV-FUEL-{props['cell_id']}",
                    "suggested_intervention": "Assess preventive vegetation management, forest access and additional seasonal surveillance.",
                    "responsible_authority": "Forest authority",
                    "monitoring_indicator": "Fuel-management completion records and detection recurrence in the cell.",
                    "review_date": (date.today() + timedelta(days=180)).isoformat(),
                }
            )
    if not recommendations:
        recurrence["quality_flags"] = list(
            dict.fromkeys(recurrence["quality_flags"] + ["no_prevention_recommendations_derived"])
        )
    return {
        **envelope(
            module="recovery_intelligence",
            generated_at=parse_datetime(recurrence["generated_at"]),
            scenario_scope="HISTORICAL_PREVENTION_ANALYSIS",
            observation_time=recurrence.get("observation_time"),
            data_sources=recurrence["data_sources"],
            quality_flags=recurrence["quality_flags"],
            assumptions=[
                "Recommendations are derived only from observed recurrence patterns and nearby mapped assets.",
                "Each recommendation includes evidence, an authority, a monitoring indicator and a review date.",
                "Unverified cause hypotheses must not be used as ground-truth training labels.",
            ],
            uncertainty={
                "kind": "evidence-based-prevention",
                "calibrated_probability": False,
                "statement": "Prevention suggestions are advisory and require local-authority review.",
            },
        ),
        "bbox": recurrence["bbox"],
        "cell_size_m": recurrence["cell_size_m"],
        "recommendations": recommendations,
        "recommendation_count": len(recommendations),
        "quality_flags": recurrence["quality_flags"],
    }
