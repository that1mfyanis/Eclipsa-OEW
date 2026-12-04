# OEW — Implementation log

Append-only. Newest entries at the bottom. Never delete history.

---

## 2026-12-04 — Stage 0: repository inspection (read-only)
- **Inspected:**
  - git state: branch `salah` @ `33c2c20`, `origin/main` @ `246d5a5`; raw files staged under `data/raw/`
  - both copies of `PROJECT_CONTEXT.md` (identical apart from line endings)
  - nested M0 code, the top-level `backend/`, both M0 snapshots
- **Findings:**
  - The top-level `backend/app` source was missing (empty directories). Only `.venv`, egg-info and the pytest cache remained.
  - The nested `Desktop/track2_earthwatch/backend` is the only code: M0 ingestion only.
  - Raw SHA-256 hashes match both manifests.
  - Snapshot A (top-level): 7 of 7 outputs and 10 of 10 quarantine files hash-match; it uses a +3600 s epoch correction.
  - Snapshot B (nested): only `quality_report.json` of 20 artifacts is present.
  - The data supports the +3600 s shift: 0 weather key collisions and 120 samples per grid with it, against 227 collisions without it.
  - No incident polygon exists anywhere.
- **Commands:**
  - read-only git, `find` and `sha256sum`
  - Python analysis scripts in the scratchpad
  - nested tests: `python -B -m unittest discover -s backend/tests` from `Desktop/track2_earthwatch`
- **Tests:** nested M0 suite: 14 run, 13 passed, 1 error. `test_supplied_files_end_to_end_via_cli` fails with FileNotFoundError because the raw files moved to the top-level `data/raw/`.
- **Files changed:** none.

## 2026-12-04 — Stage 0.5: baseline decision
- The user selected **snapshot B** (nested, manifest SHA-256 `51f04a4042aed325ac5b2297ab68318b4749648f69f479150508bf08a094c608`).
- B is missing 19 artifacts. The user chose to provide them rather than reproduce them.
- **Files changed:** none.

## 2026-12-04 02:57 UTC — Persistent memory, backend location, Stage 2 (synthetic incident polygons)
- **User decisions:**
  - create the checkpoint, log and TODO docs: yes
  - new code goes in the top-level `backend/app/`: yes
  - incident polygon: "generate a sample with many rows". Implemented as 15 SYNTHETIC features.
- **Created:**
  - `backend/pyproject.toml`: restored from the existing `oew_backend-0.1.0.dist-info` metadata, same pins, no new dependencies
  - `backend/app/__init__.py`, `backend/app/modules/__init__.py`, `backend/app/modules/incidents/__init__.py`
  - `backend/app/modules/incidents/validation.py`: validator for type, empty geometry, ring closure, finite/in-range positions, probable lat/lon swap, AOI, winding (warning), shapely validity with an unapplied `make_valid` proposal, holes, components, CRS member, metric area/perimeter/extent in local AEQD, duplicate IDs
  - `backend/app/modules/incidents/synthetic.py`: deterministic generator; 15 cases anchored on organizer depots or fixed coordinates
  - `data/synthetic/incident_polygons.geojson` (SHA-256 `ffc3565cc05885d76dbede3446df087deba74250853787e4117eba3c3fa2652b`)
  - `data/synthetic/incident_polygons_validation.json` (SHA-256 `36cf5994888d1d286ded0c684ba6d38d70177b5c3c6656c05be52acc7cd88f01`)
  - `data/synthetic/README.md`
  - `backend/tests/test_incident_polygons.py`
  - `IMPLEMENTATION_CHECKPOINT.md`, `IMPLEMENTATION_LOG.md`, `TODO.md`
- **Modified / deleted:** none (beyond the files created above).
- **Decisions:**
  - Synthetic polygons are built in metres in local AEQD, then projected to EPSG:4326, rounded to 6 decimals and oriented per RFC 7946.
  - `generated_at = as_of = 2026-12-01T23:00:00Z`, a logical clock aligned with baseline B.
  - `design_intent` is explicitly not a feasibility result.
- **Problems and fixes:**
  - `shapely.ops.transform` is deprecated in shapely 2.2. Switched to `shapely.transform`; output bytes were unchanged.
  - Placement check showed INC-SYN-009 overlaps GF-04 and INC-SYN-012 overlaps GF-03. Corrected the descriptions.
- **Commands:**
  - `backend/.venv/Scripts/python.exe -W error::DeprecationWarning -m app.modules.incidents.synthetic` → 15/15 VALID; rerun is byte-identical
  - `backend/.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_incident_polygons.py` → **18 passed**

## 2026-12-04 — Stage 2 approved
- The user approved Stage 2 (the synthetic incident polygons and the validator).
- Checked the nested `Desktop/track2_earthwatch/data/clean/`: still only `manifest.json` and `quality_report.json`. Snapshot B's 19 artifacts have not arrived, so Stage 1 remains BLOCKED.
- **Files modified:** `IMPLEMENTATION_CHECKPOINT.md`, `TODO.md`, `IMPLEMENTATION_LOG.md` (status only).

## 2026-12-04 — Environment: API dependencies
- **User decisions:** answered "yes". Interpreted as: install the API packages, and keep the existing Python 3.14.2 (no 3.12 install).
- **Command:** `backend/.venv/Scripts/python.exe -m pip install fastapi pydantic "uvicorn[standard]" httpx`
- **Installed:** fastapi 0.165.1, pydantic 2.14.4, pydantic-core 2.50.5, starlette 1.10.0, uvicorn 0.55.0, httpx 0.29.0, websockets 17.4, plus their transitive dependencies.
- **Modified:** `backend/pyproject.toml` (pins added: runtime fastapi/pydantic/uvicorn[standard]; dev httpx).
- **Verification:**
  - `pytest -q -p no:cacheprovider` → 18 passed
  - imports OK
  - `pip check` → no broken requirements
