"""Scenario store: isolated scenarios, revision history, atomic publication.

Separation
----------
* baseline (read-only ``Baseline``/``GridWeather``/incident file) – never written;
* scenario inputs (``ScenarioInputs``, a SYNTHETIC layer, one immutable copy per revision);
* scenario-derived outputs (per revision, keyed ``M8:…`` / ``M9:…``);
* simulation state (``MissionSimulator`` objects, reached only through a ``MissionHost``).

Injection = ``prepare`` (pure: validate, apply, recompute only affected outputs,
plan mission effects) + ``publish`` (compare-and-set under a lock). A prepared
result whose base revision is no longer current, or whose missions moved since
preparation, is rejected as stale; nothing is half-applied. If recalculation
raises, nothing is published and the previous revision stays current.
"""

from __future__ import annotations

import hashlib
import json
import threading
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional, Protocol

from shapely.geometry import MultiPoint, shape

from app.core.contracts import (
    DataClassification, Depot, MissionState, Provenance, Scenario, ScenarioEvent, ScenarioRevision,
    SimulationOverrides,
)
from app.modules.coverage.config import CoverageConfig
from app.modules.feasibility.config import FeasibilityConfig
from app.modules.feasibility.evaluator import evaluate_route
from app.modules.incidents.validation import validate_geometry
from app.modules.simulation.engine import ACTIVE, TERMINAL, MissionSimulator
from app.modules.simulation.factory import build_successor, rebind_planned

from . import MODEL_VERSION, events as ev, graph
from .inputs import ScenarioInputs, ScenarioWeather, effective_depot, hash_dump, incident_geometry
from .outputs import EvalContext, compute_pair, keys, pair_affected, region_hits
from .replan import in_flight_state, replan


class ScenarioError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Any = None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


class MissionHost(Protocol):
    def get(self, mission_id: str) -> Optional[MissionSimulator]: ...
    def replace(self, mission_id: str, sim: MissionSimulator) -> None: ...
    def add(self, sim: MissionSimulator, parent_id: Optional[str]) -> None: ...


@dataclass(frozen=True)
class RevisionRecord:
    revision: ScenarioRevision
    inputs: ScenarioInputs
    outputs: dict[str, dict]
    event: Optional[ScenarioEvent]


@dataclass
class ScenarioRecord:
    scenario: Scenario
    targets: list[tuple[str, str]]
    fcfg: FeasibilityConfig
    ccfg: Optional[CoverageConfig]
    # Optional non-baseline survey targets supplied when the scenario is created. They live only
    # in the scenario input layer; the read-only baseline incident registry is never modified.
    target_inputs: dict[str, dict[str, Any]] = field(default_factory=dict)
    revisions: list[RevisionRecord] = field(default_factory=list)
    missions: dict[str, dict] = field(default_factory=dict)        # mission_id -> {incident_id, depot_id, fcfg}
    known_missions: set = field(default_factory=set)
    failures: list[dict] = field(default_factory=list)
    lock: threading.RLock = field(default_factory=threading.RLock)
    origin: Optional[dict] = None           # set when the scenario was loaded from a saved document

    @property
    def current(self) -> RevisionRecord:
        return self.revisions[-1]


@dataclass
class Prepared:
    scenario_id: str
    base_revision_id: str
    record: RevisionRecord
    mission_actions: list[dict]
    mission_versions: dict[str, tuple]


def _version(sim: MissionSimulator) -> tuple:
    return (id(sim), sim.run, sim.step_count, sim.state)


