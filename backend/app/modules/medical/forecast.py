"""Fire forecasts for M22: one service, two providers, immutable revisions.

* ``P2_ENGINE`` — OEW's existing spread model (P2, through ``p2_bridge``), run on the incident's current
  perimeter with the inputs that actually exist. Wind speed and direction are essential: without them no
  forecast is produced (UNKNOWN). Other missing inputs are reported (REDUCED quality) and P2 applies its
  own documented neutral factor or default; no value is invented here.
* ``SCENARIO_SYNTHETIC`` — predicted perimeters supplied by an M11 ``FIRE_FORECAST_REVISION`` event.

Nothing is extrapolated from hotspots, circles or guessed expansion speeds. Identical inputs reuse the
same forecast revision; a failed or invalid run publishes nothing and the previous revision is only
reported, never used as current.
"""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timedelta
from typing import Any, Optional

from pydantic import Field
from shapely.geometry import shape

from app.core.contracts import DataClassification, Model, Provenance

from .contracts import FireForecast, ForecastResult, ForecastStatus, ForecastStep, InputQuality
from .p2_bridge import P2Engine

P2_SCENARIOS = {"central": "BASELINE", "envelope": "PESSIMISTIC", "lower": "OPTIMISTIC"}


class WindInput(Model):
    speed_kmh: float = Field(ge=0)
    from_deg: float = Field(ge=0, lt=360)
    valid_at: datetime
    source: str
    classification: str          # DataClassification value of the source


class WeatherValue(Model):
    value: float
    valid_at: datetime
    source: str
    classification: str