- **Note:** Starlette's TestClient emits a deprecation warning recommending `httpx2`. No action taken.
- Stage 1 is still BLOCKED on snapshot B's artifacts.

## 2026-12-04 — CONTINUE: Stage 1 partial verification
- **Resume check:**
  - The repo matches the checkpoint (git status as recorded; synthetic fixture SHA-256 unchanged).
  - B's 19 artifacts are not in the nested `data/clean/`, Downloads or Desktop.
  - `git ls-remote` shows no new branches (main `246d5a5`, yanis `33c2c20`).
- **Ran (read-only, inline Python with `backend/.venv`):**
  - raw hashes and byte counts against B's manifest
  - quality-report hash
  - per-collection and per-file reconciliation
  - manifest vs quality-report equality
  - independent recount from the raw files: FIRMS issues, AOI 804, EONET counts and categories, weather duplicate keys 227 without an epoch shift, value ranges, null preservation, depot nulls
- **Result:** every check that can run PASSES.
  - 8 of the 19 missing artifacts are recorded in the manifest as zero-byte ledgers. They were not recreated.
  - Not recounted: confidence mismatch / unknown-sensor counts (they depend on the nested alias rules).
- **Created:** `docs/stage1_m0_verification.md` (PARTIAL / BLOCKED report).
- **Modified:** `IMPLEMENTATION_CHECKPOINT.md`, `TODO.md`, `IMPLEMENTATION_LOG.md`.
- **Next:** when the artifacts arrive, finish Stage 1 sections 1 and 5 of the report, then wait for approval.

## 2026-12-04 — Stage 1: reproduce, restore and verify baseline B
- **User decision:** "Reproduce B instead" (instead of supplying the files).
- **Commands:**
  - `py install -y --target="C:\Users\salah\.oew-runtimes\python-3.12.3" 3.12.3`: unpacked privately, not registered.
  - In `Desktop/track2_earthwatch`: created `.venv` from that 3.12.3 and ran `pip install -r backend/requirements.txt` → numpy 2.2.6, pyarrow 20.0.0, shapely 2.1.1, tzdata 2025.2.
  - `.venv/Scripts/python.exe -B -m backend.app.modules.ingestion --input C:/Users/salah/Eclipsa-OEW/data/raw --output C:/Users/salah/Eclipsa-OEW/data/derived/m0_repro_b/clean`. Exit 0; raw hashes the same before and after.
- **Result:** 20/20 artifact hashes match B's manifest. The regenerated manifest.json and quality_report.json are byte-identical to B's.
- **Restore:** copied the 19 missing files into `Desktop/track2_earthwatch/data/clean/` with `cp -n` (no overwrite). Both locations are gitignored.
- **Created:**
  - `backend/app/modules/baseline/__init__.py`
  - `backend/app/modules/baseline/verify_m0.py`: read-only verifier, 81 checks
  - `backend/tests/test_m0_baseline.py`
  - `docs/stage1_m0_verification.json`
- **Modified:** `docs/stage1_m0_verification.md` (rewritten as the complete report), `IMPLEMENTATION_CHECKPOINT.md`, `TODO.md`.
- **Verification:**
  - `python -m app.modules.baseline.verify_m0` → 81/81 PASS
  - `pytest -q` → first run 19 passed, 1 failed: my test expected the wrong value (epoch 1795856247 is 08:57:27 UTC, not 06:57:27). Fixed the test. Rerun → **20 passed**.
- **Finding:** all 227 weather rows dropped as duplicate keys have Unix-epoch timestamps. This confirms the 1 h epoch limitation of B, documented and accepted.
- **Next:** wait for Stage 1 approval, then Stage 3.

## 2026-12-04 — Stage 1 approved; Stage 3 started
- The user approved Stage 1. Started Stage 3 (shared contracts and M8).

## 2026-12-04 — Stage 3: shared contracts and M8 (P4)
- **Created:**
  - `backend/app/core/`: `__init__`, `contracts.py`, `units.py`, `geo.py`
  - `backend/app/modules/baseline/loader.py`
  - `backend/app/modules/weather/`: `__init__`, `sampler.py`
  - `backend/app/modules/feasibility/`: `__init__`, `config.py`, `wind.py`, `battery.py`, `evaluator.py`, `preliminary.py`, `ranking.py`, `reachability.py`, `adverse.py`, `sampler_adapter.py`
  - `backend/app/api/`: `__init__`, `errors.py`, `state.py`, `feasibility.py`
  - `backend/app/main.py`
  - `backend/tests/m8_fixtures.py`, `test_m8_feasibility.py`, `test_m8_api.py`
  - `docs/modules/m8_feasibility.md`
- **Decisions:**
  - Status precedence: hard → unknown → budget.
  - `EXCEEDS_BUDGET_EVEN_AT_FULL_BATTERY` is a sound bound, so it counts as a hard violation.
  - A preliminary lower-bound pass returns UNKNOWN, never GO.
  - Gust check is not required by default (flagged instead).
  - Weather at a point is ESTIMATED; nearest grid at or before `as_of`, limits 3 h / 75 km.
  - Ranking is lexicographic with no weights.
  - Reachability uses a constant depot wind.
  - Adverse defaults to wind × 1.5.
- **Problems and fixes:**
  - Pydantic treated `REQUIRED_KINDS` as a field. Fixed with `ClassVar`.
  - Wh test: the 150 Wh capacity I chose still met the reserve (the route uses ~58 Wh). Fixed the test to use capacity = route energy.
  - Cleaned up a no-op loop in the route test.
- **Verification:** `pytest -q` → **69 passed**, twice. The only warning is Starlette's TestClient `httpx2` deprecation.
- **Baseline matrix** at as_of, with overrides available=true / battery=100 %: 7 of 30 depot–incident pairs pass the preliminary lower bound; the rest fail. Without overrides, nothing is GO.
- **Next:** wait for Stage 3 approval, then Stage 4 (M9).

