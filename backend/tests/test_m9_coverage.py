"""Stage 4 / P5: M9 coverage planning. Geometries and weather are SYNTHETIC fixtures."""

import json

import pytest
from shapely.geometry import MultiPolygon, Polygon, mapping, shape

from app.core.contracts import FeasibilityStage, FeasibilityStatus as FS, SegmentKind
from app.core.geo import LocalMetric
from app.modules.coverage.config import CoverageConfig
from app.modules.coverage.lines import line_positions, plan_ops
from app.modules.coverage.planner import CoveragePlanningError, plan_coverage, rank_key
from app.modules.feasibility.config import FeasibilityConfig, SyntheticEnergyModel

from m8_fixtures import AS_OF, LAT0, LON0, depot, provider

# incident centred ~3 km east of the fixture depot
LM = LocalMetric(LON0 + 0.035, LAT0)


def geo(shp):
    """Plain GeoJSON (lists, as received over HTTP); the validator rejects tuples."""
    return json.loads(json.dumps(mapping(LM.to_lonlat(shp))))


RECT = Polygon([(-1000, -700), (1000, -700), (1000, 700), (-1000, 700)])                # 2.0 x 1.4 km
CONCAVE = Polygon([(-1200, -1200), (1200, -1200), (1200, -200), (-200, -200), (-200, 1200), (-1200, 1200)])
HOLE = Polygon(RECT.exterior.coords, [[(-300, -200), (300, -200), (300, 200), (-300, 200)]])
MULTI = MultiPolygon([Polygon([(-1500, -400), (-700, -400), (-700, 400), (-1500, 400)]),
                      Polygon([(700, -400), (1500, -400), (1500, 400), (700, 400)])])
TRIANGLE = Polygon([(-1000, -800), (1000, -800), (0, 900)])
BIG = Polygon([(-6000, -4000), (6000, -4000), (6000, 4000), (-6000, 4000)])


def plan(shp, d=None, prov=None, **kw):
    return plan_coverage(geo(shp), "INC-T", d or depot(), prov or provider(), AS_OF, **kw)


# ------------------------------------------------------------------ geometry primitives
def test_line_positions_spacing_never_exceeds_configured():
    ys = line_positions(0, 2000, 450, 360)
    assert ys[0] == pytest.approx(225) and ys[-1] == pytest.approx(1775)
    assert max(b - a for a, b in zip(ys, ys[1:])) <= 360 + 1e-9
    assert line_positions(0, 300, 450, 360) == [150]


def test_default_spacing_is_360m():
    r = plan(RECT)
    assert r.parameters["line_spacing_max_m"] == pytest.approx(360.0)
    assert r.selected.line_spacing_m == pytest.approx(360.0)


@pytest.mark.parametrize("shp,full", [(RECT, True), (CONCAVE, True), (HOLE, True), (MULTI, True)])
def test_shapes_are_fully_covered_in_calm_air(shp, full):
    r = plan(shp)
    s = r.selected
    assert s.feasibility_status == FS.SIMULATION_FEASIBLE and not s.partial
    assert s.full_coverage is full and s.coverage_fraction == 1.0 and s.gap_count == 0
    assert s.target_area_m2 == pytest.approx(LM.to_metric(shape(geo(shp))).area, rel=1e-8)  # planner uses its own AEQD origin
    assert s.covered_area_m2 <= s.target_area_m2 + 1e-6


def test_hole_is_excluded_from_target_area():
    assert plan(HOLE).selected.target_area_m2 == pytest.approx(RECT.area - 600 * 400, rel=1e-6)


def test_disconnected_components_need_transit():
    s = plan(MULTI).selected
    kinds = [seg.kind for seg in s.route.segments]
    assert SegmentKind.TRANSIT in kinds and s.transit_distance_m >= 1400 - 1e-6 - 450  # gap 1.4 km minus extensions


