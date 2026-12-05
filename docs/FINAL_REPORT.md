# OEW (Orbital Early Warning): backend final report

_Stage 7 (integration and final verification), 2026-12-04, approved. Additions requested after the final review are in §11. Branch `salah`; nothing committed._

> **Offline software simulation only.** Every UAV result is a modeled software result: `SIMULATION_FEASIBLE`/`SIMULATED_GO` are labels inside the simulation, not flight authorization or a safety assessment. Nothing connects to or commands an aircraft. Incident polygons and scenario events are SYNTHETIC; telemetry and plans are SIMULATED.

## 1. Repository and architecture

### Layout
A backend-only modular monolith in `backend/app/` (Python 3.14.2, `backend/.venv`; FastAPI 0.165.1, Pydantic 2.14.4, Shapely 2.2.0, pyproj 3.8.0). There is **no frontend**, and a test enforces this.

| Layer | Location |
|---|---|
| Contracts | `core/contracts.py` |
| Units and geodesy | `core/units.py`, `core/geo.py` |
| Baseline access and M0 verifier | `modules/baseline/` |
| Geometry validation and synthetic polygons | `modules/incidents/` |
| Weather lookup (minimal M4) and Open-Meteo adapter | `modules/weather/` |
| M8 feasibility | `modules/feasibility/` |
| M9 coverage | `modules/coverage/` |
| M10 simulation | `modules/simulation/` |
| M11 scenarios and replanning | `modules/scenarios/` |
| HTTP / WebSocket | `api/` (`feasibility`, `coverage`, `missions`, `scenarios`, `weather`, `errors`, `state`), `main.py` |

### Data flow
1. **Baseline B.** Loaded read-only, once: `api/state.py`.
2. **M8 checks a route.** The route is checked against wind, gust, crosswind and speed limits, and against the battery-time budget (plus optional Wh).
3. **M9 builds and ranks routes.**
   - It builds complete lawnmower routes and runs every one through FINAL M8, with budget-only partial truncation.
   - It ranks them lexicographically.
4. **M10 flies the selected route** deterministically and publishes telemetry over REST and WebSocket.
5. **M11 layers synthetic events** over the never-mutated baseline. It:
   - recomputes only the affected M8/M9 outputs;
   - gates planned missions before launch;
   - replans missions in flight into successor missions that keep the coverage already flown.

### Not implemented
These modules don't exist and are not imitated: M1–M3, M5–M7, M12. M11 reports them as unsupported.

## 2. Selected and verified M0 baseline
| Item | Value |
|---|---|
| Snapshot | B: `Desktop/track2_earthwatch/data/clean` (user decision, Stage 0.5) |
| Manifest | SHA-256 `51f04a4042aed325ac5b2297ab68318b4749648f69f479150508bf08a094c608`, schema m0.1, `as_of` 2026-12-01T23:00:00Z |
| Artifacts | All present. The 19 missing ones were restored by a byte-identical reproduction (20/20 hashes, Python 3.12.3 + pins) with no overwrite. |
| Verification | `python -m app.modules.baseline.verify_m0` gives **81/81 PASS** (rerun in Stage 7). Report: `docs/stage1_m0_verification.md` / `.json`. |
| Known limitation (accepted) | Integer epoch timestamps are not shifted. All 227 weather rows B drops as duplicate keys are epoch rows (≈1 h early), so some grids have hourly gaps. M8 flags those samples `WEATHER_HOURLY_GAP_AT_GRID`. |
| Integrity in Stage 7 | `test_e2e_integration.py` hashes 26 protected files (21 B artifacts, 4 raw inputs, the synthetic polygons) before and after two full end-to-end runs: unchanged. Baseline depots keep `available` / `battery_pct` = null. |

Snapshot A (`data/clean`) was left untouched; it is not the baseline.

## 3. Incident polygon validation
- No polygon file was supplied. At the user's request, 15 SYNTHETIC polygons were generated deterministically: `data/synthetic/incident_polygons.geojson`, SHA-256 `ffc3565c…652b`.
- They pass the read-only validator (15/15 VALID, no repairs). Report: `data/synthetic/incident_polygons_validation.json`.
- The validator never repairs geometry; it only proposes `make_valid`. Invalid input is rejected by every endpoint and by scenario events (tested end to end).