## 2026-12-04 — Stage 3 approved; Stage 4 started
- The user approved Stage 3. The gust policy stays "flag, not block". Started Stage 4 (M9 coverage planning).

## 2026-12-04 — Stage 4: M9 coverage planning (P5)
- **Created:**
  - `backend/app/modules/coverage/`: `__init__`, `config.py`, `lines.py`, `planner.py`
  - `backend/app/api/coverage.py`
  - `backend/tests/test_m9_coverage.py`, `test_m9_api.py`
  - `docs/modules/m9_coverage.md`
- **Modified:**
  - `backend/app/core/contracts.py`: extended `CoverageCandidate` and `CoverageResult`
  - `backend/app/modules/weather/sampler.py`: added `cached_provider`
  - `backend/app/main.py`: mounted the coverage router
  - `IMPLEMENTATION_CHECKPOINT.md`, `TODO.md`
- **Decisions:**
  - Spacing ≤ 360 m. Lines extended by swath/2.
  - Semicircle turns. Nearest-first component order.
  - Coverage counts SURVEY strips only.
  - `full_coverage` requires uncovered area ≤ 1e-3 m².
  - Partial truncation only for budget-only failures (binary search over survey-piece prefixes).
  - Lexicographic ranking.
- **Problems and fixes:**
  - The test helper produced shapely `mapping()` tuples, which the Stage 2 validator rejects (`RING_TOO_SHORT`). I fixed the helper to emit JSON lists and did not change the validator.
  - The concave-polygon area check differed by 1.3e-9 relative, because the planner and the test use different AEQD origins. I set the tolerance to rel=1e-8.
- **Verification:** `pytest -q` → **101 passed**, twice. The only warning is the Starlette `httpx2` deprecation.
- **Baseline smoke matrix** (overrides available / 100 %): 12 of 30 pairs SIMULATION_FEASIBLE (5 full, 7 partial), each ≤ 0.14 s.
- **Next:** wait for Stage 4 approval, then Stage 5 (M10).

## 2026-12-04 — Stage 4 approved; Stage 5 started
- The user approved Stage 4. Started Stage 5 (M10 mission simulation).

## 2026-12-04 — Stage 5: M10 deterministic mission simulation (P5)
- **Created:**
  - `backend/app/modules/simulation/`: `__init__`, `config.py`, `track.py`, `engine.py`, `factory.py`
  - `backend/app/api/missions.py`
  - `backend/tests/test_m10_simulation.py`, `test_m10_api.py`
  - `docs/modules/m10_simulation.md`
- **Modified:**
  - `backend/app/core/contracts.py`: `Mission` extended; `StateTransition` added; `TelemetrySnapshot` extended additively
  - `backend/app/core/geo.py`: added `LocalMetric.to_metric_xy`
  - `backend/app/main.py`: mounted the missions router
  - `IMPLEMENTATION_CHECKPOINT.md`, `TODO.md`
- **Decisions:**
  - Constant M8 average ground speed per leg.
  - Position, battery, energy and coverage are pure functions of elapsed time; elapsed time after k steps is exactly k·dt_s.
  - Pause freezes the simulation clock.
  - Non-feasible missions are refused unless `allow_non_feasible` is set; then they end in SIMULATED_MISSION_FAILURE.
  - Replay reruns the command log.
  - Real-time `speed` paces wall time only.
  - WebSocket protocol: hello / telemetry / restart / end / error. Close codes 4404 / 4409 / 4400.
  - No confidence layer.
- **Problems and fixes:** the first real-time runner slept `tick_wall_s` per single step, so `speed=1` ran 20× too fast. Fixed by using a tick period of steps·dt/speed. A test now covers the pacing math.
- **Verification:** M10 tests 43/43 on the first run. Full `pytest -q` → **144 passed**, twice; the only warning is the Starlette `httpx2` deprecation.
- **Checks against M8 and M9:** final elapsed time = M8 total duration; end battery = M8 `end_battery_pct`; energy = M8 `remaining_wh`; covered area = M9 planned area (relative 1e-9).
- **Baseline B:** with overrides, 43.6 min missions run headless in about 0.03 s.
- **Next:** wait for Stage 5 approval, then Stage 6 (M11).

## 2026-12-04 — Stage 5 approved; Stage 6 started
- The user approved Stage 5. Started Stage 6 (M11 scenario injection and adaptive replanning).

## 2026-12-04 — Stage 6: M11 scenario injection and adaptive replanning (P6)
- **Created:**
  - `backend/app/modules/scenarios/`: `__init__`, `graph.py`, `events.py`, `inputs.py`, `outputs.py`, `replan.py`, `store.py`
  - `backend/app/api/scenarios.py`
  - `backend/tests/test_m11_scenarios.py`, `test_m11_api.py`
  - `docs/modules/m11_scenarios.md`
- **Modified (all additive):**
  - `feasibility/evaluator.py`: `start_point`, plus the hard code `ROUTE_NOT_STARTING_AT_START_POINT`
  - `coverage/planner.py`: `start_point`, `start_kind`
  - `simulation/engine.py`: `declare_failure`, `initial_covered`
  - `simulation/factory.py`: `rebind_planned`, `build_successor`
  - `core/contracts.py`: Mission `parent_mission_id`; ScenarioEvent, ScenarioRevision and ReplanningResult fields
  - `api/missions.py`: WebSocket forwards `revision` and `successor` notices
  - `main.py`, `IMPLEMENTATION_CHECKPOINT.md`, `TODO.md`
- **Decisions:**
  - Scenario inputs are an immutable SYNTHETIC layer; effective depots are copies.
  - Scenario wind is a layer over the grid lookup, with the age measured from the event.
  - Revision 0 = baseline inputs.
  - Recalculations are limited to (incident, depot) targets set at creation.
  - Prepare/publish uses compare-and-set, with STALE_REVISION / STALE_MISSION_STATE rejection.
  - Failures keep the previous revision.
  - Events must not precede the baseline `as_of` or the previous event.
  - Launch gate: the same route is re-evaluated, and scenario missions can't bypass it.
  - Availability and ground-battery events don't apply in flight.
  - Replanning options and ranking follow master prompt §14.5/§14.6; uncovered slivers under 1,000 m² are reported, not planned.
