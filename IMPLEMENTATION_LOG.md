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

## 2026-12-04 — TODO.md replaced by the master audit checklist (user request; no code change)
- **Request:** the user pasted the "OEW Master Audit & Full Integration Prompt" (sections 1–12; the paste ends inside section 12) and asked for it in `TODO.md`, deleting the existing list.
- **`TODO.md` now holds:** section 0, the starting point checked on HEAD `3b5c47d8`; then read everything first, the functionality inventory (the prompt's 10 classifications), the data traceability matrix, reviews A–F (M0, P3 alerting, P4 feasibility, P5 coverage and telemetry, P6 / M11 scenarios, M22) and G (in the repository but not in the prompt: ThermoSense classification, camera streaming, drone ops, terrain and weather snapshots, the cockpit's browser-side spread model, the unmounted dashboard), field-level verification, website integration, map layers, data status, API completeness, tests, way of working.
- **Kept from the old list:** P3 score weights (no specification source), gust policy G2, the P2/P3 weather / terrain 500 when Open-Meteo is unreachable, real road and hospital data and OSRM for M22. **Dropped:** G5, G6, the user reviews (additions, demo, M22), the M1–M3 note (now the ThermoSense check in G), housekeeping (README run steps, nested M0 e2e path, empty `backend/tools/`), the Darija note, the Next proxy time-limit and live Open-Meteo checks, the M22 journal reload, committing M22 (done: `4c2f393e`). Old list: `git show 4c2f393e:TODO.md`.
- **Checked for section 0 (read-only):** live routes and unmounted components; the cockpit's built-in Kabylie dataset and browser-side spread model; the hardcoded "before" snapshot (`OewCockpit.tsx:1873-1881`); the GO / NO GO button (`DroneMissionSidebar.tsx:186-187`); the operations the website calls, matched by method against the live OpenAPI: drone API 18 of 66 plus the telemetry WebSocket, P2/P3 2 of 36 plus the camera WebSocket.
- No code changed, no tests run; the audit has not started. Nothing committed.

## 2026-12-04 — Audit section 1: documents read and inventories (read-only; user: "Start section 1")
- **Output:** `docs/audit/01-inventory.md`: the documents read (teammate documents and configuration in full; the drone-side documents written in earlier sessions by headings), 13 referenced-but-missing items, 6 flagged conflicts, the backend inventory by the prompt's categories, the API inventory (live OpenAPI of both services matched by method and path against the frontend clients), the storage inventory and the website inventory (routes, import graph, clients, state, data sources, map layers, panels, states).
- **Main facts:** the website calls 18 of 66 drone operations and 2 of 36 P2/P3 operations; the other P2/P3 client (`services/api.ts`, 18 operations) is unreachable. 22 frontend files are reachable from the routes, 36 code files are not. The live cockpit takes its incidents, detections, weather, zones, perimeter and FRP series from `data/mockAlgeriaData.ts` and constants, and its spread contours from a browser model. `var/p2p3.sqlite3` holds 4 zones and no incidents, simulations or alerts. ThermoSense outputs are committed under `data/ml/` but no service reads them. Map layer 4 is labelled "scanned" but shows the planned coverage.
- **Flagged for the user:** M22 website work conflicts with the earlier M22 "no frontend" rule (`TODO.md` §6). Stale teammate documents are listed, not changed.
- `TODO.md` section 1 ticked; section 0 pointers added. No code, data or configuration changed; no tests run. Nothing committed.

## 2026-12-05 — Audit section 2: functionality inventory (read-only; user: "Start section 2")
- **Output:** `docs/audit/02-functionality-inventory.md`. It lists 64 functionalities: A–F as in the prompt, and G for what the repository holds beyond the prompt's list.
  - Each row has: purpose; inputs → processing → outputs; module and data models; endpoints; expected website location; backend, website and display state; the tests that cover it; and one of the 10 classifications.
  - Every cited value, endpoint, line number and test mapping was checked against the code.
  - The prompt does not define the classifications, so the file states how it reads `BROKEN_INTEGRATION` and `FRONTEND_DISPLAY_MISSING`.
