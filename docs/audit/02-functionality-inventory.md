# Audit section 2: functionality inventory

_2026-12-05, on HEAD `3b5c47d8`. Built from [01-inventory.md](01-inventory.md), the code, and the test runs below. No code, data or configuration was changed. This is the persistent audit checklist: later sections update the status column when they fix or verify something._

## How to read it

- One row per functionality. Areas A–F follow the audit prompt (§5); area G holds what the repository contains beyond that list.
- **Status** uses the prompt's ten classifications. When a feature is connected for some uses and not others, the status names the missing part and the details say what is connected.
- The prompt names the classifications without defining them. Two are read this way here:
  - `BROKEN_INTEGRATION`: the website calls the backend, but even when the backend answers it shows wrong data. That covers a hardcoded input or "before" value, a constant or browser value in place of the result, and a result under the wrong label.
  - `FRONTEND_DISPLAY_MISSING`: the website calls the backend and shows correct values, but leaves out returned values the operator needs.
  - Values shown only when the backend gives no result do not change the status. They are listed under "What this means", item 4.
- **Backend:** "yes" = the code exists and runs in a service (the Tests column says what was tested); "offline" = code runs only as a manual command-line or notebook step.
- **Website:** "live" = a page that a route reaches calls it; "unmounted" = only code that no route reaches calls it; "no" = nothing calls it.
- **Shown complete:** "no" = the website shows wrong, mock or constant data instead, or nothing; "partial" = some returned values are not shown (checked field by field in section 5); "n/a" = nothing is shown.
- **Tests:** per-file results of the runs below.

## Test runs on the merged tree (2026-12-05)

| Suite | Command | Result |
|---|---|---|
| Drone API, `backend/tests` | `PYTHONPATH=. .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider -W ignore::DeprecationWarning` (from `backend/`) | `2 failed, 354 passed, 1 warning in 50.16s` |
| Root `tests/` (M0, P2/P3, camera, ThermoSense) | `backend/.venv/Scripts/python.exe -m pytest -p no:cacheprovider -rs` | `1 warning, 7 errors in 2.92s`: collection stopped, no test ran |
| Root, continuing past the collection errors | same, plus `--continue-on-collection-errors` | `34 passed, 1 skipped, 1 warning, 7 errors, 5 subtests passed in 56.81s` (the skip is the opt-in live API test) |
| Frontend lint | `npm run lint` | exit 0, no findings |
| Frontend types | `tsc --noEmit --incremental false -p .` | exit 0, no errors |

**Failures and errors (nothing was changed to make them pass):**