class ScenarioStore:
    def __init__(self, baseline_depots: list[Depot], weather, incidents: dict[str, dict], baseline_as_of: datetime,
                 manifest_sha256: str):
        self.depots = {d.depot_id: d for d in baseline_depots}
        self.weather, self.incidents = weather, incidents
        self.as_of, self.manifest_sha256 = baseline_as_of, manifest_sha256
        self.scenarios: dict[str, ScenarioRecord] = {}
        self._lock = threading.RLock()
        # consumers outside M8-M10 (M22): {name: consumer}; see app.modules.scenarios.extensions
        self.consumers: dict[str, Any] = {}
        self.consumer_results: dict[str, list[dict]] = {}     # revision id -> consumer reports (live injections)

    # ------------------------------------------------------------------ helpers
    def get(self, scenario_id: str) -> ScenarioRecord:
        rec = self.scenarios.get(scenario_id)
        if rec is None:
            raise ScenarioError(404, "SCENARIO_NOT_FOUND", f"unknown scenario {scenario_id}")
        return rec

    def context(self, rec: ScenarioRecord, inputs: ScenarioInputs, revision_id: str) -> EvalContext:
        depots = {k: effective_depot(d, inputs) for k, d in self.depots.items()}
        return EvalContext(inputs, depots, ScenarioWeather(self.weather, inputs.wind_layers, rec.scenario.scenario_id),
                           self.incidents, rec.scenario.scenario_id, revision_id, rec.fcfg, rec.ccfg)

    def _new_record(self, scenario_id: str, targets, seed: int, fcfg, ccfg,
                    target_inputs: Optional[dict[str, dict[str, Any]]] = None) -> ScenarioRecord:
        target_inputs = deepcopy(target_inputs or {})
        rec = ScenarioRecord(Scenario(scenario_id=scenario_id, baseline_manifest_sha256=self.manifest_sha256,
                                      created_at=self.as_of, seed=seed), list(targets), fcfg, ccfg, target_inputs)
        rid = f"{scenario_id}:0"
        inputs = ScenarioInputs(as_of=self.as_of, incident_geometries=target_inputs)
        ctx = self.context(rec, inputs, rid)
        outputs: dict[str, dict] = {}
        for inc, dep in rec.targets:
            outputs.update(compute_pair(inc, dep, ctx))
        rev = ScenarioRevision(
            scenario_id=scenario_id, revision_id=rid, generated_at=self.as_of,
            provenance=Provenance(source="app.modules.scenarios.store", inputs=[f"baseline:{self.manifest_sha256}"]),
            data_classification=DataClassification.SIMULATED,
            quality_flags=["SIMULATION_ONLY", *(
                ["SCENARIO_REVISION_0_USES_SUPPLIED_TARGET_GEOMETRY"] if target_inputs
                else ["SCENARIO_REVISION_0_EQUALS_BASELINE_INPUTS"]
            )],
            model_version=MODEL_VERSION, config_version=rec.fcfg.version(), previous_revision_id=None,
            triggering_event_id=None, affected_dependencies=[], recalculated_outputs=sorted(outputs),
            unsupported_outputs=[], sequence=0, as_of=self.as_of)
        rec.revisions.append(RevisionRecord(rev, inputs, outputs, None))
        return rec

    # ------------------------------------------------------------------ create
    def _validate_target_inputs(self, targets: list[tuple[str, str]],
                                target_inputs: Optional[dict[str, dict[str, Any]]]) -> dict[str, dict[str, Any]]:
        supplied = deepcopy(target_inputs or {})
        target_ids = {inc for inc, _ in targets}
        extra = sorted(set(supplied) - target_ids)
        if extra:
            raise ScenarioError(422, "UNUSED_TARGET_GEOMETRY",
                                "supplied incident geometry is not referenced by a scenario target",
                                {"incident_ids": extra})
        for inc, _ in targets:
            item = supplied.get(inc)
            if inc not in self.incidents and item is None:
                raise ScenarioError(404, "INCIDENT_NOT_FOUND", f"unknown incident {inc}")
            if item is None:
                continue
            report = validate_geometry(item.get("geometry"))
            if report["status"] != "VALID":
                raise ScenarioError(422, "INCIDENT_GEOMETRY_INVALID",
                                    "supplied scenario target geometry failed validation", report)
            classification = item.get("data_classification")
            if classification not in {"OBSERVED", "ESTIMATED", "SYNTHETIC"}:
                raise ScenarioError(422, "TARGET_CLASSIFICATION_INVALID",
                                    "scenario target geometry must be OBSERVED, ESTIMATED, or SYNTHETIC",
                                    {"incident_id": inc, "data_classification": classification})
            provenance = item.get("provenance")
            if not isinstance(provenance, str) or not provenance.strip():
                raise ScenarioError(422, "TARGET_PROVENANCE_REQUIRED",
                                    "supplied scenario target geometry requires provenance",
                                    {"incident_id": inc})
            supplied[inc] = {
                "geometry": item["geometry"],
                "event_id": None,
                "data_classification": classification,
                "provenance": provenance.strip(),
            }
        return supplied

    def create(self, scenario_id: str, targets: list[tuple[str, str]], seed: int = 0,
               fcfg: Optional[FeasibilityConfig] = None, ccfg: Optional[CoverageConfig] = None,
               target_inputs: Optional[dict[str, dict[str, Any]]] = None) -> ScenarioRecord:
        if scenario_id == "baseline" or not scenario_id:
            raise ScenarioError(422, "SCENARIO_ID_RESERVED", "'baseline' is reserved for the read-only baseline")
        normalized_targets = sorted(set(map(tuple, targets)))
        normalized_inputs = self._validate_target_inputs(normalized_targets, target_inputs)
        for _, dep in normalized_targets:
            if dep not in self.depots:
                raise ScenarioError(404, "DEPOT_NOT_FOUND", f"unknown depot {dep}")
        with self._lock:
            if scenario_id in self.scenarios:
                raise ScenarioError(409, "SCENARIO_EXISTS", f"scenario {scenario_id} already exists")
            rec = self._new_record(scenario_id, normalized_targets, seed, fcfg or FeasibilityConfig(), ccfg,
                                   normalized_inputs)
            self.scenarios[scenario_id] = rec
        return rec

    # ------------------------------------------------------------------ prepare
    def prepare(self, scenario_id: str, req: ev.EventRequest, host: Optional[MissionHost] = None,
                rec: Optional[ScenarioRecord] = None) -> Prepared:
        rec = rec or self.get(scenario_id)
        base = rec.current
        if req.expected_revision_id is not None and req.expected_revision_id != base.revision.revision_id:
            raise ScenarioError(409, "STALE_REVISION", "expected revision is not the current revision",
                                {"expected": req.expected_revision_id, "current": base.revision.revision_id})
        seq = len(rec.scenario.events) + 1
        last = rec.scenario.events[-1].effective_at if rec.scenario.events else self.as_of
        mission_ids = set(rec.missions) | rec.known_missions
        v = ev.validate(req, inputs=base.inputs, baseline_as_of=self.as_of, last_effective_at=last,
                        depot_ids=set(self.depots),
                        incident_ids=set(self.incidents) | {inc for inc, _ in rec.targets},
                        mission_ids=mission_ids,
                        event_ids={e.event_id for e in rec.scenario.events}, medical=self._consumer_ids())
        validation = {"status": v["status"], "errors": v["errors"], "warnings": v["warnings"]}
        if v["status"] != "VALID":
            raise ScenarioError(422, "EVENT_INVALID", "event failed validation (not applied)", validation)
        rid = f"{scenario_id}:{seq}"
        event_id = req.event_id or f"EVT-{seq:04d}"
        req_mods, unsupported = graph.split(req.event_type)
        event = ScenarioEvent(
            scenario_id=scenario_id, revision_id=rid, generated_at=v["effective_at"],
            provenance=Provenance(source="scenario-injection", detail={"supplied_by": req.provenance or "unspecified"}),
            data_classification=DataClassification.SYNTHETIC, quality_flags=["SYNTHETIC_SCENARIO_EVENT"],
            model_version=MODEL_VERSION, config_version="m11-events-1", event_id=event_id, sequence=seq,
            event_type=req.event_type, effective_at=v["effective_at"], affected_entities=v["affected_entities"],
            payload=v["payload"].model_dump(mode="json"), validation=validation,
            required_recalculations=req_mods, unsupported_recalculations=unsupported)
        try:
            inputs = ev.apply(base.inputs, event_id, req.event_type, v["payload"], v["effective_at"])
            ctx = self.context(rec, inputs, rid)
            outputs = dict(base.outputs)
            recalculated = []
            for inc, dep in rec.targets:
                geom = incident_geometry(inc, self.incidents, inputs)
                if pair_affected(v["payload"], inc, dep, ctx.depots[dep], geom):
                    new = compute_pair(inc, dep, ctx)
                    outputs.update(new)
                    recalculated += sorted(new)
            actions, versions = ([], {}) if host is None else self._mission_actions(rec, event, v["payload"], ctx, host)
        except Exception as exc:     # failed recalculation: keep the previous valid revision
            rec.failures.append({"event_id": event_id, "base_revision_id": base.revision.revision_id,
                                 "error": f"{type(exc).__name__}: {exc}"})
            raise ScenarioError(500, "RECALCULATION_FAILED", "recalculation failed; previous revision kept",
                                {"event_id": event_id, "current_revision_id": base.revision.revision_id,
                                 "error": f"{type(exc).__name__}: {exc}"}) from exc
        deps = [f'{r["input"]}->{r["module"]}:{r["status"]}' for r in graph.dependencies(req.event_type)]
        flags = ["SIMULATION_ONLY", "SCENARIO_DERIVED_NOT_BASELINE"]
        if req.event_type == "NEW_HOTSPOT":
            flags.append("HOTSPOT_STORED_NOT_PROPAGATED_M1_M3_MISSING")
        rev = ScenarioRevision(
            scenario_id=scenario_id, revision_id=rid, generated_at=inputs.as_of,
            provenance=Provenance(source="app.modules.scenarios.store",
                                  inputs=[base.revision.revision_id, f"event:{event_id}"]),
            data_classification=DataClassification.SIMULATED, quality_flags=flags, model_version=MODEL_VERSION,
            config_version=rec.fcfg.version(), previous_revision_id=base.revision.revision_id,
            triggering_event_id=event_id, affected_dependencies=deps, recalculated_outputs=recalculated,
            unsupported_outputs=unsupported, sequence=seq, as_of=inputs.as_of,
            carried_over_outputs=sorted(set(outputs) - set(recalculated)),
            mission_effects=[a["effect"] for a in actions])
        return Prepared(scenario_id, base.revision.revision_id, RevisionRecord(rev, inputs, outputs, event),
                        actions, versions)

    def _mission_affected(self, payload, sim: MissionSimulator) -> bool:
        p, m = payload, sim.mission
        if isinstance(p, (ev.WindVectorChange, ev.SustainedWindChange, ev.GustChange)):
            pts = [(s.start.lon, s.start.lat) for s in m.route.segments] + [(m.route.segments[-1].end.lon,
                                                                            m.route.segments[-1].end.lat)]
            return region_hits(p.region_bbox, [MultiPoint(pts)])
        if isinstance(p, (ev.DepotAvailabilityChange, ev.DepotOperationalLimitChange, ev.DepotWindLimitChange)):
            return p.depot_id == m.depot_id
        if isinstance(p, ev.BatteryStateChange):
            return p.depot_id == m.depot_id if p.depot_id else p.mission_id == m.mission_id
        if isinstance(p, ev.IncidentFootprintChange):
            return p.incident_id == m.incident_id
        return False

    def _mission_actions(self, rec: ScenarioRecord, event: ScenarioEvent, payload, ctx: EvalContext,
                         host: MissionHost) -> tuple[list[dict], dict]:
        actions, versions = [], {}
        rid = ctx.revision_id
        for mid in sorted(rec.missions):
            sim = host.get(mid)
            if sim is None or not self._mission_affected(payload, sim):
                continue
            versions[mid] = _version(sim)
            mctx = rec.missions[mid]
            depot = ctx.depots[sim.mission.depot_id]
            base_eff = {"mission_id": mid, "state_before": sim.state.value, "event_id": event.event_id}
            if sim.state in TERMINAL:
                actions.append({"mission_id": mid, "kind": "none",
                                "effect": {**base_eff, "action": "NONE", "reason": "MISSION_TERMINAL"}})
                continue
            in_flight = sim.state in ACTIVE or sim.state == MissionState.PAUSED
            mbat = ctx.inputs.mission_battery.get(mid)
            if not in_flight:      # ground state: launch gate on the same route
                if isinstance(payload, ev.IncidentFootprintChange):
                    actions.append({"mission_id": mid, "kind": "command", "command": "require_replan",
                                    "reason": "INCIDENT_FOOTPRINT_CHANGED",
                                    "effect": {**base_eff, "action": "REPLAN_REQUIRED",
                                               "reason": "INCIDENT_FOOTPRINT_CHANGED_ROUTE_PLANNED_ON_OLD_FOOTPRINT"}})
                    continue
                ov = SimulationOverrides(battery_pct=mbat["battery_pct"]) if mbat else None
                route = sim.mission.route.model_copy(update={"revision_id": rid, "scenario_id": ctx.scenario_id})
                f = evaluate_route(route, depot, ctx.weather, ctx.inputs.as_of, mctx["fcfg"], ov)
                f = f.model_copy(update={"route": sim.mission.route})
                new = rebind_planned(sim, f, depot, mctx["fcfg"].energy_model, rid)
                actions.append({"mission_id": mid, "kind": "replace", "sim": new,
                                "effect": {**base_eff, "action": "LAUNCH_GATE_REEVALUATED",
                                           "status": f.status.value, "simulated_launch_decision": f.decision.value,
                                           "launch_blocked": f.status.value != "SIMULATION_FEASIBLE",
                                           "reason_codes": f.reason_codes}})
                continue
            if isinstance(payload, ev.DepotAvailabilityChange) or (
                    isinstance(payload, ev.BatteryStateChange) and payload.depot_id is not None):
                actions.append({"mission_id": mid, "kind": "none",
                                "effect": {**base_eff, "action": "NONE",
                                           "reason": "NOT_APPLICABLE_IN_FLIGHT_GROUND_STATE_ONLY"}})
                continue
            st = in_flight_state(sim, mbat["battery_pct"] if mbat else None)
            target = None
            if isinstance(payload, ev.IncidentFootprintChange):
                target = sim.lm.to_metric(shape(payload.geometry))
            result, opt = replan(sim, st, depot=depot, weather=ctx.weather, as_of=ctx.inputs.as_of,
                                 fcfg=mctx["fcfg"], scenario_id=ctx.scenario_id, revision_id=rid,
                                 event_id=event.event_id, target_metric=target)
            act = {"mission_id": mid, "kind": "replan", "was_paused": sim.state == MissionState.PAUSED}
            if opt is not None:
                succ = build_successor(sim, opt.route, opt.feasibility, battery_pct=st.battery_pct,
                                       energy_remaining_wh=st.energy_remaining_wh, depot=depot,
                                       target_metric=target if target is not None else sim.coverage.target,
                                       covered_metric=st.covered, start_time=st.sim_time,
                                       scenario_id=ctx.scenario_id, revision_id=rid, event_id=event.event_id,
                                       option=opt.kind, partial=opt.kind == "REDUCE_REMAINING_COVERAGE",
                                       planned_covered_area_m2=opt.covered_total.area)
                result = result.model_copy(update={"successor_mission_id": succ.mission.mission_id,
                                                   "parent_state_after": MissionState.REPLAN_REQUIRED})
                act.update(successor=succ, command="require_replan", reason=f"SCENARIO_EVENT:{event.event_id}")
            elif result.outcome == "NO_MODELED_RETURN_FEASIBLE":
                result = result.model_copy(update={"parent_state_after": MissionState.SIMULATED_MISSION_FAILURE})
                act.update(command="declare_failure", reason="NO_MODELED_RETURN_FEASIBLE")
            else:
                result = result.model_copy(update={"parent_state_after": MissionState.REPLAN_REQUIRED})
                act.update(command="require_replan", reason="REPLAN_UNDETERMINED")
            act["effect"] = {**base_eff, "action": "REPLANNED", "outcome": result.outcome,
                             "replanning": result.model_dump(mode="json")}
            actions.append(act)
        return actions, versions

    # ------------------------------------------------------------------ publish
    def publish(self, prepared: Prepared, host: Optional[MissionHost] = None,
                rec: Optional[ScenarioRecord] = None) -> RevisionRecord:
        rec = rec or self.get(prepared.scenario_id)
        with rec.lock:
            cur = rec.current.revision.revision_id
            if cur != prepared.base_revision_id:
                raise ScenarioError(409, "STALE_REVISION", "a newer revision was published after this computation",
                                    {"computed_on": prepared.base_revision_id, "current": cur})
            if host is not None:
                for mid, ver in prepared.mission_versions.items():
                    sim = host.get(mid)
                    if sim is None or _version(sim) != ver:
                        raise ScenarioError(409, "STALE_MISSION_STATE",
                                            "a mission changed after this computation", {"mission_id": mid})
            # publish: the revision becomes current and the event is recorded in one step
            rec.revisions.append(prepared.record)
            rec.scenario.events.append(prepared.record.event)
            if host is not None:
                self._apply_actions(rec, prepared, host)
        return prepared.record

    def _apply_actions(self, rec: ScenarioRecord, prepared: Prepared, host: MissionHost):
        for a in prepared.mission_actions:
            mid = a["mission_id"]
            if a["kind"] == "replace":
                host.replace(mid, a["sim"])
            elif a["kind"] == "command":
                host.get(mid).command(a["command"], a["reason"])
            elif a["kind"] == "replan":
                parent = host.get(mid)
                succ = a.get("successor")
                if succ is not None:          # successor first, so parent subscribers learn its id before "end"
                    host.add(succ, mid)
                    succ.command("start")
                    if a["was_paused"]:
                        succ.command("pause")
                    sid = succ.mission.mission_id
                    rec.missions[sid] = dict(rec.missions[mid])
                    rec.known_missions.add(sid)
                parent.command(a["command"], a["reason"])

    def inject(self, scenario_id: str, req: ev.EventRequest, host: Optional[MissionHost] = None) -> RevisionRecord:
        rec = self.get(scenario_id)
        with rec.lock:
            r = self.publish(self.prepare(scenario_id, req, host), host)
            self._notify(scenario_id, r)
            return r

    # ------------------------------------------------------------------ consumers (M22)
    def _consumer_ids(self) -> Optional[dict[str, set[str]]]:
        if not self.consumers:
            return None
        merged: dict[str, set[str]] = {}
        for _, c in sorted(self.consumers.items()):
            for k, v in c.entity_ids().items():
                merged.setdefault(k, set()).update(v)
        return merged

    def _notify(self, scenario_id: str, r: RevisionRecord) -> None:
        """Live injections only (replay and import publish directly and notify nobody). A consumer failure
        never undoes the published revision; it is reported."""
        reports = []
        for name, c in sorted(self.consumers.items()):
            try:
                out = c.on_published(self, scenario_id, r)
            except Exception as exc:
                out = {"consumer": name, "status": "FAILED", "error": f"{type(exc).__name__}: {exc}"}
            if out is not None:
                reports.append(out)
        self.consumer_results[r.revision.revision_id] = reports

    def attach_mission(self, scenario_id: str, sim: MissionSimulator, fcfg: FeasibilityConfig):
        rec = self.get(scenario_id)
        with rec.lock:
            rec.missions[sim.mission.mission_id] = {"incident_id": sim.mission.incident_id,
                                                    "depot_id": sim.mission.depot_id, "fcfg": fcfg}
            rec.known_missions.add(sim.mission.mission_id)

    # ------------------------------------------------------------------ replay
    def replay(self, scenario_id: str) -> dict:
        """Recompute every revision from the baseline and the recorded events (mission effects
        depend on simulation timing and are reported, not re-executed)."""
        rec = self.get(scenario_id)
        with rec.lock:
            events = list(rec.scenario.events)
            tmp = self._new_record(scenario_id, rec.targets, rec.scenario.seed, rec.fcfg, rec.ccfg,
                                   rec.target_inputs)
            tmp.known_missions = set(rec.known_missions)
            for e in events:
                self.publish(self.prepare(scenario_id, _event_request(e), None, tmp), None, tmp)
            a = [_fingerprint(r) for r in rec.revisions]
            b = [_fingerprint(r) for r in tmp.revisions]
        mismatch = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None)
        if mismatch is None and len(a) != len(b):
            mismatch = min(len(a), len(b))
        return {"scenario_id": scenario_id, "revisions": len(a), "equivalent": mismatch is None,
                "first_mismatch_revision": None if mismatch is None else rec.revisions[mismatch].revision.revision_id}


