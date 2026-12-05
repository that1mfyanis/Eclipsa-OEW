"""Stage 6 / P6: M11 scenarios and replanning. Inputs are SYNTHETIC fixtures (calm or
constant synthetic wind); outputs are SIMULATED and not evidence of real performance."""

import copy
import math
from datetime import timedelta

import pytest
from shapely.affinity import translate

from app.core.contracts import FeasibilityStatus as FS, MissionState as S
from app.core.geo import geodesic
from app.modules.coverage.planner import plan_coverage
from app.modules.feasibility.config import FeasibilityConfig
from app.modules.scenarios import store as store_mod
from app.modules.scenarios.events import EventRequest
from app.modules.scenarios.inputs import incident_geometry
from app.modules.scenarios.replan import in_flight_state, replan
from app.modules.scenarios.store import ScenarioError, ScenarioStore
from app.modules.simulation.factory import build_simulation

from m8_fixtures import AS_OF, LAT0, LON0, TAS, depot, provider
from test_m9_coverage import RECT, geo

FAR = translate(RECT, 30000, 0)          # ~30 km east of the depots
DEPOTS = [depot("DEP-A"), depot("DEP-B", lat=LAT0 + 0.05), depot("DEP-N", battery_pct=None, lat=LAT0 - 0.02)]
INCIDENTS = {"INC-T": {"id": "INC-T", "geometry": geo(RECT)}, "INC-U": {"id": "INC-U", "geometry": geo(FAR)}}
TARGETS = [("INC-T", "DEP-A"), ("INC-T", "DEP-B"), ("INC-U", "DEP-A")]


class Host:
    def __init__(self):
        self.m = {}

    def get(self, k):
        return self.m.get(k)

    def replace(self, k, sim):
        self.m[k] = sim

    def add(self, sim, parent):
        self.m[sim.mission.mission_id] = sim


def mk(prov=None, targets=TARGETS, sid="S"):
    st = ScenarioStore(DEPOTS, prov or provider(), INCIDENTS, AS_OF, "test-manifest")
    st.create(sid, targets)
    return st


def req(t, at=None, **payload):
    return EventRequest(event_type=t, payload=payload, effective_at=at)


def mission(st, host, sid="S", inc="INC-T", dep="DEP-A", sim_cfg=None):
    rec = st.get(sid)
    ctx = st.context(rec, rec.current.inputs, rec.current.revision.revision_id)
    g = incident_geometry(inc, st.incidents, rec.current.inputs)
    cov = plan_coverage(g, inc, ctx.depots[dep], ctx.weather, rec.current.inputs.as_of, scenario_id=sid,
                        revision_id=rec.current.revision.revision_id)
    sim = build_simulation(cov, g, ctx.depots[dep], None, FeasibilityConfig(), sim_cfg)
    host.m[sim.mission.mission_id] = sim
    st.attach_mission(sid, sim, FeasibilityConfig())
    return sim


def flying(st, host, steps=400, **kw):
    sim = mission(st, host, **kw)
    sim.command("start")
    sim.step(steps)
    assert sim.state == S.SURVEY
    return sim


def effect(rev, mid):
    return next(e for e in rev.revision.mission_effects if e["mission_id"] == mid)


# ------------------------------------------------------------------ isolation, baseline
def test_scenarios_are_isolated_and_baseline_untouched():
    st = mk()
    st.create("S2", TARGETS)
    depots_before = [d.model_dump() for d in DEPOTS]
    inc_before = copy.deepcopy(INCIDENTS)
    st.inject("S", req("DEPOT_AVAILABILITY_CHANGE", depot_id="DEP-A", available=False))
    st.inject("S", req("INCIDENT_FOOTPRINT_CHANGE", incident_id="INC-T", geometry=geo(translate(RECT, 500, 0))))
    a, b = st.get("S").current.outputs, st.get("S2").current.outputs
    assert a["M9:coverage:INC-T:DEP-A"]["status"] == "SIMULATION_INFEASIBLE"
    assert b["M9:coverage:INC-T:DEP-A"]["status"] == "SIMULATION_FEASIBLE"
    assert [d.model_dump() for d in DEPOTS] == depots_before and INCIDENTS == inc_before
    assert st.depots["DEP-A"] is DEPOTS[0] and DEPOTS[0].available is True
    assert st.get("S").revisions[0].inputs.depot_patches == {}         # older revisions keep their inputs
    with pytest.raises(ScenarioError) as e:
        st.create("baseline", [])
    assert e.value.code == "SCENARIO_ID_RESERVED"