1. **Drone, 2 failures:** `test_e2e_integration.py::test_no_frontend_code_in_repository` and `test_m8_feasibility.py::test_no_frontend_files_introduced`. These guards keep the drone work backend-only by looking for web files outside `frontend/`. They now find 11 files that the ThermoSense merge committed under `data/ml/recovery/`: a notebook map (`demonstration/demo_map.html`) and a CatBoost Jupyter widget bundle (`version_diagnostic/share/jupyter/…`, 10 files). Neither is website or backend code. Making them pass needs a decision: exclude `data/` artifacts in the two guards, or remove the bundle from the repository (a teammate's files). The guards also still mention the deleted `demo/`.
2. **Root, 7 collection errors:** `test_fire_targets`, `test_incident_clusters`, `test_incident_geometry`, `test_incident_pipeline`, `test_short_context`, `test_supervised_classifier`, `test_thermal_features` import `backend.app.modules.classification`, which no longer exists: the code moved to `app/modules/classification`. `test_fire_targets` also imports `backend.tools.export_thermal_features`, which is not in the repository. Even with corrected imports, the libraries they use (SciPy, scikit-learn, CatBoost, XGBoost, LightGBM) are not installed in the project environment. None of the ThermoSense tests can run today.
3. **No frontend tests exist.** Lint and type checks are the only frontend checks.

## Overview

| ID | Functionality | Status | Backend | Website | Shown complete | Tests |
|---|---|---|---|---|---|---|
| **A** | **M0: data ingestion and preparation** | | | | | |
| A1 | Canonical organizer bundle: normalization, validation, deduplication, quarantine, quality report, manifest | `API_MISSING` | yes | no | no | `test_ingestion` 14 passed; `test_m0_baseline` 2 passed |
| A2 | Raw-file validation and geofence import into P2/P3 | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_datasets` 3 passed |
| A3 | Thermal detections (FIRMS) for operators | `API_MISSING` | yes (data) | no | no (mock) | via `test_ingestion` |
| A4 | EONET events and geometries | `API_MISSING` | yes (data) | no | n/a | via `test_ingestion` |
| A5 | Organizer weather grid: wind, slope, dryness | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | no (mock, operator inputs) | `test_open_meteo` 8 passed (`/weather/sample`); the grid is used in `test_m8_feasibility` (38 passed + 1 guard failure) |
| A6 | Protected zones (organizer geofences) | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | no (constants) | `test_zones_threats` 3, `test_datasets` 3, `test_terrain_obstacles` 22 passed |
| A7 | Depot profiles | `IMPLEMENTED_AND_INTEGRATED` | yes | live | partial | `test_m8_api` 11, `test_drone_requirements_audit` 21 passed |
| **B** | **P3: incident alerting** | | | | | |
| B1 | Incident records, snapshots and observed footprints | `IMPLEMENTED_BUT_NOT_INTEGRATED` (also `DATA_MISSING`) | yes | unmounted | n/a | `test_api` 2, `test_persistence` 2 passed; `assess-state` and `observed-footprint` have no endpoint test that ran |
| B2 | State assessment and alert generation: NEW, ESCALATED, ZONE_THREATENED; score; deduplication; cooldown; simulated notification | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | unmounted | n/a | `test_alerts` 3, `test_alert_metrics_exact` 1, `test_persistence` 2 passed (module); its endpoint (`assess-state`) only in the skipped live test |
| B3 | Alert list, detail, history and lifecycle: acknowledge, resolve, reopen | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | unmounted (list, acknowledge, resolve) | n/a | `test_alerts` 3 passed (lifecycle, module); `test_api` 2 passed (list, acknowledge); no endpoint test for history, resolve or reopen |
| B4 | Alert metrics | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | unmounted | n/a | `test_alert_metrics_exact` 1, `test_api` 2 passed |
| B5 | Alert and spread configuration | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | unmounted | n/a | no test of the `/config` endpoint found |
| B6 | Synthetic state injection for alert testing | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_api` 2 passed |
| **C** | **P4: UAV mission feasibility (M8)** | | | | | |
| C1 | Simulated UAV profile and launch state | `FRONTEND_DISPLAY_MISSING` | yes | live (overrides sent) | partial | `test_m8_feasibility` 38 + 1 guard failure, `test_m8_api` 11 passed |
| C2 | Preliminary feasibility (every depot, never a GO) | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_m8_api` 11 passed (endpoint); `test_m8_feasibility` (module) |
| C3 | Final route feasibility: decision, status, reasons, durations, battery, wind and gust limits, weather quality, missing inputs | `BROKEN_INTEGRATION` | yes | live (inside the coverage plan) | no | `test_m8_feasibility`, `test_m8_api` 11, `test_drone_requirements_audit` 21 passed |
| C4 | Depot comparison and ranking | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_m8_feasibility`, `test_m9_api` 5 passed |
| C5 | Reachability map | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_m8_api` 11 passed; `test_m8_feasibility` |
| C6 | Adverse-wind check (wind × 1.5 by default) | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_m8_api` 11 passed; `test_m8_feasibility` |
| C7 | Launch windows over a requested horizon | `BROKEN_INTEGRATION` | yes | live | no | `test_drone_ops` 9 passed |
| C8 | Weather source for feasibility: baseline grid or Open-Meteo snapshot | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_open_meteo` 8 passed |
| C9 | Terrain and geofence obstacles | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_terrain_obstacles` 22 passed |
| **D** | **P5: coverage planning and simulated telemetry (M9, M10)** | | | | | |
| D1 | Coverage planning | `BROKEN_INTEGRATION` | yes | live | no | `test_m9_coverage` 27, `test_m9_api` 5 passed |
| D2 | Coverage comparison across depots | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_m9_api` 5 passed |
| D3 | Multi-sortie coverage with coverage memory | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_drone_ops` 9 passed |
| D4 | Mission simulation and states | `IMPLEMENTED_AND_INTEGRATED` | yes | live (not step, require-replan) | partial | `test_m10_simulation` 34, `test_m10_api` 12 passed |
| D5 | Live telemetry (WebSocket and REST history) | `FRONTEND_DISPLAY_MISSING` | yes | live | partial | `test_m10_api` 12, `test_speed_control` 2 passed |
| D6 | Actual covered area of a mission | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | no | `test_m10_api` 12 (endpoint), `test_m10_simulation` 34 passed |
| D7 | Playback speed | `IMPLEMENTED_AND_INTEGRATED` | yes | live | yes | `test_speed_control` 2 passed |
| D8 | Mission replay | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_m10_api` 12 passed |
| D9 | Return to base | `IMPLEMENTED_AND_INTEGRATED` | yes | live | partial | `test_drone_ops` 9 passed |
| **E** | **P6 / M11: scenario injection and replanning** | | | | | |
| E1 | Scenario creation and synthetic event injection (16 event types) | `IMPLEMENTED_BUT_NOT_INTEGRATED` (15 of 16 types) | yes | live (wind only) | partial | `test_m11_scenarios` 38, `test_m11_api` 6 passed |
| E2 | Revisions and before / after comparison | `BROKEN_INTEGRATION` | yes | live (diff fetched) | no | `test_scenario_persistence_diff` 12 passed |
| E3 | Affected modules and recalculated outputs | `FRONTEND_DISPLAY_MISSING` | yes | no | n/a | `test_m11_scenarios`, `test_m11_api` |
| E4 | Launch gate and in-flight replanning (reroute, ground, return) | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_m11_scenarios` 38 passed |
| E5 | Deterministic replay, save / load, import / export, compare, hotspot list | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_scenario_persistence_diff` 12 passed |
| **F** | **M22: predictive medical response and ambulance routing** | | | | | |
| F1 | Hospital ingestion and discovery | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes (SYNTHETIC data) | no | n/a | `test_m22_hospitals` 7 passed |
| F2 | Fire forecasts for M22 (P2 engine reused) | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_m22_forecast` 10 passed |
| F3 | Road network and forecast road exposure | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes (SYNTHETIC data) | no | n/a | `test_m22_roads_exposure` 10 passed |
| F4 | Staging points | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_m22_staging_ranking` 17 passed |
| F5 | Ambulance routing, alternatives, time-dependent validation | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes (local graph) | no | n/a | `test_m22_routing` 19 passed |
| F6 | Ranking with explanations; assessments, revisions, replan, replay | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_m22_api` 18, `test_m22_staging_ranking` 17 passed |
| F7 | Scenario-driven M22 replanning (7 M22 event types) | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | no | n/a | `test_m22_api` 18 passed |
| F8 | Real hospital and road data for the study area; OSRM server | `BLOCKED_BY_EXTERNAL_DEPENDENCY` | no data | no | n/a | — |
| **G** | **In the repository, outside the prompt's list** | | | | | |
| G1 | P1: thermal feature engineering (ThermoSense) | `DATA_MISSING` | offline | no | n/a | `test_thermal_features`, `test_short_context`: not run (collection error) |
| G2 | P1: detection classification (vegetation fire vs stationary source) | `API_MISSING` | offline, outputs committed | no | no (mock) | `test_supervised_classifier`, `test_fire_targets`: not run |
| G3 | P1: clustering into incident candidates (ST-DBSCAN) | `API_MISSING` | offline, outputs committed | no | no (constants) | `test_incident_clusters`, `test_incident_pipeline`: not run |
| G4 | P1: incident footprints (operational and historical GeoJSON) | `API_MISSING` | offline, outputs committed | no | no (constant perimeter) | `test_incident_geometry`, `test_fire_targets`: not run |
| G5 | P1: EONET corroboration | `API_MISSING` | offline, outputs committed | no | n/a | `test_fire_targets`: not run |
| G6 | P1: incident tracking across snapshots (stable ids, merge / split, footprint evolution) | `NOT_IMPLEMENTED` | no | no | n/a | — |
| G7 | P2: weather and terrain retrieval (Open-Meteo; DEM slope and aspect) | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | unmounted | n/a | `test_weather_terrain` 3 passed (module); endpoints only in the skipped live test |
| G8 | P2: fire spread simulation (3 scenarios; 1, 3 and 6 h) | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | unmounted | no (browser model) | `test_propagation` 2 passed (module); endpoints only in the skipped live test |
| G9 | P2: protected-zone intersection and ETI | `BROKEN_INTEGRATION` | yes | live (the call always fails; reply ignored) | no (browser estimate) | `test_zones_threats` 3 passed (module); endpoints only in the skipped live test |
| G10 | P2: protected-zone management (CRUD, GeoJSON import / export, OpenStreetMap import) | `IMPLEMENTED_BUT_NOT_INTEGRATED` | yes | unmounted (list, create) | n/a | `test_zones_threats` 3, `test_datasets` 3 passed (module); endpoints only in the skipped live test |
| G11 | P2: land cover and fuel (ESA WorldCover) | `BLOCKED_BY_EXTERNAL_DEPENDENCY` | optional, off | no | no (operator input) | — |
| G12 | P2: population exposure (WorldPop) | `NOT_IMPLEMENTED` | no (interface only) | no | n/a | — |
| G13 | Mobile camera streaming | `IMPLEMENTED_AND_INTEGRATED` | yes | live | not checked | `test_camera_signaling` 1 passed |
| G14 | Decision radar map (M12) | `PARTIALLY_IMPLEMENTED` | — | live | no | none (frontend) |
| G15 | Incident intelligence panel: evidence, FRP trend, classification reasons, freshness, alert history | `API_MISSING` | — | live (mock) | no | none (frontend) |
| G16 | Timeline separating observed, forecast and scenario time | `PARTIALLY_IMPLEMENTED` | — | live (browser clock) | no | none (frontend) |
| G17 | Report from a frozen revision (M12) | `NOT_IMPLEMENTED` | no | no | n/a | — |
| G18 | Provenance and synthetic labels on the website | `PARTIALLY_IMPLEMENTED` | — | live | no | none (frontend) |
| G19 | Backend availability status | `FRONTEND_DISPLAY_MISSING` | yes | live (drone API only) | partial | none (frontend) |
| G20 | Interface languages (fr, ar, en) | `IMPLEMENTED_AND_INTEGRATED` | — | live | not checked | none (frontend) |

## Details

### A. M0: data ingestion and preparation

| ID | Purpose | Inputs → processing → outputs | Module · data models | API | Expected website location |
|---|---|---|---|---|---|
| A1 | Reproducible cleaned snapshot of the four organizer files, with provenance and quality flags | `data/raw` (4 files) → UTC parsing, coordinate and time validation, exact and key deduplication, quarantine, confidence and satellite normalization, zone lat/lon swap → `data/clean` (baseline B: Parquet, CSV, GeoJSON, JSON, `quality_report.json`, `manifest.json`, `quarantine/`) | `p2p3/ingestion/` (Arrow schemas in `contracts.py`); the drone API reads and verifies B (`modules/baseline/loader.py`, `verify_m0.py`) | none | source, last update and quality next to the data they describe; nothing exists in the cockpit |
| A2 | Validate the 4 raw files and load the 4 geofences into the P2/P3 database | `data/raw` → strict per-row validation → report, `import_rejections`, `protected_zones` | `p2p3/datasets.py`, `cli.py` | `POST /api/v1/testing/validate-datasets` | data-quality view; none live. Its FIRMS counts differ from A1 (section 1, 1.4 item 3) |
| A3 | Show detection time, coordinates, FRP, confidence, satellite and quality flags | `data/clean/detections.parquet` (15,000 rows) | M0 export only | none | map layer 5 and the Intel panel's detection list, both fed today by constants and `MOCK_SATELLITE_DETECTIONS` |
| A4 | Corroborating hazard events | `data/clean/events.parquet`, `event_geometries.geojson` | M0 export only | none | map layer and incident evidence; none today |
| A5 | Wind and terrain proxies used by feasibility and coverage | `weather.parquet` → nearest-site vector lookup with distance and age | drone `modules/weather/sampler.py` (`GridWeather`) | `POST /api/v1/weather/sample` | wind HUD and weather panel, showing the values the backend used; today they show operator inputs and `MOCK_WEATHER_BY_LOCATION` |
| A6 | Protected areas threatened by fire | organizer geofences (lat/lon swapped once) → P2/P3 `protected_zones` (4 rows); drone geofence list | `p2p3/zones.py`; drone `terrain/obstacles.py` | `GET /api/v1/zones` (P2/P3); `GET /api/v1/geofences` (drone) | map layer 1, fed today by `DEFAULT_ZONES` |
| A7 | Depot location and simulated UAV profile | baseline B `depots.json` | drone `core/contracts.py` `Depot` | `GET /api/v1/depots` | map layer 6 and the depot modal (live). When the API does not answer, the constant `DEFAULT_DEPOTS` is shown without a fallback label |

### B. P3: incident alerting

| ID | Purpose | Inputs → processing → outputs | Module · data models | API | Expected website location |
|---|---|---|---|---|---|
| B1 | Persistent incidents with observed footprints and snapshots | API callers only → validated WGS84 geometry, snapshot rows. **Nothing creates incidents from detections; the database holds none** | `p2p3/service.py`, `database.py`; tables `incidents`, `incident_snapshots` | `/api/v1/incidents` (create, list, get, observed footprint, assess state) | cockpit incident selector and Intel panel (constants and mock today); unmounted `FireIncidentsView`, `OverviewView` |
| B2 | Meaningful alerts without repetition | incident snapshot + threats → state comparison, explainable 0–100 score, stable dedup key, cooldown and bypass, inhibition, `SIMULATED` notification → alert rows and audit | `p2p3/alerts.py`, `notifications.py`; tables `alerts`, `alert_events`, `suppressions`, `notification_attempts` | `POST /api/v1/incidents/{id}/assess-state` | the cockpit's place-alert toasts ("Alerte automatique envoyée") and signal history, which today are generated in the browser from the browser threat estimate (`OewCockpit.tsx:757-808`) and never reach P3; unmounted dashboard views |
| B3 | Operator view and actions on alerts | alert id → lifecycle change with audit | `p2p3/alerts.py` | `/api/v1/alerts`, `/{id}`, `/{id}/history`, `/{id}/acknowledge`, `/resolve`, `/reopen` | same as B2 |
| B4 | Generation, suppression, bypass, acknowledgement and critical counts | alert tables → exact counts | `p2p3/database.py` metrics query | `GET /api/v1/alerts/metrics` | unmounted `SettingsView` |
| B5 | Thresholds, weights and spread settings, persisted with history | PATCH body → validated, versioned config | `p2p3/config.py`, table `configuration` | `GET`, `PATCH /api/v1/config` | unmounted `SettingsView` |
| B6 | Reproduce alert situations with synthetic changes | FRP, footprint, spread, wind, ETI, zones → assessment | `p2p3/service.py` | `POST /api/v1/testing/incidents/{id}/inject` | cockpit hotspot modal (local only today) |

### C. P4: UAV mission feasibility (M8)

| ID | Purpose | Inputs → processing → outputs | Module · data models | API | Expected website location |
|---|---|---|---|---|---|
| C1 | The aircraft and launch state used in every decision | depot profile (55 min, 65 km/h, 450 m swath, 42 km/h wind limit, 20 % reserve) + overrides (availability, battery %, gust limit) → effective profile, reported in `FeasibilityResult.inputs_used` | `feasibility/evaluator.py` (`effective_profile`, `resolve_inputs`), `core/contracts.py` | inside C3 and D1 responses | mission sidebar and depot modal: overrides are sent; the profile values are not shown. The UAV name (`ATLAS-RECON-X1`, `CockpitIntelDesktop.tsx:656`) and the 42 km/h limit in the wind modal (`CockpitModals.tsx:222`) are fixed text: they match both depots today but are not read from them |
| C2 | Early screening of every depot by straight-line reach | incident, depots, weather → never-GO preliminary result and ranking | `feasibility/preliminary.py`, `ranking.py` | `POST /api/v1/feasibility/preliminary` | depot modal or sidebar depot list; none today |
| C3 | Explainable simulated GO / NO-GO / UNDETERMINED for the full round trip | route segments + wind + profile → per-segment ground speed, durations, battery proxy, reserve, wind and gust checks → `FeasibilityResult` | `feasibility/{wind,battery,evaluator}.py`; `FeasibilityStatus`, `SimulatedDecision`, `DurationBreakdown` | inside `POST /api/v1/coverage/plan`; `POST /api/v1/feasibility/route` | sidebar decision button and depot modal (durations, reason codes, battery margin). The button reads "GO (simulé)" for `SIMULATED_GO` and "NO GO" for everything else, `UNDETERMINED` included. **It also reads "GO (simulé)" when there is no backend decision at all:** `OewCockpit.tsx:882-885` turns wind above 42 km/h into NO GO in the browser, and otherwise uses the plan's decision or `SIMULATED_GO`. Before flight the "Batterie" tile shows the plan's battery margin, and 24 % without a plan (`OewCockpit.tsx:871-876`). Status, missing inputs, wind and gust constraints and weather quality are not shown |
| C4 | Choose the best depot by margin, coverage and robustness | per-depot results → lexicographic ranking | `feasibility/ranking.py`, coverage compare | `POST /api/v1/feasibility/preliminary`, `POST /api/v1/coverage/compare` | depot modal; none today |
| C5 | Where each depot can reach and return | depot, weather → reachability grid | `feasibility/reachability.py` | `POST /api/v1/depots/{id}/reachability` | map layer; none today |
| C6 | Robustness to stronger wind | same route under `AdverseWeatherConfig` (default: wind × 1.5) → comparison | `feasibility/adverse.py` | option `adverse` of `POST /api/v1/feasibility/preliminary` | depot modal; none today |
| C7 | Next feasible launch times | incident, depot, horizon, step (the cockpit sends 6 h and 60 min) → feasibility per window | `drone_ops/windows.py` | `POST /api/v1/feasibility/launch-windows` | depot modal ("Scanner fenêtres (+6h)"), live. **Always computed for `INC-SYN-001`**, whatever incident the cockpit shows |
| C8 | Use live forecast weather instead of the baseline grid | Open-Meteo request → stored snapshot → weather provider | `weather/open_meteo.py`, `api/weather.py` | `POST /api/v1/weather/open-meteo/snapshots`, `GET /weather/snapshots`, `GET /weather/snapshots/{id}`, `POST /weather/sample` | wind HUD and weather panel (operator values today) |
| C9 | Keep the route clear of terrain and protected zones | DEM snapshot (bundled or Open-Meteo) + geofences → obstacle profile, detours | `terrain/{dem,obstacles}.py` | `/api/v1/terrain/*` (7 operations), `GET /api/v1/geofences` | map layers; none today |

### D. P5: coverage planning and simulated telemetry (M9, M10)

| ID | Purpose | Inputs → processing → outputs | Module · data models | API | Expected website location |
|---|---|---|---|---|---|
| D1 | A lawnmower route that sweeps the incident with the sensor swath | incident polygon (by id for `INC-SYN-001`, otherwise the cockpit's hardcoded perimeter), depot, overrides, weather → lines spaced at swath × (1 − overlap), orientation search, holes and MultiPolygons, partial coverage, priority sector → `CoverageResult` | `coverage/{config,lines,planner}.py`; `CoverageCandidate`, `CoverageResult` | `POST /api/v1/coverage/plan` | map layers 4 and 7, the sidebar coverage bar and "Zone scannée" (live). The default incident `KAB-0412` is planned over the cockpit's constant perimeter. Before flight, "scanned" is the planned coverage; with no plan the bar shows 96 % (`OewCockpit.tsx:863-869`). Not shown: uncovered area, survey lines, gaps, keep-out, candidates |
| D2 | Compare the plan from each depot | incident, depots → candidates per depot | `coverage/planner.py` | `POST /api/v1/coverage/compare` | depot modal; none today |
| D3 | Cover what one battery cannot, over several sorties | incident, depot → sorties with coverage memory | `drone_ops/sorties.py` | `POST /api/v1/coverage/sorties` | sidebar; none today |
| D4 | Deterministic simulated flight and its states | plan → states PLANNED, OUTBOUND, SURVEY, RETURN, COMPLETED, PAUSED, ABORTED, REPLAN_REQUIRED, SIMULATED_MISSION_FAILURE | `simulation/{engine,track,factory}.py`, `api/missions.py` | `/api/v1/missions` (create, list, get, start, pause, resume, abort, restart, run, step, require-replan) | sidebar controls (live; step and require-replan unused) |
| D5 | Watch the simulated flight live | mission → `TelemetrySnapshot` stream | `simulation/engine.py`; `TelemetrySnapshot` | `GET /api/v1/missions/{id}/telemetry`; WebSocket `/telemetry/ws` | sidebar and map (live). Shown: position, battery, battery time, coverage fraction, speed, elapsed time, altitude. Not shown: simulated timestamp, current segment, remaining survey area, covered area, reason codes, heading. Without telemetry, a browser timer moves the drone (`OewCockpit.tsx:565`) |
| D6 | Show what the flight actually covered | traversed survey segments → covered geometry | `simulation/engine.py` (`CoverageModel`) | `GET /api/v1/missions/{id}/coverage`; `covered_area_m2` in telemetry | map layer 4, which shows the planned coverage instead |
| D7 | Change the simulation speed without changing results | speed factor | `api/missions.py` | `POST /api/v1/missions/{id}/speed` | sidebar (live) |
| D8 | Replay a finished mission | mission id → recorded telemetry | `api/missions.py` | `POST /api/v1/missions/{id}/replay` | sidebar; none today |
| D9 | Ground the aircraft and bring it home | mission → return legs, successor mission | `drone_ops/rtb.py` | `POST /api/v1/missions/{id}/return-to-base` | sidebar (live); outcome and reasons appear only in a toast |

### E. P6 / M11: scenario injection and replanning

| ID | Purpose | Inputs → processing → outputs | Module · data models | API | Expected website location |
|---|---|---|---|---|---|
| E1 | Inject synthetic changes mid-crisis | events (NEW_HOTSPOT, wind vector, sustained wind, gust, depot availability, depot limits, depot wind limit, battery, incident footprint, and 7 M22 types) → validated, sequenced, SYNTHETIC, new revision | `scenarios/{events,store,inputs}.py` | `POST /api/v1/scenarios`, `POST /api/v1/scenarios/{id}/events` | wind, hotspot and depot modals. Only wind is sent, always to scenario `cockpit-live` for `INC-SYN-001` (depot availability and battery are set when it is created); the hotspot modal only changes the screen |
| E2 | Compare before and after a change | two revisions → input and output differences | `scenarios/diff.py` | `GET /scenarios/{id}/diff`, `/revisions`, `/revisions/{rev}`, `/compare` | diff modal (live): the "before" values are hardcoded (`OewCockpit.tsx:1873-1881`) and the backend diff is printed as raw JSON |
| E3 | Explain which modules were recomputed | event type → dependency graph → recalculated outputs in the inject response | `scenarios/graph.py`, `outputs.py` | `GET /scenarios/dependency-graph`; `InjectResponse.recalculated` | diff modal; not shown |
| E4 | Decide when to reroute, ground or return | revision + mission state → launch gate or in-flight options | `scenarios/replan.py`, `store.py` | `POST /scenarios/{id}/missions` and replanning on injection | sidebar. The cockpit creates missions outside scenarios, so its injections never replan the flying mission |
| E5 | Reproduce and share scenarios | event log → identical revisions; JSON files | `scenarios/persistence.py`, `store.py` | `/scenarios/{id}/replay`, `/save`, `/export`, `/scenarios/saved`, `/saved/{id}/load`, `/import`, `/compare`, `/{id}/hotspots`, list, get | scenario controls; none today |

### F. M22: predictive medical response and ambulance routing

| ID | Purpose | Inputs → processing → outputs | Module · data models | API | Expected website location |
|---|---|---|---|---|---|
| F1 | Hospitals near the fire, with explicit unknowns | hospital GeoJSON (OSM / Healthsites tags; SYNTHETIC demo set) → attribute states, freshness, exposure, entrances | `medical/{hospitals,discovery}.py`; `medical/contracts.py` | `GET /api/v1/incidents/{id}/medical-response/hospitals`, `GET /medical-response/datasets` | none exists (decision needed: section 1, 1.4 item 1) |
| F2 | Forecast fire revisions for access planning | incident footprint + weather → P2 engine runs in M22's own database → forecast steps | `medical/{forecast,p2_bridge}.py` | `GET /api/v1/medical-response/forecasts/{id}` | same |
| F3 | Which roads the forecast fire may reach, and when | road GeoJSON + forecast → per-segment exposure status and first conflict time (never "damage") | `medical/{roads,road_fire_exposure_analyzer}.py` | `GET /medical-response/assessments/{id}/road-exposure` | same |
| F4 | Safe places to stage ambulances | footprint + forecast + roads → candidate staging points | `medical/fire_access_point_generator.py` | inside assessments | same |
| F5 | Routes and alternatives that stay clear of the forecast fire over time | road graph or OSRM → candidates → time-dependent validation | `medical/{routing,route_validation}.py` | `GET /medical-response/assessments/{id}/routes` | same |
| F6 | Ranked, explained recommendations with revisions | all of the above → weight-free ranking, explanations, revision history | `medical/{ranking,assessment,service,store}.py` | `/medical-response/assessments` (create, list, get, revisions, replan, replay) | same |
| F7 | Re-plan when roads, hospitals or forecasts change | M22 scenario events → consumer → new assessment revision | `medical/scenario_link.py`, `scenarios/extensions.py` | via `POST /api/v1/scenarios/{id}/events` | same |
| F8 | Real-world inputs | not supplied: hospital and road files for the study area (`$OEW_M22_HOSPITAL_FILES`, `$OEW_M22_ROAD_NETWORK_FILES`), an OSRM server (`$OEW_M22_OSRM_URL`) | — | — | — |

### G. In the repository, outside the prompt's list

| ID | Purpose | Inputs → processing → outputs | Module · data models | API | Expected website location |
|---|---|---|---|---|---|
| G1 | Features that separate fires from other heat sources | M0 detections + external archives (FIRMS history, flares, EMSR533, WorldCover, humidity) → feature tables. The tables (`data/derived/thermal/*`) are not in the repository | `app/modules/classification/{__main__,behaviour,sources,providers,collect,short_context}.py` | none | none (offline step) |
| G2 | Label detections as presumed vegetation fire or stationary source | features → CatBoost, policy "Priority Optimized" with thresholds 0.130 / 0.712 (`PROGRESS.md`) → `classified_detections.parquet` (committed) | `classification/{supervised,labels,polygons}.py` | none | Intel panel and map layer 5 (mock today) |
| G3 | Group detections into incident candidates | classified detections → ST-DBSCAN → `clustered_detections.parquet`, `incident_intelligence.csv` (committed) | `classification/{incident_clusters,clustering,incidents}.py` | none | incident selector and Intel panel (constants today) |
| G4 | Estimated thermal footprint per incident | clusters → alpha shape in a local metric projection → `operational_fire_footprints.geojson`, `historical_fire_footprints.geojson` (committed) | `classification/incident_geometry.py` | none | map layer 3 (a constant perimeter today) |
| G5 | Link incidents to EONET events | footprints + EONET → `eonet_matches.csv` (committed) | `classification/wildfire_matches.py` | none | incident evidence; none today |
| G6 | Stable incident identity over time | — (the ThermoSense README states that cross-snapshot identity needs incident tracking) | — | — | incident panel |
| G7 | Weather and terrain for spread | Open-Meteo forecast / archive / elevation → classified weather fields, slope and aspect. Returns HTTP 500 when Open-Meteo is unreachable | `p2p3/{weather,terrain}.py` | `/api/v1/weather/point`, `/weather/incidents/{id}`, `/terrain/point`, `/terrain/incidents/{id}` | weather panel (mock today); unmounted `WeatherIntelligenceView` |
| G8 | Where the fire may spread in 1, 3 and 6 h | incident footprint + weather + fuel + terrain → grid spread, 3 scenarios → projections | `p2p3/propagation.py`; tables `simulation_runs`, `projections` | `POST /api/v1/simulations`, `/simulations/{id}/projections`, `/simulations/{id}/compare` | map layer 2 and impact bar, fed today by the browser model `lib/fireSpreadModel.ts`; unmounted `SpreadPredictionView` |
| G9 | Which protected zones are threatened and when | projections + zones → intersections, ETI per scenario | `p2p3/threats.py`; table `threat_assessments` | `POST /api/v1/threats/{id}/assess`, `GET /api/v1/threats/{id}`; also computed by `POST /simulations` | zone threats and ETI in the cockpit, fed by the browser estimate. When the cockpit shows a place alert it also sends `POST /threats/INC-SYN-001/assess` to P2/P3 (`OewCockpit.tsx:806, 847`); P2/P3 holds no incidents, answers 404, and the reply is ignored |
| G10 | Maintain the protected areas | zone CRUD, GeoJSON import / export, OpenStreetMap (Overpass) import | `p2p3/zones.py` | `/api/v1/zones` (8 operations) | unmounted `ProtectedAreasView` and `SettingsView`; the unreachable `services/api.ts` lists and creates zones |
| G11 | Fuel classes from land cover | optional rasterio + remote tiles; disabled by default (`P2P3_WORLDCOVER_ENABLED=false`); rasterio is not installed | `p2p3/landcover.py` | none | fuel input in the map HUD (operator value today) |
| G12 | People exposed in threatened zones | interface only (`PopulationProvider`); population stays null | `p2p3/zones.py` | — | zone threat details |
| G13 | Real phone video in the drone camera panel | WebRTC; signaling over the P2/P3 WebSocket; in-memory sessions | `p2p3/camera_signaling.py`; `CameraStreamPanel`, `MobileCameraBroadcaster` | `/api/v1/camera/sessions`, `/camera/sessions/{id}`, WebSocket `/camera/ws/{id}` | live |
| G14 | One map with all operational layers | 8 layers: depots (6), route and drone (7) and planned coverage (4) come from the drone API; zones, footprint, hotspots, forecast ellipses and wind arrows come from constants, mock data or the browser model | `CockpitMapCanvas.tsx` | — | live |
| G15 | Explain each incident | Intel panel fed by `data/mockAlgeriaData.ts` | `CockpitIntelDesktop.tsx` | — (P1 outputs have no API; P3 alerts are not called) | live, mock |
| G16 | Keep observation, forecast and scenario time apart | a 0–6 h browser clock drives the map and charts | `OewCockpit.tsx` | — | live |
| G17 | Exportable report of a frozen revision | — | — | — | unmounted `ReportsView` shows alerts and incidents; no report generation exists |
| G18 | Label observed, estimated, forecast and synthetic data | the decision button reads "GO (simulé)" and some toasts say "simulé"; constants, mock data and browser estimates carry no label | cockpit components | — | live |
| G19 | Tell the operator when a backend is down | drone `GET /api/v1/health` once at load → offline flag and toasts; P2/P3 `/health` is not checked by live pages | `OewCockpit.tsx` | `GET /api/v1/health` (drone), `GET /health` (P2/P3) | live (drone API only) |
| G20 | French, Arabic and English interface | `lib/i18n.ts` (`fr`, `ar`, `en`) | — | — | live; right-to-left layout not checked |

## Counts by status

| Status | Rows |
|---|---:|
| `IMPLEMENTED_AND_INTEGRATED` | 6 |
| `IMPLEMENTED_BUT_NOT_INTEGRATED` | 32 |
| `PARTIALLY_IMPLEMENTED` | 3 |
| `API_MISSING` | 8 |
| `DATA_MISSING` | 1 |
| `FRONTEND_DISPLAY_MISSING` | 4 |
| `BROKEN_INTEGRATION` | 5 |
| `NOT_IMPLEMENTED` | 3 |
| `UNKNOWN` | 0 |
| `BLOCKED_BY_EXTERNAL_DEPENDENCY` | 2 |
| **Total** | **64** |

## What this means for the next sections

1. **P2 is missing from the prompt's review list.** Fire spread, threatened zones and ETI (G7–G12) are implemented and their modules are tested, but they are not on the live site, and they feed P3 and M22. They are added to `TODO.md` §4G so they get their own review.
2. **Most of the gap is integration, not implementation:** 32 rows are implemented but no live page uses them (for E1, only the wind event is used), and 8 more have outputs that no API serves.
3. **Five rows show wrong data today**, and section 5 starts with them:
   - C3: a "GO (simulé)" with no backend decision, which breaks the rule that an unknown result is never shown as positive.
   - D1: a constant perimeter for the default incident, and 96 % coverage without a plan.
   - C7: launch windows always for `INC-SYN-001` (the wind injection in E1 has the same problem).
   - E2: hardcoded "before" values.
   - G9: the only live P2/P3 call fails every time.
4. **Invented values appear when a backend result is missing**, and none of them is labelled:
   - `SIMULATED_GO`;
   - 96 % coverage and 24 % battery;
   - the `DEFAULT_DEPOTS` list;
   - a browser-timed flight;
   - place alerts reported as sent ("Alerte automatique envoyée") that no backend produced.
   They belong to `TODO.md` §6 (mock data out of the production path) and §8 (no-data, unknown and stale states).
5. **P2/P3 endpoints with no test that ran:**
   - weather, terrain, simulations, threats and zones;
   - incident `assess-state` and observed footprint;
   - alert history, resolve and reopen;
   - `/config`.
   Their modules are tested, and only the opt-in live test, which was skipped, calls the endpoints.
6. **Correction to section 1:** the live cockpit calls a third P2/P3 operation directly (`POST /threats/{id}/assess`). The section 1 matcher looked only at the API client files. `01-inventory.md`, `TODO.md` §0 and this file are corrected.
7. **Decisions needed from the user before fixing:** the two no-frontend guard tests (exclude `data/` artifacts or remove the widget bundle); the ThermoSense test imports and their missing libraries (installing them needs approval); M22 on the website (section 1, 1.4 item 1).
