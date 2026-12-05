# M11: Scenario injection and adaptive replanning (Stage 6, P6)

> **Simulation only.**
> - Injected events are SYNTHETIC; scenario outputs are SIMULATED.
> - Nothing is real-world flight authorization or a command to an aircraft. A `SIMULATED_GO` is a software decision inside the simulation.

## Code
- `backend/app/modules/scenarios/`:

| File | What it does |
|---|---|
| `graph.py` | Dependency graph over the modules that exist |
| `events.py` | Payload schemas, validation, pure `apply` |
| `inputs.py` | SYNTHETIC input layer: effective depots, incident overrides, `ScenarioWeather` |
| `outputs.py` | Per-target M8/M9 outputs and affected-pair selection |
| `replan.py` | In-flight replanning |
| `store.py` | Revisions, prepare/publish, mission effects, replay |

- API: `backend/app/api/scenarios.py`.
- Additive changes to earlier modules (all existing tests unchanged and passing):
  - M8 `evaluate_route(..., start_point=None)`: an in-flight remaining route may start at the simulated position; it must still end at the depot. New hard code `ROUTE_NOT_STARTING_AT_START_POINT`.
  - M9 `plan_coverage(..., start_point=None, start_kind="OUTBOUND")`: plan from an in-flight position. The first leg is OUTBOUND or TRANSIT; no preliminary depot check is run.
  - M10:
    - `declare_failure` command, which leads to SIMULATED_MISSION_FAILURE;
    - `initial_covered`: coverage already flown by a parent mission, never counted again;
    - `factory.rebind_planned` and `factory.build_successor`;
    - `Mission.parent_mission_id`.
  - Contracts: `ScenarioEvent`, `ScenarioRevision` and `ReplanningResult` got additive fields.
- Tests:
  - `backend/tests/test_m11_scenarios.py`: 34 tests with SYNTHETIC fixtures.
  - `backend/tests/test_m11_api.py`: 6 tests on baseline B, REST and WebSocket.

## Events (all SYNTHETIC, validated, never repaired)
| `event_type` | Payload | Affects |
|---|---|---|
| `NEW_HOTSPOT` | `hotspot_id, lon, lat, [detected_at, frp_mw, confidence]` | Stored only. M1–M3 don't exist, so nothing is recalculated. |
| `WIND_VECTOR_CHANGE` | `wind_speed_ms, wind_from_deg (FROM), [gust_ms], [region_bbox]` | M4 layer, M8, M9, M10 |
| `SUSTAINED_WIND_CHANGE` | `wind_speed_ms, [region_bbox]` (direction kept from baseline) | same |
| `GUST_CHANGE` | `gust_ms, [region_bbox]` | M4 layer, M8, M9, M10 |
| `DEPOT_AVAILABILITY_CHANGE` | `depot_id, available` | M8, M9; M10 launch gate only |
| `DEPOT_OPERATIONAL_LIMIT_CHANGE` | `depot_id` + any of `return_reserve_fraction, max_battery_s, max_ground_speed_ms, max_airspeed_ms` | M8, M9, M10 |
| `DEPOT_WIND_LIMIT_CHANGE` | `depot_id` + `max_sustained_wind_ms` and/or `max_gust_ms` | M8, M9, M10 |
| `BATTERY_STATE_CHANGE` | `battery_pct` + exactly one of `depot_id` (ground) or `mission_id` (that mission) | M8, M9, M10 |
| `INCIDENT_FOOTPRINT_CHANGE` | `incident_id, geometry` (must pass the Stage 2 validator) | M8, M9, M10 |

**Event record.** Each stored event has:
- `event_id` (supplied or `EVT-NNNN`), `sequence`, `scenario_id`;
- `effective_at`, which defaults to the scenario's current time;
- `revision_id` (the revision it produced), `data_classification = SYNTHETIC`, provenance;
- `affected_entities`, `validation {status, errors, warnings}`;
- `required_recalculations` and `unsupported_recalculations`.

