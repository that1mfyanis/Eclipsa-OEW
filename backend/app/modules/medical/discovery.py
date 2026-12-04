"""Hazard-aware hospital discovery.

For each facility within ``search_radius_m`` of the current perimeter: distance from the perimeter,
current exposure (observed perimeter / modeled exclusion area) and forecast exposure, computed separately
for the facility geometry and for its emergency entrance, and the road access point. Forecast exposure never
closes a facility and listing never means a facility is operating.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from shapely.geometry import Point, shape

from .config import MedicalResponseConfig
from .contracts import (AccessPoint, Attr, AttrStatus, ExposureTiming, HospitalCandidate, HospitalExposureStatus,
                        HospitalRecord)
from .road_fire_exposure_analyzer import ForecastView
from .roads import RoadNetwork


def effective_record(rec: HospitalRecord, overrides: dict[str, dict[str, Any]]) -> HospitalRecord:
    """Apply SYNTHETIC scenario status changes (operational / capacity) to a copy of the record."""
    o = overrides.get(rec.hospital_id)
    if not o:
        return rec
    update = {}
    for field in ("operational_status", "capacity_status"):
        if field in o:
            update[field] = Attr(**o[field])
    flags = list(rec.quality_flags) + [f"SCENARIO_OVERRIDE:{k}:{o[k]['source']}" for k in sorted(update)]
    return rec.model_copy(update={**update, "quality_flags": flags})


def freshness(rec: HospitalRecord, as_of: datetime, max_age_s: float) -> str:
    a = rec.operational_status
    ts = a.as_of if a.status == AttrStatus.VERIFIED else rec.last_verified_at
    if ts is None:
        return "UNKNOWN"
    return "STALE" if (as_of - ts).total_seconds() > max_age_s else "FRESH"


def exposure_status(view: ForecastView, fac: ExposureTiming, ent: Optional[ExposureTiming]
                    ) -> tuple[HospitalExposureStatus, list[str]]:
    parts = [("FACILITY", fac)] + ([("EMERGENCY_ENTRANCE", ent)] if ent is not None else [])
    reasons = []
    for name, t in parts:
        if t.in_exclusion_area:
            reasons.append(f"{name}_IN_CURRENT_MODELED_HAZARD_AREA")
    if reasons:
        return HospitalExposureStatus.CURRENTLY_IN_MODELED_HAZARD, reasons
    if not view.usable:
        return HospitalExposureStatus.UNKNOWN, ["NO_USABLE_FIRE_FORECAST"]
    for name, t in parts:
        if t.first_forecast_exposure_at is not None:
            reasons.append(f"{name}_REACHED_BY_PREDICTED_PERIMETER_BY:{t.first_forecast_exposure_at.isoformat()}"
                           f" (earliest possible {t.earliest_possible_arrival_at.isoformat()})")
    if reasons:
        return HospitalExposureStatus.FORECAST_EXPOSED, reasons
    for name, t in parts:
        if t.first_envelope_exposure_at is not None:
            reasons.append(f"{name}_REACHED_ONLY_BY_UNCERTAINTY_ENVELOPE_BY:{t.first_envelope_exposure_at.isoformat()}")
    if reasons:
        return HospitalExposureStatus.FORECAST_UNCERTAIN, reasons
    return HospitalExposureStatus.NOT_EXPOSED_IN_MODELED_FORECAST, [
        f"NOT_REACHED_BY_ANY_MODELED_GEOMETRY_BEFORE:{view.horizon_end.isoformat()}"]


def access_point(rec: HospitalRecord, network: Optional[RoadNetwork], max_snap_m: float) -> AccessPoint:
    ent = rec.emergency_entrance
    if ent.value is not None:
        lon, lat, kind, reasons = ent.value["lon"], ent.value["lat"], "EMERGENCY_ENTRANCE", []
        if ent.status != AttrStatus.VERIFIED:
            reasons.append(f"EMERGENCY_ENTRANCE_{ent.status.value}")
    else:
        lon, lat, kind = rec.lon, rec.lat, "FACILITY_LOCATION"
        reasons = ["EMERGENCY_ENTRANCE_NOT_PROVIDED_FACILITY_LOCATION_USED"]
    if network is None:
        return AccessPoint(lon=lon, lat=lat, kind=kind, reasons=reasons + ["NO_ROAD_NETWORK"])
    snap = network.nearest_node(lon, lat, max_snap_m)
    if snap is None:
        return AccessPoint(lon=lon, lat=lat, kind=kind, reasons=reasons + [f"NO_ROAD_NODE_WITHIN_{max_snap_m:g}_M"])
    return AccessPoint(lon=lon, lat=lat, kind=kind, node_id=snap[0], snap_distance_m=round(snap[1], 1),
                       reasons=reasons)


def discover(records: list[HospitalRecord], view: ForecastView, network: Optional[RoadNetwork],
             cfg: MedicalResponseConfig, as_of: datetime) -> list[HospitalCandidate]:
    out = []
    lm = view.lm
    for rec in records:
        geom = lm.to_metric(shape(rec.geometry))
        dist = float(view.observed.distance(geom))
        if dist > cfg.search_radius_m:
            continue
        fac = view.timing(geom)
        ent = None
        if rec.emergency_entrance.value is not None:
            v = rec.emergency_entrance.value
            ent = view.timing(Point(lm.to_metric_xy(v["lon"], v["lat"])))
        status, reasons = exposure_status(view, fac, ent)
        fresh = freshness(rec, as_of, cfg.facility_status_max_age_s)
        if fresh != "FRESH":
            reasons.append(f"FACILITY_STATUS_FRESHNESS_{fresh}")
        if view.stale:
            reasons.append("FORECAST_STALE")
        out.append(HospitalCandidate(hospital=rec, distance_to_perimeter_m=round(dist, 1), facility_exposure=fac,
                                     entrance_exposure=ent, exposure_status=status, freshness=fresh,
                                     access_point=access_point(rec, network, cfg.max_snap_distance_m),
                                     reasons=reasons))
    return sorted(out, key=lambda c: (c.distance_to_perimeter_m, c.hospital.hospital_id))
