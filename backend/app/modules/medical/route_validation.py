"""Time-dependent route validation: could the modeled fire reach a road segment before the simulated
ambulance has left it?

For each route: segment entry / exit times from the departure time and the cumulative segment durations;
for each segment the predicted fire arrival (earliest possible = previous forecast step) and the envelope
arrival. A segment is a FORECAST_CONFLICT when the earliest possible predicted arrival is before the exit
time plus the lead-time margin; envelope-only reaches and segments still travelled after the forecast
horizon are uncertain. With only a total duration, the whole journey window is used for every segment
(TOTAL_ONLY_LIMITED, more conservative); with no duration, timing is UNKNOWN.
"""

from __future__ import annotations

import hashlib
import math
from datetime import datetime, timedelta
from typing import Any, Optional

from shapely.geometry import LineString

from .config import MedicalResponseConfig
from .contracts import (Endpoint, ExposureTiming, RecordClass, RoadExposureStatus, RoadSegment, RouteAssessment,
                        RouteSegmentTiming, RouteStatus, SegmentExposure, TimingLevel)
from .road_fire_exposure_analyzer import ForecastView, RoadFireExposureAnalyzer, assess_segment
from .routing import RouteCandidate

BLOCK_FINDINGS = {"BLOCKED_CONFIRMED_CLOSURE": RouteStatus.BLOCKED_BY_CONFIRMED_ROAD_CLOSURE,
                  "BLOCKED_CURRENT_FIRE_PERIMETER": RouteStatus.CURRENTLY_BLOCKED,
                  "BLOCKED_MODELED_EXCLUSION": RouteStatus.BLOCKED_BY_MODELED_FIRE_EXCLUSION}


def route_id(direction: str, origin: Endpoint, destination: Endpoint, provider: str, segment_ids: list[str]) -> str:
    key = "|".join([direction, origin.ref_id, destination.ref_id, provider, *segment_ids])
    return "RT-" + hashlib.sha256(key.encode()).hexdigest()[:12]


def combined_timing(parts: list[Optional[ExposureTiming]]) -> Optional[ExposureTiming]:
    """Worst case over several geometries (facility and emergency entrance)."""
    ts = [t for t in parts if t is not None]
    if not ts:
        return None

    def first(attr):
        vals = [getattr(t, attr) for t in ts if getattr(t, attr) is not None]
        return min(vals) if vals else None

    return ExposureTiming(in_observed_perimeter=any(t.in_observed_perimeter for t in ts),
                          in_exclusion_area=any(t.in_exclusion_area for t in ts),
                          first_forecast_exposure_at=first("first_forecast_exposure_at"),
                          earliest_possible_arrival_at=first("earliest_possible_arrival_at"),
                          first_envelope_exposure_at=first("first_envelope_exposure_at"),
                          earliest_possible_envelope_arrival_at=first("earliest_possible_envelope_arrival_at"))


class SegmentResolver:
    """Exposure of route segments: local-network segments through the analyzer, provider pieces (OSRM) by
    their own geometry, with closures matched to closed network segments within a tolerance."""

    def __init__(self, view: ForecastView, analyzer: Optional[RoadFireExposureAnalyzer],
                 cfg: MedicalResponseConfig, record_class: RecordClass):
        self.view, self.analyzer, self.cfg, self.record_class = view, analyzer, cfg, record_class
        self._closed = None
        self._cache: dict[tuple, SegmentExposure] = {}

    def _closed_lines(self):
        if self._closed is None:
            self._closed = []
            if self.analyzer is not None:
                net, lm = self.analyzer.network, self.view.lm
                for sid, seg in net.segments.items():
                    c = (self.analyzer.overlay.get(sid) if sid in self.analyzer.overlay else
                         ({"status": seg.closure_status, "source": seg.closure_source or seg.source,
                           "verified": seg.closure_verified, "origin": "ROAD_DATASET"} if seg.closure_status else None))
                    if c is not None:
                        self._closed.append((sid, c, net.metric_line(lm, sid).buffer(self.cfg.closure_match_tolerance_m)))
        return self._closed

    def exposure(self, cand: RouteCandidate, i: int) -> SegmentExposure:
        sid = cand.segment_ids[i]
        if cand.in_network and self.analyzer is not None and sid in self.analyzer.network.segments:
            return self.analyzer.segment(sid)
        key = (sid, tuple(map(tuple, cand.segment_coords[i])))
        e = self._cache.get(key)
        if e is None:
            line = self.view.lm.to_metric(LineString(cand.segment_coords[i]))
            overlay = {}
            for csid, c, buf in self._closed_lines():
                if buf.covers(line):
                    overlay[sid] = {**c, "matched_network_segment": csid}
                    break
            seg = RoadSegment(segment_id=sid, from_node="", to_node="",
                              geometry={"type": "LineString", "coordinates": cand.segment_coords[i]},
                              length_m=cand.segment_lengths_m[i], source=cand.provider,
                              record_classification=self.record_class)
            e = assess_segment(seg, line, self.view, overlay)
            self._cache[key] = e
        return e