- **Counts:** 6 `IMPLEMENTED_AND_INTEGRATED`, 32 `IMPLEMENTED_BUT_NOT_INTEGRATED`, 3 `PARTIALLY_IMPLEMENTED`, 8 `API_MISSING`, 1 `DATA_MISSING`, 4 `FRONTEND_DISPLAY_MISSING`, 5 `BROKEN_INTEGRATION`, 3 `NOT_IMPLEMENTED`, 0 `UNKNOWN`, 2 `BLOCKED_BY_EXTERNAL_DEPENDENCY`.
- **Test baseline on the merged tree (run, exact):**
  - Drone: `2 failed, 354 passed, 1 warning in 50.16s`. Both failures are the no-frontend guards, which find 11 ThermoSense notebook files under `data/ml/recovery/`.
  - Root: `1 warning, 7 errors in 2.92s`; collection stopped and no test ran. With `--continue-on-collection-errors`: `34 passed, 1 skipped, 1 warning, 7 errors, 5 subtests passed in 56.81s`. The 7 errors are ThermoSense test files importing the moved `backend.app.modules.classification` and the missing `backend.tools.export_thermal_features`.
  - Frontend: `npm run lint` and `tsc --noEmit` both exit 0.
- **Found:**
  - The decision button reads "GO (simulé)" when there is no backend decision (`OewCockpit.tsx:882-885`).
  - Coverage 96 % and battery 24 % are shown when there is no plan.
  - The default incident is planned over a constant perimeter.
  - Launch windows and the wind scenario always use `INC-SYN-001`.
  - The cockpit's place alerts are made in the browser.
  - The only live P2/P3 call (`POST /threats/INC-SYN-001/assess`) always gets a 404, and its reply is ignored.
  - Several P2/P3 endpoints are called only by the skipped live test.
- **Correction to section 1:** that P2/P3 call was missed, because the matcher read only the API client files. The live site uses 3 of the 36 P2/P3 operations, not 2. `docs/audit/01-inventory.md` and `TODO.md` §0 are corrected; the section 1 entry above is left as written.
- **Flagged for the user:**
  - the guard tests vs the ThermoSense notebook files;
  - the ThermoSense tests' imports and uninstalled libraries;
  - the M22 "no frontend" rule (unchanged).
- **`TODO.md`:** section 2 and the §10 baseline ticked; new items in §4B, §4C, §4D, §4G and §10. No code, data or configuration changed. Nothing committed.

## 2026-12-05 — Audit section 3: data traceability matrix (read-only; user: "Start section 3")
- **Output:** `docs/audit/03-traceability-matrix.md`.
  - The seven chains through which the live cockpit receives backend data.
  - 75 fields: the prompt's "website must show" lists A–F, plus the P1 and P2 fields those depend on. Each is traced source → … → display with file and line references, units, time, provenance and missing-value handling, and the layer of its real cause.
- **Results:**
  - 7 Complete;
  - 14 Fix display;
  - 12 Fix mapping;
  - 6 Fix input;
  - 18 Fix fetching (13 of them M22);
  - 7 Fix API;
  - 9 Fix backend;
  - 2 Investigate.
- **Found:**
  - The backend plans with the dataset's wind and time (2026-12-01T23:00Z) and with an assumed full, available drone (the cockpit's defaults). The screen shows the operator's wind and a browser clock.
  - `planCoverage` labels the end-of-mission battery as a margin and the time margin as remaining time. It drops the weather flags, the gust constraints and the inputs used.
  - `LaunchWindowRow` uses three field names the backend never sends.
  - Four mission states never reach the screen.
  - P3's real gap is upstream: nothing creates incidents.
  - M22's API already serves every listed field.
  - The Intel panel's "FWI" is a browser formula with invented weights.
  - The 6 mock incidents are marked `provenance: "OBSERVED"`.
  - Two place alerts start as already sent.
- **`TODO.md`:** section 3 ticked; new items in §4C (which wind and time the decision uses), §4G (FWI), §5 (client mapping), §6 (invented values, polling) and §9 (suppression records). No code, data or configuration changed. Nothing committed.

