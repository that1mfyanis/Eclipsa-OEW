"""Synthetic scenario events: payload schemas, validation and application to inputs.

Every accepted event is SYNTHETIC. Validation never repairs anything: an invalid
event is rejected with its validation report and no revision is created.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.modules.incidents.validation import DEFAULT_AOI_BBOX, validate_geometry

from .inputs import ScenarioInputs, WindLayer


class _P(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Region(_P):
    region_bbox: Optional[list[float]] = Field(default=None, min_length=4, max_length=4,
                                               description="[west, south, east, north] degrees; omit = everywhere")

    @model_validator(mode="after")
    def _bbox(self):
        b = self.region_bbox
        if b is not None and not (-180 <= b[0] < b[2] <= 180 and -90 <= b[1] < b[3] <= 90):
            raise ValueError("region_bbox must be [west, south, east, north] with west<east, south<north")
        return self


class NewHotspot(_P):
    hotspot_id: str = Field(min_length=1, max_length=64)
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    detected_at: Optional[datetime] = None
    frp_mw: Optional[float] = Field(default=None, ge=0)
    confidence: Optional[str] = None


class WindVectorChange(_Region):
    wind_speed_ms: float = Field(ge=0, le=100)
    wind_from_deg: float = Field(ge=0, lt=360)
    gust_ms: Optional[float] = Field(default=None, ge=0, le=150)


class SustainedWindChange(_Region):
    wind_speed_ms: float = Field(ge=0, le=100)


class GustChange(_Region):
    gust_ms: float = Field(ge=0, le=150)


class DepotAvailabilityChange(_P):
    depot_id: str
    available: bool


class DepotOperationalLimitChange(_P):
    depot_id: str
    return_reserve_fraction: Optional[float] = Field(default=None, ge=0, lt=1)
    max_battery_s: Optional[float] = Field(default=None, gt=0)
    max_ground_speed_ms: Optional[float] = Field(default=None, gt=0)
    max_airspeed_ms: Optional[float] = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _one(self):
        if all(getattr(self, k) is None for k in ("return_reserve_fraction", "max_battery_s",
                                                   "max_ground_speed_ms", "max_airspeed_ms")):
            raise ValueError("at least one operational limit is required")
        return self


class DepotWindLimitChange(_P):
    depot_id: str
    max_sustained_wind_ms: Optional[float] = Field(default=None, ge=0)
    max_gust_ms: Optional[float] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _one(self):
        if self.max_sustained_wind_ms is None and self.max_gust_ms is None:
            raise ValueError("max_sustained_wind_ms or max_gust_ms is required")
        return self


class BatteryStateChange(_P):
    depot_id: Optional[str] = None       # ground battery of the depot's UAV (before launch)
    mission_id: Optional[str] = None     # current battery of a simulated mission
    battery_pct: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def _target(self):
        if (self.depot_id is None) == (self.mission_id is None):
            raise ValueError("give exactly one of depot_id or mission_id")
        return self


class IncidentFootprintChange(_P):
    incident_id: str
    geometry: dict[str, Any]


PAYLOADS: dict[str, type[_P]] = {
    "NEW_HOTSPOT": NewHotspot,
    "WIND_VECTOR_CHANGE": WindVectorChange,
    "SUSTAINED_WIND_CHANGE": SustainedWindChange,
    "GUST_CHANGE": GustChange,
    "DEPOT_AVAILABILITY_CHANGE": DepotAvailabilityChange,
    "DEPOT_OPERATIONAL_LIMIT_CHANGE": DepotOperationalLimitChange,
    "DEPOT_WIND_LIMIT_CHANGE": DepotWindLimitChange,
    "BATTERY_STATE_CHANGE": BatteryStateChange,
    "INCIDENT_FOOTPRINT_CHANGE": IncidentFootprintChange,
}


class EventRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_type: str
    payload: dict[str, Any]
    event_id: Optional[str] = Field(default=None, pattern=r"^[A-Za-z0-9_.:\-]{1,64}$")
    effective_at: Optional[datetime] = None        # default: the current scenario as_of
    provenance: Optional[str] = Field(default=None, max_length=200, description="who/what injected the event")
    data_classification: Optional[str] = None      # if given it must be SYNTHETIC
    expected_revision_id: Optional[str] = None     # optimistic concurrency: reject if not current


def _region_entities(p) -> list[str]:
    return ["weather:" + ("region:" + ",".join(f"{x:g}" for x in p.region_bbox) if p.region_bbox else "all")]


def validate(req: EventRequest, *, inputs: ScenarioInputs, baseline_as_of: datetime, last_effective_at: datetime,
             depot_ids: set[str], incident_ids: set[str], mission_ids: set[str], event_ids: set[str]) -> dict:
    """Return {status, errors, warnings, payload (model or None), effective_at, affected_entities}."""
    errors: list[str] = []
    warnings: list[str] = []
    payload = None
    eff = req.effective_at or inputs.as_of
    if req.event_type not in PAYLOADS:
        errors.append(f"UNKNOWN_EVENT_TYPE:{req.event_type}")
    else:
        try:
            payload = PAYLOADS[req.event_type].model_validate(req.payload)
        except ValidationError as exc:
            errors += [f"PAYLOAD_INVALID:{'.'.join(map(str, e['loc'])) or '-'}:{e['msg']}" for e in exc.errors()]
    if req.data_classification not in (None, "SYNTHETIC"):
        errors.append("DATA_CLASSIFICATION_MUST_BE_SYNTHETIC")
    if req.event_id is not None and req.event_id in event_ids:
        errors.append("DUPLICATE_EVENT_ID")
    if eff.tzinfo is None:
        errors.append("EFFECTIVE_AT_NOT_TIMEZONE_AWARE")
    else:
        if eff < baseline_as_of:
            errors.append("EVENT_BEFORE_BASELINE_AS_OF")
        if eff < last_effective_at:
            errors.append("EVENT_OUT_OF_ORDER")
    affected: list[str] = []
    p = payload
    if p is not None:
        if isinstance(p, NewHotspot):
            affected = [f"hotspot:{p.hotspot_id}"]
            w, s, e, n = DEFAULT_AOI_BBOX
            if not (w <= p.lon <= e and s <= p.lat <= n):
                errors.append("HOTSPOT_OUTSIDE_AOI")
            if any(h["hotspot_id"] == p.hotspot_id for h in inputs.hotspots):
                errors.append("DUPLICATE_HOTSPOT_ID")
            if p.detected_at is not None and p.detected_at.tzinfo is not None and eff.tzinfo is not None \
                    and p.detected_at > eff:
                errors.append("HOTSPOT_DETECTED_AFTER_EFFECTIVE_AT")
        elif isinstance(p, (WindVectorChange, SustainedWindChange, GustChange)):
            affected = _region_entities(p)
            if isinstance(p, WindVectorChange) and p.gust_ms is not None and p.gust_ms < p.wind_speed_ms:
                warnings.append("GUST_BELOW_SUSTAINED_WIND")
        elif isinstance(p, BatteryStateChange):
            if p.depot_id is not None:
                affected = [f"depot:{p.depot_id}"]
                if p.depot_id not in depot_ids:
                    errors.append(f"UNKNOWN_DEPOT:{p.depot_id}")
            else:
                affected = [f"mission:{p.mission_id}"]
                if p.mission_id not in mission_ids:
                    errors.append(f"UNKNOWN_MISSION:{p.mission_id}")
        elif isinstance(p, IncidentFootprintChange):
            affected = [f"incident:{p.incident_id}"]
            if p.incident_id not in incident_ids:
                errors.append(f"UNKNOWN_INCIDENT:{p.incident_id}")
            g = validate_geometry(p.geometry)
            if g["status"] != "VALID":
                errors += [f"INCIDENT_GEOMETRY_INVALID:{x}" for x in g["errors"]] or ["INCIDENT_GEOMETRY_INVALID"]
        else:   # depot events
            affected = [f"depot:{p.depot_id}"]
            if p.depot_id not in depot_ids:
                errors.append(f"UNKNOWN_DEPOT:{p.depot_id}")
    return {"status": "VALID" if not errors else "INVALID", "errors": errors, "warnings": warnings,
            "payload": payload, "effective_at": eff, "affected_entities": affected}


def apply(inputs: ScenarioInputs, event_id: str, event_type: str, payload: _P, effective_at: datetime) -> ScenarioInputs:
    """Pure: return new inputs; ``inputs`` is left untouched."""
    new = inputs.model_copy(deep=True)
    new.as_of = max(inputs.as_of, effective_at)
    p = payload

    def depot_patch(depot_id, values):
        cur = dict(new.depot_patches.get(depot_id, {}))
        cur.update({k: v for k, v in values.items() if v is not None})
        cur["events"] = list(cur.get("events", [])) + [event_id]
        new.depot_patches[depot_id] = cur

    if isinstance(p, NewHotspot):
        new.hotspots.append({**p.model_dump(mode="json"), "event_id": event_id, "data_classification": "SYNTHETIC"})
    elif isinstance(p, WindVectorChange):
        new.wind_layers.append(WindLayer(event_id=event_id, effective_at=effective_at, region_bbox=p.region_bbox,
                                         wind_speed_ms=p.wind_speed_ms, wind_from_deg=p.wind_from_deg,
                                         gust_ms=p.gust_ms))
    elif isinstance(p, SustainedWindChange):
        new.wind_layers.append(WindLayer(event_id=event_id, effective_at=effective_at, region_bbox=p.region_bbox,
                                         wind_speed_ms=p.wind_speed_ms))
    elif isinstance(p, GustChange):
        new.wind_layers.append(WindLayer(event_id=event_id, effective_at=effective_at, region_bbox=p.region_bbox,
                                         gust_ms=p.gust_ms))
    elif isinstance(p, DepotAvailabilityChange):
        depot_patch(p.depot_id, {"available": p.available})
    elif isinstance(p, (DepotOperationalLimitChange, DepotWindLimitChange)):
        depot_patch(p.depot_id, p.model_dump(exclude={"depot_id"}))
    elif isinstance(p, BatteryStateChange):
        if p.depot_id is not None:
            depot_patch(p.depot_id, {"battery_pct": p.battery_pct})
        else:
            new.mission_battery[p.mission_id] = {"battery_pct": p.battery_pct, "event_id": event_id}
    elif isinstance(p, IncidentFootprintChange):
        new.incident_geometries[p.incident_id] = {"geometry": p.geometry, "event_id": event_id}
    return new