def _finding(e: SegmentExposure, exit_at: Optional[datetime], view: ForecastView, margin: timedelta
             ) -> tuple[str, list[str]]:
    if e.status in (RoadExposureStatus.CONFIRMED_CLOSED, RoadExposureStatus.CONFIRMED_DAMAGED):
        return "BLOCKED_CONFIRMED_CLOSURE", [f"{e.status.value}:{(e.closure or {}).get('source')}"]
    if e.closure is not None:
        return "UNVERIFIED_CLOSURE_REPORT", [f"UNVERIFIED_{e.closure.get('status')}_REPORT:{e.closure.get('source')}"]
    if e.in_observed_perimeter:
        return "BLOCKED_CURRENT_FIRE_PERIMETER", ["SEGMENT_INSIDE_CURRENT_OBSERVED_PERIMETER"]
    if e.in_exclusion_area:
        return "BLOCKED_MODELED_EXCLUSION", ["SEGMENT_INSIDE_MODELED_EXCLUSION_BUFFER"]
    if not view.usable:
        return "FORECAST_UNAVAILABLE", ["NO_USABLE_FIRE_FORECAST"]
    if exit_at is None:
        return "TIMING_UNKNOWN", ["SEGMENT_TRAVEL_TIME_UNKNOWN"]
    limit = exit_at + margin
    if e.earliest_possible_arrival_at is not None and e.earliest_possible_arrival_at < limit:
        return "FORECAST_CONFLICT", [
            f"FIRE_MAY_ARRIVE_FROM:{e.earliest_possible_arrival_at.isoformat()}"
            f"(predicted_by:{e.first_forecast_exposure_at.isoformat()})_BEFORE_EXIT_PLUS_MARGIN:{limit.isoformat()}"]
    if e.earliest_possible_envelope_arrival_at is not None and e.earliest_possible_envelope_arrival_at < limit:
        return "ENVELOPE_CONFLICT", [
            f"UNCERTAINTY_ENVELOPE_MAY_ARRIVE_FROM:{e.earliest_possible_envelope_arrival_at.isoformat()}"
            f"_BEFORE_EXIT_PLUS_MARGIN:{limit.isoformat()}"]
    if view.horizon_end is not None and limit > view.horizon_end:
        return "BEYOND_FORECAST_HORIZON", [f"AMBULANCE_ON_SEGMENT_AFTER_FORECAST_HORIZON:{view.horizon_end.isoformat()}"]
    return "NONE", []


