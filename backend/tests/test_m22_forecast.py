"""M22 forecast integration: OEW's existing P2 engine is reused (not re-implemented), every forecast
revision is explicit and timestamped, missing inputs stay visible, and failures publish nothing."""

from datetime import timedelta

import pytest
from shapely.geometry import shape

from app.modules.medical import synthetic as syn
from app.modules.medical.contracts import DataClassification, ForecastStatus, InputQuality
from app.modules.medical.forecast import ForecastInputs, ForecastService, WeatherValue, WindInput
from app.modules.medical.p2_bridge import DEFAULT_DATABASE, P2Engine, load_p2
from m22_fixtures import FIRE, T0, polygon, synthetic_forecast

AGE = 3 * 3600


@pytest.fixture(scope="module")
def service(tmp_path_factory):
    return ForecastService(P2Engine(tmp_path_factory.mktemp("m22p2") / "p2.sqlite3"))


def wv(value):
    return WeatherValue(value=value, valid_at=T0, source="test", classification="SYNTHETIC")


def inputs(scenario_id="t", **over) -> ForecastInputs:
    rec = syn.incident_record()
    base = dict(incident_id=syn.INCIDENT_ID, scenario_id=scenario_id, geometry=rec["geometry"],
                geometry_classification="SYNTHETIC", geometry_source="test", basis_time=T0, horizon_minutes=120,
                wind=WindInput(speed_kmh=25.0, from_deg=270.0, valid_at=T0, source="test", classification="SYNTHETIC"),
                temperature_c=wv(32.0), relative_humidity_pct=wv(25.0), precipitation_mm=wv(0.0),
                terrain=rec["terrain"], terrain_source="test", fuel_type="SHRUBLAND", fuel_source="test",
                dryness_index=0.6, dryness_source="test")
    base.update(over)
    return ForecastInputs(**base)


def metric_bounds(geojson):
    return syn.metric().to_metric(shape(geojson)).bounds


def test_p2_package_is_loaded_from_the_repository_without_installation():
    p2 = load_p2()
    assert hasattr(p2.propagation, "PropagationEngine") and p2.origin.replace("\\", "/").endswith("/p2p3")


def test_m22_keeps_its_p2_runs_in_its_own_database(monkeypatch, tmp_path):
    monkeypatch.delenv("OEW_M22_P2_DATABASE", raising=False)
    assert P2Engine().database_path == DEFAULT_DATABASE and DEFAULT_DATABASE.parent.name == "var"
    monkeypatch.setenv("OEW_M22_P2_DATABASE", str(tmp_path / "x.sqlite3"))
    assert P2Engine().database_path == tmp_path / "x.sqlite3"
    assert not (tmp_path / "x.sqlite3").exists()          # nothing is created before a forecast is requested


def test_p2_engine_forecast_has_timestamped_steps_and_a_scenario_envelope(service):
    r = service.forecast(inputs(), as_of=T0, max_input_age_s=AGE)
    assert r.status == ForecastStatus.AVAILABLE and r.reasons == []
    fc = r.forecast
    assert fc.provider == "P2_ENGINE" and "PropagationEngine" in fc.model_name
    assert fc.provenance.source == "p2p3.propagation.PropagationEngine" and fc.p2_run_id
    assert [s.horizon_minutes for s in fc.steps] == list(range(10, 130, 10))
    assert all(s.target_at == T0 + timedelta(minutes=s.horizon_minutes) for s in fc.steps)
    assert fc.basis_time == T0 and fc.time_step_minutes == 10 and fc.spatial_resolution_m == 100.0
    assert fc.input_quality == InputQuality.COMPLETE and fc.missing_inputs == []
    assert fc.uncertainty["not_probability"] is True and fc.uncertainty["calibrated_probability"] is None
    assert {"P2_ENGINE_REUSED", "P2_COEFFICIENTS_NOT_CALIBRATED", "SCENARIO_ENVELOPE_NOT_A_PROBABILITY"} <= set(
        fc.quality_flags)
    assert fc.data_classification == DataClassification.SYNTHETIC
    assert fc.observed_perimeter == syn.incident_geometry() and fc.observed_perimeter_classification == "SYNTHETIC"
    observed = shape(fc.observed_perimeter)
    prev_area = 0.0
    for s in fc.steps:
        central, env = shape(s.predicted_perimeter), shape(s.uncertainty_envelope)
        assert central.buffer(1e-6).covers(observed)            # the forecast starts from the observed perimeter
        assert env.buffer(1e-6).covers(central)                  # PESSIMISTIC contains BASELINE
        assert central.area >= prev_area
        prev_area = central.area
    # wind from the west: the predicted perimeter grows further east than west
    minx, _, maxx, _ = metric_bounds(fc.steps[-1].predicted_perimeter)
    assert maxx - FIRE[2] > FIRE[0] - minx