# ------------------------------------------------------------------ validation and ordering
@pytest.mark.parametrize("r,code", [
    (req("ALIENS"), "UNKNOWN_EVENT_TYPE"),
    (req("DEPOT_AVAILABILITY_CHANGE", depot_id="DEP-A"), "PAYLOAD_INVALID"),
    (req("DEPOT_AVAILABILITY_CHANGE", depot_id="NOPE", available=True), "UNKNOWN_DEPOT"),
    (req("BATTERY_STATE_CHANGE", battery_pct=50), "PAYLOAD_INVALID"),
    (req("BATTERY_STATE_CHANGE", mission_id="MSN-x", battery_pct=50), "UNKNOWN_MISSION"),
    (req("NEW_HOTSPOT", hotspot_id="H", lon=30.0, lat=50.0), "HOTSPOT_OUTSIDE_AOI"),
    (req("WIND_VECTOR_CHANGE", wind_speed_ms=5, wind_from_deg=400), "PAYLOAD_INVALID"),
    (req("GUST_CHANGE", gust_ms=5, region_bbox=[5, 30, 4, 31]), "PAYLOAD_INVALID"),
    (req("DEPOT_WIND_LIMIT_CHANGE", depot_id="DEP-A"), "PAYLOAD_INVALID"),
    (req("INCIDENT_FOOTPRINT_CHANGE", incident_id="INC-T",
         geometry={"type": "Polygon", "coordinates": [[[4.0, 36.7], [4.1, 36.8], [4.1, 36.7], [4.0, 36.8], [4.0, 36.7]]]}),
     "INCIDENT_GEOMETRY_INVALID"),
    (EventRequest(event_type="DEPOT_AVAILABILITY_CHANGE", payload={"depot_id": "DEP-A", "available": True},
                  data_classification="OBSERVED"), "DATA_CLASSIFICATION_MUST_BE_SYNTHETIC"),
    (req("DEPOT_AVAILABILITY_CHANGE", at=AS_OF - timedelta(hours=1), depot_id="DEP-A", available=True),
     "EVENT_BEFORE_BASELINE_AS_OF"),
])
def test_invalid_events_rejected_without_revision(r, code):
    st = mk()
    with pytest.raises(ScenarioError) as e:
        st.inject("S", r)
    assert e.value.code == "EVENT_INVALID" and any(x.startswith(code) for x in e.value.details["errors"])
    assert len(st.get("S").revisions) == 1 and st.get("S").scenario.events == []


def test_events_are_synthetic_ordered_and_traceable():
    st = mk()
    r1 = st.inject("S", req("DEPOT_AVAILABILITY_CHANGE", at=AS_OF + timedelta(minutes=30), depot_id="DEP-A",
                            available=True))
    with pytest.raises(ScenarioError) as e:
        st.inject("S", req("DEPOT_AVAILABILITY_CHANGE", at=AS_OF + timedelta(minutes=10), depot_id="DEP-A",
                           available=False))
    assert "EVENT_OUT_OF_ORDER" in e.value.details["errors"]
    with pytest.raises(ScenarioError) as e:
        st.inject("S", EventRequest(event_type="NEW_HOTSPOT", event_id="EVT-0001",
                                    payload={"hotspot_id": "H1", "lon": 4.1, "lat": 36.7}))
    assert "DUPLICATE_EVENT_ID" in e.value.details["errors"]
    r2 = st.inject("S", req("NEW_HOTSPOT", hotspot_id="H1", lon=4.1, lat=36.7))
    ev1, ev2 = r1.event, r2.event
    assert (ev1.sequence, ev2.sequence) == (1, 2) and ev1.event_id == "EVT-0001"
    for e_, r_ in ((ev1, r1), (ev2, r2)):
        assert e_.data_classification.value == "SYNTHETIC" and e_.scenario_id == "S"
        assert e_.revision_id == r_.revision.revision_id and e_.validation["status"] == "VALID"
        assert e_.provenance.source == "scenario-injection" and e_.affected_entities
    assert ev2.effective_at == r1.inputs.as_of            # default effective_at = current scenario time
    assert r2.inputs.hotspots[0]["data_classification"] == "SYNTHETIC"


