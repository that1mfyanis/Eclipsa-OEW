"""Stage 3 / P4: M8 simulated feasibility. All fixtures SYNTHETIC."""

import math
from datetime import timedelta, timezone, datetime
from pathlib import Path

import pytest

from app.core.contracts import (
    DataClassification, FeasibilityStatus as FS, MissionRoute, RouteSegment, SegmentKind, SimulatedDecision as SD,
    SimulationOverrides, Waypoint,
)
from app.core.geo import destination
from app.modules.feasibility.adverse import compare_adverse
from app.modules.feasibility.battery import available_simulation_s, battery_budget
from app.modules.feasibility.config import AdverseWeatherConfig, FeasibilityConfig, SyntheticEnergyModel
from app.modules.feasibility.evaluator import evaluate_route
from app.modules.feasibility.preliminary import evaluate_preliminary
from app.modules.feasibility.ranking import rank_depots
from app.modules.feasibility.reachability import reachability
from app.modules.feasibility.wind import ground_speed, turn_duration
from app.modules.weather.sampler import GridWeather, wind_vector

from m8_fixtures import AS_OF, TAS, depot, no_weather, out_and_back, provider


def run(d, route=None, prov=None, **kw):
    return evaluate_route(route or out_and_back(d), d, prov or provider(), AS_OF, **kw)


# ------------------------------------------------------------------ battery-time proxy
@pytest.mark.parametrize("pct,minutes", [(100, 44.0), (50, 16.5), (20, 0.0), (10, 0.0), (75, 30.25)])
def test_battery_time_proxy_exact_formula(pct, minutes):
    assert available_simulation_s(pct, 55 * 60, 0.20) == pytest.approx(55.0 * max(0.0, pct / 100.0 - 0.20) * 60)
    assert available_simulation_s(pct, 55 * 60, 0.20) / 60 == pytest.approx(minutes)


def test_return_reserve_calculation():
    b = battery_budget(100.0, 3300.0, 0.20, required_s=1650.0)
    assert b.available_s == pytest.approx(2640.0)
    assert b.margin_s == pytest.approx(990.0)
    assert b.end_battery_pct == pytest.approx(50.0) and b.reserve_satisfied
    over = battery_budget(100.0, 3300.0, 0.20, required_s=2700.0)
    assert over.reserve_satisfied is False and over.end_battery_pct < 20.0


def test_battery_at_or_below_reserve_is_infeasible():
    r = run(depot(battery_pct=20.0))
    assert r.status == FS.SIMULATION_INFEASIBLE and "NO_USABLE_BATTERY_ABOVE_RESERVE" in r.reason_codes


# ------------------------------------------------------------------ unknown inputs
def test_missing_battery_is_unknown_not_assumed():
    r = run(depot(battery_pct=None))
    assert r.status == FS.UNKNOWN and r.decision == SD.SIMULATED_UNDETERMINED
    assert "BATTERY_STATE_UNKNOWN" in r.reason_codes and r.battery.available_s is None
    assert r.inputs_used["battery_pct"]["source"] == "missing"


def test_missing_availability_is_unknown_and_unavailable_is_infeasible():
    assert run(depot(available=None)).status == FS.UNKNOWN
    r = run(depot(available=False))
    assert r.status == FS.SIMULATION_INFEASIBLE and "DEPOT_UNAVAILABLE" in r.reason_codes


def test_overrides_are_labelled_synthetic():
    d = depot(available=None, battery_pct=None)
    r = run(d, overrides=SimulationOverrides(available=True, battery_pct=80))
    assert r.status == FS.SIMULATION_FEASIBLE
    assert r.inputs_used["battery_pct"]["classification"] == "SYNTHETIC"
    assert r.inputs_used["battery_pct"]["source"] == "explicit_simulation_input"


def test_exceeds_budget_even_at_full_battery_is_infeasible_despite_unknowns():
    d = depot(available=None, battery_pct=None)
    r = run(d, out_and_back(d, dist_m=30_000))   # 60 km at 18 m/s > 44 min
    assert r.status == FS.SIMULATION_INFEASIBLE
    assert "EXCEEDS_BUDGET_EVEN_AT_FULL_BATTERY" in r.reason_codes