EXPORT_FORMAT = "oew-scenario/1"


def _event_request(e: ScenarioEvent) -> ev.EventRequest:
    return ev.EventRequest(event_type=e.event_type, payload=e.payload, event_id=e.event_id,
                           effective_at=e.effective_at, provenance=e.provenance.detail.get("supplied_by"))


def export_scenario(store: "ScenarioStore", scenario_id: str) -> dict:
    """Self-contained, deterministic document: definition + ordered events + a hash per revision.
    Simulation state of attached missions, telemetry and the failure log are not saved."""
    rec = store.get(scenario_id)
    with rec.lock:
        return {
            "format": EXPORT_FORMAT, "model_version": MODEL_VERSION, "scenario_id": scenario_id,
            "baseline_manifest_sha256": store.manifest_sha256, "baseline_as_of": store.as_of.isoformat(),
            "seed": rec.scenario.seed,
            "targets": [{
                "incident_id": i,
                "depot_id": d,
                **{k: deepcopy(v) for k, v in rec.target_inputs.get(i, {}).items() if k != "event_id"},
            } for i, d in rec.targets],
            "feasibility_config": rec.fcfg.model_dump(mode="json"),
            "coverage_config": rec.ccfg.model_dump(mode="json") if rec.ccfg is not None else None,
            "known_missions": sorted(rec.known_missions),
            "events": [_event_request(e).model_dump(mode="json", exclude_none=True) for e in rec.scenario.events],
            "revisions": [{"revision_id": r.revision.revision_id, "sha256": _fingerprint_sha(r),
                           "mission_effects": r.revision.mission_effects} for r in rec.revisions],
            "data_classification": "SYNTHETIC",
            "not_saved": ["simulation state of attached missions", "telemetry", "failed recalculation log"],
        }


