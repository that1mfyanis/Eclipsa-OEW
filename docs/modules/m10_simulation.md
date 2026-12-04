# M10: Deterministic mission simulation (Stage 5, P5)

> **Offline software simulation only.**
> - Telemetry is SIMULATED; it is not a measurement.
> - Nothing here controls or represents a physical aircraft, and results are never flight authorization.

## Code
- `backend/app/modules/simulation/`:
  - `config.py`: `MODEL_VERSION = m10-simulation-0.1.0`, `SimulationConfig`
  - `track.py`: route kinematics as a function of time
  - `engine.py`: state machine, telemetry, coverage, replay
  - `factory.py`: builds a simulator from an M9 `CoverageResult`
- API: `backend/app/api/missions.py` (REST + WebSocket); sessions are held in memory.
- Contracts: `Mission` (extended), new `StateTransition`, and `TelemetrySnapshot` (extended additively) in `backend/app/core/contracts.py`.
- Tests:
  - `backend/tests/test_m10_simulation.py`: synthetic fixtures.
  - `backend/tests/test_m10_api.py`: baseline B with synthetic incidents, REST and WebSocket.

## Input
The simulator takes the selected M9 candidate:
- its FINAL M8 `FeasibilityResult` and complete `MissionRoute`;
- the incident geometry, and the coverage parameters used by M9;
- the depot's effective profile and the optional synthetic energy model from M8.

It rejects virtual or preliminary routes, a missing selected route, and a depot that doesn't match the route.

`mission_id` is a SHA-256 hash of the route, feasibility status, battery budget, energy availability, simulation config and start time. Identical inputs give the same mission.

## Kinematics (`track.py`)
- **Speed.** Each leg is flown at the constant average ground speed implied by M8 (`length_m / duration_s`). The simulated timeline therefore reproduces M8 durations exactly.
- **Frame.** Geometry is evaluated in the incident's local AEQD frame, the same frame M9 planned in.
  - Straight legs (OUTBOUND, SURVEY, TRANSIT, RETURN) use linear interpolation.
  - TURN legs are a semicircle on the chord, swept clockwise for `turn_direction = +1`; the course rotates by π·f. This matches the M8 turn model and M9's convention.
- **Unflyable legs.** A leg without an M8 duration (no forward progress, missing weather) can't be flown in the model. The track ends there.

## Time and determinism
- **Fixed steps.** After `k` steps, elapsed time = `k · dt_s` exactly. Simulation time is logical and starts at the route's `as_of` (or `start_time`), never at the wall clock.
- **Pure functions of time.** Position, battery, energy and coverage depend only on elapsed time.
- **Replay.** Every accepted command is logged with the step it was applied at. `replay()` reruns that log on a fresh simulator and produces byte-identical telemetry.
- **Speed setting.** `speed` (simulation seconds per wall second) and `tick_wall_s` only pace the optional real-time runner:
  - steps per tick = `max(1, round(speed · tick_wall_s / dt_s))`;
  - tick period = `steps · dt_s / speed`.

  They are excluded from `config_version` because they never change results.
- **Termination.** The last step ends exactly at the stop time, so the final elapsed time can fall between grid points.

## State machine
| Command | Allowed from | Result |
|---|---|---|
| `start` | PLANNED | Phase of the first leg. Refused with `MISSION_NOT_SIMULATION_FEASIBLE` unless M8 status is SIMULATION_FEASIBLE or `allow_non_feasible = true`. |
| `pause` | OUTBOUND / SURVEY / RETURN | PAUSED. The simulation clock is frozen: `step` advances nothing. |
| `resume` | PAUSED | Phase at the current time |
| `abort` | PLANNED, active, PAUSED | ABORTED (terminal), `ABORTED_BY_COMMAND` + reason |
| `require_replan` | PLANNED, active, PAUSED | REPLAN_REQUIRED (terminal); this is the M11 hook |
| `restart` | any | PLANNED. New `run`; history, transitions and command log are cleared. |

Other rules:
- **Phases.** Phase transitions follow the route: OUTBOUND → SURVEY (SURVEY, TURN and TRANSIT legs) → RETURN.
- **Completion.** End of route gives **COMPLETED** with `ROUTE_COMPLETED`.
- **Modeled failure.** These give **SIMULATED_MISSION_FAILURE**:
  - `RESERVE_REACHED_BEFORE_ROUTE_COMPLETION`: the battery-time budget above the reserve runs out first;
  - `ENERGY_RESERVE_REACHED_BEFORE_ROUTE_COMPLETION`: the synthetic Wh model reaches its reserve first;
  - `SEGMENT_NOT_FLYABLE_IN_MODEL`, `SEGMENT_INDEX:i` plus the M8 codes: a leg can't be flown.
- **Invalid commands.** They raise `INVALID_TRANSITION` and change nothing.

## Telemetry (`TelemetrySnapshot`, data_classification SIMULATED)
- **Identity:** `mission_id`, `scenario_id`, `revision_id`, `run`, `sequence` (0.. within a run), `step`.
- **Time and state:** `sim_time`, `elapsed_s`, `state`.
- **Position and motion:**
  - `lon`, `lat`;
  - `segment_index`, `segment_kind`, `course_rad`;
  - `speed_ms`: the M8 ground speed of the leg; 0 when PLANNED, PAUSED or terminal;
  - `distance_flown_m`.