def test_same_inputs_reuse_the_revision_and_changed_inputs_publish_a_new_one(service):
    a = service.forecast(inputs("rev"), as_of=T0, max_input_age_s=AGE)
    b = service.forecast(inputs("rev"), as_of=T0 + timedelta(minutes=5), max_input_age_s=AGE)
    assert a.forecast.forecast_id == b.forecast.forecast_id and a.forecast.revision_id.endswith(":rev:1")
    assert a.previous_forecast_id is None
    south = WindInput(speed_kmh=35.0, from_deg=180.0, valid_at=T0, source="test", classification="SYNTHETIC")
    c = service.forecast(inputs("rev", wind=south), as_of=T0, max_input_age_s=AGE)
    assert c.forecast.forecast_revision == 2 and c.forecast.revision_id == f"FCST:{syn.INCIDENT_ID}:rev:2"
    assert c.previous_forecast_id == a.forecast.forecast_id != c.forecast.forecast_id
    assert [f.forecast_revision for f in service.series(syn.INCIDENT_ID, "rev")] == [1, 2]
    assert service.get(a.forecast.forecast_id) == a.forecast              # earlier revisions stay unchanged
    # wind from the south: now the perimeter grows north
    _, miny, _, maxy = metric_bounds(c.forecast.steps[-1].predicted_perimeter)
    assert maxy - FIRE[3] > FIRE[1] - miny


def test_missing_wind_makes_the_forecast_unavailable_and_keeps_the_previous_one(service):
    first = service.forecast(inputs("nowind"), as_of=T0, max_input_age_s=AGE)
    r = service.forecast(inputs("nowind", wind=None), as_of=T0, max_input_age_s=AGE)
    assert r.status == ForecastStatus.UNAVAILABLE and r.forecast is None
    assert r.reasons == ["ESSENTIAL_INPUT_MISSING:WIND_SPEED_AND_DIRECTION"]
    assert r.previous_forecast_id == first.forecast.forecast_id
    assert len(service.series(syn.INCIDENT_ID, "nowind")) == 1


def test_missing_secondary_inputs_reduce_quality_and_are_listed_not_imputed(service):
    r = service.forecast(inputs("reduced", temperature_c=None, relative_humidity_pct=None, precipitation_mm=None,
                                terrain=[], fuel_type=None, dryness_index=None), as_of=T0, max_input_age_s=AGE)
    fc = r.forecast
    assert r.status == ForecastStatus.AVAILABLE and fc.input_quality == InputQuality.REDUCED
    assert set(fc.missing_inputs) == {"temperature_c", "relative_humidity_pct", "precipitation_mm",
                                      "terrain_slope_aspect", "fuel_type", "dryness_index"}
    assert "MISSING_INPUT:fuel_type" in fc.quality_flags
    assert any("no value is imputed" in a for a in fc.assumptions)
    assert fc.weather_scenario["temperature_c"] is None and fc.weather_scenario["fuel_type"] == "UNKNOWN"
    odd = service.forecast(inputs("reduced", fuel_type="NOT_A_FUEL"), as_of=T0, max_input_age_s=AGE).forecast
    assert "FUEL_TYPE_NOT_A_P2_CLASS:NOT_A_FUEL" in odd.quality_flags and "fuel_type" in odd.missing_inputs


