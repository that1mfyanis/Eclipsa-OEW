"""Stage 5 / P5: M10 deterministic mission simulation. All inputs are SYNTHETIC fixtures;
outputs are SIMULATED and are not evidence of real aircraft performance."""

import json
import math

import pytest
from shapely.geometry import Polygon

from app.core.contracts import DataClassification, FeasibilityStatus as FS, MissionState as S, SegmentKind, \
    TelemetrySnapshot
from app.modules.coverage.config import CoverageConfig
from app.modules.feasibility.config import FeasibilityConfig, SyntheticEnergyModel
from app.modules.simulation.config import SimulationConfig
from app.modules.simulation.engine import SimulationError
from app.modules.simulation.factory import build_simulation

from m8_fixtures import TAS, depot, provider
from test_m9_coverage import BIG, MULTI, RECT, geo, plan

KINDS = ("OUTBOUND", "SURVEY", "TURN", "TRANSIT", "RETURN")


def em(capacity=500.0, power=300.0):
    return SyntheticEnergyModel(capacity_wh=capacity, reserve_pct=20.0, model_version="e1", provenance="test",
                                power_w={k: power for k in KINDS})


def make(shp=RECT, d=None, prov=None, sim=None, fcfg=None, ccfg=None):
    d = d or depot()
    r = plan(shp, d=d, prov=prov, config=ccfg, feasibility_config=fcfg)
    return build_simulation(r, geo(shp), d, None, fcfg, sim), r


def ran(**kw):
    s, r = make(**kw)
    s.command("start")
    s.run_to_end()
    return s, r


def dumps(sim):
    return [x.model_dump_json() for x in sim.history]


# ------------------------------------------------------------------ state machine
def test_valid_transitions_start_pause_resume():
    s, _ = make()
    assert s.state == S.PLANNED and len(s.history) == 1 and s.history[0].segment_index is None
    s.command("start")
    assert s.state == S.OUTBOUND
    s.step(5)
    s.command("pause")
    assert s.state == S.PAUSED
    s.command("resume")
    assert s.state == S.OUTBOUND
    assert [(t.from_state, t.to_state) for t in s.transitions] == [
        (S.PLANNED, S.OUTBOUND), (S.OUTBOUND, S.PAUSED), (S.PAUSED, S.OUTBOUND)]


def test_phases_follow_route_and_complete():
    s, r = ran()
    seq = [t.to_state for t in s.transitions]
    assert seq == [S.OUTBOUND, S.SURVEY, S.RETURN, S.COMPLETED]
    last = s.history[-1]
    assert last.state == S.COMPLETED and last.reason_codes == ["ROUTE_COMPLETED"] and last.speed_ms == 0.0
    assert last.elapsed_s == pytest.approx(r.selected.feasibility.durations.total_s, abs=1e-9)
    assert (last.lon, last.lat) == pytest.approx((depot().lon, depot().lat), abs=1e-9)


@pytest.mark.parametrize("state_cmds,bad", [
    ([], "pause"), ([], "resume"), (["start"], "start"), (["start"], "resume"),
    (["start", "pause"], "pause"), (["start", "abort"], "resume"), (["start", "abort"], "start"),
])
def test_invalid_transitions_rejected(state_cmds, bad):
    s, _ = make()
    for c in state_cmds:
        s.command(c)
    before = (s.state, len(s.history), len(s.command_log))
    with pytest.raises(SimulationError) as e:
        s.command(bad)
    assert e.value.code == "INVALID_TRANSITION"
    assert (s.state, len(s.history), len(s.command_log)) == before


def test_unknown_command_and_step_rules():
    s, _ = make()
    with pytest.raises(SimulationError, match="unknown"):
        s.command("fly")
    with pytest.raises(SimulationError) as e:
        s.step()
    assert e.value.code == "SIMULATION_NOT_RUNNING"
    s.command("start")
    with pytest.raises(SimulationError):
        s.step(0)
    s.run_to_end()
    with pytest.raises(SimulationError):
        s.step()
    for c in ("pause", "resume", "abort", "require_replan", "start"):
        with pytest.raises(SimulationError):
            s.command(c)


def test_abort_and_replan_are_terminal():
    s, _ = make()
    s.command("start")
    s.step(30)
    s.command("abort", "OPERATOR_TEST")
    assert s.state == S.ABORTED and s.history[-1].reason_codes == ["ABORTED_BY_COMMAND", "OPERATOR_TEST"]
    s2, _ = make()
    s2.command("require_replan", "SCENARIO_EVENT")
    assert s2.state == S.REPLAN_REQUIRED