def destination_check(timing: Optional[ExposureTiming], arrival_at: Optional[datetime], view: ForecastView,
                      margin: timedelta, kind: str) -> dict[str, Any]:
    base = {"kind": kind, "arrival_at": arrival_at.isoformat() if arrival_at else None}
    if timing is None:
        return {**base, "status": "UNKNOWN", "reasons": ["DESTINATION_EXPOSURE_NOT_COMPUTED"]}
    t = {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in timing.model_dump().items()}
    if timing.in_exclusion_area:
        return {**base, **t, "status": "IN_MODELED_HAZARD", "reasons": ["DESTINATION_IN_CURRENT_MODELED_HAZARD_AREA"]}
    if not view.usable:
        return {**base, **t, "status": "UNKNOWN", "reasons": ["NO_USABLE_FIRE_FORECAST"]}
    if timing.first_forecast_exposure_at is not None:
        if arrival_at is None:
            st = "FORECAST_EXPOSED_ARRIVAL_TIME_UNKNOWN"
        elif timing.earliest_possible_arrival_at < arrival_at + margin:
            st = "FORECAST_EXPOSED_BEFORE_ARRIVAL"
        else:
            st = "FORECAST_EXPOSED_AFTER_ARRIVAL"
        return {**base, **t, "status": st,
                "reasons": [f"PREDICTED_PERIMETER_REACHES_DESTINATION_BY:{timing.first_forecast_exposure_at.isoformat()}"]}
    if timing.first_envelope_exposure_at is not None:
        return {**base, **t, "status": "ENVELOPE_EXPOSED",
                "reasons": [f"UNCERTAINTY_ENVELOPE_REACHES_DESTINATION_BY:{timing.first_envelope_exposure_at.isoformat()}"]}
    return {**base, **t, "status": "NOT_EXPOSED_IN_MODELED_FORECAST",
            "reasons": [f"NOT_REACHED_BY_ANY_MODELED_GEOMETRY_BEFORE:{view.horizon_end.isoformat()}"]}


def _hm(d: Optional[datetime]) -> str:
    return d.strftime("%H:%M:%S") if d else "unknown"


