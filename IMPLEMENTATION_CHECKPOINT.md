# OEW — Implementation checkpoint

_Last updated: 2026-12-05 (all stages approved; post-review additions, terrain obstacles, drone ops and M22 medical response done and committed in `4c2f393e`; master audit in progress: sections 1–3 done read-only; section 4 started, reviews A–D done and committed; review E's website part (operator wind → M11 revision → re-planned P4 decision and scenario missions) done 2026-12-05, not committed; outputs in `docs/audit/`). This file describes the actual state of the repository, not plans._

## Project
**OEW: Orbital Early Warning.** A backend-only Python wildfire decision-support prototype for Algeria. Scope follows the master backend prompt (2026-12-04), which supersedes `PROJECT_CONTEXT.md` where they conflict:
- M0 baseline verification
- incident polygon validation
- M8 feasibility (P4)
- M9 coverage and M10 simulation (P5)
- M11 scenarios and replanning (P6)
- M22 predictive medical response access (advisory, added 2026-12-04 by the M22 master prompt)

There is **no frontend**. All UAV work is offline simulation; results are never flight authorization.

## Stage status

| Stage | Status |
|---|---|
| 0. Repository inspection | DONE (read-only report delivered in chat, 2026-12-04) |
| 0.5. M0 baseline decision | DONE. The user chose **snapshot B**, the nested `Desktop/track2_earthwatch/data/clean`. |
| 1. M0 verification | DONE and **APPROVED** by the user (2026-12-04). See details below. |
| 2. Incident polygon validation | DONE and **APPROVED** by the user (2026-12-04). The polygons are SYNTHETIC (generated at the user's request). |
| 3. Shared contracts and M8 | DONE and **APPROVED** (2026-12-04), including the gust policy (flag, not block). 69/69 tests pass (`docs/modules/m8_feasibility.md`). |
| 4. M9 | DONE and **APPROVED** (2026-12-04). 101/101 tests pass (`docs/modules/m9_coverage.md`). |
| 5. M10 | DONE and **APPROVED** (2026-12-04). 144/144 tests pass (`docs/modules/m10_simulation.md`). |
| 6. M11 | DONE and **APPROVED** (2026-12-04). 184/184 tests pass (`docs/modules/m11_scenarios.md`). |
| 7. Integration | DONE and **APPROVED** (2026-12-04, final review). 192/192 tests pass; M0 verifier 81/81. Final report: `docs/FINAL_REPORT.md`. |

Stage 1 details:
- B was reproduced byte-identically (20/20 hashes) with Python 3.12.3 and its pinned packages, at the user's request.
- The 19 missing files were restored without overwriting anything.
- **81/81 checks PASS.** Report: `docs/stage1_m0_verification.md`.

- **Last completed task:** Stage 7, integration and final verification:
  - `backend/tests/test_e2e_integration.py` (8 tests): full chain M0 → M8 → M9 → M10 → M11 on baseline B, run twice and compared; §17 invariants (missing stays unknown, labels, status/decision consistency, invalid geometry rejected, 26 protected files unchanged, no frontend code, OpenAPI in sync);
  - `backend/scripts/export_openapi.py` → `docs/api/openapi.json` (30 paths) and `docs/api/endpoints.md`;
  - `docs/FINAL_REPORT.md` covering every §19 deliverable.

  Verification: 192 passed (three runs), M0 verifier 81/81, `pip check` clean, raw inputs unchanged, HEAD 33c2c20, nothing committed.
- **Post-review additions (2026-12-04, requested by the user after Stage 7 approval):**
  - live playback speed (`POST /missions/{id}/speed`, WebSocket `set_speed`);
  - scenario revision diff (`GET /scenarios/{id}/diff`);
  - scenario save/load to JSON with hash-verified replay (`export`/`save`/`saved`/`load`/`import`);
  - Open-Meteo weather snapshots (`/weather/...`, `weather_snapshot_id` on M8/M9/M10 requests; FORECAST).

  22 new tests; **214/214 pass** (two runs); M0 81/81; OpenAPI 41 paths. Docs: `docs/FINAL_REPORT.md` §11, `docs/modules/weather_open_meteo.md`.
- **Demo viewer (2026-12-04, user chose a visual page outside the backend):** `demo/` (page + `serve_demo.py` wrapper + README), `.claude/launch.json`, and `GET /api/v1/incidents`. The no-frontend scans skip only `demo/`, and a new test checks that the backend doesn't depend on it. Driven in the browser pane end to end. **216/216 tests pass** (two runs); OpenAPI 42 paths. **Since removed:** `demo/` is not in the tree after the merge `860fa0ed`.
- **Real terrain obstacles (2026-12-04, user request):** real DEM (Copernicus GLO-90 through Open-Meteo, `data/external/dem_kabylie_0p02.json`), terrain-following ceiling checks in M8, keep-out detours in M9, altitude in M10, optional geofence keep-out (off by default), 8 worked examples and demo tab 3. Docs: `docs/modules/terrain_obstacles.md`.
- **Drone operations (2026-12-04, user request: the drone role P4–P6 against the brief):** new `app/modules/drone_ops/` with return to base (`POST /missions/{id}/return-to-base`), launch windows (`POST /feasibility/launch-windows`) and multi-sortie coverage (`POST /coverage/sorties`). Docs: `docs/modules/drone_ops.md`, FINAL_REPORT §13–14. Demo tab 4 "Drone ops" drives all three. **247/247 tests pass** (two runs); M0 81/81; OpenAPI 52 paths.
- **Drone audit (2026-12-04):** the user's `track2_earthwatch.zip` is byte-identical to `data/raw/`. 20 independent checks recompute every drone requirement from the raw files: all PASS (`docs/drone_requirements_audit.md`, `tests/test_drone_requirements_audit.py`).
- **Audit corrections G1, G3, G4 (2026-12-04, approved by the user after the read-only M8–M11 audit):** the critical sector (`priority_geometry`) is stored on the mission and kept by M11 replanning; tests for a failed coverage re-plan and for REDUCE_REMAINING_COVERAGE; bounded WebSocket queue (slow client closed with 1013 and a resume point). **275/275 tests pass**; checklist 38/38; OpenAPI regenerated (52 paths).
- **M22 predictive medical response access (2026-12-04, M22 master implementation prompt):** `app/modules/medical/` (17 modules) and `app/api/medical_response.py` (11 operations, no dispatch endpoint). Reuses the P2 spread engine unchanged (own SQLite file), adds road exposure, hospital registries (REAL and SYNTHETIC apart), staging candidates, local-graph routing and an OSRM adapter (mocked), time-dependent route validation, ranking without weights, immutable assessment revisions with compare-and-set, replay and change explanations, and 7 SYNTHETIC M11 event types. SYNTHETIC jury demo `backend/scripts/m22_demo.py` (13/13). **356/356 tests pass** (81 new); P2/P3 32 passed, 1 skipped; OpenAPI 62 paths. Docs: `docs/M22-MEDICAL-RESPONSE.md`. Not committed.
- **Current task:** master audit and full website integration (the user's prompt of 2026-12-04, pasted up to section 12). `TODO.md` holds the checklist; it replaced the previous TODO at the user's request (old list: `git show 4c2f393e:TODO.md`). Sections 1–3 done (read-only): `docs/audit/01-inventory.md` (corrected 2026-12-05: one more live P2/P3 call), `docs/audit/02-functionality-inventory.md` (64 functionalities classified; test baseline recorded) and `docs/audit/03-traceability-matrix.md` (75 fields traced, each with the layer of its real cause). Section 4, review A (M0) done 2026-12-05 in `docs/audit/04-reviews.md`: 6 read-only baseline endpoints in the drone API (`/api/v1/baseline`, 19 tests); the cockpit's map detections and Intel detection card now use them; not committed. Review B (P3 incident alerting) done 2026-12-05 in the same file:
  - New `p2p3/incident_import.py` imports the 3 P1 operational footprints as P3 incidents, with P2 spread and threats. It runs in the background at `p2p3 serve`, and as `p2p3 import-incidents`; 6 tests.
  - P3 alerts give per-alert suppression counts.
  - The cockpit shows P3 zones, footprints, alerts, acknowledgement and history. The browser-made place alerts are removed.
  - The FRP chart and "Preuves" come from M0.
  - The incidents are in P2/P3's runtime database `var/p2p3.sqlite3` (gitignored). Not committed.
  - Open decision: severity of a CRITICAL zone already reached shows VIGILANCE (`TODO.md` §4B).

  Review C (P4 UAV feasibility) done 2026-12-05 in the same file, frontend only (the backend is unchanged):
  - **Cause:** the cockpit sent an assumed available depot and a full battery as operator input, so the backend returned GO. The browser also made its own decision (NO GO above 42 km/h, GO with no plan).
  - **Inputs:** availability and battery now start unknown. The operator can set them as labelled simulated values, and only set values are sent.
  - **Decision:** it is the backend's, or "Décision indisponible". The start button does not start a mission without a GO.
  - **Display:** a "Faisabilité P4" block in the sidebar, and full details in the depot window: status, reasons, inputs with sources, durations, battery budget, wind with direction and grid point, gusts, weather freshness, M0 time and profile.
  - **Launch windows** use the backend's fields and the displayed perimeter.
  - **Decision C.6 (my choice, per the CDC; reversible in E):** the decision uses and shows the M0 weather at the M0 time. The operator's wind stays in the browser spread model.
  - Drone suite 2 failed / 373 passed (the known guards); tsc and lint clean. Not committed.
- **Current continuation (2026-12-05, started from clean HEAD 57e3ea15; changes uncommitted):** review D is verified. Review E is in progress. M11 accepts validated, traceable inline P1/demo target geometry without modifying the baseline, exposes a revision-locked full scenario coverage plan, and preserves the target through replay/export/import and target-scoped, revision-locked scenario mission creation. Conflicting or partial target traceability is rejected. The focused M11 API/scenario/persistence suite passes 59 tests. P3 scenario isolation is also complete: schema v2 migrates legacy state atomically, comparisons and deduplication are scenario-scoped, and the normal alert feed remains baseline-only by default; all 44 runnable P2/P3 regressions pass. Done since (2026-12-05, uncommitted, frontend only): the cockpit's committed wind creates a SYNTHETIC M11 revision for any selected footprint (inline target for P1 and demo), the decision is re-planned under that revision and labelled, "Revenir au plan M0" drops it, Play creates the mission through the scenario at that revision, and the diff window is labelled. tsc and lint clean; checked live on CLUSTER-0008 and INC-SYN-001.
- **Hotspot (2026-12-05, uncommitted):** a "Point chaud synthétique (M11)" control sends a SYNTHETIC `NEW_HOTSPOT` revision (recorded, not propagated). Checked live.
- **Scenario window (2026-12-05, uncommitted):** gust, depot wind limit and reserve events, a revision list, and a replay check.
- **2026-12-05 TODO pass (uncommitted):**
  - stale items ticked;
  - review E finished (saved scenarios);
  - C rest: depot comparison and reachability;
  - review F website part: M22 Intel card;
  - invented panel values removed.

  See the log.
- **2026-12-05 (later): §4G and §5–§11 done.**
  - Multi-sortie planning added to the depot window.
  - P2 spread projections added as a SIMULATED map layer.
  - Wind arrows limited to the demonstration incident.
  - False "hors ligne" text in the threats table fixed.
  - P2/P3 Open-Meteo failures now return 503, not 500.
  - 8 new P2/P3 API tests.
  - Field check of 15 endpoints against the frontend types.

  See the log and `docs/audit/04-reviews.md` "G and §5–§10".
- **Exact next task:** none left unchecked in `TODO.md`. Only `[?]` (user decision or external data) and `[~]` (partial, reason stated) items remain. The next step depends on the user's answers below. Nothing is committed.
- **New decisions for the user:**
  - which incident FRP aggregate P3 should use (§4B);
  - delete or keep the unmounted dashboard (§4G);
  - approve fixes to the teammate docs (§1).
- **Decisions waiting on the user:**
  - the earlier "no frontend" rule for M22, before any M22 website work (section 6);
  - the two no-frontend guard tests that fail on ThermoSense notebook files under `data/ml/recovery/`;
  - the ThermoSense tests' broken imports and uninstalled libraries;
  - whether the Intel panel may show an "FWI" with no specification (matrix G.6).

## Selected M0 baseline (snapshot B)

| Item | Value |
|---|---|
| Manifest | `data/clean/manifest.json` (SHA-256 `51f04a40…c608`), schema `m0.1`, scenario `baseline`, revision 0, as_of `2026-12-01T23:00:00Z`. The drone API loads it from there (`verify_m0.DEFAULT_BUNDLE`). The nested folder used on 2026-12-04, `Desktop/track2_earthwatch/data/clean`, no longer exists (checked 2026-12-05). |
| Artifacts | All 20 present and hash-verified. Restored by a byte-identical reproduction. `data/clean` is committed (21 files, `data/clean/** -text`); the reproduction copy is kept as evidence in `data/derived/m0_repro_b/clean` (gitignored). |
| Raw input hashes | FIRMS `9e3ebf6e…`, EONET `3e84a33d…`, weather `8ab6e97e…`, assets `12a6ae79…`. All match `data/raw/`. |
| Timestamp policy | Naive times are UTC. Integer epochs are Unix seconds, **not shifted**. |
| AOI | `[-9, 18, 12, 38]`, used to flag rows only |
| Deduplication | Exact duplicates removed. First valid row wins on a repeated key; no averaging. Weather: 5,773 rows accepted, 227 duplicate keys removed. |
| Depots | `available`, `battery_pct` and `gust_limit_kmh` are null, so M8 treats them as UNKNOWN |
| Pinned runtime | Python 3.12.3, numpy 2.2.6, pyarrow 20.0.0, shapely 2.1.1, tzdata 2025.2 |
| Known limitation | See below. The user accepted it; do not reopen. |

**Known limitation.** All 227 weather rows that B drops have epoch timestamps (confirmed in Stage 1). Stage 0 evidence suggests the epoch values are 1 h early: with +3600 s there are 0 key collisions and 120 hourly samples per grid. Under B, some grids have hourly gaps (110–119 samples), and 621 FIRMS epoch timestamps are probably 1 h early.

Snapshot A (top-level `data/clean`, `data/quarantine`) is **not** the baseline. Leave it untouched; its generating source code is gone.

## Components

| Component | State |
|---|---|
| Nested M0 code (`Desktop/track2_earthwatch/backend/app/modules/ingestion`) | Exists and is committed; not modified. It reproduced B exactly on Python 3.12.3. Its e2e test errors because the raw files moved to the top-level `data/raw/`. |
| `Desktop/track2_earthwatch/.venv` | Python 3.12.3 with numpy 2.2.6, pyarrow 20.0.0, shapely 2.1.1, tzdata 2025.2 (B's runtime; gitignored) |
| `backend/pyproject.toml` | Restored from the editable-install metadata, plus the approved API pins (fastapi, pydantic, uvicorn; httpx for dev). |
| `backend/app/modules/incidents/validation.py` | Read-only incident geometry validator. It never repairs geometry and only proposes `make_valid`. VERIFIED. |
| `backend/app/modules/incidents/synthetic.py` | Deterministic SYNTHETIC polygon generator. VERIFIED, byte-identical on rerun. |
| `data/synthetic/incident_polygons.geojson` | 15 features, all valid. SHA-256 `ffc3565c…652b`. |
| `backend/app/modules/baseline/verify_m0.py` | Read-only Stage 1 verifier (81 checks). VERIFIED. |
| `backend/tests/test_incident_polygons.py` | 18 tests, passing |
| `backend/tests/test_m0_baseline.py` | 2 tests (full verifier plus a no-write check; timestamp policy), passing |
| `backend/app/core/` | `contracts.py` (all shared Pydantic contracts, including later-stage ones), `units.py`, `geo.py` |
| `backend/app/modules/baseline/loader.py` | Read-only baseline B access; converts units once; depot state stays None |
| `backend/app/modules/weather/sampler.py` | Nearest-grid weather at or before `as_of` (no future leakage), FROM→u/v, distance and age, ESTIMATED |
| `backend/app/modules/feasibility/` | M8: `config`, `wind`, `battery` (time proxy + optional Wh), `evaluator` (final), `preliminary` (lower bound), `ranking`, `reachability`, `adverse`, `sampler_adapter`. VERIFIED. |
| `backend/app/api/` + `backend/app/main.py` | FastAPI: health, depots, preliminary, route, reachability; error envelope; OpenAPI |
| `backend/tests/test_m8_feasibility.py`, `test_m8_api.py`, `m8_fixtures.py` | 49 M8 tests (SYNTHETIC fixtures), passing |
| `backend/app/modules/coverage/` | M9: `config`, `lines` (line positions, clipping, boustrophedon operations), `planner` (strips, final M8, partial truncation, ranking). VERIFIED. |
| `backend/app/api/coverage.py` | `POST /api/v1/coverage/plan`, `POST /api/v1/coverage/compare` |
| `backend/tests/test_m9_coverage.py`, `test_m9_api.py` | 32 M9 tests, passing |
| `backend/app/modules/simulation/` | M10: `config`, `track` (time-pure kinematics), `engine` (state machine, telemetry, coverage, replay), `factory` (from the M9 plan). VERIFIED. |
| `backend/app/api/missions.py` | Mission REST (create / start / pause / resume / abort / restart / require-replan / step / run / telemetry / replay / coverage) + WebSocket `/api/v1/missions/{id}/telemetry/ws`. In-memory registry. |
| `backend/tests/test_m10_simulation.py`, `test_m10_api.py` | 43 M10 tests, passing |
| `backend/app/modules/scenarios/` | M11: `graph`, `events`, `inputs`, `outputs`, `replan`, `store`. VERIFIED. |
| `backend/app/api/scenarios.py` | Scenario REST (create / events / revisions / missions / replay / compare / dependency-graph / hotspots) + a MissionHost over the M10 registry |
| `backend/tests/test_m11_scenarios.py`, `test_m11_api.py` | 40 M11 tests, passing |
| `backend/app/modules/medical/` | M22: forecast (P2 bridge), roads and exposure, hospitals and discovery, staging, routing, route validation, ranking, assessment, store, service, SYNTHETIC demo world. VERIFIED by tests and the demo; real datasets and a live OSRM server not tested (none available). |
| `backend/app/api/medical_response.py` | M22 REST: assessments (create / list / get / revisions / routes / road-exposure / replan / replay), forecasts, datasets, incident hospitals. In-memory store, optional JSON-lines journal. |
| `backend/app/modules/scenarios/extensions.py` | Scenario consumer hooks (M22 attaches to the API's store) |
| `backend/tests/test_m22_*.py`, `m22_fixtures.py` | 81 M22 tests, passing |
| Missing entirely | Persistence (stores are in memory); M1–M7 and M12 (out of scope) |

## Technical decisions
- New backend code lives in the top-level `backend/app/`; the user approved this on 2026-12-04. The editable install in `backend/.venv` maps `app` to that folder.
- The nested M0 code stays in place, untouched.
- Metric computations use a local AEQD projection centred on each geometry. Outputs are EPSG:4326 `[lon,lat]`.
- Fixtures use a logical timestamp (`generated_at = as_of` of baseline B), following the M0 convention, for byte reproducibility.

- M8 status precedence: hard violation → INFEASIBLE; else missing required input → UNKNOWN; else budget failure → INFEASIBLE; else FEASIBLE. `EXCEEDS_BUDGET_EVEN_AT_FULL_BATTERY` is hard (battery ≤ 100 %).
- A preliminary pass is never GO: it returns UNKNOWN with `PRELIMINARY_PASS_FINAL_ROUTE_REQUIRED`.
- Gust check is not required by default (`require_gust_check=false`): missing gust data is flagged, not blocking. Confirmed by the user with the Stage 3 approval (2026-12-04).
- Prototype thresholds: weather age ≤ 3 h, grid distance ≤ 75 km, adverse wind ×1.5.
- Dataset weather applied at a point is classified ESTIMATED (source doesn't say observed or forecast).
- M9 line spacing is ≤ 360 m (450 m swath, 20 % overlap). Lines are extended by swath/2. Turns are semicircles on the chord. Coverage counts SURVEY strips only.
- `full_coverage` holds only if uncovered area ≤ 1e-3 m²; otherwise the fraction is strictly below 1.
- Partial truncation applies only when the failing codes are budget-only. Hard or UNKNOWN results are never truncated.
- The M9 ranking is lexicographic: status, priority coverage (only when a priority geometry is given; changed 2026-12-04), coverage, energy (otherwise duration), turns, ID. Without a priority geometry the order is unchanged.
- M10 timeline: constant M8 average ground speed per leg, so durations match M8 exactly. Elapsed time after k steps is exactly k·dt_s. Pause freezes the simulation clock.
- M10 refuses to start a non-FEASIBLE mission unless `allow_non_feasible` is set. A simulated non-feasible mission ends in SIMULATED_MISSION_FAILURE when the battery-time or energy reserve is reached, or when a leg can't be flown.
- The M10 real-time runner `speed` only paces wall time and is excluded from `config_version`.
- M11 replanning ranks: status, priority coverage (only when the mission has a priority geometry), total coverage, energy or duration, battery margin, weather issues, option order. A mission's id includes its priority geometry only when one is given.
- WebSocket clients have a bounded queue (1024); a slow client is closed with code 1013 and `resume_since`.
- No confidence or uncertainty layer: there are no calibrated inputs.
- M11 events are SYNTHETIC layers over a never-mutated baseline. Revisions are `{scenario}:{n}`, with prepare (pure) and publish (compare-and-set). Only affected (incident, depot) target outputs are recomputed.
- Hotspots are stored but not propagated (M1–M3 missing; reported as unsupported).
- M11 in-flight replanning compares CONTINUE / MODIFY / REDUCE / EARLY_RETURN lexicographically, with no weights. The selected option becomes a successor mission that keeps the flown coverage. If no option is feasible the outcome is NO_MODELED_RETURN_FEASIBLE and the parent goes to SIMULATED_MISSION_FAILURE.
- Additive API changes made for M11: M8 `evaluate_route(start_point=)`, M9 `plan_coverage(start_point=, start_kind=)`, M10 `declare_failure`, `initial_covered` and `Mission.parent_mission_id`. All earlier tests are unchanged.
- M22 reuses P2 for every fire forecast; without wind no forecast is run (UNAVAILABLE), missing secondary inputs give REDUCED quality, old inputs STALE. The uncertainty envelope is P2's PESSIMISTIC scenario, never a probability.
- M22 road impact policy CONSERVATIVE: a segment the predicted fire may reach before the ambulance has left it (plus a margin, default 0 s) is a FORECAST_CONFLICT. Forecast exposure is never a closure or damage claim; damage is NOT_ASSESSED (no validated model). Exclusion buffer default 0 m.
- M22 ranking is lexicographic with no weights; RECOMMENDED only when every required item is VERIFIED and fresh; anything unknown gives CONDITIONAL or UNKNOWN; nothing usable gives NO_MODELED_RELIABLE_ROUTE and human assessment.
- M11 hashes stay compatible: empty M22 layers are left out of revision hashes, and M22's WIND / INCIDENT_FOOTPRINT dependencies are kept out of `EDGES`.

## Environment
- Python 3.12.3 is unpacked privately in `C:/Users/salah/.oew-runtimes/python-3.12.3` and not registered with `py`. Only the nested `.venv` uses it, for B.
- New backend code runs on Python **3.14.2** in `backend/.venv` (the user's choice).
- Data packages: numpy 2.4.0, pandas 2.3.3, pyarrow 26.0.1, shapely 2.2.0, pyproj 3.8.0.
- API packages (pinned in `backend/pyproject.toml`): fastapi 0.165.1, pydantic 2.14.4, starlette 1.10.0, uvicorn[standard] 0.55.0, websockets 17.4.
- Dev packages: pytest 9.2.0, httpx 0.29.0.
- `pip check` is clean.
- Known warning: Starlette's TestClient prefers `httpx2` over `httpx`. It still works.

## Open issues / decisions
1. ~~B's missing artifacts.~~ Resolved 2026-12-04 by a user-approved byte-identical reproduction.
2. ~~Stage 2 approval.~~ Approved 2026-12-04.
3. ~~API dependencies and Python version.~~ Resolved 2026-12-04.
4. The nested e2e M0 test expects raw files under `Desktop/track2_earthwatch/data/raw/`. Leave it as is unless the user asks.
5. ~~Stage 1 approval.~~ Approved 2026-12-04.
6. ~~Stage 3 approval.~~ Approved 2026-12-04; the gust policy stays "flag, not block".
7. ~~Stage 4 approval.~~ Approved 2026-12-04.
8. ~~Stage 5 approval.~~ Approved 2026-12-04.
9. ~~Stage 6 approval.~~ Approved 2026-12-04.

## Post-merge state (2026-12-04)
- Merge of origin/main into salah committed locally as `860fa0ed` (author Salah Derfouf); `demo/` is not in the tree since that merge. M22 committed as `4c2f393e` (also on origin/salah). Local salah now equals origin/main (`3b5c47d8`, Merge pull request #6): 21 commits ahead of origin/salah, not pushed. The merged tree's suites were run on 2026-12-05 (audit section 2):
  - drone `2 failed, 354 passed`: the two no-frontend guards find 11 ThermoSense notebook files under `data/ml/recovery/`;
  - root `34 passed, 1 skipped, 7 errors` with `--continue-on-collection-errors`: 7 ThermoSense test files cannot load;
  - frontend lint and type check clean.
  Nothing was changed to make them pass.
  After review A (2026-12-05): drone `2 failed, 373 passed` (19 new tests; the same 2 guard failures); frontend lint and type check clean.
  After review B (2026-12-05): root `40 passed, 1 skipped, 7 errors` (6 new tests; the same 7 collection errors); drone `2 failed, 373 passed`; frontend lint and type check clean.
- Two services: P2/P3 (`p2p3`, port 8000) and the drone API (`backend/app`, port 8001); the team `frontend/` proxies both.
- Baseline B is committed at `data/clean/`; the local byte-identical copy is `data/derived/m0_repro_b/clean`.
10. ~~`data/clean` bytes differ from B.~~ Resolved 2026-12-04 (approved): restored from the derived copy, `data/clean/** -text` added; 275 passed, checklist 38/38.
11. ~~Frontend scenario calls use `{kind, payload}`.~~ Resolved 2026-12-04 (approved "Fix all three"): `droneApi.ts` sends the drone API contract; alert metrics mapped and simulation timeout raised in `api.ts`. Verified by running the real frontend service code against both APIs (14/14).
12. P3 score weights / thresholds have no specification source (teammate decision). Darija note about the route and the priority sector: unresolved requirement, nothing implemented from it.
