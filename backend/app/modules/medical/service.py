"""M22 service: resolves incidents, forecast inputs, datasets and scenario layers, then computes,
publishes and replans assessments. One instance per API process (``app.api.medical_response``).

Incidents
---------
* M22 SYNTHETIC demo incident(s) (``synthetic.py``) with explicit SYNTHETIC forecast inputs.
* Drone-registry incidents (``INC-SYN-*``): SYNTHETIC survey-target polygons, flagged as not being observed
  fire perimeters; wind from the organizer grid (ESTIMATED); other inputs missing (REDUCED forecast).
* M11 ``INCIDENT_FOOTPRINT_CHANGE`` overrides (SYNTHETIC, observed at the event time).

Datasets: the SYNTHETIC demo road network and facilities, plus optional files named in
``$OEW_M22_ROAD_NETWORK_FILES`` / ``$OEW_M22_HOSPITAL_FILES`` (``os.pathsep``-separated GeoJSON paths).
Optional OSRM server: ``$OEW_M22_OSRM_URL``.
"""

from __future__ import annotations

import os
import threading
from datetime import datetime
from typing import Any, Callable, Optional

from shapely.geometry import shape

from app.core.geo import LocalMetric

from . import synthetic
from .assessment import AssessmentInputs, IncidentContext, compute, fingerprint
from .config import MedicalResponseConfig
from .contracts import AttrStatus, MedicalAssessment, PickupPoint, RecordClass
from .discovery import discover, effective_record
from .forecast import ForecastInputs, ForecastService, WeatherValue, WindInput
from .hospitals import HospitalDatasets
from .p2_bridge import P2Engine
from .road_fire_exposure_analyzer import ForecastView
from .roads import RoadNetworkRegistry, load_network_file, load_network_geojson
from .routing import LocalGraphRouter, OsrmRouter
from .store import AssessmentError, AssessmentStore

WIND_EVENTS = ("WIND_VECTOR_CHANGE", "SUSTAINED_WIND_CHANGE")


def _dt(v: Any) -> Optional[datetime]:
    if v is None or isinstance(v, datetime):
        return v
    return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
SURVEY_TARGET_FLAG = "INCIDENT_GEOMETRY_IS_A_SURVEY_TARGET_POLYGON_NOT_AN_OBSERVED_FIRE_PERIMETER"


class ScenarioView:
    """The scenario layer an assessment revision is computed on (one immutable M11 revision)."""

    def __init__(self, scenario_id: Optional[str], revision_id: Optional[str], inputs, events: list):
        self.scenario_id, self.revision_id, self.inputs, self.events = scenario_id, revision_id, inputs, events

    @property
    def as_of(self) -> datetime:
        return self.inputs.as_of

    def event(self, event_id: str):
        return next((e for e in self.events if e.event_id == event_id), None)


