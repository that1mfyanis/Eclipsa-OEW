# Drone operations: return to base, launch windows, multi-sortie coverage

Package `backend/app/modules/drone_ops/`, API `backend/app/api/drone_ops.py`, model version `drone-ops-0.1.0`.
Simulation only. Every result carries `SIMULATION_ONLY` and is never a flight command or authorization.

These three features close the gaps found when the code was checked against the brief questions 04–06 (P4–P6). They only **add** modules and endpoints. Existing modules and their results are unchanged.

## 1. Return to base (P6, "when to ground the aircraft")
`POST /api/v1/missions/{mission_id}/return-to-base`. The body is optional: `{weather_snapshot_id?, feasibility_config?}`.

The M10 `abort` stops the simulated drone where it is. RTB instead models a **flight home**:
1. It reads the simulated in-flight state: position, battery, simulated time and coverage already flown.
2. It builds the RETURN legs to the mission depot. If the mission used terrain or geofence keep-out, those rules are rebuilt from the mission record and the legs go around the keep-out.
3. It runs the **FINAL M8 check** with battery = current simulated battery and the weather at the simulated time.
4. **Only if the check passes**, it hands over to a successor mission that flies only the RETURN legs. That successor keeps the coverage already flown and adds none. The parent becomes `ABORTED` with `RETURN_TO_BASE:<request id>`. If the parent was paused, the successor starts paused.

| Outcome | Meaning |
|---|---|
| `RETURN_TO_BASE` | Return modeled as feasible; the successor mission was created |
| `NO_MODELED_RETURN_FEASIBLE` | The check failed (for example the reserve or terrain). No route is invented, and the running mission is left untouched. |
| `UNKNOWN` | A required input is missing (position, battery, weather, terrain) |
| 409 `MISSION_NOT_AIRBORNE` | The mission is not flying (CREATED, COMPLETED, …) |

Flags:
- `FEASIBILITY_CONFIG_REBUILT_FROM_MISSION_RECORD`: only the obstacle settings are rebuilt. Pass `feasibility_config` to use others, such as the energy model.
- `RTB_LEAVES_CLEARANCE_FIRST`
- `NO_DETOUR_FOUND_STRAIGHT_RETURN_CHECKED`
- `SUCCESSOR_NOT_RECORDED_IN_SCENARIO`: the RTB is not a scenario event.

## 2. Launch windows (M8 "alternative launch window")
`POST /api/v1/feasibility/launch-windows`.

The body takes:
- the incident (`incident_id` or `incident_geometry`) and `depot_id`;
- `overrides`, `coverage_config`, `feasibility_config` and `weather_snapshot_id`;
- `start` (default: baseline as_of);
- `horizon_h` (≤ 48) and `step_min` (10–720), for at most 49 windows (422 `TOO_MANY_WINDOWS`).

For each launch time it runs the full M9 plan with the FINAL M8 check, sampling the weather **at that launch time**. The response gives:
- one row per window: status, decision, coverage, duration, battery margin, wind, weather age, sources and reasons;
- `first_go_launch_at`;
- `best_go_launch_at`, chosen by M9 ranking with the earliest winning ties;
- an outcome: `GO_WINDOW_FOUND`, `NO_GO_WINDOW_INPUTS_UNKNOWN` or `NO_GO_WINDOW_IN_HORIZON`.

**Honesty rule.** No weather value valid after a launch time is used. The baseline grid has no values after its as_of (2026-12-01T23:00Z), so its windows more than 3 h later are `UNKNOWN` / `WEATHER_STALE`; the response flags `BASELINE_GRID_HAS_NO_VALUES_AFTER_ITS_AS_OF`. Use an Open-Meteo snapshot (FORECAST) that covers the horizon to judge later windows.

Baseline example: INC-SYN-001 / DEPOT-TIZI, 6 h, 1 h step. Windows 23:00–02:00 are GO and 03:00–05:00 are UNKNOWN.

## 3. Multi-sortie coverage with coverage memory (P5, "sweep the entire area")
`POST /api/v1/coverage/sorties`.

The body has the same plan fields as above, plus:
- `max_sorties` (≤ 20, default 6);
- `turnaround_min` (default 20) and `turnaround_battery_pct` (default 100);
- `weather_policy`: `CONSTANT_AT_AS_OF` or `AT_LAUNCH_TIME`;
- `min_part_area_m2` (default 1000);
- `include_routes`.

When one battery cannot cover the fire, M9 gives an explicit partial plan. Sorties chain M9 plans from the same depot:
- each sortie plans **only the area not yet covered**, and its added area is counted once;
- if the whole remaining area does not fit one battery, the sortie takes a square **sector** (4, 2 or 1 km) of the remaining area nearest the depot (`SECTOR_DECOMPOSITION`);
- the chain stops at full coverage, at the first sortie that is not FEASIBLE (reported, not flown), when a sortie adds nothing, or at `max_sorties`.

Outcomes:
- `FULL_COVERAGE`
- `COVERED_EXCEPT_SLIVERS` (parts below `min_part_area_m2` are reported, never hidden)
- `PARTIAL_AFTER_MAX_SORTIES`
- `STOPPED` (with `stop_reason`)

The coverage fraction is 1.0 only if the uncovered area is ≤ 1e-3 m², as in M9.

SYNTHETIC assumptions, flagged:
- the turnaround time and the battery at relaunch;
- weather held constant across sorties (`CONSTANT_AT_AS_OF`), or sampled at each launch, where later sorties become UNKNOWN on the baseline grid.

Baseline examples (DEPOT-TIZI, depot assumed available at 100 %):

| Incident | One battery | Sorties |
|---|---|---|
| INC-SYN-004 | partial | `FULL_COVERAGE`, 3 sorties |
| INC-SYN-003 | partial | `PARTIAL_AFTER_MAX_SORTIES`, 6 sorties, 91.6 % |
| INC-SYN-007 | INFEASIBLE (lines too long) | sectors, 6 sorties, 3.8 % (very large fire) |

## Not modeled
- Wind that changes during one flight. M8 keeps one wind per mission, and the baseline has no later values anyway.
- Several drones flying at the same time.
- Charging logistics.

Tests: `backend/tests/test_drone_ops.py` (9), with no network.