def test_restart_resets_to_planned_new_run_and_reproduces():
    a, _ = ran()
    first = [json.loads(x) for x in dumps(a)]
    a.command("restart")
    assert a.state == S.PLANNED and a.run == 1 and a.step_count == 0 and len(a.history) == 1
    assert a.command_log == [] and a.transitions == []
    a.command("start")
    a.run_to_end()
    second = [json.loads(x) for x in dumps(a)]
    for x in first + second:
        x.pop("run")
    assert first == second


# ------------------------------------------------------------------ determinism, speed, replay
def test_fixed_step_determinism():
    a, _ = ran()
    b, _ = ran()
    assert dumps(a) == dumps(b)
    for snap in a.history[1:-1]:
        assert snap.elapsed_s == snap.step * 1.0          # exactly k·dt, no accumulation


def test_configurable_speed_does_not_change_results():
    slow = SimulationConfig(speed=1.0)
    fast = SimulationConfig(speed=500.0, tick_wall_s=0.02)
    assert (slow.steps_per_tick, slow.tick_period_s) == (1, 1.0)
    assert fast.steps_per_tick == 10 and fast.tick_period_s == pytest.approx(0.02)
    assert slow.version() == fast.version()
    a, _ = ran(sim=slow)
    b, _ = ran(sim=fast)
    assert dumps(a) == dumps(b)


def test_dt_changes_sampling_not_outcome():
    a, r = ran(sim=SimulationConfig(dt_s=1.0))
    b, _ = ran(sim=SimulationConfig(dt_s=7.0, telemetry_interval_s=14.0))
    for k in ("elapsed_s", "covered_area_m2", "battery_pct", "distance_flown_m"):
        assert getattr(a.history[-1], k) == pytest.approx(getattr(b.history[-1], k), rel=1e-12)
    assert b.history[-1].step == math.ceil(r.selected.feasibility.durations.total_s / 7.0)


def test_replay_reproduces_commands_and_telemetry():
    s, _ = make()
    s.command("start")
    s.step(100)
    s.command("pause")
    s.step(50)                                  # no-op while paused
    s.command("resume")
    s.step(333)
    s.command("pause")
    s.command("resume")
    s.run_to_end()
    rep = s.replay()
    assert dumps(rep) == dumps(s) and rep.transitions == s.transitions and rep.command_log == s.command_log


def test_replay_of_partial_run_stops_at_same_step():
    s, _ = make()
    s.command("start")
    s.step(123)
    rep = s.replay()
    assert rep.step_count == 123 and dumps(rep) == dumps(s)


# ------------------------------------------------------------------ telemetry
def test_telemetry_schema_classification_and_ids():
    s, _ = ran()
    for snap in s.history:
        again = TelemetrySnapshot.model_validate_json(snap.model_dump_json())
        assert again == snap
        assert snap.data_classification == DataClassification.SIMULATED
        assert {"SIMULATION_ONLY", "SIMULATED_TELEMETRY_NOT_A_MEASUREMENT"} <= set(snap.quality_flags)
        assert (snap.scenario_id, snap.revision_id) == ("baseline", "baseline:0")
        assert snap.mission_id == s.mission.mission_id and snap.feasibility_status == FS.SIMULATION_FEASIBLE
    assert [x.sequence for x in s.history] == list(range(len(s.history)))
    assert s.history[0].sim_time == s.start_time


def test_periodic_snapshots_follow_interval():
    s, _ = ran(sim=SimulationConfig(telemetry_interval_s=10.0))
    steps = [x.step for x in s.history]
    final = steps[-1]
    assert set(range(10, final, 10)) <= set(steps)                     # one snapshot every 10 s of sim time
    extra = set(steps) - set(range(0, final + 1, 10)) - {final}
    assert extra <= {t.step for t in s.transitions}                    # others only at state changes