## 4. Delivered components
| Deliverable | Where | Notes |
|---|---|---|
| Shared typed contracts | `core/contracts.py` | Pydantic (`extra=forbid`). `Traceable` base: scenario/revision ids, `generated_at`, provenance, classification, quality flags, model and config versions. |
| M8 feasibility engine | `modules/feasibility/`, `docs/modules/m8_feasibility.md` | Two stages:<ul><li>preliminary lower bound, never GO;</li><li>FINAL complete-route check.</li></ul>Status precedence: hard violation → unknown → budget. |
| Configurable synthetic UAV profile | `UAVProfile` + `SimulationOverrides`, scenario depot patches | Atlas-Recon-X1 values from baseline B. Availability and battery are never assumed. |
| Optional synthetic Wh model | `SyntheticEnergyModel` | Used only when every parameter is supplied; otherwise the reason is reported. |
| Wind and gust model | `feasibility/wind.py`, `weather/sampler.py` | Wind is a FROM-convention vector, with along/cross-track ground speed. Sustained and gust limits are separate. Gust is flagged, not blocking, unless `require_gust_check` (user decision). |
| Depot comparison | `feasibility/ranking.py`, `/coverage/compare` | Lexicographic, no weights |
| Modeled reachability | `feasibility/reachability.py` | Labelled `MODELED_REACHABILITY_NOT_A_SAFE_FLIGHT_BOUNDARY` |
| M9 coverage planner | `modules/coverage/`, `docs/modules/m9_coverage.md` | <ul><li>12 orientations × 2 starts, spacing ≤ 360 m;</li><li>strip union; gaps reported, never a false 100 %;</li><li>budget-only partial plans.</li></ul> |
| Priority-sector planning | `priority_geometry` (M9) | Optional. When absent: `PRIORITY_SCANNING_UNAVAILABLE_NO_VALID_PRIORITY_GEOMETRY`. No uncertainty values are invented. |
| M10 simulator, telemetry, WebSocket | `modules/simulation/`, `api/missions.py`, `docs/modules/m10_simulation.md` | <ul><li>Fixed step; time-pure kinematics.</li><li>Start, pause, resume, restart, abort, replay.</li><li>SIMULATED telemetry; coverage only on SURVEY legs.</li><li>WS hello / telemetry / end, close codes 4404 / 4409.</li></ul> |
| M11 scenario injection | `modules/scenarios/`, `api/scenarios.py`, `docs/modules/m11_scenarios.md` | <ul><li>9 SYNTHETIC event types, validated;</li><li>dependency graph over modules that exist;</li><li>revisions with prepare/publish compare-and-set; stale and failure handling; replay;</li><li>launch gate; in-flight replanning.</li></ul> |
| API and OpenAPI | `docs/api/openapi.json`, `docs/api/endpoints.md` | Generated by `backend/scripts/export_openapi.py`. 42 paths under `/api/v1/` (30 at Stage 7, 11 added in §11, `GET /incidents` in §12) plus the telemetry WebSocket. A test fails if the committed OpenAPI drifts from the app. |

## 5. Configuration
Every config is a Pydantic model whose `version()` hash is stamped on outputs as `config_version`.