def test_revision_chain_consistency():
    st = mk()
    st.inject("S", req("DEPOT_AVAILABILITY_CHANGE", depot_id="DEP-B", available=False))
    st.inject("S", req("SUSTAINED_WIND_CHANGE", wind_speed_ms=3.0))
    revs = st.get("S").revisions
    assert [r.revision.revision_id for r in revs] == ["S:0", "S:1", "S:2"]
    assert [r.revision.previous_revision_id for r in revs] == [None, "S:0", "S:1"]
    for r in revs[1:]:
        rv = r.revision
        assert rv.triggering_event_id == r.event.event_id and rv.sequence == r.event.sequence
        assert set(rv.recalculated_outputs) | set(rv.carried_over_outputs) == set(r.outputs)
        assert not set(rv.recalculated_outputs) & set(rv.carried_over_outputs)
        for k in rv.recalculated_outputs:
            assert r.outputs[k]["computed_in_revision"] == rv.revision_id


def test_deterministic_replay():
    events = [req("DEPOT_AVAILABILITY_CHANGE", depot_id="DEP-A", available=True),
              req("WIND_VECTOR_CHANGE", at=AS_OF + timedelta(minutes=5), wind_speed_ms=6.0, wind_from_deg=250.0),
              req("NEW_HOTSPOT", hotspot_id="H1", lon=4.2, lat=36.8),
              req("DEPOT_OPERATIONAL_LIMIT_CHANGE", depot_id="DEP-B", return_reserve_fraction=0.5)]
    a, b = mk(), mk()
    for e in events:
        a.inject("S", e)
        b.inject("S", e)
    assert a.replay("S")["equivalent"] is True
    fa = [store_mod._fingerprint(r) for r in a.get("S").revisions]
    fb = [store_mod._fingerprint(r) for r in b.get("S").revisions]
    assert fa == fb


# ------------------------------------------------------------------ dependency graph
def test_dependency_selection_recomputes_only_affected_outputs():
    st = mk()
    r = st.inject("S", req("DEPOT_OPERATIONAL_LIMIT_CHANGE", depot_id="DEP-B", return_reserve_fraction=0.5))
    assert r.revision.recalculated_outputs == ["M8:preliminary:INC-T:DEP-B", "M9:coverage:INC-T:DEP-B"]
    far = [LON0 + 0.30, LAT0 - 0.05, LON0 + 0.40, LAT0 + 0.05]
    r = st.inject("S", req("WIND_VECTOR_CHANGE", wind_speed_ms=5.0, wind_from_deg=0.0, region_bbox=far))
    assert r.revision.recalculated_outputs == ["M8:preliminary:INC-U:DEP-A", "M9:coverage:INC-U:DEP-A"]
    assert "M4" in r.event.required_recalculations and "M5:UNSUPPORTED_MODULE_MISSING" in r.event.unsupported_recalculations


def test_hotspot_does_not_fabricate_missing_modules():
    st = mk()
    r = st.inject("S", req("NEW_HOTSPOT", hotspot_id="H1", lon=4.1, lat=36.7, frp_mw=12.0))
    assert r.revision.recalculated_outputs == [] and r.event.required_recalculations == []
    assert {"M1:UNSUPPORTED_MODULE_MISSING", "M2:UNSUPPORTED_MODULE_MISSING", "M3:UNSUPPORTED_MODULE_MISSING"} \
        <= set(r.revision.unsupported_outputs)
    assert "M9:UNSUPPORTED_UPSTREAM_MODULE_MISSING:via_M3" in r.revision.unsupported_outputs
    assert "HOTSPOT_STORED_NOT_PROPAGATED_M1_M3_MISSING" in r.revision.quality_flags
    assert r.outputs == st.get("S").revisions[0].outputs


# ------------------------------------------------------------------ concurrency, atomicity, recovery
def test_stale_results_are_rejected_and_nothing_is_half_applied():
    st = mk()
    p = st.prepare("S", req("DEPOT_AVAILABILITY_CHANGE", depot_id="DEP-A", available=False))
    st.inject("S", req("DEPOT_AVAILABILITY_CHANGE", depot_id="DEP-B", available=False))
    before = (len(st.get("S").revisions), len(st.get("S").scenario.events))
    with pytest.raises(ScenarioError) as e:
        st.publish(p)
    assert e.value.code == "STALE_REVISION"
    assert (len(st.get("S").revisions), len(st.get("S").scenario.events)) == before
    with pytest.raises(ScenarioError) as e:
        st.inject("S", EventRequest(event_type="NEW_HOTSPOT", payload={"hotspot_id": "H", "lon": 4.1, "lat": 36.7},
                                    expected_revision_id="S:0"))
    assert e.value.code == "STALE_REVISION"