def test_concave_lines_are_clipped_into_several_pieces():
    ops, nlines = plan_ops(CONCAVE, 90, 450, 360, 0.0, 1.0, (0, -5000), 1)
    surveys = [o for o in ops if o.kind == "SURVEY"]
    assert len(surveys) == nlines  # east-west lines: every line is one piece in this L shape
    ops, nlines = plan_ops(HOLE, 90, 450, 360, 0.0, 1.0, (0, -5000), 1)
    assert len([o for o in ops if o.kind == "SURVEY"]) > nlines  # the hole splits the middle line(s)
    assert any(o.kind == "TRANSIT" for o in ops)


def test_remaining_gaps_are_reported_not_hidden():
    cfg = CoverageConfig(orientations_deg=[90], start_directions=[1], line_extension_m=0.0)
    s = plan(TRIANGLE, config=cfg).selected
    assert s.full_coverage is False and s.coverage_fraction < 1.0
    assert s.gap_count >= 1 and s.uncovered_area_m2 > 1.0
    assert "COVERAGE_INCOMPLETE" in s.reason_codes


def test_coverage_is_union_not_sum_of_strips():
    s = plan(RECT, config=CoverageConfig(orientations_deg=[90], start_directions=[1])).selected
    strips_sum = s.survey_piece_count * 450 * (s.survey_distance_m / s.survey_piece_count)
    assert s.covered_area_m2 <= s.target_area_m2 + 1e-6 < strips_sum


def test_orientation_enumeration_and_both_start_directions():
    r = plan(RECT)
    ids = {c.candidate_id for c in r.candidates}
    assert len(r.candidates) == 24
    assert {int(i.split(":")[1]) for i in ids} == set(range(0, 180, 15))
    assert {i.split(":")[2] for i in ids} == {"+", "-"}


def test_turns_and_return_are_in_the_route_and_route_is_continuous():
    s = plan(RECT).selected
    segs = s.route.segments
    assert segs[0].kind == SegmentKind.OUTBOUND and segs[-1].kind == SegmentKind.RETURN
    assert s.turn_count == s.line_count - 1 and s.turn_distance_m > 0
    for t in (x for x in segs if x.kind == SegmentKind.TURN):
        assert t.turn_direction in (1, -1) and t.course_end_rad is not None
    f = s.feasibility
    assert f.stage == FeasibilityStage.FINAL and not [c for c in f.reason_codes if c.startswith("ROUTE_")]
    assert s.total_distance_m == pytest.approx(s.outbound_distance_m + s.survey_distance_m + s.turn_distance_m
                                               + s.transit_distance_m + s.return_distance_m)


def test_no_coverage_from_transit_or_turns():
    ops, _ = plan_ops(MULTI, 0, 450, 360, 0.0, 1.0, (0, -5000), 1)
    from app.modules.coverage.planner import _strips
    only_survey = _strips(ops, 225, CoverageConfig())
    survey_ops = [o for o in ops if o.kind == "SURVEY"]
    assert only_survey.equals(_strips(survey_ops, 225, CoverageConfig()))


def test_partial_coverage_is_explicit_and_never_full():
    d = depot(battery_pct=60.0)  # 22 min budget
    r = plan(BIG, d=d)
    s = r.selected
    assert s.feasibility_status == FS.SIMULATION_FEASIBLE and s.partial
    assert s.full_coverage is False and s.coverage_fraction < 1.0 and s.uncovered_area_m2 > 0
    assert "PARTIAL_COVERAGE_ONLY" in s.reason_codes and s.survey_piece_count < s.planned_survey_piece_count
    assert r.full_coverage is False and r.uncovered_geometry is not None


def test_hard_violation_is_not_truncated_into_a_partial_plan():
    r = plan(RECT, prov=provider(speed_ms=15.0))  # above the 42 km/h sustained limit
    assert all(c.feasibility_status == FS.SIMULATION_INFEASIBLE and not c.partial for c in r.candidates)


def test_unknown_battery_stays_unknown_and_never_go():
    r = plan(RECT, d=depot(battery_pct=None))
    assert r.selected.feasibility_status == FS.UNKNOWN and r.selected.decision.value == "SIMULATED_UNDETERMINED"