def test_position_progression_and_turn_geometry():
    s, _ = ran(shp=MULTI)
    d = [x.distance_flown_m for x in s.history]
    assert all(b >= a - 1e-9 for a, b in zip(d, d[1:]))
    assert d[-1] == pytest.approx(s.track.total_m)
    for lg in s.track.legs:
        x, y, _ = lg.at(0.0)
        assert (x, y) == pytest.approx(lg.a, abs=1e-9)
        x, y, _ = lg.at(1.0)
        assert (x, y) == pytest.approx(lg.b, abs=1e-6)
        if lg.kind == SegmentKind.TURN:
            mx, my, _ = lg.at(0.5)
            h = (math.sin(lg.course_rad), math.cos(lg.course_rad))
            assert (mx - lg.a[0]) * h[0] + (my - lg.a[1]) * h[1] > 0     # arc bulges beyond the line end
            assert math.dist((mx, my), ((lg.a[0] + lg.b[0]) / 2, (lg.a[1] + lg.b[1]) / 2)) == \
                pytest.approx(math.dist(lg.a, lg.b) / 2)


def test_speed_matches_m8_ground_speed():
    s, r = ran(prov=provider(speed_ms=5.0, from_deg=200.0))
    evals = {e.index: e for e in r.selected.feasibility.segments}
    for snap in s.history:
        if snap.state in (S.OUTBOUND, S.SURVEY, S.RETURN) and snap.segment_kind != SegmentKind.TURN:
            assert snap.speed_ms == pytest.approx(evals[snap.segment_index].ground_speed_ms, rel=1e-12)
    calm, _ = ran()
    assert {round(x.speed_ms, 9) for x in calm.history if x.state == S.OUTBOUND} == {round(TAS, 9)}


def test_battery_time_progression():
    s, r = ran(d=depot(battery_pct=80.0))
    b = r.selected.feasibility.battery
    for snap in s.history:
        assert snap.battery_pct == pytest.approx(80.0 - 100.0 * snap.elapsed_s / 3300.0)
        assert snap.battery_time_remaining_s == pytest.approx(b.available_s - snap.elapsed_s)
    assert s.history[-1].battery_pct == pytest.approx(b.end_battery_pct)
    assert s.history[-1].battery_time_remaining_s == pytest.approx(b.margin_s)


def test_optional_energy_progression():
    fcfg = FeasibilityConfig(energy_model=em())
    s, r = ran(fcfg=fcfg)
    e = [x.energy_remaining_wh for x in s.history]
    assert e[0] == pytest.approx(r.selected.feasibility.energy.initial_wh)
    assert all(b <= a + 1e-12 for a, b in zip(e, e[1:]))
    assert e[-1] == pytest.approx(r.selected.feasibility.energy.remaining_wh)
    plain, _ = ran()
    assert all(x.energy_remaining_wh is None and "ENERGY_MODEL_UNAVAILABLE" in x.quality_flags for x in plain.history)


# ------------------------------------------------------------------ coverage accounting
def test_coverage_accounting_matches_m9_plan():
    for shp in (RECT, MULTI):
        s, r = ran(shp=shp)
        c = [x.covered_area_m2 for x in s.history]
        assert c[0] == 0.0 and all(b >= a - 1e-6 for a, b in zip(c, c[1:]))
        assert c[-1] == pytest.approx(r.selected.covered_area_m2, rel=1e-9)
        for x in s.history:
            assert x.covered_area_m2 + x.remaining_survey_area_m2 == pytest.approx(s.target_area_m2)


def test_no_coverage_outside_survey_legs():
    s, _ = make(shp=MULTI)
    kinds = {lg.kind for lg in s.track.legs}
    assert {SegmentKind.TRANSIT, SegmentKind.TURN} <= kinds
    for lg in s.track.legs:
        a = s.covered_target(lg.t0).area
        b = s.covered_target(lg.t0 + lg.duration_s).area
        if lg.kind == SegmentKind.SURVEY:
            assert b > a
        else:
            assert b == pytest.approx(a, abs=1e-6), lg.kind
    s.command("start")
    s.step(10)
    assert s.history[-1].state == S.OUTBOUND and s.covered_target().area == 0.0


def test_no_coverage_or_time_during_pause():
    s, _ = make()
    s.command("start")
    while s.state != S.SURVEY:
        s.step()
    s.step(20)
    s.command("pause")
    snap = s.history[-1]
    assert snap.speed_ms == 0.0 and snap.state == S.PAUSED
    assert s.step(500) == 0
    assert s.elapsed_s == snap.elapsed_s and s.covered_target().area == snap.covered_area_m2
    assert s.history[-1] is snap
    s.command("resume")
    s.step(20)
    assert s.history[-1].covered_area_m2 > snap.covered_area_m2


