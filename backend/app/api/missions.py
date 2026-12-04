"""M10 mission simulation endpoints + WebSocket telemetry (backend interface only).

Sessions live in process memory (no persistence is implemented; see docs/FINAL_REPORT.md). Handlers are
``async`` so they run on the event loop, serialising access to each simulator;
subscriber queues are fed with ``call_soon_threadsafe`` so publication is safe
from any thread.

WebSocket ``/api/v1/missions/{mission_id}/telemetry/ws?since=0[&scenario_id=&revision_id=]``

Server → client messages (JSON):
  ``{"type":"hello", mission_id, scenario_id, revision_id, run, state, data_classification, disclaimer}``
  ``{"type":"telemetry", "data": TelemetrySnapshot}``  (history from ``since``, then live)
  ``{"type":"restart", "run": n}``  (history restarts at sequence 0)
  ``{"type":"revision", run, scenario_id, revision_id}``  (M11 re-evaluated a planned mission: new run)
  ``{"type":"successor", mission_id}``  (M11 replanned an in-flight mission; follow the successor)
  ``{"type":"speed", "speed": x}``  (real-time pacing changed; results are unaffected)
  ``{"type":"end", "state": ...}`` then close 1000 once a terminal snapshot was sent
  ``{"type":"error", code, message}``; close 4404 unknown mission, 4409 scenario/revision mismatch
Client → server: ``{"type":"ping"}`` → ``{"type":"pong"}``;
  ``{"type":"set_speed", "speed": x}`` (0 < x <= 1e6 simulated seconds per wall second) → ``speed`` broadcast;
  anything else → error INVALID_MESSAGE (stays open).

Speed only paces the real-time runner against the wall clock. It is excluded from
``config_version`` and never changes telemetry, so it can change while a mission runs.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, WebSocket
from pydantic import BaseModel, ConfigDict, Field
from shapely.geometry import mapping

from app.core.contracts import (
    SIMULATION_DISCLAIMER, DataClassification, Mission, MissionState, SimulationOverrides, StateTransition,
    TelemetrySnapshot,
)
from app.modules.coverage.config import CoverageConfig
from app.modules.coverage.planner import CoveragePlanningError, plan_coverage
from app.modules.feasibility.config import FeasibilityConfig
from app.modules.simulation.config import SimulationConfig
from app.modules.simulation.engine import ACTIVE, TERMINAL, MissionSimulator, SimulationError
from app.modules.simulation.factory import build_simulation

from .errors import ApiError
from .feasibility import _depot
from .state import get_state
from .weather import resolve_weather

router = APIRouter(prefix="/api/v1/missions", tags=["missions (simulation only)"])


# ---------------------------------------------------------------------------- sessions
SUBSCRIBER_QUEUE_MAX = 1024   # messages waiting for one WebSocket client before it is declared too slow


@dataclass(eq=False)
class _Subscriber:
    """One WebSocket client. Its queue is bounded: when a client falls ``SUBSCRIBER_QUEUE_MAX``
    messages behind, further messages are dropped (never blocking the simulation), the queued
    ones are still delivered, then the socket is closed with code 1013 and ``resume_since`` so
    the client can reconnect and read the rest from the telemetry history (nothing is lost)."""
    loop: asyncio.AbstractEventLoop
    queue: asyncio.Queue
    overflowed: bool = False

    def offer(self, msg: dict):
        """Runs on the subscriber's own event loop (scheduled with ``call_soon_threadsafe``)."""
        if self.overflowed:
            return
        try:
            self.queue.put_nowait(msg)
        except asyncio.QueueFull:
            self.overflowed = True


@dataclass(eq=False)
class MissionSession:
    sim: MissionSimulator
    subscribers: set = field(default_factory=set)
    runner: Optional[asyncio.Task] = None
    speed: Optional[float] = None                   # live pacing override (None: the mission's configured speed)
    speed_log: list = field(default_factory=list)   # [{"speed", "at_step", "at_elapsed_s"}]
    wake: asyncio.Event = field(default_factory=asyncio.Event)

    def __post_init__(self):
        self.sim.listeners.append(self._publish)

    def _publish(self, kind: str, payload: Any):
        msg = ({"type": "telemetry", "data": payload.model_dump(mode="json")} if kind == "telemetry"
               else {"type": kind, **payload})
        for sub in list(self.subscribers):
            sub.loop.call_soon_threadsafe(sub.offer, msg)

    def pacing(self) -> SimulationConfig:
        cfg = self.sim.config
        return cfg if self.speed is None else cfg.model_copy(update={"speed": self.speed})

    def set_speed(self, speed: float):
        """Change real-time pacing only; the simulated trajectory and telemetry do not change."""
        if not (0 < speed <= MAX_SPEED):
            raise ApiError(422, "INVALID_SPEED", f"speed must be in (0, {MAX_SPEED:g}]", {"speed": speed})
        self.speed = float(speed)
        self.speed_log.append({"speed": self.speed, "at_step": self.sim.step_count,
                               "at_elapsed_s": self.sim.elapsed_s})
        self.wake.set()                      # an active runner recomputes its tick period at once
        self._publish("speed", {"speed": self.speed})

    def runner_active(self) -> bool:
        return self.runner is not None and not self.runner.done()

    def cancel_runner(self):
        if self.runner_active():
            self.runner.cancel()
        self.runner = None