def test_old_inputs_and_an_ended_horizon_make_the_forecast_stale(service):
    late = T0 + timedelta(hours=3, minutes=1)
    r = service.forecast(inputs(), as_of=late, max_input_age_s=AGE)
    assert r.status == ForecastStatus.STALE_DATA
    assert any(x.startswith("INPUT_STALE:wind_valid_at:") for x in r.reasons)
    assert "FORECAST_HORIZON_ENDED_BEFORE_ASSESSMENT_TIME" in r.reasons
    r2 = service.forecast(inputs(), as_of=T0 + timedelta(minutes=121), max_input_age_s=10 ** 9)
    assert r2.status == ForecastStatus.STALE_DATA and r2.reasons == ["FORECAST_HORIZON_ENDED_BEFORE_ASSESSMENT_TIME"]


def test_a_failed_or_rejected_run_publishes_nothing(service, monkeypatch):
    first = service.forecast(inputs("fail"), as_of=T0, max_input_age_s=AGE)

    def boom(**kw):
        raise RuntimeError("engine crashed")

    monkeypatch.setattr(service.engine, "run", boom)
    other = inputs("fail", wind=WindInput(speed_kmh=10.0, from_deg=90.0, valid_at=T0, source="t", classification="SYNTHETIC"))
    r = service.forecast(other, as_of=T0, max_input_age_s=AGE)
    assert r.status == ForecastStatus.UNAVAILABLE and r.reasons == ["FORECAST_RUN_FAILED:RuntimeError"]
    assert r.previous_forecast_id == first.forecast.forecast_id
    assert service.failures[-1]["reason"] == "FORECAST_RUN_FAILED:RuntimeError"
    monkeypatch.setattr(service.engine, "run", lambda **kw: {"run_status": "FAILED", "projections": []})
    r = service.forecast(other, as_of=T0, max_input_age_s=AGE)
    assert r.reasons == ["FORECAST_REJECTED:P2_RUN_NOT_COMPLETED:FAILED"]
    assert [f.forecast_id for f in service.series(syn.INCIDENT_ID, "fail")] == [first.forecast.forecast_id]


def test_no_engine_means_no_forecast_rather_than_a_substitute():
    r = ForecastService(None).forecast(inputs(), as_of=T0, max_input_age_s=AGE)
    assert r.status == ForecastStatus.UNAVAILABLE and r.reasons == ["P2_ENGINE_NOT_CONFIGURED"]


def test_scenario_supplied_synthetic_forecast_is_labelled_and_checked():
    r = synthetic_forecast([(30, (-400, -300, 400, 300), (-600, -400, 600, 400)),
                            (60, (-600, -400, 600, 400), None)])
    fc = r.forecast
    assert r.status == ForecastStatus.AVAILABLE and fc.provider == "SCENARIO_SYNTHETIC"
    assert [s.target_at for s in fc.steps] == [T0 + timedelta(minutes=30), T0 + timedelta(minutes=60)]
    assert fc.data_classification == DataClassification.SYNTHETIC and fc.uncertainty["not_probability"] is True
    assert "not model output" in fc.assumptions[0]
    bad_env = synthetic_forecast([(30, (-400, -300, 400, 300), (-100, -100, 100, 100))]).forecast
    assert "ENVELOPE_DOES_NOT_CONTAIN_PREDICTED_PERIMETER_AT:30" in bad_env.quality_flags
    line = ForecastInputs(incident_id="X", scenario_id="t", geometry=polygon(FIRE), geometry_classification="SYNTHETIC",
                          geometry_source="t", basis_time=T0, horizon_minutes=30, synthetic_event_id="E",
                          synthetic_steps=[{"horizon_minutes": 30, "geometry": {"type": "LineString",
                                                                                "coordinates": [[0, 0], [1, 1]]}}])
    r = ForecastService(None).forecast(line, as_of=T0, max_input_age_s=AGE)
    assert r.status == ForecastStatus.UNAVAILABLE
    assert r.reasons == ["FORECAST_REJECTED:PREDICTED_CENTRAL_GEOMETRY_NOT_AREAL:LineString"]