**Rejected events.** Any of the following rejects the event with 422 `EVENT_INVALID`. No revision is created.
- Request problems: unknown type, invalid payload, or a classification other than SYNTHETIC.
- Identity problems: duplicate event id, unknown depot, incident or mission.
- Content problems: a hotspot outside the AOI, or an invalid geometry.
- Timing problems: `effective_at` before the baseline `as_of`, or earlier than the previous event (`EVENT_OUT_OF_ORDER`).

## Dependency graph (`GET /api/v1/scenarios/dependency-graph`)
**Modules:**
- **Exist:** M0 (read-only, never recalculated), M4 (only the minimal nearest-grid wind lookup, with the scenario wind applied as an override layer), M8, M9, M10, M11.
- **Missing:** M1, M2, M3, M5, M6, M7, M12.

**What each row records.** For each event, every dependency row states:
- whether the module exists;
- whether its input is available;
- whether recalculation is implemented;
- a status: `RECALCULATE`, `UNSUPPORTED_MODULE_MISSING`, or `UNSUPPORTED_UPSTREAM_MODULE_MISSING` (for example, a hotspot reaches M5–M10 only through M3, which is missing).

No missing module is ever reported as executed.

**Recompute only what is affected.** Scenario outputs are `M8:preliminary:{inc}:{dep}` and `M9:coverage:{inc}:{dep}` for the scenario's `targets`. An event recomputes only the pairs it can affect:
- depot and battery events: pairs with that depot;
- incident events: pairs with that incident;
- wind events: pairs whose depot–incident bounding box (+0.02°) meets the event region.

All other outputs are carried over unchanged, with the revision they were computed in.

## Isolation, revisions, atomic publication
- **What is kept separate:**
  - the baseline: `Baseline`, `GridWeather` and the incident file, which are never written;
  - scenario inputs: an immutable `ScenarioInputs` copy per revision, with SYNTHETIC patches tagged with their event ids;
  - scenario outputs, per revision;
  - simulation state: `MissionSimulator` objects, reached only through a `MissionHost`.

  Effective depots are copies marked SYNTHETIC, with provenance listing the events that changed them.
- **Traceable non-baseline targets.** A scenario target may carry an inline Polygon or MultiPolygon
  when its incident is not in the drone service's built-in incident registry. The geometry is
  validated by the Stage 2 validator and requires an explicit `OBSERVED`, `ESTIMATED`, or
  `SYNTHETIC` classification plus provenance. It is stored in revision 0's scenario input layer and
  is included in deterministic export/import; the baseline incident registry is never modified.
  Geometry, classification and provenance are all-or-none. Conflicting traceability on duplicate
  targets for one incident is rejected instead of using list order.
- **Scenario wind.** It is a SYNTHETIC layer over the baseline grid lookup. Layers effective at or before `as_of` whose region contains the point replace the fields they set.
  - The snapshot age is measured from the event time.
  - If speed or direction stays unknown, the result is unknown; it is never invented.
- **Revision IDs.** Revisions are numbered `{scenario}:{n}`. Revision 0 holds the baseline inputs. Each revision records:
  - the previous revision, the triggering event, the affected dependencies;
  - recalculated and carried-over outputs, unsupported outputs;
  - quality flags and mission effects.
- **Prepare / publish.**
  - `prepare` is pure: it validates, applies the event, recomputes, and plans mission effects.
  - `publish` is a compare-and-set under the scenario lock. The revision, the event and the mission effects become current together.
- **Stale results are rejected:**
  - `STALE_REVISION` if the base revision is no longer current, or if `expected_revision_id` doesn't match;
  - `STALE_MISSION_STATE` if an affected mission moved after preparation.
- **Failed recalculation.** If recalculation raises, nothing is published and the previous revision stays current. The failure is recorded (`failed_recalculations`) and the API returns 500 `RECALCULATION_FAILED`.
- **Replay.** `POST /{id}/replay` recomputes every revision from the baseline and the recorded events, then compares the revisions, inputs, outputs and events. Mission effects depend on simulation timing, so they are recorded rather than re-executed.