REGISTRY: dict[str, MissionSession] = {}
MAX_SPEED = 1e6


def _session(mission_id: str) -> MissionSession:
    s = REGISTRY.get(mission_id)
    if s is None:
        raise ApiError(404, "MISSION_NOT_FOUND", f"unknown mission {mission_id}")
    return s


def _sim_call(fn, *args):
    try:
        return fn(*args)
    except SimulationError as exc:
        status = {"MISSION_NOT_SIMULATION_FEASIBLE": 409, "INVALID_TRANSITION": 409,
                  "SIMULATION_NOT_RUNNING": 409}.get(exc.code, 422)
        raise ApiError(status, exc.code, exc.message, exc.details)


async def _run_realtime(sess: MissionSession):
    """Pace fixed steps against the wall clock. Pacing never changes results; a speed
    change wakes the runner so the new tick period applies immediately."""
    while sess.sim.state in ACTIVE or sess.sim.state == MissionState.PAUSED:
        cfg = sess.pacing()
        sess.wake.clear()
        try:
            await asyncio.wait_for(sess.wake.wait(), cfg.tick_period_s)
            continue                         # pacing changed during the wait: no step, new period
        except asyncio.TimeoutError:
            pass
        if sess.sim.state in ACTIVE:
            sess.sim.step(cfg.steps_per_tick)


# ---------------------------------------------------------------------------- models
class CreateMissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    incident_id: Optional[str] = None
    incident_geometry: Optional[dict[str, Any]] = None
    depot_id: str
    overrides: Optional[SimulationOverrides] = None
    priority_geometry: Optional[dict[str, Any]] = None
    as_of: Optional[datetime] = None
    coverage_config: Optional[CoverageConfig] = None
    feasibility_config: Optional[FeasibilityConfig] = None
    simulation: Optional[SimulationConfig] = None
    weather_snapshot_id: Optional[str] = Field(default=None, description="Open-Meteo snapshot id; default: baseline grid")


class MissionView(BaseModel):
    mission: Mission
    state: MissionState
    run: int
    step: int
    elapsed_s: float
    latest: TelemetrySnapshot
    transitions: list[StateTransition]
    command_log: list[dict[str, Any]]
    realtime_runner_active: bool
    subscribers: int
    speed: float = Field(description="current real-time pacing (simulated s per wall s); never affects results")
    speed_log: list[dict[str, Any]] = Field(default_factory=list)
    disclaimer: str = SIMULATION_DISCLAIMER


class StartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    realtime: bool = False


class ReasonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: Optional[str] = Field(default=None, pattern=r"^[A-Z0-9_:\-]{1,64}$")


class SpeedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speed: float = Field(gt=0, le=MAX_SPEED, description="simulated seconds per wall second (pacing only)")


class StepRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    steps: int = Field(default=1, ge=1, le=100_000)


class ReplayResult(BaseModel):
    mission_id: str
    run: int
    commands: int
    snapshots: int
    equivalent: bool
    first_mismatch_sequence: Optional[int] = None


def _view(sess: MissionSession) -> MissionView:
    sim = sess.sim
    return MissionView(mission=sim.mission.model_copy(update={"state": sim.state}), state=sim.state, run=sim.run,
                       step=sim.step_count, elapsed_s=sim.elapsed_s, latest=sim.history[-1],
                       transitions=sim.transitions, command_log=sim.command_log,
                       realtime_runner_active=sess.runner_active(), subscribers=len(sess.subscribers),
                       speed=sess.pacing().speed, speed_log=sess.speed_log)


def _no_runner(sess: MissionSession):
    if sess.runner_active():
        raise ApiError(409, "REALTIME_RUNNER_ACTIVE", "a real-time runner is driving this mission")