def test_stale_mission_state_rejected():
    st, host = mk(), Host()
    sim = flying(st, host)
    p = st.prepare("S", req("SUSTAINED_WIND_CHANGE", wind_speed_ms=4.0), host)
    sim.step(5)
    with pytest.raises(ScenarioError) as e:
        st.publish(p, host)
    assert e.value.code == "STALE_MISSION_STATE" and len(st.get("S").revisions) == 1 and sim.state == S.SURVEY


def test_failed_recalculation_keeps_previous_revision(monkeypatch):
    st = mk()
    def boom(*a, **k):
        raise RuntimeError("synthetic failure")
    monkeypatch.setattr(store_mod, "compute_pair", boom)
    with pytest.raises(ScenarioError) as e:
        st.inject("S", req("DEPOT_AVAILABILITY_CHANGE", depot_id="DEP-A", available=False))
    rec = st.get("S")
    assert e.value.code == "RECALCULATION_FAILED" and rec.current.revision.revision_id == "S:0"
    assert rec.scenario.events == [] and rec.failures[0]["error"].startswith("RuntimeError")
    monkeypatch.undo()
    r = st.inject("S", req("DEPOT_AVAILABILITY_CHANGE", depot_id="DEP-A", available=False))
    assert r.revision.revision_id == "S:1"


# ------------------------------------------------------------------ ground-state launch gate
def test_ground_gate_depot_availability_blocks_launch():
    st, host = mk(), Host()
    sim = mission(st, host)
    mid = sim.mission.mission_id
    r = st.inject("S", req("DEPOT_AVAILABILITY_CHANGE", depot_id="DEP-A", available=False), host)
    eff = effect(r, mid)
    assert eff["action"] == "LAUNCH_GATE_REEVALUATED" and eff["simulated_launch_decision"] == "SIMULATED_NO_GO"
    new = host.get(mid)
    assert new is not sim and new.state == S.PLANNED and new.run == 1 and new.mission.revision_id == "S:1"
    with pytest.raises(Exception) as e:
        new.command("start")
    assert getattr(e.value, "code", "") == "MISSION_NOT_SIMULATION_FEASIBLE"
    r = st.inject("S", req("DEPOT_AVAILABILITY_CHANGE", depot_id="DEP-A", available=True), host)
    assert effect(r, mid)["simulated_launch_decision"] == "SIMULATED_GO"
    host.get(mid).command("start")


def test_ground_gate_low_battery_blocks_and_unknown_battery_is_not_go():
    st, host = mk(), Host()
    sim = mission(st, host)
    r = st.inject("S", req("BATTERY_STATE_CHANGE", mission_id=sim.mission.mission_id, battery_pct=21.0), host)
    eff = effect(r, sim.mission.mission_id)
    assert eff["status"] == "SIMULATION_INFEASIBLE" and "RETURN_RESERVE_VIOLATED" in eff["reason_codes"]
    r = st.inject("S", req("BATTERY_STATE_CHANGE", mission_id=sim.mission.mission_id, battery_pct=20.0), host)
    assert "NO_USABLE_BATTERY_ABOVE_RESERVE" in effect(r, sim.mission.mission_id)["reason_codes"]
    unk = mission(st, host, dep="DEP-N")                       # depot battery UNKNOWN
    assert unk.mission.feasibility.status == FS.UNKNOWN
    r = st.inject("S", req("GUST_CHANGE", gust_ms=3.0), host)
    eff = effect(r, unk.mission.mission_id)
    assert eff["status"] == "UNKNOWN" and eff["simulated_launch_decision"] == "SIMULATED_UNDETERMINED"
    with pytest.raises(Exception) as e:
        host.get(unk.mission.mission_id).command("start")
    assert getattr(e.value, "code", "") == "MISSION_NOT_SIMULATION_FEASIBLE"