def test_missing_gust_limit_is_flagged_not_invented():
    r = run(depot())
    assert r.status == FS.SIMULATION_FEASIBLE
    assert "GUST_LIMIT_UNKNOWN" in r.quality_flags and "GUST_NOT_EVALUATED" in r.quality_flags
    assert r.gust_constraints["max_gust_ms"] is None and r.gust_constraints["evaluated"] is False
    strict = run(depot(), config=FeasibilityConfig(require_gust_check=True))
    assert strict.status == FS.UNKNOWN and "GUST_LIMIT_UNKNOWN" in strict.reason_codes


def test_missing_weather_is_unknown():
    r = run(depot(), prov=no_weather)
    assert r.status == FS.UNKNOWN and "WEATHER_UNAVAILABLE" in r.reason_codes and r.durations.total_s is None


def test_stale_weather_is_unknown():
    r = run(depot(), prov=provider(age_s=4 * 3600))
    assert r.status == FS.UNKNOWN and "WEATHER_STALE" in r.reason_codes
    assert r.weather_quality.max_age_s == 4 * 3600 and r.weather_quality.stale


def test_weather_grid_distance_reported_and_enforced():
    ok = run(depot(), prov=provider(distance_m=42_000))
    assert ok.weather_quality.max_distance_m == 42_000 and ok.status == FS.SIMULATION_FEASIBLE
    far = run(depot(), prov=provider(distance_m=90_000))
    assert far.status == FS.UNKNOWN and "WEATHER_TOO_FAR" in far.reason_codes


def test_grid_sampler_no_future_leakage_and_age():
    t0 = datetime(2026, 12, 1, 20, 0, tzinfo=timezone.utc)
    rows = [{"grid_id": "G", "lon": 4.0, "lat": 36.7, "valid_at": t0 + timedelta(hours=h),
             "wind_speed_kmh": 10.0 * (h + 1), "wind_from_deg": 0.0, "provenance": {"row": h + 1}} for h in range(3)]
    gw = GridWeather(rows)
    s = gw.sample(4.1, 36.7, t0 + timedelta(hours=1, minutes=30))
    assert s.valid_at == t0 + timedelta(hours=1) and s.age_s == 1800 and s.source_wind_speed_kmh == 20.0
    assert s.distance_m == pytest.approx(8_940, rel=0.01)
    assert gw.sample(4.0, 36.7, t0 - timedelta(minutes=1)) is None
    late = gw.sample(4.0, 36.7, t0 + timedelta(hours=5))
    assert "WEATHER_HOURLY_GAP_AT_GRID" in late.quality_flags


# ------------------------------------------------------------------ wind
def test_wind_vector_from_convention():
    u, v = wind_vector(10.0, 0.0)          # FROM north -> air moves south
    assert u == pytest.approx(0.0, abs=1e-12) and v == pytest.approx(-10.0)
    u, v = wind_vector(10.0, math.pi / 2)  # FROM east -> air moves west
    assert u == pytest.approx(-10.0) and v == pytest.approx(0.0, abs=1e-12)


def test_headwind_tailwind_crosswind():
    u, v = wind_vector(5.0, 0.0)  # from north
    assert ground_speed(TAS, 0.0, u, v).ground_speed_ms == pytest.approx(TAS - 5)        # heading north: headwind
    assert ground_speed(TAS, math.pi, u, v).ground_speed_ms == pytest.approx(TAS + 5)    # heading south: tailwind
    g = ground_speed(TAS, math.pi / 2, u, v)                                              # heading east: crosswind
    assert g.ground_speed_ms == pytest.approx(math.sqrt(TAS ** 2 - 25)) and abs(g.cross_ms) == pytest.approx(5)


def test_headwind_return_costs_more_than_calm():
    d = depot()
    calm = run(d, out_and_back(d, course_deg=180), provider())
    windy = run(d, out_and_back(d, course_deg=180), provider(speed_ms=8.0, from_deg=0.0))  # return leg into wind
    assert windy.durations.return_s > calm.durations.return_s > windy.durations.outbound_s