| Config | Defaults (prototype values) |
|---|---|
| `FeasibilityConfig` (M8) | <ul><li>`max_weather_age_s` 10800;</li><li>`max_weather_distance_m` 75000;</li><li>`require_gust_check` false;</li><li>`survey_overlap_fraction` 0.2;</li><li>`turn_samples` 12;</li><li>`continuity_tolerance_m` 1.0;</li><li>`energy_model` none.</li></ul> |
| `SyntheticEnergyModel` | `capacity_wh`, `reserve_pct`, `power_w` per segment kind, `model_version`, `provenance` (all required to activate); `initial_pct` optional |
| `AdverseWeatherConfig` | wind ×1.5, +0 m/s, bearing shift 0, gust none |
| `CoverageConfig` (M9) | <ul><li>overlap 0.2;</li><li>orientations 0–165° step 15;</li><li>start directions ±1;</li><li>line extension = swath/2;</li><li>flat caps / mitre joins (quad_segs 8, mitre limit 5);</li><li>min piece 1 m;</li><li>full-coverage tolerance 1e-3 m²;</li><li>`partial_planning` true.</li></ul> |
| `SimulationConfig` (M10) | <ul><li>`dt_s` 1;</li><li>`telemetry_interval_s` 10;</li><li>`speed` 1 and `tick_wall_s` 0.05 (pacing only, excluded from `config_version`);</li><li>`allow_non_feasible` false;</li><li>`start_time` = route `as_of`;</li><li>`max_steps` 500000.</li></ul> |
| M11 constants | <ul><li>pair margin 0.02°;</li><li>in-flight sliver threshold 1,000 m² (reported as `ignored_sliver_area_m2`);</li><li>scenario `targets` chosen at creation;</li><li>scenario missions can't set `allow_non_feasible`.</li></ul> |

## 6. Provenance and data classification
| Data | Classification | Provenance |
|---|---|---|
| Baseline B rows (depots, zones, events, detections) | As recorded by M0 | Row-level `provenance` in the artifacts; manifest hashes |
| Weather at a query point | ESTIMATED | Nearest grid id, distance, age, flags. The source doesn't say whether values are observed or forecast. |
| Open-Meteo snapshot sample (optional source, §11) | FORECAST | `open-meteo:forecast-api`, snapshot id, point id, response SHA-256, fetch time; flagged as model output, not an observation |
| Scenario wind | SYNTHETIC | `scenario:{id}` with the event ids |
| Incident polygons, scenario events, hotspots, overridden depots and profiles | SYNTHETIC | Generator script / `scenario-injection` / `scenario-override` + event ids |
| Routes, feasibility results, coverage plans, missions, telemetry, revisions, replanning results | SIMULATED | Module source, input route and config ids, `model_version`, `config_version`, scenario and revision ids |

Every response carries its classification. `test_e2e_integration.py` walks every response of a full run and checks that:
- every classification is one of the five canonical values;
- telemetry is SIMULATED and events are SYNTHETIC;
- every status and decision pair is consistent, so no `SIMULATED_GO` appears with an infeasible or unknown status.

## 7. Tests (executed, actual results)
Command, from `backend/`: `.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider -W ignore::DeprecationWarning`. Result: **192 passed** on two consecutive runs (~22 s each), and again in a final run after the last docstring edit (192 passed, 36.6 s). After the §11 additions: **214 passed** on two consecutive runs (~28–30 s); M0 verifier 81/81; `pip check` clean. After the §12 demo viewer: **216 passed** on two consecutive runs (~25 s).

| File | Tests | Scope |
|---|---|---|
| `test_m0_baseline.py` | 2 | 81-check verifier, no-write check, timestamp policy |
| `test_incident_polygons.py` | 18 | Validator and synthetic generator |
| `test_m8_feasibility.py` / `test_m8_api.py` | 39 / 10 | M8 engine / API |
| `test_m9_coverage.py` / `test_m9_api.py` | 27 / 5 | M9 planner / API |
| `test_m10_simulation.py` / `test_m10_api.py` | 34 / 9 | Simulator / REST + WebSocket |
| `test_m11_scenarios.py` / `test_m11_api.py` | 34 / 6 | Scenarios and replanning / REST + WebSocket |
| `test_e2e_integration.py` | 8 | Full chain M0→M11; §17 invariants |
| `test_speed_control.py` | 2 | Live speed change (REST + WebSocket), identical telemetry (§11) |
| `test_scenario_persistence_diff.py` | 12 | Scenario save/load with hash verification; revision diff (§11) |
| `test_open_meteo.py` | 8 | Open-Meteo adapter, offline (§11) |