def validate_route(cand: RouteCandidate, *, direction: str, origin: Endpoint, destination: Endpoint,
                   departure_at: datetime, resolver: SegmentResolver, view: ForecastView, cfg: MedicalResponseConfig,
                   destination_timing: Optional[ExposureTiming]) -> RouteAssessment:
    margin = timedelta(seconds=cfg.lead_time_margin_s)
    durs = cand.segment_durations_s
    if not cand.segment_ids or all(d is not None for d in durs):
        level = TimingLevel.SEGMENT_LEVEL
    elif cand.duration_s is not None:
        level = TimingLevel.TOTAL_ONLY_LIMITED
    else:
        level = TimingLevel.UNKNOWN
    # times on the route are cumulative travel times rounded UP to the whole second (conservative: the
    # ambulance is assumed to leave a segment no earlier than computed); float noise is removed first
    def at(seconds: float) -> datetime:
        return departure_at + timedelta(seconds=math.ceil(round(seconds, 3)))

    if level == TimingLevel.SEGMENT_LEVEL:
        arrival = at(sum(durs))
    else:
        arrival = at(cand.duration_s) if cand.duration_s is not None else None
    rows: list[RouteSegmentTiming] = []
    cum = 0.0
    for i, sid in enumerate(cand.segment_ids):
        e = resolver.exposure(cand, i)
        if level == TimingLevel.SEGMENT_LEVEL:
            entry = at(cum)
            cum += durs[i]
            exit_ = at(cum)
        elif level == TimingLevel.TOTAL_ONLY_LIMITED:
            entry, exit_ = departure_at, arrival
        else:
            entry = exit_ = None
        finding, reasons = _finding(e, exit_, view, margin)
        if level == TimingLevel.TOTAL_ONLY_LIMITED:
            reasons.append("WHOLE_JOURNEY_WINDOW_USED_PER_SEGMENT_DURATION_UNKNOWN")
        rows.append(RouteSegmentTiming(order=i, segment_id=sid, length_m=round(cand.segment_lengths_m[i], 1),
                                       duration_s=round(durs[i], 1) if durs[i] is not None else None,
                                       entry_at=entry, exit_at=exit_, exposure_status=e.status,
                                       fire_first_forecast_at=e.first_forecast_exposure_at,
                                       fire_earliest_possible_arrival_at=e.earliest_possible_arrival_at,
                                       envelope_earliest_possible_arrival_at=e.earliest_possible_envelope_arrival_at,
                                       finding=finding, reasons=reasons))
    findings = {r.finding for r in rows}
    reasons: list[str] = []
    status = None
    for f, st in BLOCK_FINDINGS.items():
        if f in findings:
            status = st
            break
    if status is None:
        if "FORECAST_CONFLICT" in findings:
            status = RouteStatus.FORECAST_CONFLICT
        elif view.stale:
            status = RouteStatus.STALE_DATA
        elif not view.usable or findings & {"TIMING_UNKNOWN", "UNVERIFIED_CLOSURE_REPORT", "FORECAST_UNAVAILABLE"}:
            status = RouteStatus.UNKNOWN
        elif findings & {"ENVELOPE_CONFLICT", "BEYOND_FORECAST_HORIZON"}:
            status = RouteStatus.FORECAST_UNCERTAIN
        else:
            status = RouteStatus.NO_MODELED_FORECAST_CONFLICT
    if view.stale:
        reasons.append("FORECAST_STALE")
    if level != TimingLevel.SEGMENT_LEVEL:
        reasons.append(f"TIMING_{level.value}")
    reasons += [f"FINDING:{f}:{sum(1 for r in rows if r.finding == f)}" for f in sorted(findings - {"NONE"})]
    first = next((r for r in rows if r.finding == "FORECAST_CONFLICT"), None) or next(
        (r for r in rows if r.finding == "ENVELOPE_CONFLICT"), None)
    first_conflict = None
    if first is not None:
        fire = (first.fire_earliest_possible_arrival_at if first.finding == "FORECAST_CONFLICT"
                else first.envelope_earliest_possible_arrival_at)
        first_conflict = {"kind": first.finding, "segment_id": first.segment_id, "order": first.order,
                          "ambulance_entry_at": first.entry_at.isoformat() if first.entry_at else None,
                          "ambulance_exit_at": first.exit_at.isoformat() if first.exit_at else None,
                          "fire_earliest_possible_arrival_at": fire.isoformat() if fire else None,
                          "fire_predicted_by": first.fire_first_forecast_at.isoformat() if first.fire_first_forecast_at else None,
                          "lead_time_s": (round((fire - first.exit_at).total_seconds(), 1)
                                          if fire and first.exit_at else None),
                          "lead_time_margin_s": cfg.lead_time_margin_s}
    dest = destination_check(destination_timing, arrival, view, margin,
                             "HOSPITAL" if destination.kind == "HOSPITAL" else destination.kind)
    rid = route_id(direction, origin, destination, cand.provider, cand.segment_ids)
    expl = [f"{direction}: leaves {origin.ref_id} at {_hm(departure_at)}, arrives {destination.ref_id} at "
            f"{_hm(arrival)} ({cand.distance_m / 1000:.1f} km, "
            + (f"{cand.duration_s / 60:.1f} min" if cand.duration_s is not None else "duration unknown")
            + f", timing {level.value}, {len(rows)} segments, sources {', '.join(cand.alternative_sources)})."]
    if status in BLOCK_FINDINGS.values():
        b = next(r for r in rows if BLOCK_FINDINGS.get(r.finding) == status)
        expl.append(f"Blocked: segment {b.segment_id} (order {b.order}) {b.finding} ({'; '.join(b.reasons)}).")
    if first_conflict:
        expl.append(f"First potential conflict: segment {first_conflict['segment_id']} (order {first_conflict['order']}); "
                    f"the ambulance would leave it at {_hm(first.exit_at)} but the "
                    f"{'predicted perimeter' if first.finding == 'FORECAST_CONFLICT' else 'uncertainty envelope'} "
                    f"may reach it from {_hm(fire)}.")
    if status == RouteStatus.NO_MODELED_FORECAST_CONFLICT:
        expl.append("No modeled forecast conflict on any segment within the forecast horizon "
                    f"(margin {cfg.lead_time_margin_s:g} s). This is not a statement that the road is safe.")
    expl.append(f"Destination check at arrival: {dest['status']}.")
    return RouteAssessment(route_id=rid, direction=direction, origin=origin, destination=destination,
                           provider=cand.provider, alternative_source=",".join(cand.alternative_sources),
                           distance_m=cand.distance_m, duration_s=cand.duration_s, timing_level=level,
                           departure_at=departure_at, arrival_at=arrival,
                           geometry=cand.geometry((destination.lon, destination.lat)), segments=rows, status=status,
                           first_potential_conflict=first_conflict, destination_check=dest, reasons=reasons,
                           explanation=" ".join(expl))