## Ground-state simulated launch gate (mission PLANNED)
- **Re-evaluation.** An affecting event re-evaluates the mission's own route under the new revision with FINAL M8. The simulator is rebound as a new PLANNED run, with the WebSocket `revision` notice.
- **Decision:**
  - INFEASIBLE gives `SIMULATED_NO_GO`, and `start` is refused;
  - UNKNOWN gives `SIMULATED_UNDETERMINED`, and `start` is refused;
  - FEASIBLE gives `SIMULATED_GO`.
- **No bypass.** Scenario missions can't set `allow_non_feasible`.
- **Footprint change.** A changed incident footprint puts a planned mission in REPLAN_REQUIRED, because its route was planned on the old footprint.

## In-progress simulated replanning (mission active or PAUSED)
1. **Read the state.** The current simulated position, battery (or the event's `mission_id` battery value), synthetic energy remaining, and the coverage already flown.
2. **Preserve and measure.** Preserved coverage = flown ∩ target, using the new footprint if it changed. The remaining area is target − flown.
   - Uncovered parts smaller than 1,000 m² are reported as `ignored_sliver_area_m2`; they are not planned.
3. **Build the options.** Each is a complete remaining route from the position back to the depot, checked by FINAL M8 under the new wind, gust, limits and battery:
   - `CONTINUE_CURRENT_MISSION`: the rest of the current route, re-timed. A partial turn keeps its remaining arc.
   - `MODIFY_REMAINING_ROUTE`, or `REDUCE_REMAINING_COVERAGE` when budget-limited: an M9 re-plan of the remaining area from the current position.
   - `EARLY_RETURN`: straight back to the depot.
4. **Compare.** Options are ranked lexicographically, with no weights or scores:
   1. M8 status;
   2. priority-sector coverage (preserved + planned), only when the mission has a priority geometry (critical sector first, same rule as M9; added 2026-12-04);
   3. total coverage (preserved + planned);
   4. energy (when every option has it), otherwise duration;
   5. battery margin;
   6. weather-quality issues;
   7. fixed option order.

   **Critical sector.** `POST /missions` stores `priority_geometry` on the mission; successors inherit it. The replan clips it to the current target, reports `priority_coverage_fraction` for every option, and passes the part still to fly to the M9 re-plan. Flags: `PRIORITY_SECTOR_FIRST`, `PRIORITY_GEOMETRY_OUTSIDE_TARGET`, `PRIORITY_REMAINDER_NOT_PLANNABLE`. M9 chooses among lawnmower plans, so a sector that no lawnmower plan reaches within the remaining budget stays uncovered and is reported as such.
   **Failed re-plan.** If M9 cannot plan the remaining area, `MODIFY_REMAINING_ROUTE` is listed last as `UNAVAILABLE` with `COVERAGE_REPLAN_FAILED`; it is never selected and the other options still decide.
5. **Outcome:**
   - **A FEASIBLE option is selected:** a successor mission is created and started (and paused again if the parent was paused). The parent goes to REPLAN_REQUIRED.
     - The successor starts at the parent's simulated time, position, battery and energy.
     - Its starting coverage is the preserved coverage.
     - WebSocket subscribers of the parent receive `{"type":"successor"}`.
   - **No feasible option, some UNKNOWN:** outcome `UNKNOWN`; the parent goes to REPLAN_REQUIRED.
   - **Every option INFEASIBLE:** `NO_MODELED_RETURN_FEASIBLE`, a structured simulated emergency with decision NO_GO. The parent goes to SIMULATED_MISSION_FAILURE.
     - No route is invented.
   - **Position or battery state missing:** `UNKNOWN`, with `SIMULATED_POSITION_UNKNOWN` / `SIMULATED_BATTERY_STATE_UNKNOWN`.
6. **Events that don't apply in flight.** Depot availability and depot ground-battery events are recorded as `NOT_APPLICABLE_IN_FLIGHT_GROUND_STATE_ONLY` for missions in flight.

## API (`/api/v1/scenarios`)
- `POST /api/v1/scenarios` with `{scenario_id, targets[], seed, feasibility_config, coverage_config, events[]}`. Creation is all-or-nothing, and `baseline` is a reserved id.
- `GET` endpoints:
  - `/api/v1/scenarios`, `/{id}`;
  - `/{id}/revisions`, `/{id}/revisions/{rid}`;
  - `/{id}/hotspots`;
  - `/dependency-graph`;
  - `/compare?left=&right=`: field-by-field comparison of current outputs, no scores.
- `POST` endpoints:
  - `/{id}/events`: an `EventRequest`, optionally with `expected_revision_id`;
  - `/{id}/coverage-plan`: the full M9 plan under the current scenario revision. The optional
    `expected_revision_id` rejects a delayed/stale read instead of silently planning a newer revision;
  - `/{id}/missions`: plan and register a declared scenario target under the current revision. The
    optional `expected_revision_id` prevents launching a route from a revision the operator no
    longer sees;
  - `/{id}/replay`.
- Errors use the envelope `{code, message, details, revision}`, where `revision` is the scenario's current revision.

## Before/after diff (added after Stage 7)
- `GET /api/v1/scenarios/{id}/diff?before=&after=` compares two revisions of one scenario, field by field, with no scores.
  - Defaults: `after` = the current revision; `before` = the revision `after` was derived from.
  - Revision 0 has no previous revision: 422 `NO_PREVIOUS_REVISION` unless `before` is given.
- **Inputs** are compared per depot patch, incident footprint and mission battery (`added`/`removed`/`modified`), and per wind layer and hotspot (`added`/`removed`).
- **Outputs** are compared per key and per field. Each row has:
  - `changed_fields`, `before` and `after`;
  - `recomputed`: whether `computed_in_revision` differs. A carried-over output can't change.
- **Summary:**
  - `input_changes`;
  - `outputs_changed`, `outputs_recomputed_unchanged`, `outputs_carried_over`;
  - plus `events_between` and a `direction` (forward/backward).
- Code: `backend/app/modules/scenarios/diff.py`.

## Save / load (added after Stage 7)
- **Endpoints:**
  - `GET /{id}/export`: a deterministic JSON document (`format: oew-scenario/1`). It contains the baseline manifest hash, seed, targets, both configs, the known mission ids, the ordered events, and per revision a SHA-256 of the revision fingerprint plus its recorded mission effects.
  - `POST /{id}/save` with `{"overwrite": false}`: writes `<dir>/<id>.json` atomically. An existing file is never replaced unless `overwrite` is true (409 `SCENARIO_FILE_EXISTS`).
    - `<dir>` is `$OEW_SCENARIO_DIR`, default `data/scenarios/` (gitignored).
    - Ids are limited to `[A-Za-z0-9_.-]`, so a file name can't leave the directory.
  - `GET /saved`: lists the saved files.
  - `POST /saved/{id}/load` and `POST /import` (document in the body) rebuild the scenario.
- **How a load works:**
  1. It replays the saved events on the read-only baseline.
  2. It checks every revision hash against the document.
  3. It is all-or-nothing: on a tampered or incompatible document nothing is registered.
- **Load errors:**
  - 409 `BASELINE_MISMATCH`;
  - 409 `SCENARIO_REPLAY_MISMATCH` (with the first mismatching index);
  - 409 `SCENARIO_EXISTS`;
  - 422 `SCENARIO_FILE_INVALID` / `EVENT_INVALID`.
- **After a load.** The scenario view shows `origin` (source, file hash, verified revision count), and its export is byte-identical to the saved one.
- **Not saved:**
  - the simulation state of attached missions: they are not restored, and their recorded effects are kept as history only;
  - telemetry;
  - the failed-recalculation log.
- Code: `store.export_scenario` / `store.import_scenario`, `backend/app/modules/scenarios/persistence.py`.
- Tests: `backend/tests/test_scenario_persistence_diff.py`, 12 tests.

## Limitations
- The store is in memory. Scenarios survive a restart only if they were saved and are loaded again; missions and telemetry are not persisted.
- Scenario time (`as_of`) is the latest event time; the baseline weather keeps its own age. Mission simulation time is independent: an event applies at the mission's current simulated time.
- Wind regions are bounding boxes. Pair and mission relevance uses bounding boxes, which is conservative.
- Hotspots are stored but not propagated, because M1–M3 don't exist.