class ForecastInputs(Model):
    """Everything that determines a forecast. Its fingerprint keys the forecast revision."""
    incident_id: str
    scenario_id: str
    geometry: dict[str, Any]
    geometry_classification: str
    geometry_source: str
    basis_time: datetime
    horizon_minutes: int
    wind: Optional[WindInput] = None
    temperature_c: Optional[WeatherValue] = None
    relative_humidity_pct: Optional[WeatherValue] = None
    precipitation_mm: Optional[WeatherValue] = None
    terrain: list[dict[str, Any]] = Field(default_factory=list)     # P2 TerrainRecord fields, explicit only
    terrain_source: Optional[str] = None
    fuel_type: Optional[str] = None
    fuel_source: Optional[str] = None
    dryness_index: Optional[float] = Field(default=None, ge=0, le=1)
    dryness_source: Optional[str] = None
    hypothetical_base_ros_m_min: Optional[float] = Field(default=None, gt=0)
    spread_override_event_id: Optional[str] = None
    synthetic_steps: Optional[list[dict[str, Any]]] = None
    synthetic_event_id: Optional[str] = None
    synthetic_basis_time: Optional[datetime] = None

    def fingerprint(self) -> str:
        return hashlib.sha256(json.dumps(self.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()


class ForecastUnavailable(Exception):
    def __init__(self, reasons: list[str]):
        super().__init__("; ".join(reasons))
        self.reasons = reasons


class ForecastRejected(Exception):
    """The model ran but its output cannot be used (e.g. invalid geometry); nothing is published."""


def _valid_area(geom: dict, what: str) -> None:
    try:
        g = shape(geom)
    except Exception as exc:
        raise ForecastRejected(f"{what}_GEOMETRY_UNREADABLE:{type(exc).__name__}")
    if g.geom_type not in ("Polygon", "MultiPolygon"):
        raise ForecastRejected(f"{what}_GEOMETRY_NOT_AREAL:{g.geom_type}")
    if g.is_empty or not g.is_valid:
        raise ForecastRejected(f"{what}_GEOMETRY_INVALID")


def _p2_weather_class(classes: set[str]) -> tuple[str, list[str]]:
    """P2 WeatherClassification for the supplied inputs. P2's own importer classifies the organizer
    weather grid (ESTIMATED here, observation-or-forecast unknown) as SYNTHETIC; M22 does the same."""
    flags = []
    if "ESTIMATED" in classes:
        flags.append("ORGANIZER_GRID_CLASSIFIED_SYNTHETIC_AS_IN_P2_IMPORTER")
    if classes & {"SYNTHETIC", "ESTIMATED", "SIMULATED"}:
        return "SYNTHETIC", flags
    if "FORECAST" in classes:
        return "FORECAST", flags
    return "CURRENT_OBSERVATION", flags


class ForecastService:
    def __init__(self, engine: Optional[P2Engine]):
        self.engine = engine
        self._lock = threading.RLock()
        self._by_fp: dict[str, FireForecast] = {}
        self._by_id: dict[str, FireForecast] = {}
        self._series: dict[tuple[str, str], list[FireForecast]] = {}
        self.failures: list[dict[str, Any]] = []

    # ------------------------------------------------------------------ reads
    def get(self, forecast_id: str) -> Optional[FireForecast]:
        with self._lock:
            return self._by_id.get(forecast_id)

    def series(self, incident_id: str, scenario_id: str) -> list[FireForecast]:
        with self._lock:
            return list(self._series.get((incident_id, scenario_id), []))

    # ------------------------------------------------------------------ main entry
    def forecast(self, inp: ForecastInputs, *, as_of: datetime, max_input_age_s: float) -> ForecastResult:
        fp = inp.fingerprint()
        key = (inp.incident_id, inp.scenario_id)
        with self._lock:
            fc = self._by_fp.get(fp)
            series = self._series.get(key, [])
            last_id = series[-1].forecast_id if series else None
        if fc is None:
            try:
                built = self._build(inp, fp, as_of)
            except ForecastUnavailable as exc:
                return ForecastResult(status=ForecastStatus.UNAVAILABLE, reasons=exc.reasons,
                                      previous_forecast_id=last_id)
            except Exception as exc:     # failed or rejected run: nothing is published
                reason = (f"FORECAST_REJECTED:{exc}" if isinstance(exc, ForecastRejected)
                          else f"FORECAST_RUN_FAILED:{type(exc).__name__}")
                with self._lock:
                    self.failures.append({"incident_id": inp.incident_id, "scenario_id": inp.scenario_id,
                                          "input_fingerprint": fp, "reason": reason, "error": str(exc)[:300]})
                return ForecastResult(status=ForecastStatus.UNAVAILABLE, reasons=[reason],
                                      previous_forecast_id=last_id)
            with self._lock:
                fc = self._by_fp.get(fp) or self._publish(key, built)
        with self._lock:
            series = self._series.get(key, [])
            pos = next(i for i, f in enumerate(series) if f.forecast_id == fc.forecast_id)
            previous = series[pos - 1].forecast_id if pos > 0 else None
        status, reasons = self._freshness(fc, as_of, max_input_age_s)
        return ForecastResult(status=status, forecast=fc, reasons=reasons, previous_forecast_id=previous)

    def _publish(self, key: tuple[str, str], built: FireForecast) -> FireForecast:
        series = self._series.setdefault(key, [])
        n = len(series) + 1
        fc = built.model_copy(update={"forecast_revision": n, "revision_id": f"FCST:{key[0]}:{key[1]}:{n}"})
        series.append(fc)
        self._by_fp[fc.input_fingerprint] = fc
        self._by_id[fc.forecast_id] = fc
        return fc

    @staticmethod
    def _freshness(fc: FireForecast, as_of: datetime, max_age_s: float) -> tuple[ForecastStatus, list[str]]:
        reasons = []
        for name, ts in sorted(fc.input_timestamps.items()):
            if ts is not None and (as_of - ts).total_seconds() > max_age_s:
                reasons.append(f"INPUT_STALE:{name}:age_s={int((as_of - ts).total_seconds())}")
        if as_of > fc.basis_time + timedelta(minutes=fc.horizon_minutes):
            reasons.append("FORECAST_HORIZON_ENDED_BEFORE_ASSESSMENT_TIME")
        return (ForecastStatus.STALE_DATA if reasons else ForecastStatus.AVAILABLE), reasons

    # ------------------------------------------------------------------ providers
    def _build(self, inp: ForecastInputs, fp: str, as_of: datetime) -> FireForecast:
        _valid_area(inp.geometry, "INCIDENT")
        if inp.synthetic_steps is not None:
            return self._build_synthetic(inp, fp, as_of)
        if self.engine is None:
            raise ForecastUnavailable(["P2_ENGINE_NOT_CONFIGURED"])
        if inp.wind is None:
            raise ForecastUnavailable(["ESSENTIAL_INPUT_MISSING:WIND_SPEED_AND_DIRECTION"])
        return self._build_p2(inp, fp, as_of)

    def _build_p2(self, inp: ForecastInputs, fp: str, as_of: datetime) -> FireForecast:
        rp = shape(inp.geometry).representative_point()
        extras = {k: getattr(inp, k) for k in ("temperature_c", "relative_humidity_pct", "precipitation_mm")}
        missing = sorted(k for k, v in extras.items() if v is None)
        classes = {inp.wind.classification} | {v.classification for v in extras.values() if v is not None}
        p2_class, flags = _p2_weather_class(classes)
        sources = sorted({inp.wind.source} | {v.source for v in extras.values() if v is not None})
        record = {"latitude": rp.y, "longitude": rp.x, "timestamp": inp.wind.valid_at.isoformat(),
                  "wind_speed_kmh": inp.wind.speed_kmh, "wind_direction_from_deg": inp.wind.from_deg,
                  **{k: (v.value if v is not None else None) for k, v in extras.items()},
                  "source": "+".join(sources), "classification": p2_class, "missing_fields": missing}
        if not inp.terrain:
            missing.append("terrain_slope_aspect")
        fuel = inp.fuel_type
        if fuel is not None and fuel.upper() not in self.engine.fuel_classes():
            flags.append(f"FUEL_TYPE_NOT_A_P2_CLASS:{fuel}")
            fuel = None
        if fuel is None:
            missing.append("fuel_type")
        if inp.dryness_index is None:
            missing.append("dryness_index")
        provenance = "SYNTHETIC" if inp.geometry_classification == "SYNTHETIC" else "OBSERVED"
        out = self.engine.run(p2_incident_id=f"M22-{inp.incident_id}-{fp[:12]}", geometry=inp.geometry,
                              observed_at=inp.basis_time, provenance=provenance, weather=[record],
                              terrain=inp.terrain, default_fuel=(fuel or "UNKNOWN").upper(),
                              dryness_index=inp.dryness_index,
                              hypothetical_base_ros_m_min=inp.hypothetical_base_ros_m_min,
                              horizon_minutes=inp.horizon_minutes)
        if out["run_status"] != "COMPLETED":
            raise ForecastRejected(f"P2_RUN_NOT_COMPLETED:{out['run_status']}")
        by_h: dict[int, dict[str, dict]] = {}
        for p in out["projections"]:
            by_h.setdefault(int(p["horizon_minutes"]), {})[p["scenario"]] = p
        steps = []
        for h in sorted(by_h):
            row = by_h[h]
            if P2_SCENARIOS["central"] not in row:
                raise ForecastRejected(f"P2_CENTRAL_SCENARIO_MISSING_AT:{h}")
            geoms = {k: (row[s]["geometry"] if s in row else None) for k, s in P2_SCENARIOS.items()}
            for k, g in geoms.items():
                if g is not None:
                    _valid_area(g, f"PREDICTED_{k.upper()}")
            steps.append(ForecastStep(horizon_minutes=h, target_at=datetime.fromisoformat(row["BASELINE"]["timestamp"]),
                                      predicted_perimeter=geoms["central"], uncertainty_envelope=geoms["envelope"],
                                      lower_bound=geoms["lower"]))
        if not steps:
            raise ForecastRejected("P2_RETURNED_NO_PROJECTION")
        st = out["settings"]
        assumptions = [
            f"P2 cellular arrival-time model: {st['cell_size_m']} m cells, {st['step_minutes']}-minute steps "
            "(arrival times are rounded up to the step)",
            "one weather field for the whole run: P2 interpolates weather in space, not in time; a later wind "
            "change produces a new forecast revision",
            "scenario multipliers " + " / ".join(f"{k} {v}" for k, v in sorted(st["scenario_multipliers"].items()))
            + " (P2 configuration); BASELINE is the predicted perimeter, PESSIMISTIC the envelope",
            "no spotting, suppression or calibrated fire behaviour (P2 states its coefficients are not calibrated)",
        ]
        if any(m in missing for m in ("temperature_c", "relative_humidity_pct", "precipitation_mm")):
            assumptions.append("missing weather variables use P2's neutral multiplier 1.0; no value is imputed")
        if "terrain_slope_aspect" in missing:
            assumptions.append("no terrain supplied: P2 slope factor 1.0")
        if "fuel_type" in missing:
            assumptions.append(f"fuel type not supplied: P2 'UNKNOWN' fuel coefficient "
                               f"({st['base_ros_m_min'].get('UNKNOWN')} m/min, a P2 hypothetical value)")
        if "dryness_index" in missing:
            assumptions.append(f"dryness index not supplied: P2 default {out['dryness_index_used']}")
        if inp.hypothetical_base_ros_m_min is not None:
            assumptions.append(f"hypothetical base rate of spread {inp.hypothetical_base_ros_m_min} m/min "
                               f"(P2 input) set by SYNTHETIC scenario event {inp.spread_override_event_id}")
        flags += ["P2_ENGINE_REUSED", "P2_COEFFICIENTS_NOT_CALIBRATED", "SCENARIO_ENVELOPE_NOT_A_PROBABILITY"]
        flags += [f"MISSING_INPUT:{m}" for m in missing]
        synthetic = inp.geometry_classification == "SYNTHETIC" or p2_class == "SYNTHETIC"
        return FireForecast(
            forecast_id="FC-" + fp[:16], incident_id=inp.incident_id, scenario_id=inp.scenario_id,
            forecast_revision=1, revision_id="pending", provider="P2_ENGINE",
            model_name="P2 PropagationEngine (p2p3/propagation.py, cellular arrival-time spread)",
            model_version=f"p2p3-{out['p2_version']}", p2_run_id=out["run_id"], generated_at=as_of,
            basis_time=inp.basis_time, horizon_minutes=steps[-1].horizon_minutes,
            time_step_minutes=st["step_minutes"], spatial_resolution_m=float(st["cell_size_m"]),
            input_timestamps={"perimeter_observed_at": inp.basis_time, "wind_valid_at": inp.wind.valid_at,
                              **{f"{k}_valid_at": v.valid_at for k, v in extras.items() if v is not None}},
            weather_scenario={"wind_speed_kmh": inp.wind.speed_kmh, "wind_from_deg": inp.wind.from_deg,
                              "wind_source": inp.wind.source, "wind_classification": inp.wind.classification,
                              **{k: (v.value if v is not None else None) for k, v in extras.items()},
                              "p2_weather_classification": p2_class, "fuel_type": (fuel or "UNKNOWN").upper(),
                              "dryness_index": out["dryness_index_used"],
                              "hypothetical_base_ros_m_min": inp.hypothetical_base_ros_m_min},
            input_quality=InputQuality.REDUCED if missing else InputQuality.COMPLETE, missing_inputs=missing,
            quality_flags=flags, assumptions=assumptions,
            uncertainty={"kind": "P2_SCENARIO_ENVELOPE", "central": "BASELINE", "envelope": "PESSIMISTIC",
                         "lower": "OPTIMISTIC", "not_probability": True, "calibrated_probability": None,
                         "statement": "Scenario range from P2's uncalibrated multipliers; no probability is given."},
            observed_perimeter=inp.geometry, observed_perimeter_classification=inp.geometry_classification,
            steps=steps, input_fingerprint=fp,
            data_classification=DataClassification.SYNTHETIC if synthetic else DataClassification.SIMULATED,
            provenance=Provenance(source="p2p3.propagation.PropagationEngine",
                                  inputs=[f"incident:{inp.incident_id}", f"perimeter:{inp.geometry_source}",
                                          f"wind:{inp.wind.source}"] + (
                                      [f"scenario-event:{inp.spread_override_event_id}"]
                                      if inp.spread_override_event_id else []),
                                  detail={"p2_package": out["p2_origin"], "p2_settings": st,
                                          "p2_database": str(self.engine.database_path)}))

    def _build_synthetic(self, inp: ForecastInputs, fp: str, as_of: datetime) -> FireForecast:
        basis = inp.synthetic_basis_time or inp.basis_time
        steps, flags = [], ["SYNTHETIC_FORECAST_SUPPLIED_BY_SCENARIO_EVENT", f"SCENARIO_EVENT:{inp.synthetic_event_id}"]
        for s in sorted(inp.synthetic_steps, key=lambda s: s["horizon_minutes"]):
            _valid_area(s["geometry"], "PREDICTED_CENTRAL")
            env = s.get("envelope_geometry")
            if env is not None:
                _valid_area(env, "PREDICTED_ENVELOPE")
                if not shape(env).buffer(1e-9).covers(shape(s["geometry"])):
                    flags.append(f"ENVELOPE_DOES_NOT_CONTAIN_PREDICTED_PERIMETER_AT:{s['horizon_minutes']}")
            steps.append(ForecastStep(horizon_minutes=s["horizon_minutes"],
                                      target_at=basis + timedelta(minutes=s["horizon_minutes"]),
                                      predicted_perimeter=s["geometry"], uncertainty_envelope=env))
        if not steps:
            raise ForecastRejected("SYNTHETIC_FORECAST_HAS_NO_STEP")
        has_env = any(s.uncertainty_envelope for s in steps)
        return FireForecast(
            forecast_id="FC-" + fp[:16], incident_id=inp.incident_id, scenario_id=inp.scenario_id,
            forecast_revision=1, revision_id="pending", provider="SCENARIO_SYNTHETIC",
            model_name="Scenario-supplied synthetic forecast (M11 FIRE_FORECAST_REVISION)",
            model_version="m11-event", generated_at=as_of, basis_time=basis,
            horizon_minutes=steps[-1].horizon_minutes, time_step_minutes=None, spatial_resolution_m=None,
            input_timestamps={"perimeter_observed_at": inp.basis_time},
            weather_scenario={"supplied_by_event": inp.synthetic_event_id},
            input_quality=InputQuality.COMPLETE, quality_flags=flags,
            assumptions=["perimeters are SYNTHETIC scenario inputs, not model output and not observations"],
            uncertainty={"kind": "SCENARIO_SUPPLIED_ENVELOPE" if has_env else "NO_ENVELOPE_SUPPLIED",
                         "not_probability": True, "calibrated_probability": None},
            observed_perimeter=inp.geometry, observed_perimeter_classification=inp.geometry_classification,
            steps=steps, input_fingerprint=fp, data_classification=DataClassification.SYNTHETIC,
            provenance=Provenance(source="m11-scenario-event", inputs=[f"event:{inp.synthetic_event_id}"]))
