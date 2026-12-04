"""road_fire_exposure_analyzer: when may the modeled fire reach a road segment (or a point)?

All geometry work is in a local metric CRS (``LocalMetric``). For each forecast step the predicted
perimeter and the uncertainty envelope are kept apart. The arrival time of a segment is the first step
whose predicted perimeter intersects it; because the model only knows the perimeter at step times, the
fire may arrive at any time after the previous step, which is reported as the *earliest possible*
arrival (the observation time for the first step). This mirrors P3's ETI method (first intersecting
projection) and adds the step-resolution bound.

Statuses never claim physical damage: there is no validated road-vulnerability model, so
``damage_assessment`` is always ``NOT_ASSESSED_NO_VALIDATED_IMPACT_MODEL``. Closures and damage come only
from a verified data source or an explicit SYNTHETIC scenario event.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

import shapely
from shapely.geometry import shape
from shapely.ops import unary_union

from app.core.geo import LocalMetric

from .contracts import (ExposureTiming, FireForecast, ForecastResult, ForecastStatus, RoadExposureStatus,
                        SegmentExposure)
from .roads import RoadNetwork


@dataclass(frozen=True)
class _Step:
    target_at: datetime
    earliest_at: datetime
    central: Any
    envelope: Any          # union of the envelope and the central perimeter (never smaller than the central)


class ForecastView:
    """Metric, prepared geometries of the observed perimeter, the exclusion area and one forecast."""

    def __init__(self, lm: LocalMetric, observed_lonlat: dict, exclusion_buffer_m: float, basis_time: datetime,
                 result: Optional[ForecastResult]):
        self.lm = lm
        self.basis_time = basis_time
        self.result = result
        self.observed = lm.to_metric(shape(observed_lonlat))
        self.exclusion = self.observed.buffer(exclusion_buffer_m) if exclusion_buffer_m > 0 else self.observed
        shapely.prepare(self.observed)
        shapely.prepare(self.exclusion)
        self.forecast: Optional[FireForecast] = result.forecast if result is not None else None
        self.status = result.status if result is not None else ForecastStatus.UNAVAILABLE
        self.steps: list[_Step] = []
        if self.forecast is not None:
            fc = self.forecast
            prev = fc.basis_time
            for st in sorted(fc.steps, key=lambda s: s.horizon_minutes):
                central = lm.to_metric(shape(st.predicted_perimeter))
                env = central if st.uncertainty_envelope is None else unary_union(
                    [central, lm.to_metric(shape(st.uncertainty_envelope))])
                shapely.prepare(central)
                shapely.prepare(env)
                self.steps.append(_Step(st.target_at, prev, central, env))
                prev = st.target_at
            self._reach = unary_union([s.envelope for s in self.steps] + [self.exclusion])
        else:
            self._reach = self.exclusion
        shapely.prepare(self._reach)

    @property
    def usable(self) -> bool:
        return self.forecast is not None

    @property
    def stale(self) -> bool:
        return self.status == ForecastStatus.STALE_DATA

    @property
    def horizon_end(self) -> Optional[datetime]:
        return self.steps[-1].target_at if self.steps else None

    def reach_bounds_lonlat(self) -> tuple[float, float, float, float]:
        return tuple(float(v) for v in self.lm.to_lonlat(self._reach).bounds)

    def timing(self, geom_metric) -> ExposureTiming:
        in_obs = bool(self.observed.intersects(geom_metric))
        in_excl = bool(in_obs or self.exclusion.intersects(geom_metric))
        t = ExposureTiming(in_observed_perimeter=in_obs, in_exclusion_area=in_excl)
        if in_obs:
            t.first_forecast_exposure_at = t.earliest_possible_arrival_at = self.basis_time
            t.first_envelope_exposure_at = t.earliest_possible_envelope_arrival_at = self.basis_time
            return t
        if not self.steps or not self._reach.intersects(geom_metric):
            return t
        for s in self.steps:
            if t.first_envelope_exposure_at is None and s.envelope.intersects(geom_metric):
                t.first_envelope_exposure_at, t.earliest_possible_envelope_arrival_at = s.target_at, s.earliest_at
            if s.central.intersects(geom_metric):
                t.first_forecast_exposure_at, t.earliest_possible_arrival_at = s.target_at, s.earliest_at
                break
        return t

    def summary(self) -> dict[str, Any]:
        fc = self.forecast
        return {"status": self.status.value, "reasons": list(self.result.reasons) if self.result else [],
                "forecast_id": fc.forecast_id if fc else None, "revision_id": fc.revision_id if fc else None,
                "previous_forecast_id": self.result.previous_forecast_id if self.result else None,
                "provider": fc.provider if fc else None, "model_name": fc.model_name if fc else None,
                "model_version": fc.model_version if fc else None, "p2_run_id": fc.p2_run_id if fc else None,
                "basis_time": fc.basis_time.isoformat() if fc else self.basis_time.isoformat(),
                "horizon_end": self.horizon_end.isoformat() if self.horizon_end else None,
                "step_times": [s.target_at.isoformat() for s in self.steps],
                "time_step_minutes": fc.time_step_minutes if fc else None,
                "spatial_resolution_m": fc.spatial_resolution_m if fc else None,
                "input_quality": fc.input_quality.value if fc else "UNKNOWN",
                "missing_inputs": list(fc.missing_inputs) if fc else [],
                "quality_flags": list(fc.quality_flags) if fc else [],
                "data_classification": fc.data_classification.value if fc else None,
                "uncertainty": fc.uncertainty if fc else None}


def closure_of(segment, overlay: dict[str, dict]) -> Optional[dict[str, Any]]:
    """The closure that applies to a segment: an explicit scenario event first, else the data source."""
    if segment.segment_id in overlay:
        return dict(overlay[segment.segment_id])
    if segment.closure_status:
        return {"status": segment.closure_status, "source": segment.closure_source or segment.source,
                "verified": segment.closure_verified, "origin": "ROAD_DATASET"}
    return None


def assess_segment(segment, line_metric, view: ForecastView, overlay: dict[str, dict]) -> SegmentExposure:
    t = view.timing(line_metric)
    fc = view.forecast
    base = dict(t.model_dump(), segment_id=segment.segment_id, forecast_id=fc.forecast_id if fc else None)
    reasons: list[str] = []
    closure = closure_of(segment, overlay)
    if closure is not None and closure.get("verified"):
        status = (RoadExposureStatus.CONFIRMED_DAMAGED if closure["status"] == "DAMAGED"
                  else RoadExposureStatus.CONFIRMED_CLOSED)
        reasons.append(f"{status.value}:{closure.get('source')}")
    elif closure is not None:
        status = RoadExposureStatus.INSPECTION_REQUIRED
        reasons.append(f"UNVERIFIED_{closure['status']}_REPORT:{closure.get('source')}")
    elif t.in_observed_perimeter:
        status = RoadExposureStatus.INSPECTION_REQUIRED
        reasons.append("SEGMENT_INTERSECTS_CURRENT_OBSERVED_PERIMETER_CONDITION_UNKNOWN")
    elif t.first_forecast_exposure_at is not None:
        status = RoadExposureStatus.FORECAST_FIRE_EXPOSED
        reasons.append(f"PREDICTED_PERIMETER_REACHES_SEGMENT_BY:{t.first_forecast_exposure_at.isoformat()}")
    elif t.in_exclusion_area:
        status = RoadExposureStatus.FORECAST_POTENTIAL_DISRUPTION
        reasons.append("SEGMENT_IN_MODELED_EXCLUSION_BUFFER")
    elif not view.usable:
        status = RoadExposureStatus.UNKNOWN
        reasons.append("NO_USABLE_FIRE_FORECAST")
    elif t.first_envelope_exposure_at is not None:
        status = RoadExposureStatus.FORECAST_POTENTIAL_DISRUPTION
        reasons.append(f"ONLY_UNCERTAINTY_ENVELOPE_REACHES_SEGMENT_BY:{t.first_envelope_exposure_at.isoformat()}")
    else:
        status = RoadExposureStatus.NO_MODELED_FORECAST_EXPOSURE
        reasons.append("NO_MODELED_GEOMETRY_REACHES_SEGMENT_WITHIN_HORIZON")
    if t.in_exclusion_area and status != RoadExposureStatus.FORECAST_POTENTIAL_DISRUPTION:
        reasons.append("SEGMENT_IN_MODELED_EXCLUSION_AREA")
    if view.stale:
        reasons.append("FORECAST_STALE")
    return SegmentExposure(**base, status=status, closure=closure, reasons=reasons)


class RoadFireExposureAnalyzer:
    """Cached per-segment exposure for one (network, forecast view, closure overlay)."""

    def __init__(self, network: RoadNetwork, view: ForecastView, overlay: Optional[dict[str, dict]] = None):
        self.network, self.view, self.overlay = network, view, dict(overlay or {})
        self._cache: dict[str, SegmentExposure] = {}

    def segment(self, segment_id: str) -> SegmentExposure:
        e = self._cache.get(segment_id)
        if e is None:
            seg = self.network.segments[segment_id]
            e = assess_segment(seg, self.network.metric_line(self.view.lm, segment_id), self.view, self.overlay)
            self._cache[segment_id] = e
        return e

    def area(self, bounds: tuple[float, float, float, float]) -> list[SegmentExposure]:
        ids = set(self.network.ids_in_bounds(bounds)) | {s for s in self.overlay if s in self.network.segments}
        return [self.segment(i) for i in sorted(ids)]

    def blocked_ids(self) -> set[str]:
        """Segments not usable now: confirmed closed or damaged, inside the observed perimeter or the
        exclusion area (data closures, scenario closures, and anything the view marks as current hazard)."""
        out = set()
        for sid in self.network.segments:
            seg = self.network.segments[sid]
            c = closure_of(seg, self.overlay)
            if c is not None and c.get("verified"):
                out.add(sid)
        bounds = self.view.reach_bounds_lonlat()
        for sid in self.network.ids_in_bounds(bounds):
            if self.view.exclusion.intersects(self.network.metric_line(self.view.lm, sid)):
                out.add(sid)
        return out

    def forecast_exposed_ids(self) -> set[str]:
        """Segments a predicted perimeter or the envelope reaches within the horizon."""
        if not self.view.usable:
            return set()
        out = set()
        for sid in self.network.ids_in_bounds(self.view.reach_bounds_lonlat()):
            t = self.segment(sid)
            if t.first_forecast_exposure_at is not None or t.first_envelope_exposure_at is not None:
                out.add(sid)
        return out
