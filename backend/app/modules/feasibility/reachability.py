"""Modeled out-and-back reachability around a depot (simulation only).

For each course c (every ``bearing_step_deg``) the maximum radius R satisfies

    R / gs(c) + R / gs(c + π) = T,   T = available battery-time − survey allowance

using one wind vector sampled at the depot (constant-field assumption). The
result is a modeled envelope, NOT a real-world safe-flight boundary.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Optional

from shapely.geometry import Polygon, mapping

from app.core.contracts import (
    DataClassification, Depot, FeasibilityStatus, Provenance, ReachabilityResult, SimulationOverrides,
)
from app.core.geo import destination

from .battery import available_simulation_s
from .config import MODEL_VERSION, FeasibilityConfig
from .evaluator import effective_profile, resolve_inputs
from .wind import ground_speed

LIMITATIONS = [
    "Single wind vector sampled at the depot applied over the whole area (constant field).",
    "Straight out-and-back legs; survey time only via survey_allowance_s; no turns.",
    "No terrain, obstacles, airspace or altitude modeled.",
    "Coarse organizer weather grid (~100 km); gusts not observed.",
    "Battery-time proxy, not an energy model.",
]


def reachability(depot: Depot, weather, as_of: datetime, config: Optional[FeasibilityConfig] = None,
                 overrides: Optional[SimulationOverrides] = None, survey_allowance_s: float = 0.0,
                 bearing_step_deg: int = 10, scenario_id: str = "baseline",
                 revision_id: str = "baseline:0") -> ReachabilityResult:
    config = config or FeasibilityConfig()
    profile = effective_profile(depot, overrides)
    inputs = resolve_inputs(depot, overrides)
    params = {"survey_allowance_s": survey_allowance_s, "bearing_step_deg": bearing_step_deg,
              "inputs": inputs, "cruise_airspeed_ms": profile.cruise_airspeed_ms}
    codes: list[str] = []
    geometry = None

    def result(status):
        return ReachabilityResult(
            scenario_id=scenario_id, revision_id=revision_id, generated_at=as_of,
            provenance=Provenance(source="app.modules.feasibility.reachability", inputs=[depot.provenance.source]),
            data_classification=DataClassification.SIMULATED,
            quality_flags=["SIMULATION_ONLY", "CONSTANT_WIND_FIELD"]
            + (["OBSTACLES_NOT_MODELED_IN_ENVELOPE"] if config.obstacles_active() else []),
            model_version=MODEL_VERSION, config_version=config.version(), depot_id=depot.depot_id,
            geometry=geometry, status=status, reason_codes=codes, limitations=LIMITATIONS, parameters=params)

    battery = inputs["battery_pct"]["value"]
    if inputs["available"]["value"] is False:
        codes.append("DEPOT_UNAVAILABLE")
        return result(FeasibilityStatus.SIMULATION_INFEASIBLE)
    if battery is None:
        codes.append("BATTERY_STATE_UNKNOWN")
        return result(FeasibilityStatus.UNKNOWN)
    snap = weather(depot.lon, depot.lat, as_of)
    if snap is None or snap.age_s > config.max_weather_age_s or snap.distance_m > config.max_weather_distance_m:
        codes.append("WEATHER_UNAVAILABLE" if snap is None else "WEATHER_NOT_USABLE")
        return result(FeasibilityStatus.UNKNOWN)
    params["wind"] = {"grid_id": snap.grid_id, "speed_ms": snap.wind_speed_ms, "from_rad": snap.wind_from_rad,
                      "distance_m": snap.distance_m, "age_s": snap.age_s}
    if snap.wind_speed_ms > profile.max_sustained_wind_ms:
        codes.append("WIND_LIMIT_EXCEEDED")
        return result(FeasibilityStatus.SIMULATION_INFEASIBLE)
    budget = available_simulation_s(battery, profile.max_battery_s, profile.return_reserve_fraction) - survey_allowance_s
    params["transit_budget_s"] = budget
    if budget <= 0:
        codes.append("NO_TRANSIT_BUDGET")
        return result(FeasibilityStatus.SIMULATION_INFEASIBLE)
    pts, radii = [], {}
    for deg in range(0, 360, bearing_step_deg):
        c = math.radians(deg)
        a = ground_speed(profile.cruise_airspeed_ms, c, snap.u_ms, snap.v_ms)
        b = ground_speed(profile.cruise_airspeed_ms, c + math.pi, snap.u_ms, snap.v_ms)
        r = 0.0 if (a.reason or b.reason) else budget / (1 / a.ground_speed_ms + 1 / b.ground_speed_ms)
        radii[deg] = r
        pts.append(destination(depot.lon, depot.lat, c, r))
    params["radius_m_by_course_deg"] = radii
    poly = Polygon(pts)
    if poly.is_empty or not poly.is_valid or poly.area == 0:
        codes.append("REACHABILITY_GEOMETRY_NOT_RELIABLE")
        return result(FeasibilityStatus.UNKNOWN)
    geometry = mapping(poly)
    if inputs["available"]["value"] is None:
        codes.append("DEPOT_AVAILABILITY_UNKNOWN")
        return result(FeasibilityStatus.UNKNOWN)
    codes.append("MODELED_ENVELOPE_COMPUTED")
    return result(FeasibilityStatus.SIMULATION_FEASIBLE)