What `test_e2e_integration.py` covers:
- the full chain M0→M8→M9→M10→M11 run twice and compared byte for byte;
- the §17 guarantees:
  - missing values stay unknown;
  - invalid geometry is rejected;
  - labels are preserved;
  - nothing infeasible is shown as feasible;
  - baseline files are unchanged;
  - stale revisions are rejected;
  - deterministic reruns;
  - no frontend;
- OpenAPI completeness and sync.

Also executed:
- the standalone M0 verifier: 81/81 PASS;
- `pip check`: no broken requirements.

The only warning is Starlette's TestClient recommending `httpx2` over `httpx`. It is harmless.

**Not run:** the nested M0 end-to-end test (`Desktop/track2_earthwatch/...`). It expects raw files under the nested `data/raw/`, which moved to the top-level `data/raw/`. Left untouched by decision. Its other 13 tests pass.

## 8. Known limitations and unsupported capabilities
- **Persistence: partial.**
  - Scenarios can be saved to and loaded from JSON with verified replay (§11).
  - Missions, telemetry and Open-Meteo snapshots live in process memory and are lost on restart. Snapshots can be re-imported from their raw responses.
  - Recovery covers failed recalculation (the previous revision is kept).
- **Missing modules.** M1–M3, M5–M7 and M12 don't exist. Hotspot events are stored but not propagated. There is no spread simulation, no protected-zone or ETI calculation, no alerts and no reporting.
- **Weather.**
  - Nearest-point wind only: the ~100 km baseline grid, or the points of an Open-Meteo snapshot (§11).
  - Wind is constant per segment at `as_of`. There is no terrain and no interpolation.
  - Baseline gust data is absent. Open-Meteo gusts are used only if a depot gust limit is set.
  - Scenarios use the baseline grid plus their synthetic wind layers.
- **Battery.** A time proxy: `55·max(0, b − 0.20)` min. It is not an energy model; Wh is used only with a complete synthetic model.
- **Kinematics.** Constant average ground speed per leg. Turns are geometric semicircles, with no bank-angle or minimum-radius model. Hovering while paused uses nothing. Abort doesn't model a return home.
- **Coverage.** A modeled sensor footprint with no confidence or uncertainty layer, because there are no calibrated inputs. Separate parts of an area are visited greedily, nearest first. Partial plans are prefixes of the planned order.
- **Scenarios.** Wind regions and relevance tests use bounding boxes, which is conservative. Recomputation is limited to the scenario's configured (incident, depot) targets. Mission effects are recorded but not re-executed on replay.
- **Baseline timing.** The accepted 1 h epoch limitation of snapshot B (§2).

## 9. File-change summary (all uncommitted)
**Created:**
- Docs: `IMPLEMENTATION_CHECKPOINT.md`, `IMPLEMENTATION_LOG.md`, `TODO.md`.
- Backend code:
  - `backend/pyproject.toml` (restored metadata + pins);
  - all 52 files under `backend/app/`;
  - `backend/scripts/export_openapi.py`;
  - 15 files under `backend/tests/`.
- Data and reports:
  - `data/synthetic/{incident_polygons.geojson, incident_polygons_validation.json, README.md}`;
  - `docs/stage1_m0_verification.{md,json}`;
  - `docs/modules/m8_feasibility.md`, `m9_coverage.md`, `m10_simulation.md`, `m11_scenarios.md`, `weather_open_meteo.md`;
  - `docs/api/{openapi.json, endpoints.md}`;
  - this report.

Total: about 6,300 lines of application code and 2,600 lines of tests.

