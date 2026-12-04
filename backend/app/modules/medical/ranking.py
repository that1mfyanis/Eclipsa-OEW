"""Deterministic ranking of dispatch and transport options. No score and no weights: options are
classified by explicit rules, then ordered by a lexicographic key whose terms are listed in
``RANKING_METHOD``. Unknown never counts as positive.

Dispatch option = (hospital, staging point) for HOSPITAL_TO_STAGING; transport option = (pickup point,
hospital) for PICKUP_TO_HOSPITAL. The best route of a pair is the first by (route status order, timing
level, duration, distance, route id).
"""

from __future__ import annotations

import hashlib
from typing import Optional

from typing import Any

from .contracts import (AttrStatus, Classification, ForecastStatus, HospitalCandidate, HospitalExposureStatus,
                        InputQuality, RankedOption, RouteAssessment, RouteStatus, RoutingOutcome, StagingCandidate,
                        StagingStatus, TimingLevel)

RANKING_METHOD = [
    "1. options whose facility is verified closed, verified full or verified to have no emergency department "
    "(transport), or verified not to host ambulances (dispatch), are NOT_ELIGIBLE",
    "2. blocked routes (confirmed closure, current perimeter, modeled exclusion) or no road route: BLOCKED",
    "3. a FORECAST_CONFLICT route or a destination the predicted perimeter reaches: FORECAST_EXPOSED",
    "4. stale or unknown route assessment, a failed routing provider, or an endpoint without road access: UNKNOWN",
    "5. RECOMMENDED_CANDIDATE only if: no modeled forecast conflict with segment-level timing, destination not "
    "reached by any modeled geometry, forecast AVAILABLE with COMPLETE inputs, facility operational status "
    "VERIFIED OPERATIONAL and fresh, emergency department VERIFIED (transport) or ambulance station VERIFIED "
    "(dispatch), and (dispatch) a staging point not reached by the envelope; otherwise CONDITIONAL_CANDIDATE",
    "order: classification, verified capability (emergency department / ambulance station) before unknown, "
    "verified operational before unknown, destination exposure (none < envelope < unknown < exposed), known "
    "travel time (shorter first, unknown last), distance, option id",
]
CLASS_ORDER = {Classification.RECOMMENDED_CANDIDATE: 0, Classification.CONDITIONAL_CANDIDATE: 1,
               Classification.UNKNOWN: 2, Classification.FORECAST_EXPOSED: 3, Classification.BLOCKED: 4,
               Classification.NOT_ELIGIBLE: 5}
ROUTE_ORDER = {RouteStatus.NO_MODELED_FORECAST_CONFLICT: 0, RouteStatus.FORECAST_UNCERTAIN: 1,
               RouteStatus.UNKNOWN: 2, RouteStatus.STALE_DATA: 3, RouteStatus.FORECAST_CONFLICT: 4,
               RouteStatus.BLOCKED_BY_MODELED_FIRE_EXCLUSION: 5, RouteStatus.CURRENTLY_BLOCKED: 6,
               RouteStatus.BLOCKED_BY_CONFIRMED_ROAD_CLOSURE: 7, RouteStatus.NO_ROUTE: 8}
TIMING_ORDER = {TimingLevel.SEGMENT_LEVEL: 0, TimingLevel.TOTAL_ONLY_LIMITED: 1, TimingLevel.UNKNOWN: 2}
DEST_ORDER = {"NOT_EXPOSED_IN_MODELED_FORECAST": 0, "ENVELOPE_EXPOSED": 1, "UNKNOWN": 2}
BLOCKED_ROUTES = {RouteStatus.BLOCKED_BY_CONFIRMED_ROAD_CLOSURE, RouteStatus.CURRENTLY_BLOCKED,
                  RouteStatus.BLOCKED_BY_MODELED_FIRE_EXCLUSION, RouteStatus.NO_ROUTE}


def best_route(routes: list[RouteAssessment]) -> Optional[RouteAssessment]:
    if not routes:
        return None
    return min(routes, key=lambda r: (ROUTE_ORDER[r.status], TIMING_ORDER[r.timing_level],
                                      r.duration_s if r.duration_s is not None else float("inf"), r.distance_m,
                                      r.route_id))


def capability(h: HospitalCandidate, transport: bool) -> tuple[str, Any]:
    """The facility capability an option needs: emergency department (transport destination) or
    ambulance station (dispatch origin)."""
    rec = h.hospital
    return ("EMERGENCY_DEPARTMENT", rec.emergency_department) if transport else ("AMBULANCE_STATION",
                                                                                rec.ambulance_station)