def import_scenario(store: "ScenarioStore", doc: dict, source: Optional[dict] = None) -> ScenarioRecord:
    """Rebuild a saved scenario by replaying its events on the baseline, then check every
    revision hash against the document. All-or-nothing: nothing is registered on any error."""
    if not isinstance(doc, dict) or doc.get("format") != EXPORT_FORMAT:
        raise ScenarioError(422, "SCENARIO_FILE_INVALID", f"expected format {EXPORT_FORMAT!r}",
                            {"format": doc.get("format") if isinstance(doc, dict) else None})
    sid = doc.get("scenario_id")
    if not isinstance(sid, str) or not sid:
        raise ScenarioError(422, "SCENARIO_FILE_INVALID", "scenario_id missing")
    if doc.get("baseline_manifest_sha256") != store.manifest_sha256:
        raise ScenarioError(409, "BASELINE_MISMATCH", "the saved scenario was built on a different baseline",
                            {"saved": doc.get("baseline_manifest_sha256"), "current": store.manifest_sha256})
    try:
        target_rows = doc.get("targets", [])
        targets = [(t["incident_id"], t["depot_id"]) for t in target_rows]
        target_inputs: dict[str, dict[str, Any]] = {}
        for target in target_rows:
            traceability_keys = ("geometry", "data_classification", "provenance")
            present = [key in target for key in traceability_keys]
            if any(present) and not all(present):
                raise ScenarioError(
                    422,
                    "TARGET_TRACEABILITY_REQUIRED",
                    "geometry, data_classification and provenance must be supplied together",
                    {"incident_id": target.get("incident_id")},
                )
            if not any(present):
                continue
            supplied = {
                key: target[key]
                for key in traceability_keys
            }
            previous = target_inputs.get(target["incident_id"])
            if previous is not None and previous != supplied:
                raise ScenarioError(
                    422,
                    "TARGET_TRACEABILITY_CONFLICT",
                    "duplicate targets for one incident must use identical traceability",
                    {"incident_id": target["incident_id"]},
                )
            target_inputs[target["incident_id"]] = supplied
        fcfg = FeasibilityConfig(**doc["feasibility_config"])
        ccfg = CoverageConfig(**doc["coverage_config"]) if doc.get("coverage_config") is not None else None
        events = [ev.EventRequest(**e) for e in doc.get("events", [])]
        saved = [(r["revision_id"], r["sha256"]) for r in doc["revisions"]]
        effects = {r["revision_id"]: r.get("mission_effects", []) for r in doc["revisions"]}
        seed = int(doc.get("seed", 0))
    except ScenarioError:
        raise
    except Exception as exc:
        raise ScenarioError(422, "SCENARIO_FILE_INVALID", f"{type(exc).__name__}: {exc}")
    if sid == "baseline":
        raise ScenarioError(422, "SCENARIO_ID_RESERVED", "'baseline' is reserved for the read-only baseline")
    normalized_inputs = store._validate_target_inputs(targets, target_inputs)
    for _, dep in targets:
        if dep not in store.depots:
            raise ScenarioError(404, "DEPOT_NOT_FOUND", f"unknown depot {dep}")
    if sid in store.scenarios:
        raise ScenarioError(409, "SCENARIO_EXISTS", f"scenario {sid} already exists")
    tmp = store._new_record(sid, sorted(set(targets)), seed, fcfg, ccfg, normalized_inputs)
    tmp.known_missions = set(doc.get("known_missions", []))
    for e in events:
        store.publish(store.prepare(sid, e, None, tmp), None, tmp)
    rebuilt = [(r.revision.revision_id, _fingerprint_sha(r)) for r in tmp.revisions]
    if rebuilt != saved:
        first = next((i for i, (x, y) in enumerate(zip(rebuilt, saved)) if x != y), min(len(rebuilt), len(saved)))
        raise ScenarioError(409, "SCENARIO_REPLAY_MISMATCH",
                            "replaying the saved events did not reproduce the saved revisions",
                            {"first_mismatch_index": first, "saved_revisions": len(saved),
                             "rebuilt_revisions": len(rebuilt)})
    # restore the recorded (not re-executed) mission effects; they are outside the revision hash
    tmp.revisions = [RevisionRecord(r.revision.model_copy(update={"mission_effects": effects.get(
        r.revision.revision_id, [])}), r.inputs, r.outputs, r.event) for r in tmp.revisions]
    tmp.origin = {"loaded_from": source or {"kind": "document"}, "verified_revisions": len(rebuilt),
                  "mission_state_restored": False,
                  "note": "events replayed on the baseline; every revision hash matched the saved document"}
    with store._lock:
        if sid in store.scenarios:
            raise ScenarioError(409, "SCENARIO_EXISTS", f"scenario {sid} already exists")
        store.scenarios[sid] = tmp
    return tmp


def _fingerprint_sha(r: RevisionRecord) -> str:
    return hashlib.sha256(_fingerprint(r).encode("utf-8")).hexdigest()


def _fingerprint(r: RevisionRecord) -> str:
    return json.dumps({"revision": r.revision.model_dump(mode="json", exclude={"mission_effects"}),
                       "inputs": hash_dump(r.inputs), "outputs": r.outputs,
                       "event": r.event.model_dump(mode="json") if r.event else None}, sort_keys=True)
