"""M10 deterministic mission simulator (offline software simulation only).

Nothing here controls, commands or represents a physical aircraft.

Determinism
-----------
Simulation time advances only through fixed steps: after ``k`` steps the elapsed
time is exactly ``k · dt_s`` (no floating accumulation). Position, battery,
energy and coverage are pure functions of elapsed time (see ``track.py``), so
the same mission, configuration and command sequence always yields the same
telemetry. Every accepted command is logged with the step at which it was
applied; ``replay()`` re-runs that log on a fresh simulator.

State machine
-------------
PLANNED --start--> OUTBOUND / SURVEY / RETURN (phase follows the route leg:
SURVEY, TURN and TRANSIT legs are the SURVEY phase).
Active phases --pause--> PAUSED --resume--> active phase (simulation clock frozen
while paused: no time, battery or coverage progress).
PLANNED / active / PAUSED --abort--> ABORTED, --require_replan--> REPLAN_REQUIRED.
Active --end of route--> COMPLETED.
Active --modeled failure--> SIMULATED_MISSION_FAILURE (battery-time reserve or
synthetic energy reserve reached before the route ends, or a leg that M8 could
not time). Any state --restart--> PLANNED (new run, history cleared).
Active / PAUSED --declare_failure--> SIMULATED_MISSION_FAILURE (used by M11 when no
modeled return is feasible).
Terminal states: COMPLETED, ABORTED, REPLAN_REQUIRED, SIMULATED_MISSION_FAILURE.

Battery (time proxy, same as M8)::

    battery_pct(t)            = initial_pct − 100 · t / max_battery_s
    battery_time_remaining(t) = max_battery_s · max(0, initial_pct/100 − reserve) − t

Coverage accumulates only along SURVEY legs: area(target ∩ ∪ strips flown so far),
strips buffered exactly as in M9. Turns, transits, outbound, return and paused
time never add coverage.
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

import shapely
from shapely.geometry import LineString, Polygon

from app.core.contracts import (
    DataClassification, FeasibilityStatus, Mission, MissionState as S, Provenance, SegmentKind, StateTransition,
    TelemetrySnapshot,
)
from app.core.geo import LocalMetric
from app.modules.coverage.config import CoverageConfig

from .config import MODEL_VERSION, SimulationConfig
from .track import Track

ACTIVE = frozenset({S.OUTBOUND, S.SURVEY, S.RETURN})
TERMINAL = frozenset({S.COMPLETED, S.ABORTED, S.REPLAN_REQUIRED, S.SIMULATED_MISSION_FAILURE})
PHASE = {SegmentKind.OUTBOUND: S.OUTBOUND, SegmentKind.SURVEY: S.SURVEY, SegmentKind.TURN: S.SURVEY,
         SegmentKind.TRANSIT: S.SURVEY, SegmentKind.RETURN: S.RETURN}
COMMANDS: dict[str, frozenset] = {
    "start": frozenset({S.PLANNED}),
    "pause": ACTIVE,
    "resume": frozenset({S.PAUSED}),
    "abort": ACTIVE | {S.PLANNED, S.PAUSED},
    "require_replan": ACTIVE | {S.PLANNED, S.PAUSED},
    "restart": frozenset(S),
    # M11: no modeled return is feasible after a scenario event (structured simulated emergency)
    "declare_failure": ACTIVE | {S.PAUSED},
}

Listener = Callable[[str, Any], None]


class SimulationError(Exception):
    def __init__(self, code: str, message: str, details: Any = None):
        super().__init__(message)
        self.code, self.message, self.details = code, message, details


@dataclass(frozen=True)
class BatteryModel:
    initial_pct: Optional[float]
    max_battery_s: float
    reserve_fraction: float

    @property
    def available_s(self) -> Optional[float]:
        if self.initial_pct is None:
            return None
        return self.max_battery_s * max(0.0, self.initial_pct / 100.0 - self.reserve_fraction)

    def pct(self, t: float) -> Optional[float]:
        return None if self.initial_pct is None else self.initial_pct - 100.0 * t / self.max_battery_s

    def remaining_s(self, t: float) -> Optional[float]:
        a = self.available_s
        return None if a is None else a - t


@dataclass(frozen=True)
class EnergyModel:
    """SYNTHETIC Wh model taken from the M8 energy configuration (power per leg kind)."""
    initial_wh: float
    reserve_wh: float
    power_w: dict[str, float]


@dataclass(frozen=True)
class CoverageModel:
    target: Any                 # metric (AEQD) Polygon / MultiPolygon
    half_swath_m: float
    buffer: CoverageConfig

    def strip(self, a, b):
        if math.dist(a, b) <= 0:
            return Polygon()
        c = self.buffer
        return LineString([a, b]).buffer(self.half_swath_m, cap_style=c.buffer_cap_style,
                                          join_style=c.buffer_join_style, quad_segs=c.buffer_quad_segs,
                                          mitre_limit=c.buffer_mitre_limit)


class MissionSimulator:
    def __init__(self, mission: Mission, track: Track, lm: LocalMetric, coverage: CoverageModel,
                 battery: BatteryModel, energy: Optional[EnergyModel], config: SimulationConfig,
                 start_time: datetime, run: int = 0, _union_cache: Optional[dict] = None,
                 initial_covered=None):
        self.mission, self.track, self.lm, self.coverage = mission, track, lm, coverage
        self.battery, self.energy, self.config, self.start_time = battery, energy, config, start_time
        self.listeners: list[Listener] = []
        self._survey = track.survey_legs()
        self._survey_end = [lg.t0 + lg.duration_s for lg in self._survey]
        # initial_covered: coverage already flown by a parent mission (M11 successor); never re-counted
        self.initial_covered = initial_covered if initial_covered is not None else Polygon()
        self._union_cache = _union_cache if _union_cache is not None else {0: self.initial_covered}
        self.target_area_m2 = coverage.target.area
        self._stop = self._stop_condition()
        self._flags = self._quality_flags()
        self.run = run
        self._reset()

    # ------------------------------------------------------------------ setup
    def _quality_flags(self) -> list[str]:
        f = ["SIMULATION_ONLY", "SIMULATED_TELEMETRY_NOT_A_MEASUREMENT", "COVERAGE_IS_MODELED_SENSOR_FOOTPRINT",
             "CONSTANT_AVERAGE_GROUND_SPEED_PER_LEG"]
        if self.battery.initial_pct is None:
            f.append("BATTERY_UNKNOWN_NOT_MODELED")
        if self.energy is None:
            f.append("ENERGY_MODEL_UNAVAILABLE")
        if self.mission.partial:
            f.append("PARTIAL_COVERAGE_PLAN")
        if self.mission.feasibility.status != FeasibilityStatus.SIMULATION_FEASIBLE:
            f.append("NON_FEASIBLE_MISSION_SIMULATED_ON_REQUEST")
        return f

    def _energy_used(self, t: float) -> float:
        if self.energy is None:
            return 0.0
        used = 0.0
        for lg in self.track.legs:
            if lg.t0 >= t:
                break
            used += self.energy.power_w[lg.kind.value] * min(lg.duration_s, t - lg.t0) / 3600.0
        return used

    def _energy_exhausted_at(self) -> Optional[float]:
        if self.energy is None:
            return None
        budget = self.energy.initial_wh - self.energy.reserve_wh
        if budget <= 0:
            return 0.0
        used = 0.0
        for lg in self.track.legs:
            p = self.energy.power_w[lg.kind.value]
            e = p * lg.duration_s / 3600.0
            if used + e > budget:
                return lg.t0 + (budget - used) * 3600.0 / p
            used += e
        return None

    def _stop_condition(self) -> tuple[float, S, list[str]]:
        tr = self.track
        if tr.complete:
            cands = [(tr.total_s, 1, S.COMPLETED, ["ROUTE_COMPLETED"])]
        else:
            cands = [(tr.blocked_at_s, 0, S.SIMULATED_MISSION_FAILURE,
                      ["SEGMENT_NOT_FLYABLE_IN_MODEL", f"SEGMENT_INDEX:{tr.blocked_segment}"] + tr.blocked_reasons)]
        end = cands[0][0]
        avail = self.battery.available_s
        if avail is not None and avail < end:
            cands.append((avail, 0, S.SIMULATED_MISSION_FAILURE, ["RESERVE_REACHED_BEFORE_ROUTE_COMPLETION"]))
        te = self._energy_exhausted_at()
        if te is not None and te < end:
            cands.append((te, 0, S.SIMULATED_MISSION_FAILURE, ["ENERGY_RESERVE_REACHED_BEFORE_ROUTE_COMPLETION"]))
        t, _, st, codes = min(cands, key=lambda c: (c[0], c[1]))
        return t, st, codes

    def _reset(self):
        self.state = S.PLANNED
        self.step_count = 0
        self.elapsed_s = 0.0
        self.history: list[TelemetrySnapshot] = []
        self.transitions: list[StateTransition] = []
        self.command_log: list[dict] = []
        self.reason_codes: list[str] = []
        self._emit()

    # ------------------------------------------------------------------ queries
    def phase_at(self, t: float) -> S:
        la = self.track.leg_at(t)
        return PHASE[la[0].kind] if la else S.OUTBOUND

    def covered_geometry(self, t: Optional[float] = None):
        """Metric union of strips flown up to t (not clipped to the target)."""
        t = self.elapsed_s if t is None else t
        n = bisect.bisect_right(self._survey_end, t)
        base = self._union(n)
        la = self.track.leg_at(t)
        if la and la[0].kind == SegmentKind.SURVEY and 0.0 < la[1] < 1.0:
            lg, f = la
            x, y, _ = lg.at(f)
            base = shapely.union(base, self.coverage.strip(lg.a, (x, y)))
        return base

    def _union(self, n: int):
        cache = self._union_cache
        m = max(k for k in cache if k <= n)
        g = cache[m]
        for i in range(m, n):
            lg = self._survey[i]
            g = shapely.union(g, self.coverage.strip(lg.a, lg.b))
            cache[i + 1] = g
        return g

    def covered_target(self, t: Optional[float] = None):
        return shapely.intersection(self.covered_geometry(t), self.coverage.target)

    # ------------------------------------------------------------------ telemetry
    def _emit(self):
        t = self.elapsed_s
        moving = self.state in ACTIVE
        la = self.track.leg_at(t) if self.state != S.PLANNED else None
        if la:
            lg, f = la
            x, y, course = lg.at(f)
            seg_index, kind, dist = lg.index, lg.kind, lg.d0 + f * lg.length_m
            speed = lg.speed_ms if moving else 0.0
        else:
            (x, y), course, seg_index, kind, dist, speed = self.track.origin, None, None, None, 0.0, 0.0
        lon, lat = self.lm.point_to_lonlat(x, y)
        covered = self.covered_target(t).area
        ta = self.target_area_m2
        energy_rem = None if self.energy is None else self.energy.initial_wh - self._energy_used(t)
        m = self.mission
        snap = TelemetrySnapshot(
            scenario_id=m.scenario_id, revision_id=m.revision_id,
            generated_at=self.start_time + timedelta(seconds=t),
            provenance=Provenance(source="app.modules.simulation.engine",
                                  detail={"mission_id": m.mission_id, "route_id": m.route.route_id},
                                  inputs=[m.route.route_id, f"feasibility:{m.feasibility.status.value}"]),
            data_classification=DataClassification.SIMULATED, quality_flags=list(self._flags),
            model_version=MODEL_VERSION, config_version=self.config.version(),
            mission_id=m.mission_id, sim_time=self.start_time + timedelta(seconds=t), elapsed_s=t,
            state=self.state, lon=lon, lat=lat, segment_index=seg_index, segment_kind=kind,
            course_rad=course, speed_ms=speed, distance_flown_m=dist,
            battery_pct=self.battery.pct(t), battery_time_remaining_s=self.battery.remaining_s(t),
            energy_remaining_wh=energy_rem, covered_area_m2=covered,
            remaining_survey_area_m2=max(0.0, ta - covered), coverage_fraction=min(1.0, covered / ta) if ta else None,
            feasibility_status=m.feasibility.status, reason_codes=list(self.reason_codes),
            sequence=len(self.history), run=self.run, step=self.step_count,
            **self._altitude(lon, lat, moving))
        self.history.append(snap)
        self._notify("telemetry", snap)
        return snap

    def _altitude(self, lon: float, lat: float, airborne: bool) -> dict:
        ot = (self.mission.feasibility.obstacles or {}).get("terrain")
        if not ot:
            return {}
        from app.modules.terrain.obstacles import SNAPSHOTS
        snap = SNAPSHOTS.get(ot["snapshot_id"])
        z = snap.elevation_at(lon, lat) if snap is not None else None
        if z is None:
            return {}
        alt = min(z + ot["height_agl_m"], ot["ceiling_amsl_m"]) if airborne else z
        return {"ground_elevation_m": round(z, 1), "altitude_amsl_m": round(alt, 1)}

    def _notify(self, kind: str, payload: Any):
        for fn in list(self.listeners):
            fn(kind, payload)

    def _transition(self, to: S, trigger: str, codes: Optional[list[str]] = None):
        self.transitions.append(StateTransition(run=self.run, step=self.step_count, elapsed_s=self.elapsed_s,
                                                from_state=self.state, to_state=to, trigger=trigger,
                                                reason_codes=codes or []))
        self.state = to

    # ------------------------------------------------------------------ commands
    def command(self, name: str, reason: Optional[str] = None) -> TelemetrySnapshot:
        if name not in COMMANDS:
            raise SimulationError("UNKNOWN_COMMAND", f"unknown command {name!r}", {"allowed": sorted(COMMANDS)})
        if self.state not in COMMANDS[name]:
            raise SimulationError("INVALID_TRANSITION", f"cannot {name} from {self.state.value}",
                                  {"state": self.state.value, "command": name,
                                   "allowed_from": sorted(s.value for s in COMMANDS[name])})
        if name == "restart":
            self.run += 1
            self._notify("restart", {"run": self.run})
            self._reset()
            return self.history[-1]
        if name == "start":
            st = self.mission.feasibility.status
            if st != FeasibilityStatus.SIMULATION_FEASIBLE and not self.config.allow_non_feasible:
                raise SimulationError("MISSION_NOT_SIMULATION_FEASIBLE",
                                      f"mission feasibility is {st.value}; set allow_non_feasible to simulate it",
                                      {"reason_codes": self.mission.feasibility.reason_codes})
        self.command_log.append({"step": self.step_count, "command": name, "reason": reason})
        extra = [reason] if reason else []
        if name == "start":
            self._transition(self.phase_at(0.0), "start")
            if self._stop[0] <= 0.0:
                return self._terminate()
        elif name == "pause":
            self._transition(S.PAUSED, "pause")
        elif name == "resume":
            self._transition(self.phase_at(self.elapsed_s), "resume")
        elif name == "abort":
            self.reason_codes = ["ABORTED_BY_COMMAND"] + extra
            self._transition(S.ABORTED, "abort", self.reason_codes)
        elif name == "require_replan":
            self.reason_codes = ["REPLAN_REQUIRED"] + extra
            self._transition(S.REPLAN_REQUIRED, "require_replan", self.reason_codes)
        elif name == "declare_failure":
            self.reason_codes = ["SIMULATED_MISSION_FAILURE_DECLARED"] + extra
            self._transition(S.SIMULATED_MISSION_FAILURE, "declare_failure", self.reason_codes)
        return self._emit()

    def _terminate(self) -> TelemetrySnapshot:
        t, st, codes = self._stop
        self.elapsed_s = t
        ph = self.phase_at(t)
        if self.state in ACTIVE and ph != self.state and st == S.COMPLETED:
            self._transition(ph, "route_progress")
        self.reason_codes = list(codes)
        self._transition(st, "route_end" if st == S.COMPLETED else "modeled_failure", self.reason_codes)
        return self._emit()

    def _advance(self):
        k = self.step_count + 1
        t = k * self.config.dt_s
        self.step_count = k
        if t >= self._stop[0]:
            self._terminate()
            return
        self.elapsed_s = t
        ph = self.phase_at(t)
        if ph != self.state:
            self._transition(ph, "route_progress")
            self._emit()
        elif k % self.config.interval_steps == 0:
            self._emit()

    def step(self, n: int = 1) -> int:
        """Advance up to n fixed steps. While PAUSED nothing advances (returns 0)."""
        if n < 1:
            raise SimulationError("INVALID_STEP_COUNT", "n must be >= 1")
        if self.state == S.PAUSED:
            return 0
        if self.state not in ACTIVE:
            raise SimulationError("SIMULATION_NOT_RUNNING", f"cannot step in state {self.state.value}",
                                  {"state": self.state.value})
        done = 0
        while done < n and self.state in ACTIVE:
            self._advance()
            done += 1
        return done

    def run_to_end(self) -> int:
        if self.state not in ACTIVE:
            raise SimulationError("SIMULATION_NOT_RUNNING", f"cannot run in state {self.state.value}",
                                  {"state": self.state.value})
        done = 0
        while self.state in ACTIVE:
            if self.step_count >= self.config.max_steps:
                raise SimulationError("MAX_STEPS_EXCEEDED", "max_steps reached", {"max_steps": self.config.max_steps})
            self._advance()
            done += 1
        return done

    # ------------------------------------------------------------------ replay
    def fresh(self) -> "MissionSimulator":
        return MissionSimulator(self.mission, self.track, self.lm, self.coverage, self.battery, self.energy,
                                self.config, self.start_time, run=self.run, _union_cache=self._union_cache,
                                initial_covered=self.initial_covered)

    def _step_until(self, k: int):
        while self.step_count < k and self.state in ACTIVE:
            self._advance()

    def replay(self) -> "MissionSimulator":
        """Re-run the current run's command log on a fresh simulator."""
        sim = self.fresh()
        for e in self.command_log:
            sim._step_until(e["step"])
            sim.command(e["command"], e["reason"])
        sim._step_until(self.step_count)
        return sim
