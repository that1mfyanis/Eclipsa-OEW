"""Build a simulator from an M9 coverage plan (selected candidate, FINAL M8 route)."""

from __future__ import annotations

import hashlib
import json
from typing import Optional

from shapely.geometry import shape

from app.core.contracts import (
    CoverageResult, DataClassification, Depot, FeasibilityStage, Mission, MissionState, Provenance,
    SimulationOverrides,
)
from app.core.geo import LocalMetric
from app.modules.coverage.config import CoverageConfig
from app.modules.feasibility.config import FeasibilityConfig
from app.modules.feasibility.evaluator import effective_profile

from .config import MODEL_VERSION, SimulationConfig
from .engine import BatteryModel, CoverageModel, EnergyModel, MissionSimulator, SimulationError
from .track import Track


def build_simulation(coverage: CoverageResult, incident_geometry: dict, depot: Depot,
                     overrides: Optional[SimulationOverrides] = None,
                     feasibility_config: Optional[FeasibilityConfig] = None,
                     config: Optional[SimulationConfig] = None,
                     priority_geometry: Optional[dict] = None) -> MissionSimulator:
    """``priority_geometry`` is the critical sector the coverage plan was made with; it is stored on
    the mission so M11 replanning keeps flying it first."""
    cfg = config or SimulationConfig()
    fcfg = feasibility_config or FeasibilityConfig()
    sel = coverage.selected
    if sel is None or sel.feasibility is None or sel.feasibility.route is None:
        raise SimulationError("NO_SELECTED_ROUTE", "coverage result has no selected candidate route")
    feas, route = sel.feasibility, sel.feasibility.route
    if feas.stage != FeasibilityStage.FINAL or route.virtual:
        raise SimulationError("ROUTE_NOT_FINAL", "only FINAL, non-virtual routes can be simulated")
    if depot.depot_id != route.depot_id:
        raise SimulationError("DEPOT_MISMATCH", "depot does not match the route",
                              {"depot_id": depot.depot_id, "route_depot_id": route.depot_id})
    geom = shape(incident_geometry)
    c = geom.centroid
    lm = LocalMetric(c.x, c.y)          # same frame as the M9 planner
    target = lm.to_metric(geom)
    ccfg = CoverageConfig(**coverage.parameters["coverage_config"])
    cov = CoverageModel(target, coverage.parameters["swath_m"] / 2.0, ccfg)
    prof = effective_profile(depot, overrides)
    battery = BatteryModel(feas.battery.initial_battery_pct, prof.max_battery_s, prof.return_reserve_fraction)
    energy = None
    em = fcfg.energy_model
    if em is not None and feas.energy.available and feas.energy.initial_wh is not None \
            and feas.energy.reserve_wh is not None:
        energy = EnergyModel(feas.energy.initial_wh, feas.energy.reserve_wh, dict(em.power_w))
    track = Track(route, feas, lm)
    start = cfg.start_time or route.generated_at
    ident = {"route": route.model_dump(mode="json"), "status": feas.status.value,
             "battery": feas.battery.model_dump(mode="json"), "energy": energy is not None,
             "sim": cfg.version(), "start": start.isoformat()}
    if priority_geometry is not None:      # only then: ids of missions without a sector are unchanged
        ident["priority_geometry"] = priority_geometry
    key = json.dumps(ident, sort_keys=True).encode()
    mission_id = "MSN-" + hashlib.sha256(key).hexdigest()[:16]
    mission = Mission(
        scenario_id=coverage.scenario_id, revision_id=coverage.revision_id, generated_at=coverage.generated_at,
        provenance=Provenance(source="app.modules.simulation.factory",
                              inputs=[route.route_id, f"incident:{coverage.incident_id}"],
                              detail={"candidate_id": sel.candidate_id, "coverage_model": coverage.model_version}),
        data_classification=DataClassification.SIMULATED, quality_flags=["SIMULATION_ONLY"],
        model_version=MODEL_VERSION, config_version=cfg.version(),
        mission_id=mission_id, incident_id=coverage.incident_id, depot_id=depot.depot_id, route=route,
        feasibility=feas, candidate_id=sel.candidate_id, partial=sel.partial, target_area_m2=sel.target_area_m2,
        planned_covered_area_m2=sel.covered_area_m2, simulation_config=cfg.model_dump(mode="json"),
        priority_geometry=priority_geometry)
    return MissionSimulator(mission, track, lm, cov, battery, energy, cfg, start)


def rebind_planned(sim: MissionSimulator, feasibility, depot: Depot, energy_model, revision_id: str) -> MissionSimulator:
    """M11 ground state: same route re-evaluated under a new scenario revision. Returns a new
    PLANNED simulator (next run) whose launch gate is the new feasibility status."""
    if feasibility.route is None or feasibility.route.route_id != sim.mission.route.route_id:
        raise SimulationError("ROUTE_MISMATCH", "re-evaluation must use the mission's own route")
    prof = effective_profile(depot, None)
    battery = BatteryModel(feasibility.battery.initial_battery_pct, prof.max_battery_s, prof.return_reserve_fraction)
    energy = None
    if energy_model is not None and feasibility.energy.available and feasibility.energy.initial_wh is not None:
        energy = EnergyModel(feasibility.energy.initial_wh, feasibility.energy.reserve_wh, dict(energy_model.power_w))
    mission = sim.mission.model_copy(update={"feasibility": feasibility, "revision_id": revision_id,
                                             "state": sim.state})
    return MissionSimulator(mission, Track(sim.mission.route, feasibility, sim.lm), sim.lm, sim.coverage, battery,
                            energy, sim.config, sim.start_time, run=sim.run + 1)


def build_successor(parent: MissionSimulator, route, feasibility, *, battery_pct: float,
                    energy_remaining_wh: Optional[float], depot: Depot, target_metric, covered_metric,
                    start_time, scenario_id: str, revision_id: str, event_id: str, option: str,
                    partial: bool, planned_covered_area_m2: float) -> MissionSimulator:
    """M11 in-flight successor: continues from the parent's simulated position with the
    parent's flown coverage preserved (never re-counted) and the current battery/energy."""
    prof = effective_profile(depot, None)
    battery = BatteryModel(battery_pct, prof.max_battery_s, prof.return_reserve_fraction)
    energy = None
    if parent.energy is not None and energy_remaining_wh is not None and feasibility.energy.available:
        energy = EnergyModel(energy_remaining_wh, parent.energy.reserve_wh, dict(parent.energy.power_w))
    key = json.dumps({"parent": parent.mission.mission_id, "event": event_id, "option": option,
                      "route": route.model_dump(mode="json")}, sort_keys=True).encode()
    pm = parent.mission
    mission = pm.model_copy(update={
        "mission_id": "MSN-" + hashlib.sha256(key).hexdigest()[:16], "parent_mission_id": pm.mission_id,
        "scenario_id": scenario_id, "revision_id": revision_id, "generated_at": start_time,
        "provenance": Provenance(source="app.modules.scenarios.replan",
                                 inputs=[pm.mission_id, route.route_id, f"event:{event_id}"],
                                 detail={"option": option}),
        "route": route, "feasibility": feasibility, "state": MissionState.PLANNED, "candidate_id": option,
        "partial": partial, "target_area_m2": target_metric.area, "planned_covered_area_m2": planned_covered_area_m2})
    cov = CoverageModel(target_metric, parent.coverage.half_swath_m, parent.coverage.buffer)
    return MissionSimulator(mission, Track(route, feasibility, parent.lm), parent.lm, cov, battery, energy,
                            parent.config, start_time, initial_covered=covered_metric)