def test_partial_plan_simulation_is_flagged_and_incomplete():
    s, r = ran(shp=BIG, d=depot(battery_pct=60.0))
    last = s.history[-1]
    assert r.selected.partial and last.state == S.COMPLETED
    assert "PARTIAL_COVERAGE_PLAN" in last.quality_flags and last.remaining_survey_area_m2 > 0
    assert last.coverage_fraction == pytest.approx(r.selected.coverage_fraction, rel=1e-9)


# ------------------------------------------------------------------ infeasible missions
NOPART = CoverageConfig(partial_planning=False)


def test_infeasible_mission_is_not_started_by_default():
    s, r = make(d=depot(battery_pct=35.0), ccfg=NOPART)
    assert r.selected.feasibility_status == FS.SIMULATION_INFEASIBLE
    with pytest.raises(SimulationError) as e:
        s.command("start")
    assert e.value.code == "MISSION_NOT_SIMULATION_FEASIBLE" and s.state == S.PLANNED


def test_infeasible_mission_ends_in_modeled_failure_when_requested():
    s, r = make(d=depot(battery_pct=35.0), ccfg=NOPART, sim=SimulationConfig(allow_non_feasible=True))
    s.command("start")
    s.run_to_end()
    last = s.history[-1]
    avail = 3300.0 * (0.35 - 0.20)
    assert last.state == S.SIMULATED_MISSION_FAILURE and last.reason_codes == ["RESERVE_REACHED_BEFORE_ROUTE_COMPLETION"]
    assert last.elapsed_s == pytest.approx(avail) and last.battery_time_remaining_s == pytest.approx(0.0, abs=1e-9)
    assert last.feasibility_status == FS.SIMULATION_INFEASIBLE
    assert "NON_FEASIBLE_MISSION_SIMULATED_ON_REQUEST" in last.quality_flags


def test_energy_reserve_failure():
    fcfg = FeasibilityConfig(energy_model=em(capacity=80.0))
    s, r = make(fcfg=fcfg, ccfg=NOPART, sim=SimulationConfig(allow_non_feasible=True))
    assert "ENERGY_RESERVE_VIOLATED" in r.selected.feasibility.reason_codes
    s.command("start")
    s.run_to_end()
    last = s.history[-1]
    assert last.reason_codes == ["ENERGY_RESERVE_REACHED_BEFORE_ROUTE_COMPLETION"]
    assert last.elapsed_s == pytest.approx(64.0 * 3600 / 300.0)
    assert last.energy_remaining_wh == pytest.approx(16.0)


def test_unflyable_leg_fails_immediately():
    s, _ = make(prov=provider(speed_ms=TAS + 5.0, from_deg=90.0), sim=SimulationConfig(allow_non_feasible=True))
    assert not s.track.complete and s.track.blocked_segment == 0
    s.command("start")
    last = s.history[-1]
    assert last.state == S.SIMULATED_MISSION_FAILURE and last.elapsed_s == 0.0
    assert last.reason_codes[:2] == ["SEGMENT_NOT_FLYABLE_IN_MODEL", "SEGMENT_INDEX:0"]


def test_unknown_battery_stays_unknown():
    s, r = make(d=depot(battery_pct=None))
    assert r.selected.feasibility_status == FS.UNKNOWN
    with pytest.raises(SimulationError):
        s.command("start")
    s2, _ = make(d=depot(battery_pct=None), sim=SimulationConfig(allow_non_feasible=True))
    s2.command("start")
    s2.run_to_end()
    assert s2.state == S.COMPLETED
    assert all(x.battery_pct is None and x.battery_time_remaining_s is None for x in s2.history)
    assert "BATTERY_UNKNOWN_NOT_MODELED" in s2.history[-1].quality_flags


def test_factory_rejects_non_final_or_mismatched_inputs():
    r = plan(RECT)
    with pytest.raises(SimulationError) as e:
        build_simulation(r, geo(RECT), depot(depot_id="OTHER"))
    assert e.value.code == "DEPOT_MISMATCH"
    with pytest.raises(SimulationError) as e:
        build_simulation(r.model_copy(update={"selected": None}), geo(RECT), depot())
    assert e.value.code == "NO_SELECTED_ROUTE"


def test_tiny_polygon_mission():
    tiny = Polygon([(-150, -125), (150, -125), (150, 125), (-150, 125)])
    s, r = ran(shp=tiny)
    assert s.state == S.COMPLETED and s.history[-1].covered_area_m2 == pytest.approx(r.selected.covered_area_m2)
