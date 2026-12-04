"""Synthetic scenario events: payload schemas, validation and application to inputs.

Every accepted event is SYNTHETIC. Validation never repairs anything: an invalid
event is rejected with its validation report and no revision is created.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal, Optional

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


# --------------------------------------------------------------------------- M22 (medical response) inputs
_SEGMENT_ID = r"^[A-Za-z0-9_.:/#\-]{1,128}$"


class RoadClosure(_P):
    segment_ids: list[Annotated[str, Field(pattern=_SEGMENT_ID)]] = Field(min_length=1, max_length=200)
    closure_kind: Literal["CLOSED", "DAMAGED"] = "CLOSED"
    confirmed: bool = Field(default=True, description="false = an unverified report (inspection required)")
    reason: Optional[str] = Field(default=None, max_length=200)


class RoadReopening(_P):
    segment_ids: list[Annotated[str, Field(pattern=_SEGMENT_ID)]] = Field(min_length=1, max_length=200)


class HospitalOperationalStatusChange(_P):
    hospital_id: str = Field(min_length=1, max_length=96)
    operational_status: Literal["OPERATIONAL", "LIMITED", "CLOSED"]
    verified: bool = True


class HospitalCapacityStatusChange(_P):
    hospital_id: str = Field(min_length=1, max_length=96)
    capacity_status: Literal["AVAILABLE", "LIMITED", "FULL"]
    verified: bool = True


class RoutingProviderStatusChange(_P):
    provider: Literal["LOCAL_GRAPH", "OSRM"]
    status: Literal["AVAILABLE", "DEGRADED", "UNAVAILABLE"]


class ForecastStepIn(_P):
    horizon_minutes: int = Field(gt=0, le=1440)
    geometry: dict[str, Any]
    envelope_geometry: Optional[dict[str, Any]] = None


class FireForecastRevision(_P):
    incident_id: str
    basis_time: Optional[datetime] = None          # default: the event's effective_at
    steps: list[ForecastStepIn] = Field(min_length=1, max_length=48)

    @model_validator(mode="after")
    def _order(self):
        h = [s.horizon_minutes for s in self.steps]
        if h != sorted(set(h)):
            raise ValueError("steps must have strictly increasing horizon_minutes")
        return self


class FireSpreadRateChange(_P):
    incident_id: str
    hypothetical_base_ros_m_min: float = Field(gt=0, le=100)


MEDICAL_EVENT_TYPES = ("ROAD_CLOSURE", "ROAD_REOPENING", "HOSPITAL_OPERATIONAL_STATUS_CHANGE",
                       "HOSPITAL_CAPACITY_STATUS_CHANGE", "ROUTING_PROVIDER_STATUS_CHANGE", "FIRE_FORECAST_REVISION",
                       "FIRE_SPREAD_RATE_CHANGE")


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
    "ROAD_CLOSURE": RoadClosure,
    "ROAD_REOPENING": RoadReopening,
    "HOSPITAL_OPERATIONAL_STATUS_CHANGE": HospitalOperationalStatusChange,
    "HOSPITAL_CAPACITY_STATUS_CHANGE": HospitalCapacityStatusChange,
    "ROUTING_PROVIDER_STATUS_CHANGE": RoutingProviderStatusChange,
    "FIRE_FORECAST_REVISION": FireForecastRevision,
    "FIRE_SPREAD_RATE_CHANGE": FireSpreadRateChange,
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
             depot_ids: set[str], incident_ids: set[str], mission_ids: set[str], event_ids: set[str],
             medical: Optional[dict[str, set[str]]] = None) -> dict:
    """Return {status, errors, warnings, payload (model or None), effective_at, affected_entities}.

    ``medical`` holds the ids known to an attached M22 consumer (road_segment_ids, hospital_ids,
    incident_ids); without it, M22 event types are rejected (nothing could consume them)."""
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
            if p.incident_id not in incident_ids and p.incident_id not in (medical or {}).get("incident_ids", set()):
                errors.append(f"UNKNOWN_INCIDENT:{p.incident_id}")
            g = validate_geometry(p.geometry)
            if g["status"] != "VALID":
                errors += [f"INCIDENT_GEOMETRY_INVALID:{x}" for x in g["errors"]] or ["INCIDENT_GEOMETRY_INVALID"]
        elif req.event_type in MEDICAL_EVENT_TYPES:
            affected = _validate_medical(p, medical, inputs, incident_ids, eff, errors, warnings)
        else:   # depot events
            affected = [f"depot:{p.depot_id}"]
            if p.depot_id not in depot_ids:
                errors.append(f"UNKNOWN_DEPOT:{p.depot_id}")
    return {"status": "VALID" if not errors else "INVALID", "errors": errors, "warnings": warnings,
            "payload": payload, "effective_at": eff, "affected_entities": affected}


def _geometry_errors(geom: dict, what: str) -> list[str]:
    g = validate_geometry(geom)
    if g["status"] == "VALID":
        return []
    return [f"{what}_GEOMETRY_INVALID:{x}" for x in g["errors"]] or [f"{what}_GEOMETRY_INVALID"]


def _validate_medical(p, medical: Optional[dict[str, set[str]]], inputs: ScenarioInputs, incident_ids: set[str],
                      eff: datetime, errors: list[str], warnings: list[str]) -> list[str]:
    if medical is None:
        errors.append("MEDICAL_RESPONSE_MODULE_NOT_ATTACHED")
        return []
    if isinstance(p, (RoadClosure, RoadReopening)):
        known = medical.get("road_segment_ids", set())
        errors += [f"UNKNOWN_ROAD_SEGMENT:{s}" for s in p.segment_ids if s not in known]
        if len(set(p.segment_ids)) != len(p.segment_ids):
            errors.append("DUPLICATE_SEGMENT_ID")
        if isinstance(p, RoadReopening):
            warnings += [f"SEGMENT_NOT_CLOSED_IN_SCENARIO:{s}" for s in p.segment_ids if s not in inputs.road_closures]
        return [f"road:{s}" for s in p.segment_ids]
    if isinstance(p, (HospitalOperationalStatusChange, HospitalCapacityStatusChange)):
        if p.hospital_id not in medical.get("hospital_ids", set()):
            errors.append(f"UNKNOWN_HOSPITAL:{p.hospital_id}")
        return [f"hospital:{p.hospital_id}"]
    if isinstance(p, RoutingProviderStatusChange):
        return [f"routing:{p.provider}"]
    if p.incident_id not in incident_ids and p.incident_id not in medical.get("incident_ids", set()):
        errors.append(f"UNKNOWN_INCIDENT:{p.incident_id}")
    if isinstance(p, FireForecastRevision):
        basis = p.basis_time or eff
        if basis.tzinfo is None:
            errors.append("BASIS_TIME_NOT_TIMEZONE_AWARE")
        elif eff.tzinfo is not None and basis > eff:
            errors.append("FORECAST_BASIS_TIME_AFTER_EFFECTIVE_AT")
        for st in p.steps:
            errors += [f"{e}:h{st.horizon_minutes}" for e in _geometry_errors(st.geometry, "PREDICTED")]
            if st.envelope_geometry is not None:
                errors += [f"{e}:h{st.horizon_minutes}" for e in _geometry_errors(st.envelope_geometry, "ENVELOPE")]
    return [f"incident:{p.incident_id}"]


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
    elif isinstance(p, RoadClosure):
        for sid in p.segment_ids:
            new.road_closures[sid] = {"status": p.closure_kind, "confirmed": p.confirmed, "reason": p.reason,
                                      "event_id": event_id, "effective_at": effective_at.isoformat()}
    elif isinstance(p, RoadReopening):
        for sid in p.segment_ids:
            new.road_closures.pop(sid, None)
    elif isinstance(p, HospitalOperationalStatusChange):
        cur = dict(new.hospital_status.get(p.hospital_id, {}))
        cur["operational_status"] = {"value": p.operational_status, "verified": p.verified, "event_id": event_id,
                                     "effective_at": effective_at.isoformat()}
        new.hospital_status[p.hospital_id] = cur
    elif isinstance(p, HospitalCapacityStatusChange):
        cur = dict(new.hospital_status.get(p.hospital_id, {}))
        cur["capacity_status"] = {"value": p.capacity_status, "verified": p.verified, "event_id": event_id,
                                  "effective_at": effective_at.isoformat()}
        new.hospital_status[p.hospital_id] = cur
    elif isinstance(p, RoutingProviderStatusChange):
        new.routing_status[p.provider] = {"status": p.status, "event_id": event_id,
                                          "effective_at": effective_at.isoformat()}
    elif isinstance(p, FireForecastRevision):
        new.fire_forecasts[p.incident_id] = {**p.model_dump(mode="json"), "event_id": event_id,
                                             "basis_time": (p.basis_time or effective_at).isoformat()}
    elif isinstance(p, FireSpreadRateChange):
        new.spread_overrides[p.incident_id] = {"hypothetical_base_ros_m_min": p.hypothetical_base_ros_m_min,
                                               "event_id": event_id}
    return new
