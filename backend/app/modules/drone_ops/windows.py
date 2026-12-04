"""Launch-window search (M8 "alternative launch window").

The complete M8 + M9 check (preliminary, full lawnmower route, FINAL feasibility) is
run for a series of launch times. Each run samples the weather source at its own
launch time, exactly as a plan made at that time would, and keeps the M8 assumption
that the wind is constant during the mission.

* The weather sampler never uses a value valid after the launch time. With the baseline
  grid (no values after its ``as_of``) later windows therefore become WEATHER_STALE ->
  UNKNOWN: there is no forecast to judge them, and none is invented.
* With an Open-Meteo snapshot (FORECAST) covering the horizon, future windows are judged
  on forecast values; they stay forecasts.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from app.core.contracts import FeasibilityStatus, SimulationOverrides
from app.modules.coverage.config import CoverageConfig
from app.modules.coverage.planner import CoveragePlanningError, plan_coverage, rank_key
from app.modules.feasibility.config import FeasibilityConfig

MAX_WINDOWS = 49


def launch_windows(geometry: dict, incident_id: str, depot, weather, start: datetime, *, horizon_h: float,
                   step_min: float, coverage_config: Optional[CoverageConfig] = None,
                   feasibility_config: Optional[FeasibilityConfig] = None,
                   overrides: Optional[SimulationOverrides] = None, revision_id: str = "baseline:0") -> dict:
    n = int(horizon_h * 60 // step_min) + 1
    if n > MAX_WINDOWS:
        raise ValueError(f"{n} windows requested (max {MAX_WINDOWS}); use a larger step or a shorter horizon")
    rows, results = [], {}
    for k in range(n):
        t = start + timedelta(minutes=k * step_min)
        try:
            cov = plan_coverage(geometry, incident_id, depot, weather, t, coverage_config, feasibility_config,
                                overrides, revision_id=revision_id)
        except CoveragePlanningError as exc:
            rows.append({"launch_at": t, "status": "PLANNING_FAILED", "decision": "SIMULATED_UNDETERMINED",
                         "reason_codes": [str((exc.details or {}).get("reason") or "COVERAGE_PLANNING_FAILED")],
                         "message": str(exc)})
            continue
        s = cov.selected
        f = s.feasibility
        wq = f.weather_quality
        results[t] = s
        rows.append({
            "launch_at": t, "status": s.feasibility_status.value, "decision": s.decision.value,
            "coverage_fraction": s.coverage_fraction, "partial": s.partial, "full_coverage": s.full_coverage,
            "total_duration_s": s.total_duration_s, "battery_margin_s": f.battery.margin_s,
            "max_wind_ms": wq.max_wind_speed_ms, "weather_max_age_s": wq.max_age_s,
            "weather_sources": wq.grid_ids, "candidate_id": s.candidate_id, "reason_codes": list(s.reason_codes)})
    go = [t for t, s in results.items() if s.feasibility_status == FeasibilityStatus.SIMULATION_FEASIBLE]
    best = min(go, key=lambda t: (rank_key(results[t]), t)) if go else None
    if go:
        outcome = "GO_WINDOW_FOUND"
    elif any(r["status"] == "UNKNOWN" for r in rows):
        outcome = "NO_GO_WINDOW_INPUTS_UNKNOWN"
    else:
        outcome = "NO_GO_WINDOW_IN_HORIZON"
    return {
        "incident_id": incident_id, "depot_id": depot.depot_id, "start": start, "horizon_h": horizon_h,
        "step_min": step_min, "outcome": outcome, "windows": rows,
        "first_go_launch_at": min(go) if go else None, "best_go_launch_at": best,
        "best_method": "M9 candidate ranking (status, coverage, priority, energy/duration, turns) among GO windows; "
                       "earliest wins ties",
        "quality_flags": ["SIMULATION_ONLY", "WEATHER_SAMPLED_AT_EACH_LAUNCH_TIME",
                          "WEATHER_ASSUMED_CONSTANT_DURING_EACH_MISSION", "NO_VALUE_AFTER_LAUNCH_TIME_USED"],
        "data_classification": "SIMULATED", "model_version": "drone-ops-0.1.0",
    }