# ---------------------------------------------------------------------------- endpoints
@router.post("", response_model=MissionView)
async def create_mission(req: CreateMissionRequest):
    st = get_state()
    if (req.incident_id is None) == (req.incident_geometry is None):
        raise ApiError(422, "INCIDENT_REQUIRED", "give exactly one of incident_id or incident_geometry")
    if req.incident_id is not None:
        feat = st.incidents.get(req.incident_id)
        if feat is None:
            raise ApiError(404, "INCIDENT_NOT_FOUND", f"unknown incident {req.incident_id}")
        geometry, incident_id = feat["geometry"], req.incident_id
    else:
        geometry, incident_id = req.incident_geometry, "REQUEST-GEOMETRY"
    depot = _depot(req.depot_id)
    try:
        cov = plan_coverage(geometry, incident_id, depot, resolve_weather(req.weather_snapshot_id),
                            req.as_of or st.baseline.as_of,
                            req.coverage_config, req.feasibility_config, req.overrides, req.priority_geometry,
                            revision_id=st.baseline.revision_id)
    except CoveragePlanningError as exc:
        raise ApiError(422, "COVERAGE_PLANNING_FAILED", str(exc), exc.details)
    sim = _sim_call(lambda: build_simulation(cov, geometry, depot, req.overrides, req.feasibility_config,
                                             req.simulation, priority_geometry=req.priority_geometry))
    sess = REGISTRY.get(sim.mission.mission_id)
    if sess is None:          # identical inputs -> identical mission id: return the existing session
        sess = REGISTRY[sim.mission.mission_id] = MissionSession(sim)
    return _view(sess)


@router.get("", response_model=list[dict])
async def list_missions():
    return [{"mission_id": k, "state": s.sim.state.value, "run": s.sim.run, "incident_id": s.sim.mission.incident_id,
             "depot_id": s.sim.mission.depot_id} for k, s in sorted(REGISTRY.items())]


@router.get("/{mission_id}", response_model=MissionView)
async def get_mission(mission_id: str):
    return _view(_session(mission_id))


@router.post("/{mission_id}/start", response_model=MissionView)
async def start(mission_id: str, req: Optional[StartRequest] = None):
    sess = _session(mission_id)
    _sim_call(sess.sim.command, "start")
    if req and req.realtime and sess.sim.state in ACTIVE:
        sess.runner = asyncio.get_running_loop().create_task(_run_realtime(sess))
    return _view(sess)


def _command(name: str):
    async def handler(mission_id: str, req: Optional[ReasonRequest] = None):
        sess = _session(mission_id)
        if name == "restart":
            sess.cancel_runner()
        _sim_call(sess.sim.command, name, req.reason if req else None)
        if name in ("abort", "require_replan"):
            sess.cancel_runner()
        return _view(sess)
    handler.__name__ = name
    return handler


for _name, _path in (("pause", "pause"), ("resume", "resume"), ("abort", "abort"), ("restart", "restart"),
                     ("require_replan", "require-replan")):
    router.add_api_route(f"/{{mission_id}}/{_path}", _command(_name), methods=["POST"], response_model=MissionView,
                         name=_name)


@router.post("/{mission_id}/speed", response_model=MissionView)
async def set_speed(mission_id: str, req: SpeedRequest):
    """Change the real-time playback speed, also while the runner is active."""
    sess = _session(mission_id)
    sess.set_speed(req.speed)
    return _view(sess)


@router.post("/{mission_id}/step", response_model=MissionView)
async def step(mission_id: str, req: Optional[StepRequest] = None):
    sess = _session(mission_id)
    _no_runner(sess)
    _sim_call(sess.sim.step, (req or StepRequest()).steps)
    return _view(sess)


@router.post("/{mission_id}/run", response_model=MissionView)
async def run_to_end(mission_id: str):
    sess = _session(mission_id)
    _no_runner(sess)
    _sim_call(sess.sim.run_to_end)
    return _view(sess)


@router.get("/{mission_id}/telemetry", response_model=list[TelemetrySnapshot])
async def telemetry(mission_id: str, since: int = 0, limit: int = 10_000):
    if since < 0 or limit < 1:
        raise ApiError(422, "INVALID_RANGE", "since must be >= 0 and limit >= 1")
    return _session(mission_id).sim.history[since:since + limit]


@router.post("/{mission_id}/replay", response_model=ReplayResult)
async def replay(mission_id: str):
    sim = _session(mission_id).sim
    rep = _sim_call(sim.replay)
    a = [s.model_dump_json() for s in sim.history]
    b = [s.model_dump_json() for s in rep.history]
    mismatch = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None)
    if mismatch is None and len(a) != len(b):
        mismatch = min(len(a), len(b))
    return ReplayResult(mission_id=mission_id, run=sim.run, commands=len(sim.command_log), snapshots=len(a),
                        equivalent=mismatch is None, first_mismatch_sequence=mismatch)


@router.get("/{mission_id}/coverage")
async def coverage(mission_id: str):
    sim = _session(mission_id).sim
    g = sim.covered_target()
    return {"mission_id": mission_id, "run": sim.run, "elapsed_s": sim.elapsed_s, "state": sim.state.value,
            "covered_area_m2": g.area, "target_area_m2": sim.target_area_m2,
            "geometry": None if g.is_empty else mapping(sim.lm.to_lonlat(g)),
            "data_classification": DataClassification.SIMULATED.value,
            "quality_flags": ["SIMULATION_ONLY", "COVERAGE_IS_MODELED_SENSOR_FOOTPRINT",
                              "NO_CONFIDENCE_LAYER_NO_CALIBRATED_INPUTS"],
            "scenario_id": sim.mission.scenario_id, "revision_id": sim.mission.revision_id,
            "disclaimer": SIMULATION_DISCLAIMER}