## 2026-12-05 — Audit section 4, review A: M0 data on the website (user: "Start section 4")
- **Output:** `docs/audit/04-reviews.md` §A. It covers requirements, what the backend holds, what the website showed, the real cause per field, the changes, tests, the live check, the status and leads.
- **Backend (drone API):**
  - `modules/baseline/loader.py` gives read-only access to baseline B: detections, detail by id, EONET events with geometry, quality report, quarantine records and counts, and an artifact hash check.
  - The new `api/baseline.py` adds 6 GET endpoints under `/api/v1/baseline`: status, quality, quarantine, detections (bbox, time, paging, newest first, `total`), detection detail with the raw row, and events.
  - Unknown values stay null.
  - `docs/api/openapi.json` and `endpoints.md` were regenerated with `backend/scripts/export_openapi.py`; the diff only adds the 6 routes.
  - New `tests/test_baseline_api.py`: 19 tests.
- **Frontend:** `DEFAULT_HOTSPOTS` is removed.
  - The map shows the 300 newest M0 detections around the default view. Unknown FRP is drawn grey, the tooltip shows confidence, satellite, quality flags, source and row, and the legend gives "300 plus récentes sur 4203 (base M0)".
  - The Intel detection card shows the 6 newest within ±0.1° of the active place. It gives the source, revision, integrity check, `as_of`, counts, the total and the lag to `as_of`, with loading, error, offline and empty states.
  - Hotspots injected by the operator are labelled synthetic. Offline, nothing is invented.
  - Files: `services/droneApi.ts`, `OewCockpit.tsx`, `CockpitMapCanvas.tsx`, `CockpitIntelDesktop.tsx`, `lib/i18n.ts`.
- **Tests (run):**
  - `test_baseline_api.py`: 19 passed.
  - Drone suite: `2 failed, 373 passed, 1 warning in 52.51s`. The 2 are the known ThermoSense guard failures.
  - The first run gave `3 failed, 372 passed`: `test_openapi_documents_every_route` failed until the OpenAPI docs were regenerated.
  - Frontend `tsc --noEmit` and lint exit 0.
- **Website check (run):**
  - The drone API was restarted with the new code.
  - `/cockpit` loads the status, the map's 300 detections (8 with unknown FRP drawn grey) and the place's 6, with the texts described in the review.
  - With the drone API stopped, no detection is drawn and the screen says the data is unavailable. The API was restarted after the check.
- **Status:**
  - A3 detections: `API_MISSING` → `IMPLEMENTED_AND_INTEGRATED`.
  - A1 bundle: `API_MISSING` → `FRONTEND_DISPLAY_MISSING` (details through the API only).
  - A4 EONET: → `IMPLEMENTED_BUT_NOT_INTEGRATED` (map layer in section 7).
  - Weather (A.5, A.7) moved to C (decision C.6); zones (A.8) moved to B.
- **Found:**
  - No M0 detection lies inside the cockpit's constant perimeter.
  - No control opens the hotspot, wind or diff windows.
  - The Intel place cards' `extraNote` and `areaLabel` are never rendered.
- **`IMPLEMENTATION_CHECKPOINT.md`:** the baseline table named the nested folder used on 2026-12-04 (`Desktop/track2_earthwatch/data/clean`), which no longer exists. It now names `data/clean`, where the drone API loads B (manifest SHA-256 `51f04a40…c608`; 20 artifacts checked).
- **`TODO.md`:** new items in §4A–§4E, §6, §7 and §10. Nothing committed.

## 2026-12-05 — Audit section 4, review B: P3 incident alerting

Full write-up: `docs/audit/04-reviews.md` part B. The user left the design choices to me ("chosse what u find suatable", "u choose", "u chose read the cdc"). Following the CDC and M7:
- P3 incidents come from the P1 operational footprints, labelled as estimates.
- Threatened zones come from P2 spread and threats.
- The cockpit shows P3's dashboard alerts only.