- **Problems and fixes:** two test expectations were wrong.
  - At 21 % battery there is still budget above the reserve, so the correct code is `RETURN_RESERVE_VIOLATED`. Added a real UNKNOWN-battery depot case.
  - A footprint shifted north still contained all flown coverage; the test now shifts it east.

  No production-code change was needed for either.
- **Verification:** `pytest -q` → **184 passed**, twice. M8, M9 and M10 tests passed unchanged after the additive edits (144/144 checked before the M11 tests were added).
- **Next:** wait for Stage 6 approval, then Stage 7 (integration).

## 2026-12-04 — Stage 6 approved; Stage 7 started
- The user approved Stage 6. Started Stage 7 (integration and final verification).

## 2026-12-04 — Stage 7 complete (awaiting final review)
- **Created:** `backend/tests/test_e2e_integration.py` (8 tests), `backend/scripts/export_openapi.py`, `docs/api/openapi.json`, `docs/api/endpoints.md`, `docs/FINAL_REPORT.md`.
- **Modified:** `backend/app/api/missions.py` docstring only (states that no persistence is implemented).
- **Problems and fixes (tests/tooling only):**
  - The preliminary-unknown assertion was too strict: preliminary results can be INFEASIBLE from hard codes. The assertion now checks that no preliminary result is GO.
  - The protected-file hash skipped subdirectories (15 files); switched to `rglob` (26 files).
  - The export script's docstring raised a SyntaxWarning on `\S`; it is now a raw string.
- **Verification:** `pytest -q` → **192 passed** (three runs, the last after the docstring edit); `verify_m0` → 81/81 PASS; `pip check` clean; staged `data/raw` unchanged; nothing committed.
- **Next:** the user's final review.

## 2026-12-04 — Stage 7 approved (final review)
- The user approved Stage 7. All stages 0–7 are complete and approved. Nothing committed; optional housekeeping (README, nested M0 test path, empty `backend/tools/`, commit) waits for the user's OK.

## 2026-12-04 — Post-review additions (P4–P6 gaps)
- **Request:** after checking the code against the P4–P6 requirement table, the user asked to implement the gaps that are pure backend work.
- **Created:** `app/api/weather.py`, `app/modules/weather/open_meteo.py`, `app/modules/scenarios/diff.py`, `app/modules/scenarios/persistence.py`; tests `test_speed_control.py` (2), `test_scenario_persistence_diff.py` (12), `test_open_meteo.py` (8); `docs/modules/weather_open_meteo.md`.
- **Modified (additive):**
  - `app/api/missions.py`: `/speed`, WebSocket `set_speed`, the runner reads its pacing each tick and wakes on a change, `weather_snapshot_id`;
  - `app/api/scenarios.py`: diff, export, save, saved, load, import; a successor keeps the parent's speed;
  - `app/api/feasibility.py`, `app/api/coverage.py`: `weather_snapshot_id`;
  - `app/modules/scenarios/store.py`: `export_scenario`, `import_scenario`, `origin`;
  - `app/main.py`: weather router;
  - docs (m10, m11, FINAL_REPORT §11), OpenAPI regenerated (41 paths).
- **Decisions:**
  - Speed is pacing only and is not in the command log or `config_version`.
  - A load replays the events and must reproduce every revision hash, or nothing is registered.
  - Mission state is not saved.
  - Open-Meteo data is classified FORECAST. Snapshots are frozen and content-addressed. Units are checked, never converted. Distances are measured to the model grid points.
  - The fetch uses the standard library (no new dependency) and happens only on an explicit request.
- **Problems and fixes (test expectations only):**
  - The gap age after two null hours is 2 h, not 3 h.
  - A passing preliminary check is UNKNOWN with `PRELIMINARY_PASS_FINAL_ROUTE_REQUIRED` by design.
- **Network:** one manual live Open-Meteo request (2 points, coordinates and dates only) confirmed the response format. Tests use no network.
- **Verification:** `pytest -q` → **214 passed** (two runs); `verify_m0` 81/81; `pip check` clean; raw inputs unchanged; `data/scenarios/` not written by tests; nothing committed.

## 2026-12-04 — Demo viewer
- **Request:** the user asked for an interface to see that the backend works, and chose a visual demo page outside the backend.
- **Created:**
  - `demo/static/{index.html, app.js, style.css}` (no external libraries);
  - `demo/serve_demo.py`: a wrapper that mounts `/demo/` and the unchanged API at `/`;
  - `demo/README.md`;
  - `.claude/launch.json`.
- **Backend:** `GET /api/v1/incidents` (read-only SYNTHETIC polygons). OpenAPI regenerated (42 paths).
- **Tests:**
  - the no-frontend scans in `test_e2e_integration.py` and `test_m8_feasibility.py` now skip exactly `<repo>/demo/` (user-approved scope change);
  - new `test_backend_does_not_depend_on_the_demo_viewer` and `test_incidents_endpoint_lists_the_synthetic_polygons`.
- **Problems and fixes:**
  - a quoting slip in the new test's string literal;
  - FastAPI's `_IncludedRouter` has no `.path`, so the test now checks `GET /demo/` returns 404 on the backend app;
  - the page's prompt dialog was replaced with the Scenario id field;
  - a horizontal overflow in the side panel.
- **Browser check:** plan, live flight (30.9 min, 100 %), live speed change, honest UNKNOWN without assumptions, Open-Meteo fetch and plan, scenario with in-flight replanning and a successor, diff, replay, save, server restart and load (4 revisions verified), and the second load refused.
  - The demo wrote `data/scenarios/DEMO-2.json` (gitignored).
- **Verification:** `pytest -q` → **216 passed** (two runs); `verify_m0` 81/81; `pip check` clean; raw inputs unchanged; nothing committed.