- **Battery** (time proxy, same as M8): `battery_pct = initial − 100·t / max_battery_s`, `battery_time_remaining_s = available_s − t`. Both are None when the battery is UNKNOWN.
- **Energy:** `energy_remaining_wh` = initial Wh − Σ power[kind]·time / 3600. It is present only when the M8 synthetic energy model is complete.
- **Coverage:** `covered_area_m2`, `remaining_survey_area_m2` (target − covered), `coverage_fraction`.
- **Status:** `feasibility_status` (the mission's M8 status), `reason_codes` (terminal or command codes).
- **Quality flags:**
  - always `SIMULATION_ONLY`, `SIMULATED_TELEMETRY_NOT_A_MEASUREMENT`, `COVERAGE_IS_MODELED_SENSOR_FOOTPRINT`, `CONSTANT_AVERAGE_GROUND_SPEED_PER_LEG`;
  - when applicable, `BATTERY_UNKNOWN_NOT_MODELED`, `ENERGY_MODEL_UNAVAILABLE`, `PARTIAL_COVERAGE_PLAN`, `NON_FEASIBLE_MISSION_SIMULATED_ON_REQUEST`.
- **When snapshots are emitted:** at creation (PLANNED), at every state change, and every `telemetry_interval_s` (rounded to whole steps).

**Coverage accounting.** Coverage = area(target ∩ ∪ strips flown so far). Strips are buffered exactly as in M9: a flat cap, plus a partial strip for the survey leg in progress.
- Outbound, turns, transits, return and paused time add nothing.
- At completion the covered area equals M9's planned covered area (within 1e-9 relative in tests).
- There is **no confidence or uncertainty layer**: there are no calibrated sensor inputs, so none is invented. The coverage endpoint carries the flag `NO_CONFIDENCE_LAYER_NO_CALIBRATED_INPUTS`.

## API (`/api/v1/missions`, simulation only)
- `POST /api/v1/missions`: plans coverage (M9) and builds the simulation. Idempotent for identical inputs.
- `GET` endpoints:
  - `/api/v1/missions` and `/{id}`;
  - `/{id}/telemetry?since=&limit=`;
  - `/{id}/coverage`: covered GeoJSON, SIMULATED.
- `POST` control endpoints:
  - `/{id}/start` with `{"realtime": bool}`;
  - `/{id}/pause`, `/{id}/resume`, `/{id}/abort`, `/{id}/restart`, `/{id}/require-replan`, with optional `{"reason": "CODE"}`;
  - `/{id}/step` with `{"steps": n}`, and `/{id}/run`, both refused while a real-time runner is active;
  - `/{id}/replay`: returns `{equivalent, first_mismatch_sequence}`;
  - `/{id}/speed` with `{"speed": x}` (0 < x ≤ 1e6): changes the real-time playback speed, also while the runner is active (added after Stage 7).
    - It wakes the runner, so the new tick period applies at once.
    - The view reports `speed` and `speed_log`.
    - Pacing only: `config_version`, the command log, telemetry and replay are unchanged.
    - A successor mission created by M11 keeps the parent's speed.
- `POST /api/v1/missions` also accepts `weather_snapshot_id` (an Open-Meteo snapshot; see `weather_open_meteo.md`). Without it, the baseline grid is used.
- **Errors** use the standard envelope. Invalid transitions and non-feasible starts return 409. An unknown mission returns 404.

## WebSocket: `/api/v1/missions/{id}/telemetry/ws?since=0[&scenario_id=&revision_id=]`
- **Server → client:**
  - `hello`: ids, run, state, SIMULATED, disclaimer;
  - `telemetry`: history from `since`, then live, with no gaps or duplicates;
  - `restart`: after a restart, history begins again at sequence 0;
  - `end`: sent after a terminal snapshot, then the server closes with code 1000;
  - `speed`: `{"type":"speed","speed":x}`, sent to every subscriber when the playback speed changes.
- **Client → server:**
  - `{"type":"ping"}` gets `{"type":"pong"}`;
  - `{"type":"set_speed","speed":x}` changes the speed (broadcast as `speed`); an invalid value gets `error INVALID_SPEED`;
  - anything else gets `error INVALID_MESSAGE`.

  In every case the connection stays open.
- **Error closes:** 4404 unknown mission, 4409 scenario or revision mismatch, 4400 invalid `since`.
- **Slow client (added 2026-12-04):** each client has a bounded queue (`SUBSCRIBER_QUEUE_MAX` = 1024 messages). When a client falls that far behind, further messages are dropped for it (the simulation is never blocked), the queued ones are still delivered, then the server sends `error SUBSCRIBER_TOO_SLOW` with `run` and `resume_since` and closes with code **1013**. Reconnecting with `?since=<resume_since>` continues from the telemetry history with no gap.
- **Disconnect:** the subscriber is removed and the simulation continues.

## Baseline B check (overrides available=true, battery 100 %, headless)
| Incident / depot | Result | Duration | Coverage | End battery |
|---|---|---|---|---|
| INC-SYN-007 / TIZI | COMPLETED | 43.6 min (2,616 steps, 0.03 s) | 1.2 % (partial plan) | 20.7 % |
| INC-SYN-005 / TARF | COMPLETED | 40.4 min | 59.9 % (partial plan) | 26.5 % |
| INC-SYN-006 / TARF | COMPLETED | 41.0 min | 100 % | 25.4 % |

## Limitations
- Constant speed per leg: there is no acceleration, climb, or wind change within a leg. Weather is the M8 sample taken at `as_of` and is not time-varying.
- Pause freezes the simulation. Hover consumption while paused is not modelled.
- ABORTED is terminal and doesn't model a return-to-home leg.
- Sessions are in memory only; mission simulation state is not persisted. Scenarios can be saved and loaded (see `m11_scenarios.md`), but their attached missions are not.