- **Root cause:** nothing created P3 incidents, so alerts, spread and threats were empty. The cockpit made its own "sent" place alerts from a browser estimate on a constant perimeter. They posted to a P3 incident that does not exist (`INC-SYN-001`).
- **Backend (P2/P3):**
  - New `p2p3/incident_import.py`. For each `VEGETATION_FIRE_CANDIDATE` footprint it:
    - creates an OBSERVED incident labelled "not a verified burn perimeter";
    - picks the nearest weather grid point within 75 km, with its latest record not after the observation and at most 3 h old (SYNTHETIC);
    - runs P2 spread and threats (a zone counts on an IMPACT in any scenario; overlap gives ETI 0), or uses overlaps only when no weather is usable;
    - gives P3 one snapshot (`frp_mw` null; the window's FRP statistics in the measurements).
  - The import is idempotent and completes an interrupted import.
  - `p2p3/cli.py`: background import at `serve`, and a new `import-incidents` command.
  - `p2p3/alerts.py`: `suppressed_repetitions` and `last_suppressed_at` per alert (fields only added).
  - `docs/P2-P3-API-REFERENCE.md` updated.
  - New `tests/test_incident_import.py`: 6 tests.
- **Frontend:**
  - New `services/p3Api.ts`.
  - `OewCockpit.tsx` reads P3 every 30 s and toasts only new alerts. It uses the drone API's geofences when P2/P3 is down, and acknowledges as "Opérateur cockpit".
  - The place alerts, signal history, resend buttons and `INC-SYN-001/assess` posts are removed.
  - The Menaces table uses the organizer zones and is labelled as a browser estimate. The FRP chart and "Preuves" come from M0 (detections inside the displayed perimeter, EONET events in its box).
  - `CockpitIntelDesktop.tsx`: "Zones protégées" and "Alertes P3" cards (metrics, severity, score parts, explanation, sources, history, acknowledgement).
  - `CockpitMapCanvas.tsx`: P3 footprint layer, and zone tooltips with organizer criticality and P2/P3 status. The "Notifié / Signaler" strip is removed.
  - `lib/i18n.ts`: legends. `lib/utils.ts`: `pointInRing`. `services/droneApi.ts`: `listGeofences`, `listBaselineEvents`.
- **Tests (run):**
  - `test_incident_import.py`: 6 passed.
  - Root suite: `40 passed, 1 skipped, 1 warning, 7 errors in 28.24s`. The 7 are the same ThermoSense collection errors.
  - Drone suite: `2 failed, 373 passed, 1 warning in 54.92s`. The 2 are the same guard failures.
  - Frontend `tsc --noEmit` and lint exit 0.
- **Website check (run):**
  - P2/P3 was restarted and imported CLUSTER-0001, -0007 and -0008, giving 7 alerts: NEW ×3, and ZONE_THREATENED for GF-01, GF-02, GF-03 (ETI 0) and GF-04 (pessimistic, 4 h 40).
  - `/cockpit` shows the footprints, zone statuses, the 2 cards, details and history.
  - One alert (CLUSTER-0008 NEW, INFO) was acknowledged from the cockpit. This stays in the local P3 store.
  - With P2/P3 stopped, both cards say offline and the zones come from M0. After the restart the import logged "0 imported, 3 already in P3", and the page recovered without a reload.
  - After the check, the alert-count plurals were fixed ("1 acquittée").
- **Decision needed:** a CRITICAL zone already overlapped scores 40 (VIGILANCE). On a first observation the score is at most 55, so CRITICAL cannot be reached. Keep it, or derive severity from the zone criticality.
- **Also open:**
  - missing factors are not flagged (M7);
  - the dedup key has no scenario (M7, section E);
  - incident ids are not stable across ThermoSense runs (G6);
  - the incident selector is still constant (D).
- **`TODO.md`:** §4B checked, with new items in §4B, §4D and §4G. `IMPLEMENTATION_CHECKPOINT.md`: next task is review C. Nothing committed.

## 2026-12-05 — Audit section 4, review C: P4 UAV mission feasibility

- **Request:** "Start review C". Output: part C of `docs/audit/04-reviews.md`.
- **Decision C.6 (mine, per the CDC; the user had delegated it).** The decision uses and shows the M0 weather at the M0 time (2026-12-01T23:00Z). The operator's wind feeds only the browser spread model; sending it into the decision is section E. Reversible.
- **Causes found:**
  - the cockpit sent an assumed available depot and a 100 % battery as operator input, so the backend returned GO; the depot file has both unknown (C.3);
  - the browser made its own decision: NO GO above 42 km/h of operator wind, GO with no plan, and UNDETERMINED shown as NO GO (C.10);
  - the battery at landing was labelled as a margin, with a 24 % fallback, and a margin of 0 was hidden (C.4, C.5);
  - the wind and time used were not shown (C.6, C.14);
  - status, gusts, durations, reasons, inputs and weather freshness were dropped by the mapping (C.7–C.9, C.11–C.13);
  - launch windows read field names the backend never sends and always used `INC-SYN-001` (C.15);
  - the offline depot copy had invented values (C.1).
- **Changes (frontend only; backend unchanged):**
  - `services/droneApi.ts`: the full feasibility view, overrides sent only when set and labelled SYNTHETIC, the backend's launch-window fields, `sampleWeather`, and French labels.
  - `OewCockpit.tsx`: availability and battery start null. The first plan sends only the depot. The decision's wind comes from `/weather/sample`. No browser decision. The start button does not start without a GO. Launch windows use the displayed perimeter.
  - `DroneMissionSidebar.tsx`: the "Faisabilité P4" block.
  - `CockpitModals.tsx`: unknown or simulated inputs, the profile, `FeasibilityDetails`, and the launch-window grid.
  - `CockpitIntelDesktop.tsx` and `CockpitMapCanvas.tsx`: labels, and unknown values shown as unknown.
- **Tests (run):**
  - Drone suite: `2 failed, 373 passed, 1 warning in 155.75s`. The 2 are the known no-frontend guards.
  - Frontend `tsc --noEmit` and lint exit 0.
- **Website check (run):**
  - Default: NON DÉTERMINÉ with its reasons. The wind used reads "33 km/h du ONO (283°) • WIND-45 à 38.3 km • 2026-12-01 23:00 UTC". The battery reads "—". The start button refused with a toast. The details window was complete.
  - With simulated inputs (available, 100 %): GO (simulé), 31 % at landing, margin 6 min.
  - Launch windows: 23:00–02:00Z GO, 03:00–05:00Z ND (stale weather).
  - Mission MSN-ac1ce5945c94e666 started, with the battery from telemetry.
  - Drone API stopped: "Décision indisponible", "API drone hors ligne : pas de décision P4", and the depot tooltips from the local copy. The drone API was restarted afterwards.
- **Left open:**
  - the operator wind into the decision (E);
  - the unreachable wind window's false text (E);
  - the sidebar constants and the offline browser flight (D);
  - preliminary, compare, reachability, adverse and Open-Meteo not on the website.
- **Updated:** `TODO.md` §4C checked, with new items in §4D and §4E. `IMPLEMENTATION_CHECKPOINT.md`: the next task is review D. Nothing committed.

## 2026-12-05 — Resumed at 52be67ad

- Verified branch salah and a clean initial tree. Reviews A–C are in history. Their earlier uncommitted status describes the previous checkout.
- D: removed the browser-generated survey route, moving position and elapsed flight clock. Start and pause wait for a successful API command. The sidebar shows segment, time, revision, remaining area, measured-in-simulation speed and AMSL altitude. The map fetches the mission coverage geometry and preserves polygon holes. Plan metrics preserve missing values.
- A: connected the Intel detection card to the existing quality and quarantine endpoints, with collection selection and ten records per page.
- B: read OWE.md (mission and alert deduplication), PROJECT_CONTEXT.md M7 and docs/P2-P3-ALERT-ENGINE.md. Retained the configurable thresholds under delegated authority. A new zone triggers an independent immediate alert. Its criticality remains a score input; the CDC prescribes no severity floor.
- Verification: 97 tests passed across test_m9_coverage, test_m9_api, test_m10_simulation, test_m10_api and test_baseline_api (two dependency warnings). Four P3 alert/metrics tests passed. TypeScript and ESLint passed. A React server-render check exercised missing telemetry and a paused zero-speed, zero-altitude snapshot. Browser verification remains open.

### M0 website verification and M7 follow-up

- The checkout-specific API ran on port 8016 and the frontend used its existing proxy on port 3016. Edge opened the real cockpit, expanded the M0 report, selected weather duplicates and advanced from records 1–10 to 11–20 of 227. The browser showed the source filename, rejected duplicate row and retained row. The EONET layer rendered seven map paths from the organizer dataset.
- The no-telemetry cockpit showed unknown position, elapsed time, speed and altitude. Flight command and replay sequences still need a full browser run.
- P3 now records missing score inputs in triggering measurements, including the zone id for unknown exposure. Repetitions retain the assessment's flags with its score. A zero-minute ETI now remains the earliest when several forecasts concern the same zone. Alert details show the missing inputs when recorded.
- Eleven incident-import, alert and metrics tests passed with two dependency warnings. The regression distinguishes unknown population from known zero across two zones and a repeated assessment. No score thresholds changed.

## 2026-12-05 — Review D verification

- The cockpit uses P1 footprints from P3 and registered synthetic polygons from the drone API. KAB-0412 is an explicit synthetic demo. FIRMS evidence uses the selected geometry, including multipart footprints and holes. The plan uses selected depot inputs and ignores requests superseded by selection changes. Coverage details include orientation, lane count, spacing, swath, area and gaps.
- In Edge the P1 Polygon was sent inline and the synthetic MultiPolygon INC-SYN-006 rendered both parts. An intentionally delayed response for INC-SYN-002 was discarded. A simulated INC-SYN-001 mission reached SURVEY and 53% flown coverage, paused with 140.06 ha remaining, replayed 69 equivalent snapshots, resumed and reset to PLANNED. HTTP fallback now reads the latest snapshot and accepts only increasing run and sequence numbers for the same mission.

## 2026-12-05 — Review E, backend scenario target and full-plan prerequisite

- Resumed from clean `57e3ea15` after reconciling the checklist, checkpoint, log and working tree. Review E is the checkpoint's first actionable incomplete task; earlier unchecked documentation and dependency items remain decision-gated.
- M11 scenario targets can now carry a validated inline Polygon/MultiPolygon with explicit `OBSERVED`, `ESTIMATED` or `SYNTHETIC` classification and provenance. It lives only in revision 0's scenario input layer; the baseline incident registry stays unchanged.
- Scenario export/import/replay preserve the supplied target and its traceability. Footprint-change events can address the target id in later revisions.
- Added `POST /api/v1/scenarios/{id}/coverage-plan`, returning the full M9 plan under the scenario's current input revision. `expected_revision_id` gives a 409 `STALE_REVISION` instead of silently planning against a newer revision.
- Added three API/persistence regressions covering a P1-style target, full revised plan, scenario mission, stale plan rejection, replay, export/import and baseline isolation: **3 passed**.
- Focused M11 run: **58 passed, 1 failed**. The failure is an existing priority-sector test whose generated corner intersection has zero area in this fresh Python 3.14.4 environment; the new production path does not enter that code, and the three new tests pass. This remains unverified rather than being hidden or marked complete.
- Restored locked frontend dependencies and a workspace-local backend environment so subsequent type, build and regression checks can actually run. No project dependency manifest changed.

## 2026-12-05 — Review E, P3 scenario-aware alert isolation

- Added an explicit `scenario_id` (default `baseline`) to incident snapshots and persisted alerts. Previous-snapshot comparisons, active-repeat lookup, condition keys, deduplication keys and severity inhibition are now isolated per scenario.
- Non-baseline evaluations return their own scenario state without changing the incident's baseline operational state. `GET /api/v1/alerts` defaults to baseline so synthetic alerts do not leak into the operational feed; callers can request an exact scenario.
- Raised the P2/P3 store to schema v2. A transactional, idempotent migration rebuilds the snapshot uniqueness constraint as `(scenario_id, incident_id, timestamp)`, prefixes existing alert keys with `baseline`, updates suppression keys, and preserves all alert/history/acknowledgement rows. Index creation happens only after migrated columns exist.
- Added three regressions for cross-scenario comparison/suppression, baseline state isolation, the public API default/filter, and a legacy-database migration followed by a second startup.
- **Verification:** the focused migration/API/alert/persistence set passed 12 tests. The complete runnable P2/P3 set passed **44 tests** with two dependency deprecation warnings. A broad `tests/` collection still reports the seven already-recorded ThermoSense import errors; they are unrelated and were not hidden.

## 2026-12-05 — Review E, M11 revision-safe mission prerequisite

- Scenario mission creation now accepts `expected_revision_id`, rejects a stale operator view with 409 `STALE_REVISION`, and refuses an incident/depot pair that was not declared as a scenario target. Planning and registration remain inside the scenario lock.
- Inline target geometry, classification and provenance are all-or-none. Duplicate target rows for one incident may repeat identical traceability but conflicting values are rejected in both API creation and saved-document import.
- Extended the P1 target regression through a genuine wind revision, full-plan recalculation, stale mission attempt, undeclared target attempt and a revision-matched mission. The full plan's selected coverage matches the stored M9 summary for that exact revision.
- Hardened the pre-existing critical-sector replanning regression: it now chooses a positive-area polygonal west strip of the uncovered gap instead of assuming a bounding-box corner lies inside a concave polygon. Production behavior was unchanged.
- **Verification:** M11 API, store/replanning and scenario persistence/diff: **59 passed**, two dependency deprecation warnings. The earlier zero-area test failure is resolved without weakening its priority-coverage assertions.

## 2026-12-05 — Review E, website: operator wind into the P4 decision through M11

- Request: "CONTINUE". First incomplete item: TODO §4E (reviews A–D committed; teammates had done D and E's backend prerequisites).
- `services/droneApi.ts`: plan mapping shared (`toPlanResult`); `scenarioCoveragePlan` and `createScenarioMission` with `expected_revision_id`; inline target (geometry, ESTIMATED or SYNTHETIC, provenance) for scenario creation; `m11EventLabel`.
- `OewCockpit.tsx`, `DroneMissionSidebar.tsx`, `CockpitModals.tsx`: a committed wind creates a SYNTHETIC revision and re-plans under it; the decision note names the revision and wind; "Revenir au plan M0"; Play creates the mission through the scenario; the diff window is labelled; the wind window's false text is fixed.
- Tests (run): `tsc --noEmit` and lint exit 0. No backend change.
- Website check (run): CLUSTER-0008 at 50 km/h re-planned with "vent au-delà de la limite du drone"; diff :0 → :1 in words; back to M0; INC-SYN-001 at 20 km/h with simulated inputs feasible, mission MSN-d6ffbca723c2cdf6 created at revision :3 (state SURVEY).
- Left: hotspot window and other event types without controls; saved scenarios, replay and revision list have no screen. Nothing committed.

## 2026-12-05 — Review E, website: synthetic hotspot through M11

- A "Point chaud synthétique (M11)" control opens the hotspot window. The window sends a SYNTHETIC `NEW_HOTSPOT` event as a new revision of the footprint's scenario. The marker is labelled with the revision and "non propagé : M1–M3 absents", and an active wind plan is re-planned at the new revision.
- `services/droneApi.ts`: `createScenarioAndInjectWind` takes another event in place of the wind.
- Tests (run): `tsc` and lint exit 0.
- Website check (run): CLUSTER-0001, HS-SYN-a83ce138 in revision :1. The diff shows the event and both outputs carried over. `/hotspots` lists it as SYNTHETIC.
- Left: no controls for the gust, depot-limit and footprint events; no screen for the revision list, saved scenarios or replay. Nothing committed.

## 2026-12-05 — Review E, website: other M11 events, revision list, replay

- The scenario window ("Scénario M11 : événements et révisions", available for any selected footprint) has:
  - SYNTHETIC GUST_CHANGE, DEPOT_WIND_LIMIT_CHANGE and DEPOT_OPERATIONAL_LIMIT_CHANGE controls, each of which re-plans the P4 decision under the new revision;
  - the revision list;
  - a "Rejouer et vérifier" replay check.

  The hotspot and these events share `injectScenarioEvent`. `droneApi.ts` adds `listScenarioRevisions` and `replayScenario`.
- Tests (run): `tsc` and lint exit 0.
- Website check (run):
  - INC-SYN-001: a depot wind limit of 20 km/h gave revision :1 and NO GO (simulé), with "vent au-delà de la limite du drone". The window listed both revisions.
  - Replay: its on-screen text was not seen, because the user was using the tab and the window closed. The direct API call returned `equivalent: true`.
  - The gust and reserve controls were not sent live.
- Left: no footprint-change control (no drawing tool); no saved-scenario screen. Nothing committed.

## 2026-12-05 — TODO pass: stale items, end of review E, the rest of C, review F (M22 website)

- Request: "CONTINUE … (to do) do them all".
- **Stale items checked and ticked:** 14 TODO items that reviews B–E had already fixed (mapping, launch windows, telemetry, constants, WebSocket polling, suppression per alert, the diff and wind windows, the "before" snapshot), each with a note.
- **Cockpit honesty:**
  - incident panel: the invented "Indice feu" formula and the wind × 1.35 gusts were replaced by the M0 wind and gust ("non fournies"); temperature and humidity are labelled as browser assumptions;
  - Intel place cards: weather labelled as demonstration data, and the invented area/FRP fallbacks became "—";
  - WebSocket: no fixed `127.0.0.1`.
- **E:** saved scenarios (save, list, load with hash verification).
- **C:** depot comparison (ranked preliminary + adverse wind) and the reachability envelope on the map (UNKNOWN said, not drawn).
- **F:** `services/m22Api.ts` and the `MedicalResponseCard` Intel card (hospitals near the footprint, SYNTHETIC demo assessment and ranking).
- **Docs:** `make demo` and the README `demo/` line removed; `FINAL_REPORT.md` §12 marked as history.
- **Tests (run):** `tsc --noEmit` and lint exit 0 after each step. No backend change.
- **Website check (run):** depot comparison on CLUSTER-0008; M22: CLUSTER-0001 → 404 shown, demo assessment MRA-0002 shown. Reachability and saved scenarios were checked through the cockpit proxy only, because the user was using the browser tab.
- **Left:** M22 map layers and routes; footprint-change control; teammate docs; section G; sections 5–10. Nothing committed.

## 2026-12-05 — §4G and §5–§11: functions outside the list, field checks, states, layers, data status, API, tests

- **§4G:**
  - ThermoSense covers M1–M3, and the site's CLUSTER polygons already come from it.
  - Camera streaming works through the proxy; its test passes.
  - **Added** multi-sortie planning: `DroneApi.planSorties`, a depot-window block, checked live on CLUSTER-0001.
  - Terrain and weather snapshots stay API-only (no ceiling is specified; M0 is the approved weather).
  - The browser spread model is already demo-only.
  - Dashboard: decision for the user.
  - **Added** P2 projections: `P3Api.projections`, drawn as a dotted SIMULATED map layer. CLUSTER-0008 shows 3 horizons, checked live.
  - **Fixed** the threats table, which said "P2/P3 et API drone hors ligne" for every real incident.
- **§4B FRP:** blocked; no aggregate is specified.
- **§5:** script comparing the TS interfaces with 15 live endpoints. No required field is missing.
- **§6 and §8:** states table in the docs. Remaining mock data is labelled and confined to the demo.
- **§7:** layer table. **Fixed** the wind arrows: one browser value drawn at 8 fixed points for every incident; now demonstration incident only. The P2 layer follows the "prévisions" toggle.
- **§9:** P2/P3 weather and terrain now return 503 `SOURCE_UNAVAILABLE` when Open-Meteo fails. Changes in `p2p3/weather.py`, `p2p3/terrain.py` (catch `OSError` and `HTTPException`) and `p2p3/api.py` (handlers).
- **§10 new tests:** `tests/test_p2p3_source_unavailable.py` (3) and `tests/test_p2p3_api_endpoints.py` (5). Result: 8 passed.
  - A test assumption was wrong: swapped lon/lat inside a valid range cannot be detected without an AOI. The test now checks that out-of-range coordinates are refused, as on creation.
- **Test runs:**
  - root P2/P3 suite without the 7 blocked ThermoSense files: 47 passed, 1 skipped (before the new files);
  - camera signaling: passed;
  - frontend: `tsc --noEmit` and `npm run lint` exit 0.
  - The drone API (`backend/app`) was not changed, so its suite was not re-run.
- **Files changed:**
  - `frontend/services/droneApi.ts`, `frontend/services/p3Api.ts`;
  - `frontend/components/cockpit/OewCockpit.tsx`, `CockpitModals.tsx`, `CockpitMapCanvas.tsx`;
  - `p2p3/weather.py`, `p2p3/terrain.py`, `p2p3/api.py`;
  - the two new test files.
  - Docs: `TODO.md`, `docs/audit/04-reviews.md`, this log, the checkpoint.
- **Nothing committed.**