## 2026-12-04 — Real terrain and geofence obstacles
- **Request:** "more realistic examples with real obstacles". The user chose the real DEM, with geofences optional and off by default.
- **Created:**
  - `app/modules/terrain/{dem, obstacles}.py` and `app/api/terrain.py`;
  - `data/external/dem_kabylie_0p02.json`: real Copernicus GLO-90 through Open-Meteo, coordinates only, paced requests;
  - `data/synthetic/terrain_examples.json` (EX-T1..T7, EX-G1);
  - `tests/test_terrain_obstacles.py` (22 tests);
  - demo tab 3.
- **Edited (additive):**
  - feasibility `config`, `evaluator`, `preliminary`, `reachability`;
  - coverage `planner`;
  - `contracts.py` (new optional fields);
  - `simulation/engine.py` (altitude in telemetry).
- **Problems and fixes:**
  - DEM API 429/503: pacing and a coarser grid;
  - survey ends inside the clearance: the plan target now subtracts the clearance;
  - an enclosed valley: reachable-component filter;
  - zero-area keep-out touches: now need > 1 m²;
  - "100.0 %" shown with a gap: now "99.9+ %".
- **Verification:** 238 passed (two runs); M0 81/81.

## 2026-12-04 — Drone operations (RTB, launch windows, multi-sortie)
- **Request:** check the drone role (P4–P6, brief 04–06, `OEW.pdf` and `PROJECT_CONTEXT.md`) against the code and implement what is missing, without changing existing code.
- **Gap analysis:** M8–M11 already cover the brief. Missing:
  - a modeled return to base (abort only stopped);
  - alternative launch windows;
  - multi-sortie coverage memory.
- **Created:**
  - `app/modules/drone_ops/{__init__, rtb, windows, sorties}.py` and `app/api/drone_ops.py` (3 endpoints);
  - `tests/test_drone_ops.py` (9 tests);
  - `docs/modules/drone_ops.md` and `docs/modules/terrain_obstacles.md`.
- **Edited:**
  - `app/main.py` (router);
  - `evaluator.py`: terrain `config` added to the result's `obstacles` block (additive).
- **Problems and fixes:**
  - sorties hit a micro self-intersection after projecting back: lon/lat normalization;
  - INC-SYN-007 lines exceed one battery: sector fallback;
  - a full-coverage fraction of 0.99999999: 1.0 only within 1e-3 m².
  - A test expectation was corrected: INC-SYN-003 without overrides is INFEASIBLE (over budget even at full battery is hard), not UNKNOWN.
- **Verification:** `pytest -q` → **247 passed** (two runs); `verify_m0` 81/81; `pip check` clean; OpenAPI 52 paths; nothing committed.

## 2026-12-04 — Demo tab 4 "Drone ops"
- **Request:** "Yes, add them": demo buttons for the three drone-ops endpoints.
- **Edited:**
  - `demo/static/{index.html, app.js, style.css}`: tab 4 with return to base, a launch-window strip and table, and per-sortie map layers.
  - `badge()` also colours FULL_COVERAGE / GO_WINDOW_FOUND / RETURN_TO_BASE (green) and NO_MODELED_RETURN (red).
- **Backend fix (new drone-ops code only):** `sorties.py` gives each sortie's cumulative fraction the same rule as the total: 1.0 only within 1e-3 m², otherwise ≤ 0.999999. Before, the last row showed 99.9999 % next to a 100 % total. The test now checks that the last row is 1.0.
- **Browser check:** RTB accepted mid-survey (successor flew home, parent ABORTED); launch windows 4 GO then 3 UNKNOWN; INC-SYN-004 FULL_COVERAGE in 3 sorties.

