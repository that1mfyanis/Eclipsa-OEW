"""M11 scenario endpoints (simulation only). Scenarios never modify the baseline."""

from __future__ import annotations

import asyncio
from functools import lru_cache
from typing import Any, Literal, Optional

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.core.contracts import CoverageResult, SIMULATION_DISCLAIMER, Scenario, ScenarioEvent, ScenarioRevision
from app.modules.coverage.config import CoverageConfig
from app.modules.coverage.planner import CoveragePlanningError, plan_coverage
from app.modules.feasibility.config import FeasibilityConfig
from app.modules.scenarios import graph
from app.modules.scenarios.diff import revision_diff
from app.modules.scenarios.events import EventRequest
from app.modules.scenarios.inputs import incident_geometry
from app.modules.scenarios import extensions, persistence
from app.modules.scenarios.store import ScenarioError, ScenarioStore, export_scenario, import_scenario
from app.modules.simulation.config import SimulationConfig
from app.modules.simulation.engine import MissionSimulator, SimulationError
from app.modules.simulation.factory import build_simulation

from . import missions
from .errors import ApiError
from .state import get_state

router = APIRouter(prefix="/api/v1/scenarios", tags=["scenarios (simulation only)"])


@lru_cache(maxsize=1)
def get_store() -> ScenarioStore:
    st = get_state()
    store = ScenarioStore(st.depots, st.weather, st.incidents, st.baseline.as_of, st.baseline.manifest_sha256)
    extensions.attach(store)       # consumers outside M8-M10 (M22 medical response) attach themselves here
    return store


class RegistryHost:
    """MissionHost over the M10 session registry (keeps WebSocket subscribers informed)."""

    def get(self, mission_id: str) -> Optional[MissionSimulator]:
        s = missions.REGISTRY.get(mission_id)
        return s.sim if s else None

    def replace(self, mission_id: str, sim: MissionSimulator) -> None:
        sess = missions.REGISTRY[mission_id]
        if sess._publish in sess.sim.listeners:
            sess.sim.listeners.remove(sess._publish)
        sim.listeners.append(sess._publish)
        sess.sim = sim
        sess._publish("revision", {"run": sim.run, "scenario_id": sim.mission.scenario_id,
                                   "revision_id": sim.mission.revision_id})
        sess._publish("telemetry", sim.history[-1])

    def add(self, sim: MissionSimulator, parent_id: Optional[str]) -> None:
        sess = missions.MissionSession(sim)
        missions.REGISTRY[sim.mission.mission_id] = sess
        if parent_id is not None:
            parent = missions.REGISTRY.get(parent_id)
            if parent is not None:
                sess.speed = parent.speed          # the successor keeps the live playback speed
                parent._publish("successor", {"mission_id": sim.mission.mission_id})
                if parent.runner_active():
                    parent.cancel_runner()
                    sess.runner = asyncio.get_running_loop().create_task(missions._run_realtime(sess))


HOST = RegistryHost()


def _err(exc: ScenarioError, rec=None):
    rev = rec.current.revision.revision_id if rec is not None and rec.revisions else None
    return ApiError(exc.status, exc.code, exc.message, exc.details, revision=rev)


class Target(BaseModel):
    model_config = ConfigDict(extra="forbid")
    incident_id: str
    depot_id: str
    incident_geometry: Optional[dict[str, Any]] = None
    data_classification: Optional[Literal["OBSERVED", "ESTIMATED", "SYNTHETIC"]] = None
    provenance: Optional[str] = Field(default=None, min_length=1, max_length=240)


class CreateScenarioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: str = Field(pattern=r"^[A-Za-z0-9_.\-]{1,64}$")
    targets: list[Target] = Field(default_factory=list)
    seed: int = 0
    feasibility_config: Optional[FeasibilityConfig] = None
    coverage_config: Optional[CoverageConfig] = None
    events: list[EventRequest] = Field(default_factory=list)


class ScenarioView(BaseModel):
    scenario: Scenario
    targets: list[Target]
    current_revision: ScenarioRevision
    outputs: dict[str, dict]
    missions: list[str]
    failed_recalculations: list[dict]
    origin: Optional[dict] = None
    disclaimer: str = SIMULATION_DISCLAIMER


class InjectResponse(BaseModel):
    revision: ScenarioRevision
    event: ScenarioEvent
    recalculated: dict[str, dict]
    # additive: reports of attached consumers (M22 replanning of linked medical-response assessments)
    consumers: Optional[list[dict]] = None
    disclaimer: str = SIMULATION_DISCLAIMER


class SaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    overwrite: bool = False


class ScenarioMissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    incident_id: str
    depot_id: str
    expected_revision_id: Optional[str] = None
    simulation: Optional[SimulationConfig] = None
    coverage_config: Optional[CoverageConfig] = None
    feasibility_config: Optional[FeasibilityConfig] = None


class ScenarioPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    incident_id: str
    depot_id: str
    expected_revision_id: Optional[str] = None
    coverage_config: Optional[CoverageConfig] = None
    feasibility_config: Optional[FeasibilityConfig] = None


def _view(rec) -> ScenarioView:
    cur = rec.current
    targets = []
    for incident_id, depot_id in rec.targets:
        supplied = rec.target_inputs.get(incident_id)
        targets.append(Target(
            incident_id=incident_id,
            depot_id=depot_id,
            incident_geometry=supplied and supplied.get("geometry"),
            data_classification=supplied and supplied.get("data_classification"),
            provenance=supplied and supplied.get("provenance"),
        ))
    return ScenarioView(scenario=rec.scenario, targets=targets,
                        current_revision=cur.revision, outputs=cur.outputs, missions=sorted(rec.missions),
                        failed_recalculations=rec.failures, origin=rec.origin)


def _rec(scenario_id: str):
    try:
        return get_store().get(scenario_id)
    except ScenarioError as exc:
        raise _err(exc)


@router.get("/dependency-graph")
async def dependency_graph():
    return graph.describe()


@router.get("/compare")
async def compare(left: str, right: str):
    a, b = _rec(left), _rec(right)
    out = []
    for k in sorted(set(a.current.outputs) | set(b.current.outputs)):
        x, y = a.current.outputs.get(k), b.current.outputs.get(k)
        pick = lambda o: None if o is None else {f: o.get(f) for f in ("status", "decision", "coverage_fraction",
                                                                          "total_duration_s", "reason_codes")}
        out.append({"key": k, "left": pick(x), "right": pick(y),
                    "changed": pick(x) != pick(y)})
    return {"left": {"scenario_id": left, "revision_id": a.current.revision.revision_id},
            "right": {"scenario_id": right, "revision_id": b.current.revision.revision_id},
            "comparison": out, "method": "field-by-field comparison of current-revision outputs; no scores",
            "disclaimer": SIMULATION_DISCLAIMER}


def _perr(exc: persistence.PersistenceError):
    return ApiError(exc.status, exc.code, exc.message, exc.details)


@router.get("/saved", response_model=list[dict])
async def saved_scenarios():
    """Scenario files in the save directory ($OEW_SCENARIO_DIR, default data/scenarios)."""
    return persistence.list_saved()


@router.post("/saved/{scenario_id}/load", response_model=ScenarioView)
async def load_saved(scenario_id: str):
    """Load ``<dir>/<scenario_id>.json``: replay its events on the baseline and verify every revision hash."""
    try:
        doc, sha = persistence.read(scenario_id)
    except persistence.PersistenceError as exc:
        raise _perr(exc)
    if doc.get("scenario_id") != scenario_id:
        raise ApiError(422, "SCENARIO_FILE_INVALID", "file name and scenario_id differ",
                       {"file": f"{scenario_id}.json", "scenario_id": doc.get("scenario_id")})
    try:
        rec = import_scenario(get_store(), doc, {"kind": "file", "file": f"{scenario_id}.json", "sha256": sha})
    except ScenarioError as exc:
        raise _err(exc)
    return _view(rec)


@router.post("/import", response_model=ScenarioView)
async def import_document(doc: dict[str, Any]):
    """Load a document produced by ``GET /{scenario_id}/export`` (same verification as a file load)."""
    try:
        rec = import_scenario(get_store(), doc, {"kind": "request_body"})
    except ScenarioError as exc:
        raise _err(exc)
    return _view(rec)


@router.post("", response_model=ScenarioView)
async def create(req: CreateScenarioRequest):
    store = get_store()
    target_inputs: dict[str, dict[str, Any]] = {}
    incomplete: list[str] = []
    conflicts: list[str] = []
    for target in req.targets:
        values = (target.incident_geometry, target.data_classification, target.provenance)
        if any(value is not None for value in values) and not all(value is not None for value in values):
            incomplete.append(target.incident_id)
            continue
        if target.incident_geometry is None:
            continue
        supplied = {
            "geometry": target.incident_geometry,
            "data_classification": target.data_classification,
            "provenance": target.provenance,
        }
        previous = target_inputs.get(target.incident_id)
        if previous is not None and previous != supplied:
            conflicts.append(target.incident_id)
            continue
        target_inputs[target.incident_id] = supplied
    if incomplete:
        raise ApiError(422, "TARGET_TRACEABILITY_REQUIRED",
                       "incident_geometry, data_classification and provenance must be supplied together",
                       {"incident_ids": sorted(set(incomplete))})
    if conflicts:
        raise ApiError(422, "TARGET_TRACEABILITY_CONFLICT",
                       "duplicate targets for one incident must use identical traceability",
                       {"incident_ids": sorted(set(conflicts))})
    try:
        rec = store.create(req.scenario_id, [(t.incident_id, t.depot_id) for t in req.targets], req.seed,
                           req.feasibility_config, req.coverage_config, target_inputs)
    except ScenarioError as exc:
        raise _err(exc)
    try:
        for e in req.events:
            store.inject(req.scenario_id, e, HOST)
    except ScenarioError as exc:       # creation is all-or-nothing
        store.scenarios.pop(req.scenario_id, None)
        raise _err(exc)
    return _view(rec)


