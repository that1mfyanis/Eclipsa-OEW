"""Transparent, deterministic depot comparison. No weighted score is invented:
candidates are ordered lexicographically by the criteria in ``RANKING_METHOD``."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Optional

from app.core.contracts import (
    AdverseComparison, DataClassification, DepotRanking, FeasibilityResult, FeasibilityStatus, Provenance,
)

from .config import MODEL_VERSION

RANKING_METHOD = [
    "1. status: SIMULATION_FEASIBLE < UNKNOWN (preliminary pass first) < SIMULATION_INFEASIBLE",
    "2. larger battery-time margin (s) first; unknown last",
    "3. larger synthetic energy margin (Wh) first, only if the Wh model is available",
    "4. higher modeled end-of-mission battery % (return-reserve margin) first",
    "5. smaller weather-grid distance, then smaller weather age",
    "6. shorter total modeled duration",
    "7. remains feasible under the configured adverse-wind scenario (if evaluated)",
    "8. depot_id (stable tie-break)",
]
_STATUS = {FeasibilityStatus.SIMULATION_FEASIBLE: 0, FeasibilityStatus.UNKNOWN: 1,
           FeasibilityStatus.SIMULATION_INFEASIBLE: 2}


def _neg(v: Optional[float]) -> float:
    return -v if v is not None else math.inf


def _pos(v: Optional[float]) -> float:
    return v if v is not None else math.inf


def rank_key(r: FeasibilityResult, adverse: Optional[AdverseComparison] = None):
    prelim_pass = 0 if "PRELIMINARY_PASS_FINAL_ROUTE_REQUIRED" in r.reason_codes else 1
    robust = 2
    if adverse is not None:
        robust = 0 if adverse.adverse.status == FeasibilityStatus.SIMULATION_FEASIBLE else 1
    return (_STATUS[r.status], prelim_pass, _neg(r.battery.margin_s),
            _neg(r.energy.margin_wh if r.energy.available else None), _neg(r.battery.end_battery_pct),
            _pos(r.weather_quality.max_distance_m), _pos(r.weather_quality.max_age_s),
            _pos(r.durations.total_s), robust, r.depot_id)


def rank_depots(results: list[FeasibilityResult], as_of: datetime,
                adverse: Optional[dict[str, AdverseComparison]] = None) -> DepotRanking:
    adverse = adverse or {}
    ordered = sorted(results, key=lambda r: rank_key(r, adverse.get(r.depot_id)))
    ranked = [{
        "rank": i + 1, "depot_id": r.depot_id, "stage": r.stage.value, "status": r.status.value,
        "decision": r.decision.value, "reason_codes": r.reason_codes,
        "battery_margin_s": r.battery.margin_s, "energy_margin_wh": r.energy.margin_wh if r.energy.available else None,
        "end_battery_pct": r.battery.end_battery_pct, "weather_max_distance_m": r.weather_quality.max_distance_m,
        "weather_max_age_s": r.weather_quality.max_age_s, "total_duration_s": r.durations.total_s,
        "adverse_status": adverse[r.depot_id].adverse.status.value if r.depot_id in adverse else None,
    } for i, r in enumerate(ordered)]
    first = results[0] if results else None
    return DepotRanking(
        scenario_id=first.scenario_id if first else "baseline",
        revision_id=first.revision_id if first else "baseline:0",
        generated_at=as_of, provenance=Provenance(source="app.modules.feasibility.ranking",
                                                  inputs=[r.depot_id for r in results]),
        data_classification=DataClassification.SIMULATED, quality_flags=["SIMULATION_ONLY"],
        model_version=MODEL_VERSION, config_version=first.config_version if first else "n/a",
        incident_id=first.incident_id if first else None, ranking_method=RANKING_METHOD, ranked=ranked)