## 2026-12-04 — Drone requirements audit against `track2_earthwatch.zip`
- **Request:** "recheck if all functionalities of the drone are implemented and work correctly and read carefully the file sent".
- **Zip:** 4 organizer files, byte-identical to `data/raw/` (same SHA-256 as baseline B's raw inputs). Extracted to the scratchpad only; nothing re-ingested and `data/raw/` untouched.
- **Created:**
  - `backend/tests/test_drone_requirements_audit.py`: 20 independent checks recomputed from the raw files (own parsing, pyproj/shapely), covering §3.4, M4 wind, M8, M9, M10 and M11;
  - `docs/drone_requirements_audit.md`.
- **Result:** every requirement PASS. No app code changed.
- **Verification:** `pytest -q` → **267 passed** (two runs); `verify_m0` 81/81; `pip check` clean; `data/raw/` unchanged (still staged as before); nothing committed.
- **Audit-test fixes** (the expected response shapes were wrong in the first draft): preliminary `overrides` is keyed by depot; replanning option names; `ranking_method` is per result.
- **Not built (documented):** multi-depot coverage memory. The depots are 381 km apart and the full-battery radius is about 23.8 km, so no fire is reachable from both.

## 2026-12-04 — CDC checklist, one by one, on `Eclipsa-OEW/data`
- **Request:** "did all functionalities in cdc are done, list them and check them all one by one; the data you should use are in Eclipsa-OEW\data".
- **Data:** the app was served from `data/derived/m0_repro_b/clean`, the baseline B copy inside `data/` (same manifest hash). `data/clean` (snapshot A) cannot be read by the app (other schema, no as_of). It is used as a cross-check: same depot profile, zones and wind values for the drone.
- **Created:**
  - `backend/scripts/drone_checklist.py`: 37 checks through the public API; read-only, writes only the report;
  - `docs/drone_checklist.md` (generated);
  - `docs/cdc_functionality_status.md`.
- **Result:** **36/37 PASS**. FAIL: the priority sector is not flown first. M9 ranks total coverage before priority coverage. On INC-SYN-004 with the sector in the part one battery cannot reach, it is covered 31.9 % although a feasible candidate covers it 100 %. Not fixed: changing the M9 ranking needs the user's approval.
- **Script fixes (not app bugs):**
  - deterministic missions need a restart once flown;
  - a WebSocket read waited for snapshots that 5 steps do not emit (one snapshot every ~10 sim seconds). The read is now bounded by the REST telemetry count.
- Briefs 01–03 (M1–M7) and M12 belong to other team members and are not in this repository.

## 2026-12-04 — Critical sector first (M9 ranking), approved by the user
- **Request:** "Yes, fix it": the checklist FAIL "priority sector not flown first when the battery is short".
- **Change:** `app/modules/coverage/planner.py` `rank_key` and `RANKING_METHOD` now order status, then **priority coverage** (only when a priority geometry is given), then total coverage, energy or duration, turns and ID. Without a priority geometry the term is a constant 0, so every earlier result is unchanged.
  - `model_version` was not bumped. Scenario outputs and saved scenarios contain no priority geometry, so their hashes do not change.
- **Docs:** `docs/modules/m9_coverage.md`, `IMPLEMENTATION_CHECKPOINT.md`, `docs/cdc_functionality_status.md`, `docs/drone_checklist.md` (regenerated).
- **Test:** `test_critical_sector_is_flown_first_when_the_battery_is_short` (audit file).
- **Result:** INC-SYN-004, with the sector in the part one battery cannot reach: priority coverage 31.9 % → **100 %**; total 87.0 % → 65.7 %, still reported partial.
- **Verification:** `pytest -q` → **268 passed** (two runs); `verify_m0` 81/81; `drone_checklist.py` → **37/37 PASS**; nothing committed.

## 2026-12-04 — Drone checklist on the data of GitHub branch `yanis`
- **Request:** "use the data given in yanis branch (github)".
- **Findings** (`git fetch` only, read-only; no checkout, no branch switch):
  - `origin/yanis` = `33c2c20`, the same commit as local `salah`. It holds the M0 code plus `Desktop/track2_earthwatch/data/clean/{manifest.json, quality_report.json}`; the data files are gitignored.
  - Its manifest is baseline B (`51f04a40…`), and the quality report is identical.
  - New team branch `origin/splpl` (P2/P3 merge, flattened layout): same manifest. Its raw files equal ours apart from line endings (LF vs the organizer's CRLF).
- **Change** (`backend/scripts/drone_checklist.py` only; no app code):
  - `--bundle yanis|data|PATH`, default `yanis` = `Desktop/track2_earthwatch/data/clean`;
  - new check: every data file is byte-identical to the manifest read from `origin/yanis` through `git show`.
- **Result:** **38/38 PASS** on the yanis data (20/20 files match its manifest). Report: `docs/drone_checklist.md`.

## 2026-12-04 — Read-only M8–M11 audit, then corrections G1, G3, G4 (approved)
- **Audit request:** a read-only audit of the existing drone backend against M8–M11. Nothing was modified during the audit. `pytest` 268 passed; a read-only in-flight replan probe on all 15 incidents (36 replans) had no failure. Verdict: IMPLEMENTED_BUT_NOT_FULLY_VERIFIED.
- **Approved:** "Apply G1, G3, G4". G2 (gust policy), G5 and G6 not applied.
- **G1, critical sector kept by replanning:**
  - `core/contracts.py` `Mission.priority_geometry` (optional, default None);
  - `simulation/factory.py` `build_simulation(..., priority_geometry=None)`: stored on the mission, added to the mission-id key only when given (ids without a sector are unchanged); successors inherit it through `model_copy`;
  - `api/missions.py` `create_mission` passes the request's `priority_geometry`;
  - `scenarios/replan.py` `replan`: clips the sector to the current target, reports `priority_coverage_fraction` per option, passes the part still to fly to the M9 re-plan (only if it validates), and ranks priority coverage before total coverage (`COMPARISON_METHOD` now 7 lines). Flags `PRIORITY_SECTOR_FIRST`, `PRIORITY_GEOMETRY_OUTSIDE_TARGET`, `PRIORITY_REMAINDER_NOT_PLANNABLE`.
  - Not changed: mission creation inside the scenarios API takes no priority geometry (as before).
- **G3, tests only:** `test_failed_coverage_replan_is_reported_and_never_selected`, `test_reduce_remaining_coverage_when_the_budget_allows_only_part` (test_m11_scenarios).
- **G4, bounded WebSocket queue** (`api/missions.py`): `SUBSCRIBER_QUEUE_MAX = 1024`, `_Subscriber.offer` drops and flags on overflow, the sender delivers what is queued, then sends `error SUBSCRIBER_TOO_SLOW` with `run` and `resume_since` and closes with 1013.
- **New tests (7):** the 2 above; `test_priority_sector_is_kept_and_flown_first_after_replanning` (sector 0 % → 100 %, total coverage 67.4 % → 64.9 %), `test_priority_sector_survives_into_the_successor_mission` (test_m11_scenarios); `test_subscriber_queue_is_bounded_and_overflow_drops_instead_of_blocking`, `test_slow_websocket_client_is_closed_with_resume_point_and_nothing_is_lost` (run 7 times, all pass), `test_create_mission_stores_the_priority_sector` (test_m10_api).
- **Finding while testing:** a sector deep inside the remaining area cannot be flown first when the budget is short, because M9 chooses among lawnmower plans (the test places the sector at the gap corner on the drone's side). Documented in `docs/modules/m11_scenarios.md`.
- **Docs:** `docs/modules/m11_scenarios.md`, `docs/modules/m10_simulation.md`, `docs/api/openapi.json` (regenerated, 52 paths), checkpoint, TODO, `docs/drone_checklist.md` (regenerated).
- **Verification:** `pytest -q` → **275 passed**; the OpenAPI test failed once before regeneration, as expected; `drone_checklist.py` → **38/38 PASS**. Nothing committed.

## 2026-12-04 — Post-merge review of origin/main into salah (merge in progress, not committed)
- **Request:** post-merge code review, integration and safe cleanup. No new `git merge`; no reset, clean, checkout or history rewrite.
- **Merge state:** origin/main (`eb2f3125`) merged into salah (`c1d0622`). All conflicts were already resolved; no conflict markers; the merge is a clean union (no file differs from both parents).
- **Corrections (working tree only):**
  - `PROJECT_CONTEXT.md` restored byte-identical from HEAD (main had deleted it; `OWE.md` is only the brief).
  - `.gitignore`: re-added drone local state (`data/derived/`, `data/quarantine/`, `data/scenarios/`, `.claude/`, `/Desktop/`).
  - `verify_m0.py`: M0 schemas loaded from `p2p3/ingestion/contracts.py` (fallback: legacy Desktop copy); warning when absent. `test_m0_baseline.py` now asserts the schema checks really run.
  - `drone_checklist.py`: default bundle `data/clean` (B now committed on main); compares the manifests of `origin/yanis` and `origin/main`; depot / zone / wind checks read B-format files from the other copy of B.
  - `test_e2e_integration.py`, `test_m8_feasibility.py`: the team `frontend/` (Next.js) is excluded from the "no frontend in the drone backend" checks; the demo-viewer assertion is narrowed to paths/imports.
  - `Makefile`: `test-drone` no longer skips `test_e2e_integration.py`. `README.md`: drone service, `make test-drone`, `backend/`, `demo/`, drone docs.
  - New P3 test `tests/test_alert_metrics_exact.py` (exact suppression / generation / acknowledgement counts and audit order).
- **Findings not fixed (need a decision):**
  - `data/clean` on disk is not byte-identical to B: 5 text files have CRLF (autocrlf; index content equals B) and 3 parquet files were rewritten by pyarrow 26 (same rows and schema). Proposed fix: restore bytes from `data/derived/m0_repro_b/clean` and add `data/clean/** -text` to `.gitattributes`.
  - `frontend/services/droneApi.ts` scenario calls send `{kind, payload}`; the drone API expects `event_type` (DEPOT_AVAILABILITY_CHANGE, BATTERY_STATE_CHANGE, WIND_VECTOR_CHANGE with `wind_speed_ms`). Replay: 422, 422, 404. Every other drone call works.
  - P3 score weights (`ScoreWeights`) and thresholds are teammate-chosen; no specification source. Darija note on the route/priority sector recorded as an unresolved requirement.
  - Parallel weather / terrain / geo / API code in `p2p3` and `backend/app` kept: two services with different purposes (ports 8000 / 8001). Nothing deleted.
- **Verification:** drone suite **274 passed, 1 failed** (`test_m0_baseline`: the data byte mismatches above); P2/P3 suite **32 passed, 1 skipped**; checklist **37/38** on `data/clean`, **38/38** on `data/derived/m0_repro_b/clean`. Nothing committed.

## 2026-12-04 — data/clean restored to exact baseline B (approved: "Yes, restore B")
- Copied 9 files from `data/derived/m0_repro_b/clean` (the byte-identical B reproduction) into `data/clean`: depots.json, event_geometries.geojson, zones.geojson, 3 quarantine jsonl (line endings only), and detections / events / weather.parquet.
- The 3 parquet files committed on origin/main were written by pyarrow 26 and did not match their own manifest; the merge now stages the B bytes. The text files' git content was already B (only the working copy had CRLF).
- `.gitattributes`: `data/clean/** -text` added before the existing manifest / quality_report rules, so checkouts keep B's bytes.
- No M0 rerun; `data/raw` untouched. All 20 files on disk and staged equal B.
- **Verification:** drone suite **275 passed**; P2/P3 suite **32 passed, 1 skipped**; `verify_m0.py` **81 PASS**; checklist **38/38** on `data/clean`. Merge still not committed.

## 2026-12-04 — Frontend ↔ P2/P3 API replay (read-only check, no code change)
- Replayed every request `frontend/services/api.ts` builds (seed, dashboard load, new incident per fuel option, snapshots, acknowledge / resolve, thresholds PATCH) against `p2p3.api.create_app` in process, on a temporary SQLite database, with the real frontend seed data (`frontend/data/mockAlgeriaData.ts`) and external URLs pointed at a dead local port.
- All requests accepted (201 / 200); response fields match the frontend types for incidents, zones, alerts, config, projections and threats.
- **Mismatch:** `/api/v1/alerts/metrics` returns `total_generated_alerts`, `total_suppressed_repetitions`, … ; the Settings view reads `total_alerts`, `active_alerts`, `acknowledged_alerts`, `critical_alerts`, `suppressed_count` (passed through unmapped) → those numbers stay empty.
- **Timeout:** the frontend aborts every call after 8 s (`fetchJsonWithTimeout`); `POST /api/v1/simulations` took 5.9–22.3 s here (3 of 7 runs over 8 s).
- Offline, the live weather / terrain endpoints return 500 (unhandled `WeatherUnavailable`); with internet they call Open-Meteo (not verified live; the live test is skipped without `RUN_REAL_API_TESTS=1`).

## 2026-12-04 — Frontend integration fixes (approved: "Fix all three"; frontend service files only, no backend change)
- `frontend/services/droneApi.ts` `createScenarioAndInjectWind`: events now use the drone API contract (`event_type` DEPOT_AVAILABILITY_CHANGE, BATTERY_STATE_CHANGE, WIND_VECTOR_CHANGE; `provenance` cockpit_operator_input, `data_classification` SYNTHETIC). Wind is sent as `wind_speed_ms` = km/h ÷ 3.6 and `wind_from_deg` normalized to [0, 360). The unused `DroneScenarioDiff` type now matches the real diff response.
- `frontend/services/api.ts`: `RawBackendAlertMetrics` (the P3 names) and `toAlertMetricsSummary`: total ← total_generated_alerts, active ← alerts with lifecycle ACTIVE, acknowledged ← total_acknowledged_alerts, critical ← total_unresolved_critical_alerts, suppressed ← total_suppressed_repetitions. The Settings view is unchanged.
- `frontend/services/api.ts`: `SIMULATION_TIMEOUT_MS = 60_000` for the three `POST /api/v1/simulations` calls (other calls keep 8 s).
- **Verification** (no dependency installed): the real `api.ts` / `droneApi.ts` run with Node 22 `--experimental-strip-types` (a resolve hook maps `@/` and stubs `clsx` / `tailwind-merge`) against the P2/P3 API (port 8100, temporary database, external URLs disabled) and the drone API (port 8101). Original code: 6 FAIL (seed 3/4 simulations, Settings counters, wind events rejected). Fixed code: **14/14 PASS** (4/4 simulations, a 13.1 s run included; counters equal the backend's; two wind changes give revisions cockpit-live:3 and :4 with 8.33 m/s and 15 m/s from 0°).
- Not verified: TypeScript type-check and the UI (no `node_modules`), the Next.js rewrite proxy's own time limit. Nothing committed.

## 2026-12-04 — demo/static/app.js header restored (approved: "Restore the lines")
- The two header comment lines of `demo/static/app.js` (the viewer talks only to the backend's public API; everything shown is offline simulation) had been deleted in the working copy at 17:03, not by this session. Put back from the staged version, byte for byte, with the file's CRLF line endings; the rest of the file was not touched.
- **Verification:** `git status` and `git diff` no longer list the file (the working copy equals the staged version). Nothing committed.

## 2026-12-04 — M22 predictive medical response access (master implementation prompt; backend only)
- **Request:** implement M22 in the drone backend: estimate whether hospitals, staging points and road routes may stay accessible while a simulated ambulance travels, reusing the existing P2 fire-spread engine and M11 scenarios. Advisory, offline simulation only: no dispatch endpoint, no frontend, no real ambulance command.
- **Phase 0 findings:** P2 `PropagationEngine` (`p2p3/propagation.py`) and its run / projection tables are reused unchanged (loaded by file location, own SQLite file); P3's exposure-timing method is mirrored for roads, hospitals and staging points; the repository had no hospital, road or routing component, so new providers and a SYNTHETIC demo world were added. Design and as-built notes: `docs/M22-MEDICAL-RESPONSE.md`.
- **New code:**
  - `backend/app/modules/medical/` (17 modules): config, contracts, p2_bridge, forecast, roads, road_fire_exposure_analyzer, hospitals, discovery, fire_access_point_generator, routing (local graph + OSRM adapter), route_validation, ranking, assessment, store, service, scenario_link, synthetic.
  - `backend/app/api/medical_response.py`: 11 operations (assessments, revisions, routes, road exposure, replan, replay, forecasts, datasets, incident hospitals). No dispatch endpoint.
  - `backend/app/modules/scenarios/extensions.py`: per-store consumer hooks (only the API's scenario store gets the M22 consumer).
  - `backend/scripts/m22_demo.py`: SYNTHETIC jury demo, scenarios A / B / C, 13 checks, `--out DIR` for the JSON revisions.
- **Changed existing code (additive):**
  - `app/main.py`: registers the M22 router.
  - `scenarios/events.py`: 7 SYNTHETIC event types (ROAD_CLOSURE, ROAD_REOPENING, HOSPITAL_OPERATIONAL_STATUS_CHANGE, HOSPITAL_CAPACITY_STATUS_CHANGE, ROUTING_PROVIDER_STATUS_CHANGE, FIRE_FORECAST_REVISION, FIRE_SPREAD_RATE_CHANGE), validated against the ids M22 knows.
  - `scenarios/inputs.py`: 5 M22 layers; `hash_dump` leaves them out of revision hashes while empty, so scenarios saved before M22 keep their hashes.
  - `scenarios/graph.py`: M22 node and its inputs; WIND and INCIDENT_FOOTPRINT reach M22 through `EXTENSION_CONSUMERS`, kept out of `EDGES` so existing hashes do not change. `scenarios/diff.py`: M22 layers in revision diffs.
  - `scenarios/store.py`: consumers are notified after a live injection (never replay or import); a consumer failure is reported and never undoes the published revision. `api/scenarios.py`: the API store attaches the registered hooks; `InjectResponse` gains the optional `consumers` field.
  - `docs/api/openapi.json`, `docs/api/endpoints.md` regenerated: 52 → 62 paths, 55 → 66 operations, 68 → 98 schemas; the only change to an existing schema is the optional `InjectResponse.consumers`.
- **Tests (81 new):** test_m22_forecast (10), test_m22_roads_exposure (10), test_m22_hospitals (7), test_m22_routing (19), test_m22_staging_ranking (17), test_m22_api (18), with `tests/m22_fixtures.py`. `tests/fixtures/m11_scenario_saved_before_m22.json` is a copy of a pre-M22 SYNTHETIC scenario export and proves such files still import with matching hashes. OSRM is mocked; P2 runs go to a temporary database.
- **Fixed while testing:** route times rounded up to whole seconds (arrival = last segment exit); request validators raise `PydanticCustomError` (a plain `ValueError` made the shared 422 handler fail with a 500; the shared handler was not changed); endpoints that cannot be snapped to a road are UNKNOWN, not BLOCKED; transport status is assessed per pickup point.
- **Lint / type checks:** Type checks and linting could not be run: no Python type checker or linter is installed (none was installed, per the no-new-dependency rule). Instead, a standard-library check compiled all 39 new and modified Python files and listed unused imports: 5 in M22 files were removed (tests rerun afterwards); 1 that existed before M22 (`keys` in `scenarios/store.py`) was left unchanged.
- **Verification:** drone suite `356 passed, 1 warning in 61.95s (0:01:01)` (275 existing + 81 M22); P2/P3 suite `32 passed, 1 skipped, 1 warning, 5 subtests passed in 67.40s (0:01:07)` (the skip is the live external-API test); `m22_demo.py` **13/13 checks**, exit 0. No dependency installed, no dataset or M0 output modified, `data/raw` untouched. Nothing committed.