def test_crosswind_exceeding_airspeed_is_infeasible():
    d = depot(max_sustained_wind_ms=40.0)
    r = run(d, out_and_back(d, course_deg=0), provider(speed_ms=TAS + 1, from_deg=90))
    assert r.status == FS.SIMULATION_INFEASIBLE and "CROSSWIND_EXCEEDS_AIRSPEED" in r.reason_codes


def test_no_forward_progress_is_infeasible():
    d = depot(max_sustained_wind_ms=40.0)
    r = run(d, out_and_back(d, course_deg=0), provider(speed_ms=TAS + 1, from_deg=0))
    assert "NO_FORWARD_PROGRESS" in r.reason_codes and r.status == FS.SIMULATION_INFEASIBLE


def test_sustained_wind_limit():
    r = run(depot(), prov=provider(speed_ms=12.0))  # limit 42 km/h = 11.67 m/s
    assert r.status == FS.SIMULATION_INFEASIBLE and "WIND_LIMIT_EXCEEDED" in r.reason_codes


def test_gust_limit_violation():
    d = depot(max_gust_ms=10.0)
    r = run(d, prov=provider(speed_ms=3.0, gust_ms=15.0))
    assert r.status == FS.SIMULATION_INFEASIBLE and "GUST_LIMIT_EXCEEDED" in r.reason_codes
    ok = run(d, prov=provider(speed_ms=3.0, gust_ms=8.0))
    assert ok.status == FS.SIMULATION_FEASIBLE and ok.gust_constraints["evaluated"] is True


def test_max_speed_constraints():
    r = run(depot(max_ground_speed_ms=20.0), prov=provider(speed_ms=5.0, from_deg=0.0))  # tailwind leg 23 m/s
    assert "GROUND_SPEED_LIMIT_EXCEEDED" in r.reason_codes and r.status == FS.SIMULATION_INFEASIBLE
    r2 = run(depot(max_airspeed_ms=15.0))
    assert "CRUISE_EXCEEDS_MAX_AIRSPEED" in r2.reason_codes


# ------------------------------------------------------------------ routes
def test_invalid_route_segments():
    d = depot()
    good = out_and_back(d, survey_m=1000)
    # drop the survey leg: return now starts where the survey ended, not where outbound ended
    broken = good.model_copy(update={"segments": [good.segments[0],
                                                  good.segments[2].model_copy(update={"index": 1})]})
    r = run(d, broken)
    assert r.status == FS.SIMULATION_INFEASIBLE and "ROUTE_DISCONTINUOUS" in r.reason_codes
    no_return = good.model_copy(update={"segments": good.segments[:2]})
    r2 = run(d, no_return)
    assert {"ROUTE_MISSING_RETURN", "ROUTE_NOT_ENDING_AT_DEPOT"} <= set(r2.reason_codes)
    empty = run(d, good.model_copy(update={"segments": []}))
    assert "ROUTE_EMPTY" in empty.reason_codes and empty.status == FS.SIMULATION_INFEASIBLE


def test_complete_mission_duration_breakdown_calm():
    d = depot()
    r = run(d, out_and_back(d, dist_m=5000, survey_m=2000))
    assert r.durations.outbound_s == pytest.approx(5000 / TAS, rel=1e-4)
    assert r.durations.survey_s == pytest.approx(2000 / TAS, rel=1e-4)
    assert r.durations.total_s == pytest.approx(
        r.durations.outbound_s + r.durations.survey_s + r.durations.turn_s + r.durations.transit_s + r.durations.return_s)
    assert r.battery.required_s == r.durations.total_s
    assert r.status == FS.SIMULATION_FEASIBLE and r.decision == SD.SIMULATED_GO


def test_return_reserve_checked_over_whole_route():
    d = depot(battery_pct=40.0)  # 0.20*3300 = 660 s budget
    r = run(d, out_and_back(d, dist_m=4000, survey_m=4000))  # ~ (4000+4000+~5657)/18 > 660 s
    assert r.status == FS.SIMULATION_INFEASIBLE and "RETURN_RESERVE_VIOLATED" in r.reason_codes