**Restored (gitignored, byte-identical to B's manifest):**
- the 19 missing artifacts in `Desktop/track2_earthwatch/data/clean/`;
- the reproduction evidence in `data/derived/m0_repro_b/`.

**Environment:**
- `backend/.venv` (Python 3.14.2, approved packages) and the editable-install metadata `backend/oew_backend.egg-info/`;
- an empty `backend/tools/` directory (unused; left in place, can be removed on request);
- the private Python 3.12.3 runtime in `C:/Users/salah/.oew-runtimes/` and the nested `.venv`, used only to reproduce B.

**Not modified:**
- raw inputs (`data/raw/*`, still staged as before);
- snapshot A (`data/clean`);
- the nested M0 code;
- `PROJECT_CONTEXT.md`, `.gitignore`, `README.md`.

No git command changed the branch, the index or the history.

## 10. Running it
```
cd backend
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider -W ignore::DeprecationWarning
.venv\Scripts\python.exe -m app.modules.baseline.verify_m0
.venv\Scripts\python.exe -m uvicorn app.main:app      # OpenAPI at http://127.0.0.1:8000/docs
.venv\Scripts\python.exe scripts\export_openapi.py    # regenerate docs/api/
```

## 11. Additions after the final review (2026-12-04)
These were requested after Stage 7 was approved, to close gaps found when the code was checked against the P4–P6 requirement table. Every change is additive: every request without the new fields behaves exactly as before.

| Addition | Endpoints | Docs |
|---|---|---|
| Live playback-speed change | `POST /missions/{id}/speed`; WebSocket `set_speed` → `speed` | `docs/modules/m10_simulation.md` |
| Before/after diff within one scenario | `GET /scenarios/{id}/diff?before=&after=` | `docs/modules/m11_scenarios.md` |
| Scenario save/load (JSON, hash-verified replay) | `GET /scenarios/{id}/export`, `POST /scenarios/{id}/save`, `GET /scenarios/saved`, `POST /scenarios/saved/{id}/load`, `POST /scenarios/import` | `docs/modules/m11_scenarios.md` |
| Open-Meteo weather source (FORECAST, frozen snapshots) | `POST /weather/open-meteo/snapshots`, `GET /weather/snapshots[/{id}]`, `POST /weather/sample`; `weather_snapshot_id` on feasibility, reachability, coverage and mission requests | `docs/modules/weather_open_meteo.md` |

**Code changes:**
- New files:
  - `app/api/weather.py`;
  - `app/modules/weather/open_meteo.py`;
  - `app/modules/scenarios/{diff.py, persistence.py}`.
- Edited files:
  - `app/api/{missions, scenarios, feasibility, coverage}.py`;
  - `app/modules/scenarios/store.py` (export/import; `replay` reuses the same event rebuild);
  - `app/main.py`.
- No dependency was added: the HTTP fetch uses the Python standard library.

**Network.** One manual live request to Open-Meteo checked the response format: 2 points, 2026-11-30 → 2026-12-01, coordinates and dates only. Automated tests never use the network.

**Still not implemented:**
- the confidence map updated by synthetic drone measurements;
- scanning that targets uncertain sectors.

Both need M1–M3 inputs, which don't exist. Priority scanning works when a `priority_geometry` is supplied.

## 12. Demo viewer (2026-12-04, requested by the user)

> **Status 2026-12-05:** `demo/` is no longer in the tree (removed in merge `860fa0ed`); the cockpit (`frontend/`, `/cockpit`) now shows the drone API. This section is kept as history; `make demo` and the README entry were removed.
The user asked for an interface to see the backend work. They chose a visual demo page, kept outside the backend; this changes the original "backend only" rule for that folder only.

**Files:**
- `demo/static/{index.html, app.js, style.css}`;
- `demo/serve_demo.py`: a wrapper that serves `/demo/` plus the unchanged API at `/`, from the same origin;
- `demo/README.md`;
- `.claude/launch.json`: the preview launcher.

**Isolation:**
- The backend package does not import `demo/`, mount it or serve it. A test checks this: `test_backend_does_not_depend_on_the_demo_viewer`.
- The two no-frontend scans (`test_e2e_integration.py`, `test_m8_feasibility.py`) now skip exactly `<repo>/demo/`; everywhere else they are unchanged.

**Backend change:** `GET /api/v1/incidents` lists the SYNTHETIC incident polygons, read-only. The page uses it, and a new test covers it in `test_m8_api.py`.

**Driven in the browser pane (2026-12-04):**
- **Plan and fly.** INC-SYN-001 / DEPOT-TIZI, with the depot assumed available at 100 %:
  - FEASIBLE / SIMULATED_GO;
  - live mission completed in 30.9 min with 100 % coverage, 25.0 km flown and 43.9 % battery left, matching the plan;
  - speed changed ×60 → ×300 live.
- **Without the assumption:** UNKNOWN / UNDETERMINED (`DEPOT_AVAILABILITY_UNKNOWN`, `BATTERY_STATE_UNKNOWN`).
- **Open-Meteo snapshot** (17 points, live fetch): the plan used `open-meteo:` points, 0.8 m/s wind, 23.1 min.
- **Scenario DEMO-2:**
  - a wind event (9 m/s from 90°) during the flight gave in-flight replanning with CONTINUE, MODIFY and EARLY_RETURN all FEASIBLE; CONTINUE was selected;
  - a successor mission continued from the current position, keeping 89.8 ha already covered, and completed;
  - the diff showed the added wind layer and the changed M8/M9 outputs;
  - replay: 4 revisions, identical;
  - saved `data/scenarios/DEMO-2.json`, restarted the server and loaded it with 4 revisions verified; a second load was refused with `SCENARIO_EXISTS`.

**Not covered by automated tests:** the page itself, which was checked by hand in the browser.

## 13. Real terrain and geofence obstacles (2026-12-04, requested by the user)
The user asked for "more realistic examples with real obstacles" and chose **real terrain (DEM)**, with **geofences optional and off by default**.
- Real ground elevation (Copernicus DEM GLO-90 through Open-Meteo, bundled as `data/external/dem_kabylie_0p02.json`).
- The fire polygons, the ceilings and the depot readiness in the examples are SYNTHETIC.
- M8 checks each segment against the ceiling and the geofence keep-out, and adds climb and descent time.
- M9 routes around keep-out areas (outbound, return, turns, transits) and plans only the reachable part.
- M10 reports ground and AMSL altitude.
- Eight worked examples (`data/synthetic/terrain_examples.json`) with expected results, and demo tab 3.
- Additive: requests without terrain or geofence settings give identical results and hashes.

Docs: `docs/modules/terrain_obstacles.md`. Tests: `test_terrain_obstacles.py` (22).

## 14. Drone operations: RTB, launch windows, multi-sortie (2026-12-04, requested by the user)
The user asked to check the drone role (P4/P5/P6, brief questions 04–06) against the code and to implement what was missing, without changing existing code. Three gaps were found and added as **new** modules and endpoints:

| Gap (brief) | Endpoint |
|---|---|
| Return to base from the in-flight position, checked by FINAL M8; otherwise NO_MODELED_RETURN_FEASIBLE (06) | `POST /missions/{id}/return-to-base` |
| Alternative launch windows over a horizon, weather sampled at each launch time, no future leakage (04) | `POST /feasibility/launch-windows` |
| Multi-sortie coverage with coverage memory, so the whole area can be swept (05) | `POST /coverage/sorties` |

Code:
- new `app/modules/drone_ops/{rtb, windows, sorties}.py` and `app/api/drone_ops.py`;
- `app/main.py` includes the router;
- `evaluator.py` adds the terrain `config` to the `obstacles` block, so RTB can rebuild the mission's terrain rules.

Docs: `docs/modules/drone_ops.md`. Tests: `test_drone_ops.py` (9). Demo: tab 4 "Drone ops".

**Driven in the browser pane:**
- RTB during the survey of INC-SYN-001: accepted at 72.7 % battery, 43.9 % predicted at the depot; the parent ABORTED and the successor flew the return leg live, keeping 82.8 % coverage.
- Launch windows: 23:00–02:00Z GO, 03:00–05:00Z UNKNOWN (WEATHER_STALE).
- Sorties on INC-SYN-004: FULL_COVERAGE in 3 sorties (87.0 % after the first), drawn per sortie.

**Verification:**
- `pytest -q`: **247 passed** (two runs);
- `verify_m0`: 81/81 PASS;
- `pip check`: clean;
- OpenAPI: 52 paths;
- nothing committed.