@router.get("", response_model=list[dict])
async def list_scenarios():
    return [{"scenario_id": k, "current_revision_id": r.current.revision.revision_id,
             "events": len(r.scenario.events), "missions": len(r.missions)}
            for k, r in sorted(get_store().scenarios.items())]


@router.get("/{scenario_id}", response_model=ScenarioView)
async def get_scenario(scenario_id: str):
    return _view(_rec(scenario_id))


@router.get("/{scenario_id}/revisions", response_model=list[ScenarioRevision])
async def revisions(scenario_id: str):
    return [r.revision for r in _rec(scenario_id).revisions]


@router.get("/{scenario_id}/revisions/{revision_id}")
async def revision(scenario_id: str, revision_id: str):
    rec = _rec(scenario_id)
    r = _find_revision(rec, revision_id)
    return {"revision": r.revision.model_dump(mode="json"), "inputs": r.inputs.model_dump(mode="json"),
            "outputs": r.outputs, "event": r.event.model_dump(mode="json") if r.event else None,
            "current": r is rec.current}


def _find_revision(rec, revision_id: str):
    for r in rec.revisions:
        if r.revision.revision_id == revision_id:
            return r
    raise ApiError(404, "REVISION_NOT_FOUND", f"unknown revision {revision_id}",
                   revision=rec.current.revision.revision_id)


@router.get("/{scenario_id}/diff")
async def diff(scenario_id: str, before: Optional[str] = None, after: Optional[str] = None):
    """Before/after comparison of two revisions of one scenario. Defaults: ``after`` = current
    revision, ``before`` = the revision ``after`` was derived from."""
    rec = _rec(scenario_id)
    with rec.lock:
        b = _find_revision(rec, after) if after else rec.current
        if before is None:
            prev = b.revision.previous_revision_id
            if prev is None:
                raise ApiError(422, "NO_PREVIOUS_REVISION", f"{b.revision.revision_id} has no previous revision; "
                               "give 'before' explicitly", revision=rec.current.revision.revision_id)
            before = prev
        a = _find_revision(rec, before)
        lo, hi = sorted((a.revision.sequence, b.revision.sequence))
        between = [{"event_id": e.event_id, "sequence": e.sequence, "event_type": e.event_type,
                    "effective_at": e.effective_at.isoformat(), "revision_id": e.revision_id}
                   for e in rec.scenario.events if lo < e.sequence <= hi]
        out = revision_diff(scenario_id, a, b, between)
    return {**out, "current_revision_id": rec.current.revision.revision_id, "disclaimer": SIMULATION_DISCLAIMER}


@router.post("/{scenario_id}/events", response_model=InjectResponse)
async def inject(scenario_id: str, req: EventRequest):
    rec = _rec(scenario_id)
    try:
        r = get_store().inject(scenario_id, req, HOST)
    except ScenarioError as exc:
        raise _err(exc, rec)
    return InjectResponse(revision=r.revision, event=r.event,
                          recalculated={k: r.outputs[k] for k in r.revision.recalculated_outputs},
                          consumers=get_store().consumer_results.get(r.revision.revision_id) or None)


@router.get("/{scenario_id}/export")
async def export(scenario_id: str):
    """Deterministic JSON document of the scenario (definition, ordered events, revision hashes)."""
    _rec(scenario_id)
    return export_scenario(get_store(), scenario_id)


@router.post("/{scenario_id}/save")
async def save(scenario_id: str, req: Optional[SaveRequest] = None):
    """Write the export document to ``<dir>/<scenario_id>.json`` (refuses to overwrite unless asked)."""
    _rec(scenario_id)
    doc = export_scenario(get_store(), scenario_id)
    try:
        info = persistence.save(doc, overwrite=(req or SaveRequest()).overwrite)
    except persistence.PersistenceError as exc:
        raise _perr(exc)
    return {"scenario_id": scenario_id, "revisions": len(doc["revisions"]), "events": len(doc["events"]), **info,
            "not_saved": doc["not_saved"]}


