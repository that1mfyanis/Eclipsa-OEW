"""Scenario inputs: an immutable SYNTHETIC layer on top of the read-only baseline.

The baseline objects (depots, weather rows, incident polygons) are never mutated:
effective values are produced as copies, and every overridden value carries the
SYNTHETIC classification and the id of the event that set it.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Optional

from pydantic import Field

from app.core.contracts import DataClassification, Depot, Model, Provenance, WeatherSnapshot
from app.modules.weather.sampler import wind_vector


class WindLayer(Model):
    event_id: str
    effective_at: datetime
    region_bbox: Optional[list[float]] = None        # [west, south, east, north]; None = whole scenario
    wind_speed_ms: Optional[float] = None
    wind_from_deg: Optional[float] = None
    gust_ms: Optional[float] = None

    def covers(self, lon: float, lat: float) -> bool:
        if self.region_bbox is None:
            return True
        w, s, e, n = self.region_bbox
        return w <= lon <= e and s <= lat <= n


class ScenarioInputs(Model):
    as_of: datetime
    depot_patches: dict[str, dict[str, Any]] = Field(default_factory=dict)
    wind_layers: list[WindLayer] = Field(default_factory=list)
    incident_geometries: dict[str, dict[str, Any]] = Field(default_factory=dict)   # id -> {geometry, event_id}
    hotspots: list[dict[str, Any]] = Field(default_factory=list)
    mission_battery: dict[str, dict[str, Any]] = Field(default_factory=dict)       # id -> {battery_pct, event_id}
    # M22 layers (medical response). Left out of revision hashes while empty, so scenarios saved before
    # M22 existed keep their hashes (see ``hash_dump``).
    road_closures: dict[str, dict[str, Any]] = Field(default_factory=dict)         # segment id -> closure
    hospital_status: dict[str, dict[str, Any]] = Field(default_factory=dict)       # hospital id -> status changes
    routing_status: dict[str, dict[str, Any]] = Field(default_factory=dict)        # provider -> status
    fire_forecasts: dict[str, dict[str, Any]] = Field(default_factory=dict)        # incident id -> SYNTHETIC steps
    spread_overrides: dict[str, dict[str, Any]] = Field(default_factory=dict)      # incident id -> P2 base ROS


M22_FIELDS = ("road_closures", "hospital_status", "routing_status", "fire_forecasts", "spread_overrides")


def hash_dump(inputs: ScenarioInputs) -> dict[str, Any]:
    """JSON dump used in revision hashes: M22 layers are included only when they hold something."""
    return inputs.model_dump(mode="json", exclude={k for k in M22_FIELDS if not getattr(inputs, k)})


DEPOT_FIELDS = ("available", "battery_pct")
PROFILE_FIELDS = ("return_reserve_fraction", "max_battery_s", "max_ground_speed_ms", "max_airspeed_ms",
                  "max_sustained_wind_ms", "max_gust_ms")


def effective_depot(base: Depot, inputs: ScenarioInputs) -> Depot:
    patch = inputs.depot_patches.get(base.depot_id)
    if not patch:
        return base
    upd = {k: patch[k] for k in DEPOT_FIELDS if k in patch}
    prof = {k: patch[k] for k in PROFILE_FIELDS if k in patch}
    profile = base.profile
    if prof:
        profile = profile.model_copy(update={**prof, "data_classification": DataClassification.SYNTHETIC,
                                             "provenance": Provenance(source="scenario-override",
                                                                      inputs=[base.profile.provenance.source],
                                                                      detail={"events": patch["events"]})})
    return base.model_copy(update={**upd, "profile": profile, "data_classification": DataClassification.SYNTHETIC,
                                   "provenance": Provenance(source="scenario-override",
                                                            inputs=[base.provenance.source],
                                                            detail={"events": patch["events"],
                                                                    "overridden": sorted(upd) + sorted(prof)})})


def incident_geometry(incident_id: str, base_incidents: dict[str, dict], inputs: ScenarioInputs) -> Optional[dict]:
    o = inputs.incident_geometries.get(incident_id)
    if o is not None:
        return o["geometry"]
    f = base_incidents.get(incident_id)
    return f["geometry"] if f else None


class ScenarioWeather:
    """Baseline nearest-grid lookup with SYNTHETIC wind layers applied in event order.

    Layers effective at or before ``as_of`` whose region contains the query point
    replace the fields they set (speed, FROM direction, gust). If speed or
    direction is still unknown (no baseline sample and only a partial layer),
    the result is None (unknown), never invented.
    """

    def __init__(self, base, layers: list[WindLayer], scenario_id: str):
        self.base, self.layers, self.scenario_id = base, list(layers), scenario_id

    def __call__(self, lon: float, lat: float, as_of: datetime) -> Optional[WeatherSnapshot]:
        b = self.base(lon, lat, as_of)
        active = [w for w in self.layers if w.effective_at <= as_of and w.covers(lon, lat)]
        if not active:
            return b
        speed = b.wind_speed_ms if b else None
        frm_deg = math.degrees(b.wind_from_rad) if b else None
        gust = b.gust_ms if b else None
        for w in active:
            speed = w.wind_speed_ms if w.wind_speed_ms is not None else speed
            frm_deg = w.wind_from_deg if w.wind_from_deg is not None else frm_deg
            gust = w.gust_ms if w.gust_ms is not None else gust
        if speed is None or frm_deg is None:
            return None
        frm = math.radians(frm_deg)
        u, v = wind_vector(speed, frm)
        latest = max(w.effective_at for w in active)
        flags = [f for f in (b.quality_flags if b else []) if not (gust is not None and f == "GUST_OBSERVATION_UNAVAILABLE")]
        flags += ["SCENARIO_SYNTHETIC_WIND_OVERRIDE"] + [f"SCENARIO_EVENT:{w.event_id}" for w in active]
        if b is None:
            flags.append("NO_BASELINE_SAMPLE_OVERRIDE_ONLY")
        return WeatherSnapshot(
            grid_id=f"SCENARIO:{b.grid_id if b else 'NONE'}", grid_lon=b.grid_lon if b else lon,
            grid_lat=b.grid_lat if b else lat, query_lon=lon, query_lat=lat, valid_at=latest, as_of=as_of,
            age_s=(as_of - latest).total_seconds(), distance_m=b.distance_m if b else 0.0,
            wind_speed_ms=speed, wind_from_rad=frm, u_ms=u, v_ms=v, gust_ms=gust,
            source_wind_speed_kmh=None, source_wind_from_deg=frm_deg,
            data_classification=DataClassification.SYNTHETIC,
            provenance=Provenance(source=f"scenario:{self.scenario_id}",
                                  inputs=[b.provenance.source] if b else [],
                                  detail={"events": [w.event_id for w in active]}),
            quality_flags=flags)