# ---------------------------------------------------------------------------- websocket
@router.websocket("/{mission_id}/telemetry/ws")
async def telemetry_ws(websocket: WebSocket, mission_id: str, since: int = 0,
                       scenario_id: Optional[str] = None, revision_id: Optional[str] = None):
    await websocket.accept()
    sess = REGISTRY.get(mission_id)
    if sess is None:
        await websocket.send_json({"type": "error", "code": "MISSION_NOT_FOUND", "message": mission_id})
        await websocket.close(code=4404)
        return
    m = sess.sim.mission
    if (scenario_id and scenario_id != m.scenario_id) or (revision_id and revision_id != m.revision_id):
        await websocket.send_json({"type": "error", "code": "REVISION_MISMATCH",
                                   "message": f"mission belongs to {m.scenario_id}/{m.revision_id}"})
        await websocket.close(code=4409)
        return
    if since < 0:
        await websocket.send_json({"type": "error", "code": "INVALID_RANGE", "message": "since must be >= 0"})
        await websocket.close(code=4400)
        return

    sub = _Subscriber(asyncio.get_running_loop(), asyncio.Queue(maxsize=SUBSCRIBER_QUEUE_MAX))
    sess.subscribers.add(sub)              # subscribe before reading history: no gap, duplicates skipped
    lock = asyncio.Lock()
    close_code = 1000

    async def send(msg):
        async with lock:
            await websocket.send_json(msg)

    async def sender():
        nonlocal close_code
        sim = sess.sim
        await send({"type": "hello", "mission_id": mission_id, "scenario_id": m.scenario_id,
                    "revision_id": m.revision_id, "run": sim.run, "state": sim.state.value,
                    "data_classification": DataClassification.SIMULATED.value, "disclaimer": SIMULATION_DISCLAIMER})
        run, last = sim.run, since - 1
        for snap in sim.history[since:]:
            await send({"type": "telemetry", "data": snap.model_dump(mode="json")})
            last = snap.sequence
        if sim.history and sim.history[-1].state in TERMINAL and last >= sim.history[-1].sequence:
            await send({"type": "end", "state": sim.state.value})
            return
        while True:
            if sub.overflowed and sub.queue.empty():
                # client too slow: everything queued was delivered; the rest stays in the history
                close_code = 1013
                resume = last + 1 if sess.sim.run == run else 0
                await send({"type": "error", "code": "SUBSCRIBER_TOO_SLOW",
                            "message": f"more than {sub.queue.maxsize} messages behind; reconnect with "
                                       f"since={resume} to continue from the telemetry history",
                            "run": sess.sim.run, "resume_since": resume})
                return
            msg = await sub.queue.get()
            if msg["type"] == "restart":
                run, last = msg["run"], -1
                await send(msg)
                continue
            if msg["type"] != "telemetry":      # revision / successor notices
                await send(msg)
                continue
            d = msg["data"]
            if d["run"] < run or (d["run"] == run and d["sequence"] <= last):
                continue
            run, last = d["run"], d["sequence"]
            await send(msg)
            if d["state"] in {s.value for s in TERMINAL}:
                await send({"type": "end", "state": d["state"]})
                return

    async def receiver():
        while True:
            msg = await websocket.receive()
            if msg["type"] == "websocket.disconnect":
                return
            try:
                data = json.loads(msg.get("text") or "{}")
                kind = data.get("type")
            except (ValueError, AttributeError):
                data, kind = {}, None
            if kind == "ping":
                await send({"type": "pong"})
            elif kind == "set_speed":
                try:
                    sess.set_speed(float(data.get("speed")))   # broadcast as {"type":"speed"} to every subscriber
                except (TypeError, ValueError, ApiError):
                    await send({"type": "error", "code": "INVALID_SPEED",
                                "message": f"speed must be a number in (0, {MAX_SPEED:g}]"})
            else:
                await send({"type": "error", "code": "INVALID_MESSAGE",
                            "message": "accepted: {\"type\":\"ping\"} or {\"type\":\"set_speed\",\"speed\":x}"})

    tasks = [asyncio.create_task(sender()), asyncio.create_task(receiver())]
    try:
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in pending:
            t.cancel()
        for t in pending:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await t
        if tasks[0] in done and tasks[0].exception() is None:
            with contextlib.suppress(Exception):
                await websocket.close(code=close_code)
    finally:
        sess.subscribers.discard(sub)