def _facility_terms(h: HospitalCandidate, transport: bool, verified: list[str], unknown: list[str],
                    explanation: list[str]) -> tuple[Optional[str], bool, bool]:
    """Return (not-eligible reason, capability verified, operational verified-and-fresh)."""
    rec = h.hospital
    op, cap = rec.operational_status, rec.capacity_status
    name, ca = capability(h, transport)
    fresh = h.freshness == "FRESH"
    ed_ok = ca.status == AttrStatus.VERIFIED and ca.value is True
    op_ok = op.status == AttrStatus.VERIFIED and op.value == "OPERATIONAL" and fresh
    if op.status == AttrStatus.VERIFIED and op.value == "CLOSED" and fresh:
        return "FACILITY_VERIFIED_CLOSED", ed_ok, op_ok
    if ca.status == AttrStatus.VERIFIED and ca.value is False:
        return f"NO_{name}_VERIFIED", ed_ok, op_ok
    if transport and cap.status == AttrStatus.VERIFIED and cap.value == "FULL" and fresh:
        return "CAPACITY_VERIFIED_FULL", ed_ok, op_ok
    (verified if ed_ok else unknown).append(
        f"{name}_VERIFIED" if ed_ok else f"{name}_{ca.status.value}"
        + (f"_VALUE_{ca.value}" if ca.value is not None else ""))
    if op_ok:
        verified.append("OPERATIONAL_STATUS_VERIFIED_OPERATIONAL_FRESH")
    else:
        unknown.append(f"OPERATIONAL_STATUS_{op.status.value}" + (f"_VALUE_{op.value}" if op.value else "")
                       + ("" if fresh or op.status != AttrStatus.VERIFIED else f"_{h.freshness}"))
    if transport:
        if cap.status == AttrStatus.VERIFIED and cap.value in ("AVAILABLE", "LIMITED") and fresh:
            verified.append(f"CAPACITY_VERIFIED_{cap.value}")
        else:
            unknown.append(f"CAPACITY_STATUS_{cap.status.value}" + (f"_VALUE_{cap.value}" if cap.value else ""))
            explanation.append("Capacity is not known: acceptance of a patient must be confirmed by a human.")
    return None, ed_ok, op_ok


def classify(*, transport: bool, hospital: HospitalCandidate, route: Optional[RouteAssessment],
             outcome: Optional[RoutingOutcome], forecast_status: ForecastStatus, forecast_quality: InputQuality,
             staging: Optional[StagingCandidate] = None) -> tuple[Classification, list[str], list[str], list[str]]:
    verified: list[str] = []
    unknown: list[str] = []
    expl: list[str] = []
    not_eligible, ed_ok, op_ok = _facility_terms(hospital, transport, verified, unknown, expl)
    if not_eligible:
        return Classification.NOT_ELIGIBLE, verified, unknown, [f"Not eligible: {not_eligible}."]
    if not transport and hospital.exposure_status == HospitalExposureStatus.CURRENTLY_IN_MODELED_HAZARD:
        return Classification.BLOCKED, verified, unknown, ["Blocked: the origin facility is inside the current "
                                                           "modeled hazard area."]
    if not transport and hospital.exposure_status in (HospitalExposureStatus.FORECAST_EXPOSED,
                                                      HospitalExposureStatus.FORECAST_UNCERTAIN):
        expl.append(f"Note: the origin facility itself is {hospital.exposure_status.value} later in the forecast "
                    "(after this departure); its own situation needs separate attention.")
    if route is None:
        prov = outcome.provider_status if outcome else "UNAVAILABLE"
        if prov in ("FAILED", "UNAVAILABLE"):
            return Classification.UNKNOWN, verified, unknown + [f"ROUTING_PROVIDER_{prov}"], [
                f"Routing provider {prov}: no route could be assessed (none is invented)."]
        if outcome is not None and "ENDPOINT_NOT_SNAPPED_TO_ROAD_NETWORK" in outcome.reasons:
            return Classification.UNKNOWN, verified, unknown + ["ENDPOINT_NOT_ON_ROAD_NETWORK"], [
                "An endpoint has no road node within the snap distance: road access is unknown (no route invented)."]
        return Classification.BLOCKED, verified, unknown, [
            "No road route between the endpoints in the road data: " + "; ".join(outcome.reasons if outcome else [])]
    dest = route.destination_check.get("status", "UNKNOWN")
    if route.status in BLOCKED_ROUTES or dest == "IN_MODELED_HAZARD":
        return Classification.BLOCKED, verified, unknown, [f"Blocked: route {route.status.value}, destination {dest}."]
    if route.status == RouteStatus.FORECAST_CONFLICT or dest.startswith("FORECAST_EXPOSED"):
        return Classification.FORECAST_EXPOSED, verified, unknown, [
            f"Forecast-exposed: route {route.status.value}, destination {dest} (conservative policy)."]
    if route.status in (RouteStatus.STALE_DATA, RouteStatus.UNKNOWN):
        return Classification.UNKNOWN, verified, unknown + [f"ROUTE_{route.status.value}"], [
            f"Route assessment {route.status.value}: " + "; ".join(route.reasons)]
    if route.status == RouteStatus.NO_MODELED_FORECAST_CONFLICT:
        verified.append("NO_MODELED_FORECAST_CONFLICT_ON_ROUTE")
    else:
        unknown.append(f"ROUTE_{route.status.value}")
    if route.timing_level == TimingLevel.SEGMENT_LEVEL:
        verified.append("SEGMENT_LEVEL_TIMING")
    else:
        unknown.append(f"TIMING_{route.timing_level.value}")
    if dest == "NOT_EXPOSED_IN_MODELED_FORECAST":
        verified.append("DESTINATION_NOT_REACHED_BY_MODELED_GEOMETRY")
    else:
        unknown.append(f"DESTINATION_{dest}")
    if forecast_status != ForecastStatus.AVAILABLE:
        unknown.append(f"FORECAST_{forecast_status.value}")
    if forecast_quality != InputQuality.COMPLETE:
        unknown.append(f"FORECAST_INPUT_QUALITY_{forecast_quality.value}")
    if staging is not None and staging.status != StagingStatus.CANDIDATE:
        unknown.append(f"STAGING_POINT_{staging.status.value}")
    required_ok = (route.status == RouteStatus.NO_MODELED_FORECAST_CONFLICT
                   and route.timing_level == TimingLevel.SEGMENT_LEVEL
                   and dest == "NOT_EXPOSED_IN_MODELED_FORECAST" and forecast_status == ForecastStatus.AVAILABLE
                   and forecast_quality == InputQuality.COMPLETE and op_ok and ed_ok
                   and (staging is None or staging.status == StagingStatus.CANDIDATE))
    if required_ok:
        expl.insert(0, "Recommended candidate: every required item is verified and no modeled conflict was found "
                       "(advisory; not a safety guarantee).")
        return Classification.RECOMMENDED_CANDIDATE, verified, unknown, expl
    expl.insert(0, "Conditional candidate: no modeled conflict that excludes it, but these items are unknown or "
                   "uncertain: " + ", ".join(unknown) + ".")
    return Classification.CONDITIONAL_CANDIDATE, verified, unknown, expl