def test_ground_gate_wind_and_gust_changes():
    st, host = mk(), Host()
    sim = mission(st, host)
    mid = sim.mission.mission_id
    r = st.inject("S", req("GUST_CHANGE", gust_ms=20.0), host)
    assert effect(r, mid)["simulated_launch_decision"] == "SIMULATED_GO"          # no gust limit: flagged only
    assert r.outputs["M9:coverage:INC-T:DEP-A"]["status"] == "SIMULATION_FEASIBLE"
    r = st.inject("S", req("DEPOT_WIND_LIMIT_CHANGE", depot_id="DEP-A", max_gust_ms=15.0), host)
    assert effect(r, mid)["simulated_launch_decision"] == "SIMULATED_NO_GO"
    assert "GUST_LIMIT_EXCEEDED" in effect(r, mid)["reason_codes"]
    assert r.outputs["M9:coverage:INC-T:DEP-A"]["status"] == "SIMULATION_INFEASIBLE"
    assert r.outputs["M9:coverage:INC-T:DEP-B"]["status"] == "SIMULATION_FEASIBLE"   # DEP-B limit unknown
    r = st.inject("S", req("SUSTAINED_WIND_CHANGE", wind_speed_ms=15.0), host)
    assert "WIND_LIMIT_EXCEEDED" in effect(r, mid)["reason_codes"]


def test_ground_footprint_change_requires_replan():
    st, host = mk(), Host()
    sim = mission(st, host)
    r = st.inject("S", req("INCIDENT_FOOTPRINT_CHANGE", incident_id="INC-T", geometry=geo(translate(RECT, 0, 900))),
                  host)
    assert effect(r, sim.mission.mission_id)["action"] == "REPLAN_REQUIRED" and sim.state == S.REPLAN_REQUIRED


# ------------------------------------------------------------------ in-flight replanning
def test_in_flight_continue_is_retimed_and_coverage_preserved():
    st, host = mk(), Host()
    sim = flying(st, host)
    covered = sim.covered_target().area
    remaining = sim.track.total_s - sim.elapsed_s
    r = st.inject("S", req("DEPOT_WIND_LIMIT_CHANGE", depot_id="DEP-A", max_sustained_wind_ms=15.0), host)
    rp = effect(r, sim.mission.mission_id)["replanning"]
    cont = next(o for o in rp["options"] if o["kind"] == "CONTINUE_CURRENT_MISSION")
    assert cont["status"] == "SIMULATION_FEASIBLE" and cont["duration_s"] == pytest.approx(remaining, rel=1e-6)
    assert rp["preserved_covered_area_m2"] == pytest.approx(covered)
    assert all(o["total_covered_area_m2"] >= covered - 1e-6 for o in rp["options"])
    assert sim.state == S.REPLAN_REQUIRED and rp["parent_state_after"] == "REPLAN_REQUIRED"
    succ = host.get(rp["successor_mission_id"])
    assert succ.mission.parent_mission_id == sim.mission.mission_id and succ.state == S.SURVEY
    assert succ.history[0].covered_area_m2 == pytest.approx(covered)
    assert succ.history[0].battery_pct == pytest.approx(sim.history[-1].battery_pct)
    assert succ.history[0].sim_time == sim.history[-1].sim_time
    succ.run_to_end()
    last = succ.history[-1]
    assert last.state == S.COMPLETED and last.covered_area_m2 >= covered
    assert (last.lon, last.lat) == pytest.approx((LON0, LAT0), abs=1e-9)
    assert last.coverage_fraction == pytest.approx(1.0, abs=1e-6)


def test_in_flight_wind_change_replans_and_paused_successor_stays_paused():
    st, host = mk(), Host()
    sim = flying(st, host)
    sim.command("pause")
    r = st.inject("S", req("WIND_VECTOR_CHANGE", wind_speed_ms=6.0, wind_from_deg=270.0), host)
    rp = effect(r, sim.mission.mission_id)["replanning"]
    assert rp["outcome"] in ("CONTINUE_CURRENT_MISSION", "MODIFY_REMAINING_ROUTE") and rp["decision"] == "SIMULATED_GO"
    assert host.get(rp["successor_mission_id"]).state == S.PAUSED
    durations = {o["kind"]: o["duration_s"] for o in rp["options"]}
    assert set(durations) >= {"CONTINUE_CURRENT_MISSION", "EARLY_RETURN"}