def test_priority_sector_coverage():
    pri = Polygon([(-1000, -700), (0, -700), (0, 0), (-1000, 0)])
    r = plan(RECT, priority_geometry=geo(pri))
    s = r.selected
    assert s.priority_area_m2 == pytest.approx(pri.area, rel=1e-6)
    assert s.priority_coverage_fraction == pytest.approx(1.0)
    assert "PRIORITY_SCANNING_UNAVAILABLE_NO_VALID_PRIORITY_GEOMETRY" not in r.quality_flags


def test_missing_priority_is_reported_neutral():
    r = plan(RECT)
    assert "PRIORITY_SCANNING_UNAVAILABLE_NO_VALID_PRIORITY_GEOMETRY" in r.quality_flags
    assert r.selected.priority_coverage_fraction is None


def test_priority_ranks_partial_candidates_that_cover_it():
    d = depot(battery_pct=45.0)
    pri = Polygon([(3000, -4000), (6000, -4000), (6000, 4000), (3000, 4000)])
    r = plan(BIG, d=d, priority_geometry=geo(pri))
    feasible = [c for c in r.candidates if c.feasibility_status == FS.SIMULATION_FEASIBLE]
    best = max(c.priority_coverage_fraction for c in feasible
               if c.coverage_fraction == r.selected.coverage_fraction)
    assert r.selected.priority_coverage_fraction == best


def test_energy_aware_ranking_and_duration_fallback():
    s = plan(RECT).selected
    a = s.model_copy(update={"candidate_id": "A", "total_duration_s": 100.0, "energy_wh": 50.0})
    b = s.model_copy(update={"candidate_id": "B", "total_duration_s": 90.0, "energy_wh": 60.0})
    assert sorted([a, b], key=rank_key)[0].candidate_id == "A"           # energy wins when present
    a2, b2 = a.model_copy(update={"energy_wh": None}), b.model_copy(update={"energy_wh": None})
    assert sorted([a2, b2], key=rank_key)[0].candidate_id == "B"         # otherwise duration
    em = SyntheticEnergyModel(capacity_wh=500.0, reserve_pct=20.0, model_version="e1", provenance="test",
                              power_w={k: 300.0 for k in ("OUTBOUND", "SURVEY", "TURN", "TRANSIT", "RETURN")})
    se = plan(RECT, feasibility_config=FeasibilityConfig(energy_model=em)).selected
    assert se.energy_wh is not None and se.energy_wh == pytest.approx(se.feasibility.energy.total_wh)


def test_deterministic_ranking_and_output():
    a, b = plan(CONCAVE), plan(CONCAVE)
    assert [c.candidate_id for c in a.candidates] == [c.candidate_id for c in b.candidates]
    assert a.model_dump_json() == b.model_dump_json()


@pytest.mark.parametrize("bad", [
    {"type": "Polygon", "coordinates": []},
    {"type": "Polygon", "coordinates": [[[4.0, 36.7], [4.1, 36.8], [4.1, 36.7], [4.0, 36.8], [4.0, 36.7]]]},
    {"type": "Point", "coordinates": [4.0, 36.7]},
])
def test_invalid_and_empty_geometry_rejected_not_repaired(bad):
    with pytest.raises(CoveragePlanningError):
        plan_coverage(bad, "BAD", depot(), provider(), AS_OF)


def test_tiny_target_single_pass_not_over_100_percent():
    tiny = Polygon([(-150, -125), (150, -125), (150, 125), (-150, 125)])
    s = plan(tiny).selected
    assert s.line_count == 1 and s.coverage_fraction == 1.0 and s.covered_area_m2 <= s.target_area_m2 + 1e-6


def test_output_geometries_are_lonlat():
    r = plan(RECT)
    lon, lat = r.covered_geometry["coordinates"][0][0][:2]
    assert 3.5 < lon < 4.5 and 36.0 < lat < 37.0