def option_id(direction: str, a: str, b: str) -> str:
    return "OPT-" + hashlib.sha256(f"{direction}|{a}|{b}".encode()).hexdigest()[:10]


def order_key(o: RankedOption) -> tuple:
    k = o.ranking_keys
    return (CLASS_ORDER[o.classification], k["capability_unverified"], k["operational_unverified"], k["destination_order"],
            k["duration_unknown"], o.duration_s if o.duration_s is not None else 0.0,
            o.distance_m if o.distance_m is not None else float("inf"), o.option_id)


def finalize(options: list[RankedOption]) -> list[RankedOption]:
    out = sorted(options, key=order_key)
    n = 0
    for o in out:
        if o.classification in (Classification.RECOMMENDED_CANDIDATE, Classification.CONDITIONAL_CANDIDATE):
            n += 1
            o.rank = n
        else:
            o.rank = None
    return out


def build_option(*, direction: str, transport: bool, hospital: HospitalCandidate, routes: list[RouteAssessment],
                 outcome: Optional[RoutingOutcome], forecast_status: ForecastStatus, forecast_quality: InputQuality,
                 staging: Optional[StagingCandidate] = None, pickup_id: Optional[str] = None) -> RankedOption:
    r = best_route(routes)
    cls, verified, unknown, expl = classify(transport=transport, hospital=hospital, route=r, outcome=outcome,
                                            forecast_status=forecast_status, forecast_quality=forecast_quality,
                                            staging=staging)
    rec = hospital.hospital
    dest = r.destination_check.get("status", "UNKNOWN") if r else "UNKNOWN"
    _, ca = capability(hospital, transport)
    keys = {"capability_unverified": 0 if ca.status == AttrStatus.VERIFIED and ca.value is True else 1,
            "operational_unverified": 0 if (rec.operational_status.status == AttrStatus.VERIFIED
                                            and rec.operational_status.value == "OPERATIONAL"
                                            and hospital.freshness == "FRESH") else 1,
            "destination_order": DEST_ORDER.get(dest, 3),
            "duration_unknown": 0 if r is not None and r.duration_s is not None else 1}
    pair = (pickup_id, rec.hospital_id) if transport else (rec.hospital_id, staging.staging_id if staging else "-")
    if r is not None and len(routes) > 1:
        expl.append(f"Best of {len(routes)} route alternatives: {r.route_id} ({r.status.value}); others: "
                    + ", ".join(f"{x.route_id} {x.status.value}" for x in routes if x.route_id != r.route_id) + ".")
    return RankedOption(rank=None, option_id=option_id(direction, *pair), direction=direction,
                        hospital_id=rec.hospital_id, staging_id=staging.staging_id if staging else None,
                        pickup_id=pickup_id, route_id=r.route_id if r else None, classification=cls,
                        route_status=r.status if r else RouteStatus.NO_ROUTE, destination_status=dest,
                        duration_s=r.duration_s if r else None, distance_m=r.distance_m if r else None,
                        ranking_keys=keys, verified=verified, unknown=unknown, explanation=expl)