def test_depot_limit_change_in_flight_triggers_replan_but_availability_does_not():
    st, host = mk(), Host()
    sim = flying(st, host)
    r = st.inject("S", req("DEPOT_AVAILABILITY_CHANGE", depot_id="DEP-A", available=False), host)
    assert effect(r, sim.mission.mission_id)["reason"] == "NOT_APPLICABLE_IN_FLIGHT_GROUND_STATE_ONLY"
    assert sim.state == S.SURVEY
    r = st.inject("S", req("DEPOT_OPERATIONAL_LIMIT_CHANGE", depot_id="DEP-A", return_reserve_fraction=0.30), host)
    assert effect(r, sim.mission.mission_id)["action"] == "REPLANNED"


def test_early_return_when_battery_only_allows_return():
    st, host = mk(), Host()
    sim = flying(st, host)
    stt = in_flight_state(sim)
    d_er = geodesic(stt.lon, stt.lat, LON0, LAT0)[0] / TAS
    pct = 100.0 * (0.20 + (d_er + 2.0) / 3300.0)
    covered = sim.covered_target().area
    r = st.inject("S", req("BATTERY_STATE_CHANGE", mission_id=sim.mission.mission_id, battery_pct=pct), host)
    rp = effect(r, sim.mission.mission_id)["replanning"]
    assert rp["outcome"] == "EARLY_RETURN" and "BATTERY_SET_BY_SCENARIO_EVENT" in rp["quality_flags"]
    cont = next(o for o in rp["options"] if o["kind"] == "CONTINUE_CURRENT_MISSION")
    assert cont["status"] == "SIMULATION_INFEASIBLE" and "RETURN_RESERVE_VIOLATED" in cont["reason_codes"]
    succ = host.get(rp["successor_mission_id"])
    assert succ.state == S.RETURN
    succ.run_to_end()
    assert succ.state == S.COMPLETED and succ.history[-1].covered_area_m2 == pytest.approx(covered)
    assert succ.history[-1].battery_time_remaining_s == pytest.approx(2.0, abs=1e-6)


def test_no_modeled_return_is_a_structured_simulated_emergency():
    st, host = mk(), Host()
    sim = flying(st, host)
    r = st.inject("S", req("SUSTAINED_WIND_CHANGE", wind_speed_ms=15.0), host)
    rp = effect(r, sim.mission.mission_id)["replanning"]
    assert rp["outcome"] == "NO_MODELED_RETURN_FEASIBLE" and rp["decision"] == "SIMULATED_NO_GO"
    assert rp["selected_option"] is None and rp["successor_mission_id"] is None
    assert "SIMULATED_EMERGENCY_OUTCOME" in rp["reason_codes"]
    assert all(o["status"] == "SIMULATION_INFEASIBLE" for o in rp["options"] if o["status"] != "UNAVAILABLE")
    assert sim.state == S.SIMULATED_MISSION_FAILURE
    assert sim.history[-1].reason_codes == ["SIMULATED_MISSION_FAILURE_DECLARED", "NO_MODELED_RETURN_FEASIBLE"]


def test_missing_battery_state_gives_unknown():
    from app.modules.simulation.config import SimulationConfig
    st, host = mk(), Host()
    st.inject("S", req("BATTERY_STATE_CHANGE", depot_id="DEP-A", battery_pct=100.0))
    sim = mission(st, host, sim_cfg=SimulationConfig(allow_non_feasible=True))
    sim.battery = type(sim.battery)(None, sim.battery.max_battery_s, sim.battery.reserve_fraction)
    sim.command("start")
    sim.step(400)
    r = st.inject("S", req("SUSTAINED_WIND_CHANGE", wind_speed_ms=2.0), host)
    rp = effect(r, sim.mission.mission_id)["replanning"]
    assert rp["outcome"] == "UNKNOWN" and rp["reason_codes"] == ["SIMULATED_BATTERY_STATE_UNKNOWN"]
    assert rp["successor_mission_id"] is None and sim.state == S.REPLAN_REQUIRED


def test_missing_position_gives_unknown():
    st, host = mk(), Host()
    sim = flying(st, host)
    stt = in_flight_state(sim)
    stt.lon = stt.lat = None
    rec = st.get("S")
    ctx = st.context(rec, rec.current.inputs, "S:0")
    res, opt = replan(sim, stt, depot=ctx.depots["DEP-A"], weather=ctx.weather, as_of=AS_OF,
                      fcfg=FeasibilityConfig(), scenario_id="S", revision_id="S:0", event_id="E")
    assert res.outcome == "UNKNOWN" and opt is None and "SIMULATED_POSITION_UNKNOWN" in res.reason_codes
    assert res.preserved_covered_area_m2 == pytest.approx(sim.covered_target().area)