def test_turn_segment_calm_equals_length_over_tas_and_wind_changes_it():
    dur, reason, _ = turn_duration(TAS, 565.0, 0.0, math.pi, 1, 0.0, 0.0, 12)
    assert reason is None and dur == pytest.approx(565.0 / TAS)
    u, v = wind_vector(8.0, 0.0)
    dur_w, _, _ = turn_duration(TAS, 565.0, 0.0, math.pi, 1, u, v, 12)
    assert dur_w != pytest.approx(dur)


# ------------------------------------------------------------------ energy model
def _energy(**kw):
    base = dict(capacity_wh=500.0, reserve_pct=20.0, model_version="syn-e-1", provenance="test",
                power_w={"OUTBOUND": 300.0, "SURVEY": 350.0, "TURN": 400.0, "TRANSIT": 300.0, "RETURN": 300.0})
    base.update(kw)
    return SyntheticEnergyModel(**base)


def test_optional_wh_model():
    d = depot()
    r = run(d, out_and_back(d, dist_m=5000, survey_m=2000), config=FeasibilityConfig(energy_model=_energy()))
    e = r.energy
    assert e.available and e.data_classification == DataClassification.SYNTHETIC
    assert e.by_kind_wh["SURVEY"] == pytest.approx(350.0 * r.durations.survey_s / 3600)
    assert e.remaining_wh == pytest.approx(500.0 - e.total_wh) and e.reserve_wh == 100.0
    tight = run(d, out_and_back(d, dist_m=5000, survey_m=2000),
                config=FeasibilityConfig(energy_model=_energy(capacity_wh=e.total_wh)))  # nothing left for reserve
    assert "ENERGY_RESERVE_VIOLATED" in tight.reason_codes and tight.status == FS.SIMULATION_INFEASIBLE


def test_missing_energy_parameters_fall_back_to_time_proxy():
    r = run(depot(), config=FeasibilityConfig(energy_model=SyntheticEnergyModel(capacity_wh=500.0)))
    assert r.energy.available is False and r.energy.reason.startswith("ENERGY_PARAMETERS_MISSING")
    assert "power_w.SURVEY" in r.energy.reason and r.energy.total_wh is None
    assert r.status == FS.SIMULATION_FEASIBLE and r.battery.margin_s is not None
    assert run(depot()).energy.reason == "ENERGY_MODEL_NOT_CONFIGURED"


# ------------------------------------------------------------------ preliminary, ranking, adverse, reachability
SQUARE_KM = {"type": "Polygon", "coordinates": [[[4.05, 36.70], [4.06, 36.70], [4.06, 36.709], [4.05, 36.709], [4.05, 36.70]]]}


def test_preliminary_pass_never_issues_go():
    r = evaluate_preliminary(SQUARE_KM, "INC-T", depot(), provider(), AS_OF)
    assert r.status == FS.UNKNOWN and r.decision == SD.SIMULATED_UNDETERMINED
    assert "PRELIMINARY_PASS_FINAL_ROUTE_REQUIRED" in r.reason_codes and r.route.virtual
    assert r.informational["lower_bound_survey_length_m"] == pytest.approx(r.informational["incident_area_m2"] / 450)


def test_preliminary_lower_bound_failure_is_no_go():
    far = {"type": "Polygon", "coordinates": [[[4.60, 36.70], [4.61, 36.70], [4.61, 36.71], [4.60, 36.71], [4.60, 36.70]]]}
    r = evaluate_preliminary(far, "INC-FAR", depot(), provider(), AS_OF)
    assert r.status == FS.SIMULATION_INFEASIBLE and r.decision == SD.SIMULATED_NO_GO
    assert "PRELIMINARY_LOWER_BOUND_FAILS" in r.reason_codes


