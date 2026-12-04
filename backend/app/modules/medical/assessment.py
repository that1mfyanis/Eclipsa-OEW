"""Assessment builder: one pure computation from explicit inputs to the body of a MedicalAssessment, plus
the explanation of what changed between two revisions and a replay fingerprint."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from shapely.geometry import shape

from app.core.contracts import DataClassification, Provenance
from app.core.geo import LocalMetric

from . import MODEL_VERSION
from .config import MedicalResponseConfig
from .contracts import (AssessmentStatus, Classification, Endpoint, ForecastResult, ForecastStatus, HospitalRecord,
                        InputQuality, PickupPoint, RecordClass, RouteStatus, RoutingOutcome)
from .discovery import discover
from .fire_access_point_generator import generate_staging_points
from .ranking import RANKING_METHOD, best_route, build_option, finalize
from .road_fire_exposure_analyzer import ForecastView, RoadFireExposureAnalyzer
from .roads import RoadNetwork
from .route_validation import SegmentResolver, combined_timing, validate_route
from .routing import LocalGraphRouter, OsrmRouter, RoutingResult, degrade

STATUS_SEVERITY = {AssessmentStatus.RECOMMENDED_CANDIDATES_AVAILABLE: 0, AssessmentStatus.CONDITIONAL_CANDIDATES_ONLY: 1,
                   AssessmentStatus.UNKNOWN: 2, AssessmentStatus.NO_MODELED_RELIABLE_ROUTE: 3}


@dataclass
class IncidentContext:
    incident_id: str
    geometry: dict
    classification: str            # classification of the perimeter (SYNTHETIC / OBSERVED ...)
    record_class: RecordClass      # which datasets this incident may use
    source: str
    basis_time: datetime           # observation time of the perimeter
    flags: list[str] = field(default_factory=list)

    @property
    def geometry_revision(self) -> str:
        return hashlib.sha256(json.dumps(self.geometry, sort_keys=True).encode()).hexdigest()[:16]


@dataclass
class AssessmentInputs:
    incident: IncidentContext
    as_of: datetime
    departure_at: datetime
    cfg: MedicalResponseConfig
    forecast: ForecastResult
    network: Optional[RoadNetwork]
    closures: dict[str, dict]
    hospitals: list[HospitalRecord]
    hospital_dataset: dict[str, Any]
    routing_provider: str = "LOCAL_GRAPH"
    routing_status: dict[str, Any] = field(default_factory=lambda: {"status": "AVAILABLE"})
    router: Optional[LocalGraphRouter] = None
    osrm: Optional[OsrmRouter] = None
    pickups: list[PickupPoint] = field(default_factory=list)
    scenario_id: Optional[str] = None
    scenario_revision_id: Optional[str] = None
    triggering_event: Optional[dict] = None
    notes: list[str] = field(default_factory=list)       # missing-data notes from input resolution


def _direction_status(opts, assessed: bool, essentials_missing: bool) -> Optional[AssessmentStatus]:
    if not assessed:
        return None
    classes = {o.classification for o in opts}
    if Classification.RECOMMENDED_CANDIDATE in classes:
        return AssessmentStatus.RECOMMENDED_CANDIDATES_AVAILABLE
    if Classification.CONDITIONAL_CANDIDATE in classes:
        return AssessmentStatus.CONDITIONAL_CANDIDATES_ONLY
    if Classification.UNKNOWN in classes or (not opts and essentials_missing):
        return AssessmentStatus.UNKNOWN
    return AssessmentStatus.NO_MODELED_RELIABLE_ROUTE


def compute(inp: AssessmentInputs) -> dict[str, Any]:
    cfg = inp.cfg
    inc = inp.incident
    rp = shape(inc.geometry).representative_point()
    lm = LocalMetric(rp.x, rp.y)
    view = ForecastView(lm, inc.geometry, cfg.exclusion_buffer_m, inc.basis_time, inp.forecast)
    net = inp.network
    analyzer = RoadFireExposureAnalyzer(net, view, inp.closures) if net is not None else None
    fc = inp.forecast.forecast
    fstatus = inp.forecast.status
    fquality = fc.input_quality if fc is not None else InputQuality.UNKNOWN
    hospitals = discover(inp.hospitals, view, net, cfg, inp.as_of)
    blocked = analyzer.blocked_ids() if analyzer else set()
    exposed = analyzer.forecast_exposed_ids() if analyzer else set()
    staging_status, staging, staging_search = generate_staging_points(net, view, cfg, blocked)
    resolver = SegmentResolver(view, analyzer, cfg, inc.record_class)
    rstat = str(inp.routing_status.get("status", "AVAILABLE"))
    rsrc = inp.routing_status.get("event_id")
    requests = 0

    def route_pair(direction: str, o: Endpoint, d: Endpoint, departure: datetime, dest_timing):
        nonlocal requests
        requests += 1
        prov = inp.routing_provider
        if rstat == "UNAVAILABLE":
            res = RoutingResult(prov, "UNAVAILABLE", reasons=[f"ROUTING_PROVIDER_UNAVAILABLE:{rsrc or 'configured'}"])
        elif prov == "OSRM":
            res = (inp.osrm.route((o.lon, o.lat), (d.lon, d.lat), k=cfg.max_route_alternatives) if inp.osrm else
                   RoutingResult(prov, "UNAVAILABLE", reasons=["OSRM_NOT_CONFIGURED"]))
        elif inp.router is None:
            res = RoutingResult(prov, "UNAVAILABLE", reasons=["NO_ROAD_NETWORK_FOR_INCIDENT_AREA"])
        elif o.node_id is None or d.node_id is None:
            res = RoutingResult(prov, "NO_ROUTE", reasons=["ENDPOINT_NOT_SNAPPED_TO_ROAD_NETWORK"])
        else:
            res = inp.router.route(o.node_id, d.node_id, k=cfg.max_route_alternatives, blocked=blocked,
                                   forecast_exposed=exposed)
        if rstat == "DEGRADED" and res.provider_status == "OK":
            res = degrade(res, f"ROUTING_PROVIDER_DEGRADED_TOTALS_ONLY:{rsrc or 'configured'}")
        routes = [validate_route(c, direction=direction, origin=o, destination=d, departure_at=departure,
                                 resolver=resolver, view=view, cfg=cfg, destination_timing=dest_timing)
                  for c in res.routes]
        b = best_route(routes)
        outcome = RoutingOutcome(direction=direction, origin=o, destination=d, provider=res.provider,
                                 provider_status=res.provider_status, route_ids=[r.route_id for r in routes],
                                 status=b.status if b else (RouteStatus.NO_ROUTE if res.provider_status == "NO_ROUTE"
                                                            else RouteStatus.UNKNOWN), reasons=res.reasons)
        return routes, outcome

    dispatch_routes, transport_routes, outcomes, dispatch_opts, transport_opts = [], [], [], [], []
    routed = hospitals[:cfg.max_hospitals_routed]
    snapped_pickups = []
    for p in inp.pickups:
        snap = net.nearest_node(p.lon, p.lat, cfg.max_snap_distance_m) if net is not None else None
        snapped_pickups.append((p, Endpoint(kind="PICKUP_POINT", ref_id=p.pickup_id, lon=p.lon, lat=p.lat,
                                            node_id=snap[0] if snap else None)))
    for h in routed:
        ap = h.access_point
        h_end = Endpoint(kind="HOSPITAL", ref_id=h.hospital.hospital_id, lon=ap.lon, lat=ap.lat, node_id=ap.node_id)
        h_timing = combined_timing([h.facility_exposure, h.entrance_exposure])
        for s in staging:
            s_end = Endpoint(kind="STAGING_POINT", ref_id=s.staging_id, lon=s.lon, lat=s.lat, node_id=s.node_id)
            routes, outcome = route_pair("HOSPITAL_TO_STAGING", h_end, s_end, inp.departure_at, s.exposure)
            dispatch_routes += routes
            outcomes.append(outcome)
            dispatch_opts.append(build_option(direction="HOSPITAL_TO_STAGING", transport=False, hospital=h,
                                              routes=routes, outcome=outcome, forecast_status=fstatus,
                                              forecast_quality=fquality, staging=s))
        for p, p_end in snapped_pickups:
            dep = max(p.ready_at or inp.departure_at, inp.departure_at)
            routes, outcome = route_pair("PICKUP_TO_HOSPITAL", p_end, h_end, dep, h_timing)
            transport_routes += routes
            outcomes.append(outcome)
            transport_opts.append(build_option(direction="PICKUP_TO_HOSPITAL", transport=True, hospital=h,
                                               routes=routes, outcome=outcome, forecast_status=fstatus,
                                               forecast_quality=fquality, pickup_id=p.pickup_id))
    dispatch_rank = finalize(dispatch_opts)
    transport_rank = []
    for pid in sorted({o.pickup_id for o in transport_opts}):
        transport_rank += finalize([o for o in transport_opts if o.pickup_id == pid])

    # ---------------------------------------------------------------- missing / stale information
    missing: list[str] = list(inp.notes)
    stale: list[str] = []
    if fc is None:
        missing += [f"FIRE_FORECAST_UNAVAILABLE:{r}" for r in inp.forecast.reasons] or ["FIRE_FORECAST_UNAVAILABLE"]
    else:
        missing += [f"FORECAST_INPUT_MISSING:{m}" for m in fc.missing_inputs]
    if fstatus == ForecastStatus.STALE_DATA:
        stale += [f"FORECAST:{r}" for r in inp.forecast.reasons]
    if net is None:
        missing.append("NO_ROAD_NETWORK_FOR_INCIDENT_AREA")
    if not hospitals:
        missing.append(f"NO_FACILITY_WITHIN_SEARCH_RADIUS_{cfg.search_radius_m:g}_M")
    if len(hospitals) > len(routed):
        missing.append(f"FACILITIES_NOT_ROUTED_BEYOND_NEAREST_{cfg.max_hospitals_routed}")
    if not inp.pickups:
        missing.append("NO_PICKUP_POINT_TRANSPORT_NOT_ASSESSED")
    for p, e in snapped_pickups:
        if e.node_id is None:
            missing.append(f"PICKUP_NOT_ON_ROAD_NETWORK:{p.pickup_id}")
    for h in hospitals:
        rec = h.hospital
        if h.access_point is None or h.access_point.node_id is None:
            missing.append(f"NO_ROAD_ACCESS_POINT:{rec.hospital_id}")
        for a in ("emergency_department", "operational_status", "capacity_status", "ambulance_station"):
            st = getattr(rec, a).status.value
            if st != "VERIFIED":
                missing.append(f"FACILITY_{a.upper()}_{st}:{rec.hospital_id}")
        if h.freshness == "STALE":
            stale.append(f"FACILITY_STATUS_STALE:{rec.hospital_id}")

    essentials_missing = fc is None or net is None or not hospitals
    d_status = _direction_status(dispatch_rank, True, essentials_missing or not staging)
    # transport: per pickup point, and the worst pickup for the direction (one good pickup hides nothing)
    per_pickup = {p.pickup_id: _direction_status([o for o in transport_rank if o.pickup_id == p.pickup_id], True,
                                                 essentials_missing) for p in inp.pickups}
    t_status = max(per_pickup.values(), key=lambda s: STATUS_SEVERITY[s]) if per_pickup else None
    statuses = [s for s in (d_status, t_status) if s is not None]
    overall = max(statuses, key=lambda s: STATUS_SEVERITY[s])
    # ---------------------------------------------------------------- road exposure listing
    exposure = []
    if analyzer is not None:
        ids = set(net.ids_in_bounds(view.reach_bounds_lonlat()))
        for r in dispatch_routes + transport_routes:
            ids |= {s.segment_id for s in r.segments if s.segment_id in net.segments}
        ids |= {s for s in inp.closures if s in net.segments}
        exposure = [analyzer.segment(i) for i in sorted(ids)]
    synthetic = (inc.classification == "SYNTHETIC" or inc.record_class == RecordClass.SYNTHETIC
                 or (fc is not None and fc.data_classification == DataClassification.SYNTHETIC))
    flags = ["ADVISORY_SIMULATION_ONLY", "NOT_A_DISPATCH_INSTRUCTION", "NOT_A_ROAD_SAFETY_STATEMENT",
             "FORECAST_IS_NOT_A_GUARANTEE"] + list(inc.flags)
    if inc.record_class == RecordClass.SYNTHETIC:
        flags.append("SYNTHETIC_DATASETS_ONLY")
    return {
        "incident_id": inc.incident_id,
        "incident": {"incident_id": inc.incident_id, "geometry": inc.geometry, "geometry_revision": inc.geometry_revision,
                     "classification": inc.classification, "record_class": inc.record_class.value,
                     "source": inc.source, "observed_at": inc.basis_time.isoformat(), "flags": list(inc.flags),
                     "label": "OBSERVED_PERIMETER_INPUT" if inc.classification == "OBSERVED"
                     else "SYNTHETIC_PERIMETER_INPUT"},
        "scenario_id": inp.scenario_id, "scenario_revision_id": inp.scenario_revision_id,
        "triggering_event": inp.triggering_event, "as_of": inp.as_of, "departure_at": inp.departure_at,
        "config": cfg.model_dump(mode="json"), "config_version": cfg.version(),
        "forecast": view.summary(),
        "road_network": ({**net.summary(), "closures_applied": {k: v for k, v in sorted(inp.closures.items())
                                                                if k in net.segments}}
                         if net is not None else {"status": "UNAVAILABLE"}),
        "hospital_dataset": inp.hospital_dataset,
        "routing": {"provider": inp.routing_provider, "status": rstat, "status_event": rsrc,
                    "weight": inp.router.weight if inp.router is not None and inp.routing_provider == "LOCAL_GRAPH" else None,
                    "requests": requests, "max_route_alternatives": cfg.max_route_alternatives,
                    "note": "No live traffic; durations are estimates from the road data or provider."},
        "hospitals": hospitals, "staging_status": staging_status, "staging_candidates": staging,
        "staging_search": staging_search, "road_exposure": exposure,
        "dispatch_routes": dispatch_routes, "transport_routes": transport_routes, "routing_outcomes": outcomes,
        "dispatch_ranking": dispatch_rank, "transport_ranking": transport_rank,
        "status": overall,
        "direction_status": {"HOSPITAL_TO_STAGING": d_status.value,
                             "PICKUP_TO_HOSPITAL": t_status.value if t_status else "NOT_REQUESTED",
                             **{f"PICKUP_TO_HOSPITAL:{k}": v.value for k, v in sorted(per_pickup.items())}},
        "human_assessment_required": overall != AssessmentStatus.RECOMMENDED_CANDIDATES_AVAILABLE,
        "missing_information": missing, "stale_information": stale,
        "policy": {**cfg.policy(), "ranking_method": RANKING_METHOD},
        "provenance": Provenance(source="app.modules.medical", inputs=[
            f"incident:{inc.incident_id}@{inc.geometry_revision}",
            f"forecast:{fc.forecast_id if fc else 'none'}",
            f"road-network:{net.network_id + '@' + net.revision if net else 'none'}",
            f"hospitals:{inp.hospital_dataset.get('revision')}",
            f"scenario:{inp.scenario_id}@{inp.scenario_revision_id}"], detail={"model_version": MODEL_VERSION}),
        "data_classification": DataClassification.SYNTHETIC if synthetic else DataClassification.SIMULATED,
        "quality_flags": flags,
    }


def _top_options(ranking: list[dict]) -> dict[str, Optional[dict]]:
    out: dict[str, Optional[dict]] = {}
    for o in ranking:
        key = o.get("pickup_id") or "-"
        if key not in out:
            out[key] = None
        if o.get("rank") == 1:
            out[key] = o
    return out


def _describe(o: Optional[dict]) -> Optional[str]:
    if o is None:
        return None
    return f"{o['option_id']} ({o['classification']}, hospital {o['hospital_id']}" + (
        f", staging {o['staging_id']}" if o.get("staging_id") else "") + f", route {o.get('route_id')})"


def _why_not_top(old: dict, prev: dict[str, Any], new: dict[str, Any]) -> str:
    """Why the previous top option is no longer the top option, from the two revisions only."""
    opts = {o["option_id"]: o for o in new["dispatch_ranking"] + new["transport_ranking"]}
    new_routes = {r["route_id"]: r for r in new["dispatch_routes"] + new["transport_routes"]}
    prev_routes = {r["route_id"]: r for r in prev["dispatch_routes"] + prev["transport_routes"]}
    parts = []
    o = opts.get(old["option_id"])
    if o is None:
        parts.append(f"option {old['option_id']} is no longer generated (its staging point or pickup is not a "
                     "candidate in the new revision)")
    else:
        parts.append(f"option {old['option_id']} is now {o['classification']}"
                     + (f" at rank {o['rank']}" if o.get("rank") else " and not ranked"))
    rid = old.get("route_id")
    r = new_routes.get(rid) if rid else None
    if r is not None:
        txt = f"route {rid} is now {r['status']}"
        fc = r.get("first_potential_conflict")
        if fc:
            txt += (f" (first potential conflict on {fc['segment_id']}: the ambulance would leave it at "
                    f"{fc.get('ambulance_exit_at')}, the {('predicted perimeter' if fc['kind'] == 'FORECAST_CONFLICT' else 'uncertainty envelope')} "
                    f"may reach it from {fc.get('fire_earliest_possible_arrival_at')})")
        parts.append(txt)
    elif rid and rid in prev_routes:
        exp = {e["segment_id"]: e for e in new["road_exposure"]}
        hits = [f"{s['segment_id']} {exp[s['segment_id']]['status']}" for s in prev_routes[rid]["segments"]
                if s["segment_id"] in exp and exp[s["segment_id"]]["status"] != "NO_MODELED_FORECAST_EXPOSURE"]
        parts.append(f"route {rid} is no longer produced by the router"
                     + (f"; its segments now report {', '.join(hits)}" if hits else ""))
    return "; ".join(parts) + "."


def explain_changes(prev: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """Field-by-field comparison of two assessment revisions (JSON dumps), with plain sentences."""
    summary: list[str] = []
    pf, nf = prev["forecast"], new["forecast"]
    forecast_changed = pf.get("forecast_id") != nf.get("forecast_id") or pf.get("status") != nf.get("status")
    if forecast_changed:
        summary.append(f"Fire forecast changed: {pf.get('revision_id')} ({pf.get('status')}) -> "
                       f"{nf.get('revision_id')} ({nf.get('status')}).")
    if prev["incident"]["geometry_revision"] != new["incident"]["geometry_revision"]:
        summary.append("Incident perimeter changed.")
    route_changes = []
    pr = {r["route_id"]: r for r in prev["dispatch_routes"] + prev["transport_routes"]}
    nr = {r["route_id"]: r for r in new["dispatch_routes"] + new["transport_routes"]}
    for rid in sorted(set(pr) | set(nr)):
        a, b = pr.get(rid), nr.get(rid)
        if a and b and (a["status"] != b["status"] or a.get("first_potential_conflict") != b.get("first_potential_conflict")):
            route_changes.append({"route_id": rid, "before": a["status"], "after": b["status"],
                                  "first_conflict_before": a.get("first_potential_conflict"),
                                  "first_conflict_after": b.get("first_potential_conflict")})
        elif a is None or b is None:
            route_changes.append({"route_id": rid, "before": a["status"] if a else None,
                                  "after": b["status"] if b else None})
    if route_changes:
        n = sum(1 for c in route_changes if c["before"] and c["after"])
        summary.append(f"{len(route_changes)} route assessments changed ({n} status or first-conflict changes, "
                       f"{len(route_changes) - n} routes added or removed).")
    cls_changes = []
    for key in ("dispatch_ranking", "transport_ranking"):
        po = {o["option_id"]: o for o in prev[key]}
        no = {o["option_id"]: o for o in new[key]}
        for oid in sorted(set(po) | set(no)):
            a, b = po.get(oid), no.get(oid)
            if (a or {}).get("classification") != (b or {}).get("classification") or (a or {}).get("rank") != (b or {}).get("rank"):
                cls_changes.append({"option_id": oid, "direction": (a or b)["direction"],
                                    "hospital_id": (a or b)["hospital_id"], "pickup_id": (a or b).get("pickup_id"),
                                    "staging_id": (a or b).get("staging_id"),
                                    "classification_before": (a or {}).get("classification"),
                                    "classification_after": (b or {}).get("classification"),
                                    "rank_before": (a or {}).get("rank"), "rank_after": (b or {}).get("rank")})
    if cls_changes:
        summary.append(f"{len(cls_changes)} option classifications or ranks changed.")
    tops = {}
    for key in ("dispatch_ranking", "transport_ranking"):
        a, b = _top_options(prev[key]), _top_options(new[key])
        for k in sorted(set(a) | set(b)):
            da, db = _describe(a.get(k)), _describe(b.get(k))
            if da != db:
                why = _why_not_top(a[k], prev, new) if a.get(k) else None
                tops[f"{key}:{k}"] = {"before": da, "after": db, "reason": why}
                summary.append(f"Top {key.split('_')[0]} option{'' if k == '-' else ' for ' + k} changed: "
                               f"{da} -> {db}." + (f" Reason: {why}" if why else ""))
    ps = {s["staging_id"] for s in prev["staging_candidates"]}
    ns = {s["staging_id"] for s in new["staging_candidates"]}
    if ps != ns:
        summary.append(f"Staging candidates changed: removed {sorted(ps - ns)}, added {sorted(ns - ps)}.")
    pe = {e["segment_id"]: e["status"] for e in prev["road_exposure"]}
    ne = {e["segment_id"]: e["status"] for e in new["road_exposure"]}
    road = [{"segment_id": s, "before": pe.get(s), "after": ne.get(s)} for s in sorted(set(pe) | set(ne))
            if pe.get(s) != ne.get(s)]
    if road:
        summary.append(f"{len(road)} road segment exposure statuses changed.")
    if prev["status"] != new["status"]:
        summary.append(f"Assessment status: {prev['status']} -> {new['status']}.")
    if not summary:
        summary.append("No change in forecast, routes, classifications or staging candidates.")
    t = new.get("triggering_event") or {}
    if t.get("kind") == "SCENARIO_EVENT":
        summary.insert(0, f"Triggered by scenario event {t.get('event_id')} ({t.get('event_type')}, effective "
                          f"{t.get('effective_at')}; {t.get('affected_because')}).")
    elif t.get("kind"):
        summary.insert(0, f"Triggered by {t['kind']}.")
    return {"previous_revision_id": prev["revision_id"], "forecast_changed": forecast_changed,
            "route_status_changes": route_changes, "classification_changes": cls_changes,
            "top_recommendation_changes": tops, "road_exposure_changes": road,
            "staging_changed": ps != ns, "status_before": prev["status"], "status_after": new["status"],
            "summary": summary}


VOLATILE = ("p2_run_id",)


def fingerprint(doc: dict[str, Any]) -> str:
    """Hash of an assessment revision without fields that are random by construction (P2 run ids)."""
    d = json.loads(json.dumps(doc, sort_keys=True, default=str))
    for k in VOLATILE:
        d.get("forecast", {}).pop(k, None)
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()