def test_footprint_change_in_flight_preserves_coverage_inside_new_target():
    st, host = mk(), Host()
    sim = flying(st, host)
    new = translate(RECT, 500, 0)
    r = st.inject("S", req("INCIDENT_FOOTPRINT_CHANGE", incident_id="INC-T", geometry=geo(new)), host)
    rp = effect(r, sim.mission.mission_id)["replanning"]
    succ = host.get(rp["successor_mission_id"])
    assert succ.target_area_m2 == pytest.approx(new.area, rel=1e-6)
    assert succ.history[0].covered_area_m2 == pytest.approx(rp["preserved_covered_area_m2"])
    assert rp["preserved_covered_area_m2"] < sim.covered_target().area     # part of the old coverage is outside


def test_unaffected_mission_is_left_alone():
    st, host = mk(), Host()
    sim = flying(st, host)
    far = [LON0 + 0.30, LAT0 - 0.05, LON0 + 0.40, LAT0 + 0.05]
    r = st.inject("S", req("SUSTAINED_WIND_CHANGE", wind_speed_ms=15.0, region_bbox=far), host)
    assert r.revision.mission_effects == [] and sim.state == S.SURVEY


# ------------------------------------------------- replanning: failure path, reduced coverage, priority sector
from shapely.geometry import box, shape as _shape                     # noqa: E402

from app.modules.coverage.planner import CoveragePlanningError         # noqa: E402
from app.modules.scenarios import replan as replan_mod                  # noqa: E402
from test_m9_coverage import LM                                         # noqa: E402


def _replan(st, sim, stt):
    rec = st.get("S")
    ctx = st.context(rec, rec.current.inputs, rec.current.revision.revision_id)
    return replan(sim, stt, depot=ctx.depots["DEP-A"], weather=ctx.weather, as_of=AS_OF,
                  fcfg=FeasibilityConfig(), scenario_id="S", revision_id="S:0", event_id="E-TEST")


def _budget_limited_battery(st, sim):
    """Battery % whose budget lies between an early return and the rest of the full plan
    (so only a reduced remaining plan can use it). Derived from the model itself, not invented."""
    res, _ = _replan(st, sim, in_flight_state(sim))
    d = {o["kind"]: o["duration_s"] for o in res.options if o["duration_s"] is not None}
    full = min(v for k, v in d.items() if k != "EARLY_RETURN")
    avail = (d["EARLY_RETURN"] + full) / 2.0
    assert d["EARLY_RETURN"] < avail < full
    return 100.0 * (0.20 + avail / 3300.0)


def test_failed_coverage_replan_is_reported_and_never_selected(monkeypatch):
    st, host = mk(), Host()
    sim = flying(st, host)

    def boom(*a, **k):
        raise CoveragePlanningError("forced failure for the test", {"reason": "FORCED"})
    monkeypatch.setattr(replan_mod, "plan_coverage", boom)
    res, opt = _replan(st, sim, in_flight_state(sim))
    failed = [o for o in res.options if o["status"] == "UNAVAILABLE"]
    assert [o["kind"] for o in failed] == ["MODIFY_REMAINING_ROUTE"]
    assert "COVERAGE_REPLAN_FAILED" in failed[0]["reason_codes"] and failed[0]["return_feasible"] is False
    assert res.options[-1]["status"] == "UNAVAILABLE"                 # listed after every evaluated option
    assert res.selected_option in ("CONTINUE_CURRENT_MISSION", "EARLY_RETURN") and opt is not None
    assert res.decision.value == "SIMULATED_GO"                        # the other options still decide
    assert res.preserved_covered_area_m2 == pytest.approx(sim.covered_target().area)


def test_reduce_remaining_coverage_when_the_budget_allows_only_part():
    st, host = mk(), Host()
    sim = flying(st, host)
    pct = _budget_limited_battery(st, sim)
    res, opt = _replan(st, sim, in_flight_state(sim, battery_override=pct))
    by = {o["kind"]: o for o in res.options}
    assert by["CONTINUE_CURRENT_MISSION"]["status"] == "SIMULATION_INFEASIBLE"
    red = by["REDUCE_REMAINING_COVERAGE"]
    assert red["status"] == "SIMULATION_FEASIBLE" and red["partial"] is True
    assert by["EARLY_RETURN"]["total_coverage_fraction"] < red["total_coverage_fraction"] < 1.0
    assert res.selected_option == "REDUCE_REMAINING_COVERAGE" and opt.kind == "REDUCE_REMAINING_COVERAGE"
    assert red["battery_margin_s"] >= 0.0