@router.post("/{scenario_id}/replay")
async def replay(scenario_id: str):
    _rec(scenario_id)
    return get_store().replay(scenario_id)


@router.get("/{scenario_id}/hotspots")
async def hotspots(scenario_id: str):
    rec = _rec(scenario_id)
    return {"scenario_id": scenario_id, "revision_id": rec.current.revision.revision_id,
            "hotspots": rec.current.inputs.hotspots, "data_classification": "SYNTHETIC",
            "quality_flags": ["SYNTHETIC_SCENARIO_HOTSPOTS", "NOT_PROPAGATED_M1_M3_MISSING"]}


@router.post("/{scenario_id}/coverage-plan", response_model=CoverageResult)
async def scenario_coverage_plan(scenario_id: str, req: ScenarioPlanRequest):
    """Full M9 plan under the scenario's current immutable input revision."""
    store = get_store()
    rec = _rec(scenario_id)
    if (req.incident_id, req.depot_id) not in rec.targets:
        raise ApiError(422, "TARGET_NOT_IN_SCENARIO", "incident/depot pair is not a scenario target",
                       {"incident_id": req.incident_id, "depot_id": req.depot_id},
                       revision=rec.current.revision.revision_id)
    with rec.lock:
        cur = rec.current
        rid = cur.revision.revision_id
        if req.expected_revision_id is not None and req.expected_revision_id != rid:
            raise ApiError(409, "STALE_REVISION", "expected revision is not the current revision",
                           {"expected": req.expected_revision_id, "current": rid}, revision=rid)
        ctx = store.context(rec, cur.inputs, rid)
        geom = incident_geometry(req.incident_id, store.incidents, cur.inputs)
        if geom is None:
            raise ApiError(404, "INCIDENT_NOT_FOUND", f"unknown incident {req.incident_id}", revision=rid)
        try:
            return plan_coverage(
                geom, req.incident_id, ctx.depots[req.depot_id], ctx.weather, cur.inputs.as_of,
                req.coverage_config or rec.ccfg, req.feasibility_config or rec.fcfg,
                None, None, scenario_id, rid,
            )
        except CoveragePlanningError as exc:
            raise ApiError(422, "COVERAGE_PLANNING_FAILED", str(exc), exc.details, revision=rid)


@router.post("/{scenario_id}/missions", response_model=missions.MissionView)
async def create_mission(scenario_id: str, req: ScenarioMissionRequest):
    store = get_store()
    rec = _rec(scenario_id)
    if req.simulation is not None and req.simulation.allow_non_feasible:
        raise ApiError(422, "ALLOW_NON_FEASIBLE_NOT_PERMITTED_IN_SCENARIOS",
                       "scenario missions always respect the simulated launch gate")
    if req.depot_id not in store.depots:
        raise ApiError(404, "DEPOT_NOT_FOUND", f"unknown depot {req.depot_id}")
    if (req.incident_id, req.depot_id) not in rec.targets:
        raise ApiError(422, "TARGET_NOT_IN_SCENARIO", "incident/depot pair is not a scenario target",
                       {"incident_id": req.incident_id, "depot_id": req.depot_id},
                       revision=rec.current.revision.revision_id)
    with rec.lock:
        cur = rec.current
        rid = cur.revision.revision_id
        if req.expected_revision_id is not None and req.expected_revision_id != rid:
            raise ApiError(409, "STALE_REVISION", "expected revision is not the current revision",
                           {"expected": req.expected_revision_id, "current": rid}, revision=rid)
        ctx = store.context(rec, cur.inputs, rid)
        geom = incident_geometry(req.incident_id, store.incidents, cur.inputs)
        if geom is None:
            raise ApiError(404, "INCIDENT_NOT_FOUND", f"unknown incident {req.incident_id}", revision=rid)
        fcfg = req.feasibility_config or rec.fcfg
        depot = ctx.depots[req.depot_id]
        try:
            cov = plan_coverage(geom, req.incident_id, depot, ctx.weather, cur.inputs.as_of,
                                req.coverage_config or rec.ccfg, fcfg, None, None, scenario_id, rid)
            sim = build_simulation(cov, geom, depot, None, fcfg, req.simulation)
        except CoveragePlanningError as exc:
            raise ApiError(422, "COVERAGE_PLANNING_FAILED", str(exc), exc.details, revision=rid)
        except SimulationError as exc:
            raise ApiError(422, exc.code, exc.message, exc.details, revision=rid)
        sess = missions.REGISTRY.get(sim.mission.mission_id)
        if sess is None:
            sess = missions.REGISTRY[sim.mission.mission_id] = missions.MissionSession(sim)
        store.attach_mission(scenario_id, sess.sim, fcfg)
    return missions._view(sess)