class MedicalResponseService:
    def __init__(self, *, state_provider: Callable[[], Any], scenario_store_provider: Callable[[], Any],
                 p2_database: Optional[str] = None, journal_dir: Optional[str] = None,
                 osrm_url: Optional[str] = None, load_configured_files: bool = True):
        self._state = state_provider
        self._scenarios = scenario_store_provider
        self.default_config = MedicalResponseConfig()
        self.forecasts = ForecastService(P2Engine(p2_database))
        self.networks = RoadNetworkRegistry()
        self.hospitals = HospitalDatasets()
        self.store = AssessmentStore(journal_dir)
        self.dataset_reports: list[dict[str, Any]] = []
        self.incidents_m22: dict[str, dict] = {synthetic.INCIDENT_ID: synthetic.incident_record()}
        self._routers: dict[str, LocalGraphRouter] = {}
        self._lock = threading.RLock()
        self.networks.add(load_network_geojson(synthetic.road_network_geojson()))
        self.dataset_reports.append({"kind": "road_network", "id": synthetic.NETWORK_ID, "status": "LOADED",
                                     "classification": "SYNTHETIC"})
        rep = self.hospitals.ingest_geojson(synthetic.hospitals_geojson(), dataset_id="m22-synthetic-facilities")
        self.dataset_reports.append({"kind": "hospitals", "status": "LOADED", "classification": "SYNTHETIC", **rep})
        if load_configured_files:
            self._load_files()
        url = osrm_url if osrm_url is not None else os.environ.get("OEW_M22_OSRM_URL")
        self.osrm = OsrmRouter(url) if url else None

    def _load_files(self) -> None:
        for path in filter(None, (os.environ.get("OEW_M22_ROAD_NETWORK_FILES") or "").split(os.pathsep)):
            try:
                net = load_network_file(path)
                self.networks.add(net)
                self.dataset_reports.append({"kind": "road_network", "path": path, "id": net.network_id,
                                             "status": "LOADED", "classification": net.classification.value,
                                             "report": net.report})
            except Exception as exc:
                self.dataset_reports.append({"kind": "road_network", "path": path, "status": "REJECTED",
                                             "error": f"{type(exc).__name__}: {exc}"})
        for path in filter(None, (os.environ.get("OEW_M22_HOSPITAL_FILES") or "").split(os.pathsep)):
            try:
                rep = self.hospitals.ingest_file(path)
                self.dataset_reports.append({"kind": "hospitals", "path": path, "status": "LOADED", **rep})
            except Exception as exc:
                self.dataset_reports.append({"kind": "hospitals", "path": path, "status": "REJECTED",
                                             "error": f"{type(exc).__name__}: {exc}"})

    # ------------------------------------------------------------------ ids (M11 validation)
    def entity_ids(self) -> dict[str, set[str]]:
        segs: set[str] = set()
        for s in self.networks.summaries():
            segs |= set(self.networks.get(s["network_id"]).segments)
        hosp = {r.hospital_id for r in self.hospitals.real.records()} | {
            r.hospital_id for r in self.hospitals.synthetic.records()}
        return {"road_segment_ids": segs, "hospital_ids": hosp, "incident_ids": set(self.incidents_m22)}

    def known_incident(self, incident_id: str) -> bool:
        return incident_id in self.incidents_m22 or incident_id in self._state().incidents

    # ------------------------------------------------------------------ scenario layer
    def scenario_view(self, scenario_id: Optional[str], record=None) -> ScenarioView:
        from app.modules.scenarios.inputs import ScenarioInputs
        if scenario_id in (None, "baseline"):
            st = self._state()
            return ScenarioView(None, None, ScenarioInputs(as_of=st.baseline.as_of), [])
        store = self._scenarios()
        try:
            rec = store.get(scenario_id)
        except Exception:
            raise AssessmentError(404, "SCENARIO_NOT_FOUND", f"unknown scenario {scenario_id}")
        r = record or rec.current
        seq = r.revision.sequence
        return ScenarioView(scenario_id, r.revision.revision_id, r.inputs,
                            [e for e in rec.scenario.events if e.sequence <= seq])

    # ------------------------------------------------------------------ incidents and forecast inputs
    def incident_context(self, incident_id: str, scen: ScenarioView) -> tuple[IncidentContext, dict]:
        src = self.incidents_m22.get(incident_id)
        flags: list[str] = []
        if src is not None:
            geometry, basis, cls = src["geometry"], src["observed_at"], src["classification"]
            rclass, source = RecordClass(src["record_class"]), src["source"]
            flags += list(src.get("flags", []))
        else:
            feat = self._state().incidents.get(incident_id)
            if feat is None:
                raise AssessmentError(404, "INCIDENT_NOT_FOUND", f"unknown incident {incident_id}")
            src = {"incident_id": incident_id}
            geometry, cls, rclass = feat["geometry"], "SYNTHETIC", RecordClass.SYNTHETIC
            source = "drone-registry:data/synthetic/incident_polygons.geojson"
            basis = self._state().baseline.as_of
            flags += [SURVEY_TARGET_FLAG, "PERIMETER_OBSERVATION_TIME_NOT_PROVIDED_BASELINE_AS_OF_USED"]
        o = scen.inputs.incident_geometries.get(incident_id)
        if o is not None:
            ev = scen.event(o["event_id"])
            geometry, cls, rclass = o["geometry"], "SYNTHETIC", RecordClass.SYNTHETIC
            basis = ev.effective_at if ev is not None else scen.as_of
            source = f"scenario-event:{o['event_id']}"
            flags.append(f"SCENARIO_FOOTPRINT_OVERRIDE:{o['event_id']}")
        return IncidentContext(incident_id=incident_id, geometry=geometry, classification=cls, record_class=rclass,
                               source=source, basis_time=basis, flags=flags), src

    def _wind(self, src: dict, lon: float, lat: float, scen: ScenarioView) -> tuple[Optional[WindInput], list[str]]:
        notes = []
        w = (src.get("weather") or {})
        if "wind_speed_kmh" in w and "wind_from_deg" in w:
            speed_ms = w["wind_speed_kmh"]["value"] / 3.6
            frm = w["wind_from_deg"]["value"]
            valid, source, cls = w["wind_speed_kmh"]["valid_at"], w["wind_speed_kmh"]["source"], "SYNTHETIC"
        else:
            snap = self._state().weather(lon, lat, scen.as_of)
            if snap is None:
                speed_ms = frm = None
                valid, source, cls = None, None, None
                notes.append("NO_WIND_SAMPLE_FOR_INCIDENT_LOCATION")
            else:
                speed_ms, frm = snap.wind_speed_ms, snap.source_wind_from_deg
                valid, source, cls = snap.valid_at, f"organizer-grid:{snap.grid_id}", snap.data_classification.value
                notes.append(f"WIND_FROM_NEAREST_ORGANIZER_GRID_POINT:{snap.grid_id}:distance_m={snap.distance_m:.0f}")
        layers = [x for x in scen.inputs.wind_layers if x.effective_at <= scen.as_of and x.covers(lon, lat)]
        for x in layers:
            speed_ms = x.wind_speed_ms if x.wind_speed_ms is not None else speed_ms
            frm = x.wind_from_deg if x.wind_from_deg is not None else frm
        if layers:
            touching = [x for x in layers if x.wind_speed_ms is not None or x.wind_from_deg is not None]
            if touching:
                valid = max(x.effective_at for x in touching)
                source = f"scenario:{scen.scenario_id}:" + ",".join(x.event_id for x in touching)
                cls = "SYNTHETIC"
                notes.append("SCENARIO_WIND_APPLIED_FROM_PERIMETER_BASIS_TIME_P2_HAS_ONE_WEATHER_FIELD")
        if speed_ms is None or frm is None:
            return None, notes
        return WindInput(speed_kmh=round(speed_ms * 3.6, 4), from_deg=round(frm % 360.0, 4), valid_at=valid,
                         source=source, classification=cls), notes

    def forecast_inputs(self, ctx: IncidentContext, src: dict, scen: ScenarioView, cfg: MedicalResponseConfig
                        ) -> tuple[ForecastInputs, list[str]]:
        rp = shape(ctx.geometry).representative_point()
        notes: list[str] = []
        sid = scen.scenario_id or "baseline"
        ff = scen.inputs.fire_forecasts.get(ctx.incident_id)
        if ff is not None:
            return ForecastInputs(incident_id=ctx.incident_id, scenario_id=sid, geometry=ctx.geometry,
                                  geometry_classification=ctx.classification, geometry_source=ctx.source,
                                  basis_time=ctx.basis_time, horizon_minutes=cfg.forecast_horizon_minutes,
                                  synthetic_steps=ff["steps"], synthetic_event_id=ff["event_id"],
                                  synthetic_basis_time=_dt(ff["basis_time"])), notes
        wind, wnotes = self._wind(src, rp.x, rp.y, scen)
        notes += wnotes
        w = src.get("weather") or {}

        def wv(name):
            v = w.get(name)
            return None if v is None else WeatherValue(value=v["value"], valid_at=v["valid_at"], source=v["source"],
                                                       classification=v["classification"])

        so = scen.inputs.spread_overrides.get(ctx.incident_id)
        return ForecastInputs(
            incident_id=ctx.incident_id, scenario_id=sid, geometry=ctx.geometry,
            geometry_classification=ctx.classification, geometry_source=ctx.source, basis_time=ctx.basis_time,
            horizon_minutes=cfg.forecast_horizon_minutes, wind=wind, temperature_c=wv("temperature_c"),
            relative_humidity_pct=wv("relative_humidity_pct"), precipitation_mm=wv("precipitation_mm"),
            terrain=list(src.get("terrain") or []), terrain_source=src.get("terrain_source"),
            fuel_type=src.get("fuel_type"), fuel_source=src.get("fuel_source"),
            dryness_index=src.get("dryness_index"), dryness_source=src.get("dryness_source"),
            hypothetical_base_ros_m_min=so["hypothetical_base_ros_m_min"] if so else None,
            spread_override_event_id=so["event_id"] if so else None), notes

    # ------------------------------------------------------------------ datasets
    def _network(self, ctx: IncidentContext, cfg: MedicalResponseConfig, requested: Optional[str]):
        notes = []
        if requested:
            net = self.networks.get(requested)
            if net is None:
                raise AssessmentError(404, "ROAD_NETWORK_NOT_FOUND", f"unknown road network {requested}")
            if net.classification != ctx.record_class:
                raise AssessmentError(422, "DATASET_CLASSIFICATION_MISMATCH",
                                      f"{requested} is {net.classification.value}; the incident uses "
                                      f"{ctx.record_class.value} datasets only")
            return net, notes
        rp = shape(ctx.geometry).representative_point()
        lm = LocalMetric(rp.x, rp.y)
        area = lm.to_lonlat(lm.to_metric(shape(ctx.geometry)).buffer(cfg.search_radius_m)).bounds
        nets = self.networks.for_area(ctx.record_class, area)
        if len(nets) > 1:
            notes.append(f"SEVERAL_{ctx.record_class.value}_ROAD_NETWORKS_COVER_THE_AREA_FIRST_BY_ID_USED:"
                         + ",".join(n.network_id for n in nets))
        return (nets[0] if nets else None), notes

    def _router(self, net) -> Optional[LocalGraphRouter]:
        if net is None:
            return None
        key = f"{net.network_id}@{net.revision}"
        with self._lock:
            r = self._routers.get(key)
            if r is None:
                r = self._routers[key] = LocalGraphRouter(net)
            return r

    @staticmethod
    def _closures(scen: ScenarioView) -> dict[str, dict]:
        return {sid: {"status": c["status"], "verified": bool(c.get("confirmed", True)),
                      "source": f"scenario-event:{c['event_id']}", "origin": "SCENARIO_EVENT",
                      "classification": "SYNTHETIC", "effective_at": c.get("effective_at"), "reason": c.get("reason")}
                for sid, c in sorted(scen.inputs.road_closures.items())}

    def _hospitals(self, ctx: IncidentContext, scen: ScenarioView, hospital_ids: Optional[list[str]]):
        reg = self.hospitals.registry(ctx.record_class)
        overrides = {}
        for hid, st in scen.inputs.hospital_status.items():
            o = {}
            for field in ("operational_status", "capacity_status"):
                if field in st:
                    v = st[field]
                    o[field] = {"value": v["value"],
                                "status": AttrStatus.VERIFIED if v.get("verified", True) else AttrStatus.NOT_VERIFIED,
                                "source": f"scenario-event:{v['event_id']}",
                                "as_of": _dt(v["effective_at"])}
            overrides[hid] = o
        recs = [effective_record(r, overrides) for r in reg.records()
                if hospital_ids is None or r.hospital_id in hospital_ids]
        summary = {"classification": reg.classification.value, "revision": reg.revision,
                   "records": len(reg.records()), "used": len(recs),
                   "scenario_overrides": {k: sorted(v) for k, v in sorted(overrides.items()) if v},
                   "note": "Listing a facility never means it is operating or accepting patients."}
        return recs, summary

    # ------------------------------------------------------------------ assessments
    def _compute(self, spec: dict[str, Any], scen: ScenarioView, trigger: Optional[dict]) -> dict[str, Any]:
        cfg = MedicalResponseConfig(**spec["config"])
        ctx, src = self.incident_context(spec["incident_id"], scen)
        as_of = max(scen.as_of, _dt(spec["as_of"])) if spec.get("as_of") else scen.as_of
        notes: list[str] = []
        departure = _dt(spec["departure_at"]) if spec.get("departure_at") else as_of
        if departure < as_of:
            notes.append("REQUESTED_DEPARTURE_BEFORE_ASSESSMENT_TIME_ASSESSMENT_TIME_USED")
            departure = as_of
        finp, fnotes = self.forecast_inputs(ctx, src, scen, cfg)
        notes += fnotes
        result = self.forecasts.forecast(finp, as_of=as_of, max_input_age_s=cfg.max_input_age_s)
        net, nnotes = self._network(ctx, cfg, spec.get("road_network_id"))
        notes += nnotes
        hospitals, hsummary = self._hospitals(ctx, scen, spec.get("hospital_ids"))
        rstatus = dict(scen.inputs.routing_status.get(spec["routing_provider"], {"status": "AVAILABLE"}))
        pickups = [PickupPoint(**p) for p in spec.get("pickup_points", [])]
        return compute(AssessmentInputs(
            incident=ctx, as_of=as_of, departure_at=departure, cfg=cfg, forecast=result, network=net,
            closures=self._closures(scen), hospitals=hospitals, hospital_dataset=hsummary,
            routing_provider=spec["routing_provider"], routing_status=rstatus, router=self._router(net),
            osrm=self.osrm, pickups=pickups, scenario_id=scen.scenario_id, scenario_revision_id=scen.revision_id,
            triggering_event=trigger, notes=notes))

    def create_assessment(self, req: dict[str, Any]) -> MedicalAssessment:
        if not self.known_incident(req["incident_id"]):
            raise AssessmentError(404, "INCIDENT_NOT_FOUND", f"unknown incident {req['incident_id']}")
        cfg = req.get("config") or self.default_config.model_dump(mode="json")
        spec = {"incident_id": req["incident_id"], "scenario_id": req.get("scenario_id"),
                "as_of": req.get("as_of"), "departure_at": req.get("departure_at"),
                "pickup_points": req.get("pickup_points", []), "hospital_ids": req.get("hospital_ids"),
                "road_network_id": req.get("road_network_id"),
                "routing_provider": req.get("routing_provider") or "LOCAL_GRAPH", "config": cfg}
        scen = self.scenario_view(spec["scenario_id"])
        body = self._compute(spec, scen, None)
        return self.store.create(spec, body)

    def replan(self, assessment_id: str, *, expected_revision: Optional[int] = None, record=None,
               trigger: Optional[dict] = None) -> MedicalAssessment:
        rec = self.store.get(assessment_id)
        with rec.lock:
            base = rec.current.revision
            if expected_revision is not None and expected_revision != base:
                raise AssessmentError(409, "STALE_REVISION", "expected revision is not the current revision",
                                      {"expected": expected_revision, "current": base})
            try:
                scen = self.scenario_view(rec.spec["scenario_id"], record)
                body = self._compute(rec.spec, scen, trigger or {"kind": "REPLAN_REQUESTED"})
            except AssessmentError:
                raise
            except Exception as exc:        # failed recalculation: the previous revision stays current
                self.store.record_failure(assessment_id, {"trigger": trigger, "error": f"{type(exc).__name__}: {exc}"})
                raise AssessmentError(500, "RECALCULATION_FAILED", "recalculation failed; previous revision kept",
                                      {"current_revision_id": rec.current.revision_id,
                                       "error": f"{type(exc).__name__}: {exc}"}) from exc
            return self.store.publish(assessment_id, base, body)

    # ------------------------------------------------------------------ M11 consumer
    def affected(self, a: MedicalAssessment, event) -> Optional[str]:
        t, p = event.event_type, event.payload
        if t in ("ROAD_CLOSURE", "ROAD_REOPENING"):
            net = self.networks.get(a.road_network.get("network_id") or "")
            hit = sorted(s for s in p["segment_ids"] if net is not None and s in net.segments)
            return f"ROAD_SEGMENTS_IN_ASSESSMENT_NETWORK:{','.join(hit)}" if hit else None
        if t in ("HOSPITAL_OPERATIONAL_STATUS_CHANGE", "HOSPITAL_CAPACITY_STATUS_CHANGE"):
            return (f"HOSPITAL_IN_ASSESSMENT:{p['hospital_id']}"
                    if any(h.hospital.hospital_id == p["hospital_id"] for h in a.hospitals) else None)
        if t == "ROUTING_PROVIDER_STATUS_CHANGE":
            return f"ROUTING_PROVIDER:{p['provider']}" if p["provider"] == a.routing.get("provider") else None
        if t in ("FIRE_FORECAST_REVISION", "FIRE_SPREAD_RATE_CHANGE", "INCIDENT_FOOTPRINT_CHANGE"):
            return f"INCIDENT:{p['incident_id']}" if p["incident_id"] == a.incident_id else None
        if t in WIND_EVENTS:
            rp = shape(a.incident["geometry"]).representative_point()
            b = p.get("region_bbox")
            if b is None or (b[0] <= rp.x <= b[2] and b[1] <= rp.y <= b[3]):
                return "WIND_REGION_COVERS_INCIDENT"
            return None
        return None          # gusts, depots, batteries, hotspots: not M22 inputs

    def on_scenario_event(self, scenario_id: str, record) -> Optional[dict[str, Any]]:
        linked = [r for r in self.store.all() if r.spec.get("scenario_id") == scenario_id]
        if not linked:
            return None
        event = record.event
        trigger = {"kind": "SCENARIO_EVENT", "event_id": event.event_id, "event_type": event.event_type,
                   "effective_at": event.effective_at.isoformat(), "scenario_revision_id": record.revision.revision_id}
        out = []
        for rec in linked:
            why = self.affected(rec.current, event)
            if why is None:
                out.append({"assessment_id": rec.assessment_id, "action": "NOT_AFFECTED",
                            "current_revision_id": rec.current.revision_id})
                continue
            try:
                a = self.replan(rec.assessment_id, record=record, trigger={**trigger, "affected_because": why})
                out.append({"assessment_id": rec.assessment_id, "action": "REPLANNED", "revision_id": a.revision_id,
                            "affected_because": why, "status": a.status.value,
                            "change_summary": (a.changes or {}).get("summary")})
            except AssessmentError as exc:
                out.append({"assessment_id": rec.assessment_id, "action": "FAILED", "code": exc.code,
                            "message": exc.message, "current_revision_id": rec.current.revision_id})
        return {"consumer": "M22", "event_id": event.event_id, "assessments": out}

    # ------------------------------------------------------------------ hospitals listing, replay
    def hospitals_for_incident(self, incident_id: str, scenario_id: Optional[str]) -> dict[str, Any]:
        if not self.known_incident(incident_id):
            raise AssessmentError(404, "INCIDENT_NOT_FOUND", f"unknown incident {incident_id}")
        cfg = self.default_config
        scen = self.scenario_view(scenario_id)
        ctx, src = self.incident_context(incident_id, scen)
        finp, notes = self.forecast_inputs(ctx, src, scen, cfg)
        result = self.forecasts.forecast(finp, as_of=scen.as_of, max_input_age_s=cfg.max_input_age_s)
        rp = shape(ctx.geometry).representative_point()
        view = ForecastView(LocalMetric(rp.x, rp.y), ctx.geometry, cfg.exclusion_buffer_m, ctx.basis_time, result)
        net, _ = self._network(ctx, cfg, None)
        recs, summary = self._hospitals(ctx, scen, None)
        return {"incident_id": incident_id, "scenario_id": scen.scenario_id, "scenario_revision_id": scen.revision_id,
                "as_of": scen.as_of, "incident_flags": ctx.flags, "forecast": view.summary(), "notes": notes,
                "search_radius_m": cfg.search_radius_m, "hospital_dataset": summary,
                "hospitals": discover(recs, view, net, cfg, scen.as_of)}

    def replay(self, assessment_id: str) -> dict[str, Any]:
        """Recompute every revision from its recorded inputs (spec, scenario revision, trigger) and compare
        hashes. Forecasts are looked up by input fingerprint (immutable forecast revisions)."""
        rec = self.store.get(assessment_id)
        store = self._scenarios() if rec.spec.get("scenario_id") not in (None, "baseline") else None
        tmp = AssessmentStore(journal_dir="")
        tmp.journal_dir = None
        results = []
        with rec.lock:
            revs = list(rec.revisions)
            for a in revs:
                record = None
                if store is not None:
                    srec = store.get(rec.spec["scenario_id"])
                    record = next(r for r in srec.revisions if r.revision.revision_id == a.scenario_revision_id)
                scen = self.scenario_view(rec.spec.get("scenario_id"), record)
                body = self._compute(rec.spec, scen, a.triggering_event)
                b = (tmp.create(rec.spec, body, assessment_id) if a.revision == 1 else
                     tmp.publish(assessment_id, a.revision - 1, body))
                ha, hb = fingerprint(a.model_dump(mode="json")), fingerprint(b.model_dump(mode="json"))
                results.append({"revision_id": a.revision_id, "equivalent": ha == hb, "sha256": ha})
        first = next((r["revision_id"] for r in results if not r["equivalent"]), None)
        return {"assessment_id": assessment_id, "revisions": len(results), "equivalent": first is None,
                "first_mismatch_revision": first, "per_revision": results,
                "note": "P2 run ids are random and excluded from hashes; forecasts are reused by input fingerprint."}