def test_priority_sector_is_kept_and_flown_first_after_replanning():
    st, host = mk(), Host()
    sim = flying(st, host)
    pct = _budget_limited_battery(st, sim)
    stt = in_flight_state(sim, battery_override=pct)
    # without a sector: where does the selected reduced plan leave a gap?
    res0, opt0 = _replan(st, sim, stt)
    gap = sim.coverage.target.difference(opt0.covered_total)
    gap = max(getattr(gap, "geoms", [gap]), key=lambda g: g.area)
    # sector: a polygonal strip on the drone's side (west). A bounding-box corner is not
    # necessarily part of a concave gap and can intersect it only as a zero-area line.
    x0, y0, x1, y1 = gap.bounds
    sector = gap.intersection(box(x0, y0, x0 + min(500.0, (x1 - x0) / 4), y1))
    sector = max(
        (part for part in getattr(sector, "geoms", [sector])
         if part.geom_type in {"Polygon", "MultiPolygon"} and part.area > 0),
        key=lambda part: part.area,
    )
    assert sector.area > 0
    prio = geo(sector)
    f0 = opt0.covered_total.intersection(LM.to_metric(_shape(prio))).area / sector.area
    # the same mission, now carrying that critical sector (as POST /missions stores it)
    sim.mission = sim.mission.model_copy(update={"priority_geometry": prio})
    res1, opt1 = _replan(st, sim, stt)
    assert "PRIORITY_SECTOR_FIRST" in res1.quality_flags
    assert all(o["priority_coverage_fraction"] is not None for o in res1.options if o["status"] != "UNAVAILABLE")
    sel = next(o for o in res1.options if o["kind"] == res1.selected_option)
    assert sel["status"] == "SIMULATION_FEASIBLE"
    assert sel["priority_coverage_fraction"] > f0 + 0.5               # the sector is now flown
    best = max(o["priority_coverage_fraction"] for o in res1.options if o["status"] == "SIMULATION_FEASIBLE")
    assert sel["priority_coverage_fraction"] == pytest.approx(best)   # critical sector first
    sel0 = next(o for o in res0.options if o["kind"] == res0.selected_option)
    assert sel["total_coverage_fraction"] <= sel0["total_coverage_fraction"]   # traded for total coverage
    assert any("priority" in line for line in res1.comparison_method)
    assert all(o["priority_coverage_fraction"] is None for o in res0.options)


def test_priority_sector_survives_into_the_successor_mission():
    st, host = mk(), Host()
    rec = st.get("S")
    ctx = st.context(rec, rec.current.inputs, rec.current.revision.revision_id)
    g = incident_geometry("INC-T", st.incidents, rec.current.inputs)
    prio = geo(box(300, -700, 1000, 700))
    cov = plan_coverage(g, "INC-T", ctx.depots["DEP-A"], ctx.weather, rec.current.inputs.as_of, scenario_id="S",
                        revision_id=rec.current.revision.revision_id, priority_geometry=prio)
    sim = build_simulation(cov, g, ctx.depots["DEP-A"], None, FeasibilityConfig(), priority_geometry=prio)
    plain = build_simulation(cov, g, ctx.depots["DEP-A"], None, FeasibilityConfig())
    assert sim.mission.priority_geometry == prio and plain.mission.priority_geometry is None
    assert sim.mission.mission_id != plain.mission.mission_id          # the sector is part of the identity
    host.m[sim.mission.mission_id] = sim
    st.attach_mission("S", sim, FeasibilityConfig())
    sim.command("start")
    sim.step(400)
    r = st.inject("S", req("WIND_VECTOR_CHANGE", wind_speed_ms=6.0, wind_from_deg=270.0), host)
    rp = effect(r, sim.mission.mission_id)["replanning"]
    assert "PRIORITY_SECTOR_FIRST" in rp["quality_flags"]
    succ = host.get(rp["successor_mission_id"])
    assert succ.mission.priority_geometry == prio