def test_depot_comparison_is_not_straight_line_only_and_deterministic():
    near_but_down = depot("A-NEAR", available=False, lon=4.04, lat=36.70)
    farther_ok = depot("B-FAR", lon=3.98, lat=36.70)
    unknown = depot("C-UNK", battery_pct=None, lon=4.05, lat=36.69)
    res = [evaluate_preliminary(SQUARE_KM, "INC-T", d, provider(), AS_OF) for d in (near_but_down, farther_ok, unknown)]
    order = [x["depot_id"] for x in rank_depots(res, AS_OF).ranked]
    assert order[0] == "B-FAR" and order[-1] == "A-NEAR"
    assert order == [x["depot_id"] for x in rank_depots(list(reversed(res)), AS_OF).ranked]


def test_adverse_weather_scenario_reports_difference():
    d = depot()
    cmp = compare_adverse(lambda p: run(d, out_and_back(d), p), provider(speed_ms=6.0, from_deg=0.0),
                          AdverseWeatherConfig(wind_speed_multiplier=2.5))
    assert cmp.baseline.status == FS.SIMULATION_FEASIBLE and cmp.adverse.status == FS.SIMULATION_INFEASIBLE
    assert cmp.status_changed and "WIND_LIMIT_EXCEEDED" in cmp.added_reason_codes
    mild = compare_adverse(lambda p: run(d, out_and_back(d), p), provider(speed_ms=4.0, from_deg=0.0),
                           AdverseWeatherConfig(wind_speed_multiplier=1.5))
    assert not mild.status_changed and mild.margin_delta_s < 0


def test_reachability_geometry_calm_and_wind():
    d = depot()
    calm = reachability(d, provider(), AS_OF)
    radii = list(calm.parameters["radius_m_by_course_deg"].values())
    assert calm.status == FS.SIMULATION_FEASIBLE and calm.geometry["type"] == "Polygon"
    assert min(radii) == pytest.approx(2640 * TAS / 2, rel=1e-9) == max(radii)
    windy = reachability(d, provider(speed_ms=8.0, from_deg=270), AS_OF)
    assert max(windy.parameters["radius_m_by_course_deg"].values()) < 2640 * TAS / 2
    assert windy.label == "MODELED_REACHABILITY_NOT_A_SAFE_FLIGHT_BOUNDARY"
    unk = reachability(depot(battery_pct=None), provider(), AS_OF)
    assert unk.status == FS.UNKNOWN and unk.geometry is None
    assert reachability(depot(), provider(speed_ms=20.0), AS_OF).status == FS.SIMULATION_INFEASIBLE


def test_deterministic_results():
    d = depot()
    a = run(d, out_and_back(d, survey_m=1000), provider(speed_ms=5, from_deg=33)).model_dump_json()
    b = run(d, out_and_back(d, survey_m=1000), provider(speed_ms=5, from_deg=33)).model_dump_json()
    assert a == b


def test_results_carry_traceability_and_simulation_labels():
    r = run(depot())
    assert r.data_classification == DataClassification.SIMULATED
    assert r.scenario_id and r.revision_id and r.generated_at and r.model_version and r.config_version
    assert "Not flight authorization" in r.disclaimer and "SIMULATION_ONLY" in r.quality_flags


# ------------------------------------------------------------------ baseline B integration
def test_baseline_depots_have_unknown_operational_state():
    from app.modules.baseline.loader import load_baseline
    b = load_baseline()
    deps = b.depots()
    assert [d.depot_id for d in deps] == ["DEPOT-TARF", "DEPOT-TIZI"]
    for d in deps:
        assert d.available is None and d.battery_pct is None and d.profile.max_gust_ms is None
        assert d.profile.max_battery_s == 3300 and d.profile.cruise_airspeed_ms == pytest.approx(65 / 3.6)


def test_no_frontend_files_introduced():
    root = Path(__file__).resolve().parents[2]
    demo = root / "demo"     # standalone demo viewer approved by the user 2026-12-04, outside the backend
    ui = root / "frontend"   # the team's FORESTGUARD UI (M12), merged from origin/main (PR #2), outside the backend
    bad = [p for ext in ("*.tsx", "*.jsx", "*.ts", "*.html", "*.css", "*.vue", "*.svelte")
           for p in root.rglob(ext)
           if not any(part in {".venv", ".git", "node_modules", "site-packages"} for part in p.parts)
           and demo not in p.parents and ui not in p.parents]
    assert bad == []
