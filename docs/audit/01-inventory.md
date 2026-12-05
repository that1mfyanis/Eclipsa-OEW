# Audit section 1: documents read and system inventory

_2026-12-04, on HEAD `3b5c47d8`. Read-only: no code, data or configuration was changed. This file is the output of `TODO.md` section 1 and the input for section 2 (functionality inventory) and section 3 (traceability matrix)._

_Corrected 2026-12-05 during section 2: the live cockpit also calls `POST /api/v1/threats/{incident_id}/assess` directly (sections 3, 5.5 and 6)._

How the facts were collected: documents were read with the file tools; the backend inventory comes from parsing every Python module (classes and public functions) and from grep; the API inventory comes from the live OpenAPI of both running services, matched by method and path against the frontend client code; the website inventory comes from an import graph computed from the four Next.js route files, plus grep of the live components. Line numbers refer to HEAD `3b5c47d8`.

## 1. Documents

### 1.1 Read in this section

| Document | Read | What matters for the audit |
|---|---|---|
| `README.md` | full | Lists `demo/` and `python demo/serve_demo.py`; `demo/` no longer exists. Calls the UI "FORESTGUARD … React Leaflet, Recharts" (true). |
| `OWE.md` | full | French text of the organizer brief (Track 2). Questions 1–6 = P1–P6. |
| `PROJECT_CONTEXT.md` | full | Team architecture contract: P1–P6, M0–M12, shared contracts (§4), proposed API (§6). M12 decision radar: map layers, incident panel, timeline, before/after view, PDF report. |
| `PROGRESS.md` | full | ThermoSense status and handoff: "use the operational GeoJSON as the candidate footprint input for propagation and UAV trajectory planning". Two broken links (see 1.3). |
| `STEP17_README.md` | full | Run commands use `backend.app.modules.classification…` and `backend.tests…`; in this repository the module is `app/modules/classification` and the tests are in `tests/`. |
| `docs/P2-P3-ARCHITECTURE-AND-IMPLEMENTATION.md` | full | P2/P3 data flows, unit contracts, the 14 SQLite tables, external integrations. "Deliberately excludes … the final dashboard and P1/P4/P5/P6." |
| `docs/P2-P3-API-REFERENCE.md` | full | Matches the live API except the 2 camera endpoints (documented in `MOBILE-CAMERA-STREAMING.md`). |
| `docs/P2-P3-ALERT-ENGINE.md` | full | P3 states, thresholds, score factors and their maxima, dedup key, cooldown bypass, audit and metrics. |
| `docs/P2-P3-IMPLEMENTATION-PLAN.md` | full | File plan; no conflicts found. |
| `docs/P2-P3-TESTING.md` | full | Alert scenarios A–I; supplied-data audit by the P2/P3 validator (FIRMS 14,765 valid / 440 rejected). |
| `docs/REAL-API-TEST.md` | full | Opt-in live test (FIRMS map key, Open-Meteo); skipped by default. |
| `docs/MOBILE-CAMERA-STREAMING.md` | full | WebRTC phone camera, signaling over the P2/P3 WebSocket, in-memory session registry. |
| `docs/M0-INGESTION.md` | full | M0 contract m0.1: outputs, fields, metadata, validation policies, audit files. |
| `docs/cdc_functionality_status.md` | full | Stale (see 1.4). |
| `app/modules/classification/README.md` | full | ThermoSense features, classifier, ST-DBSCAN incidents, footprint GeoJSON properties. Commands and links use the former `backend/…` layout (see 1.3). |
| `recovery/thermosense/README.md`, `RECOVERY_REPORT.md` | full | Notebook recovery runner; recovered metrics and outputs. |
| `data/synthetic/README.md` | full | The 15 SYNTHETIC incident polygons used by the drone API. |
| `frontend/AGENTS.md` | full | Next.js version notice only; no frontend specification. |
| Configuration: `.env.example`, `Makefile`, `pyproject.toml`, `backend/pyproject.toml`, `frontend/package.json`, `frontend/next.config.ts` (rewrites), `classification-requirements.txt`, `incident-requirements.txt` | full | `Makefile` target `demo` runs the deleted `demo/serve_demo.py`. `classification-requirements.txt` includes a root `requirements.txt` that does not exist. |
| The pasted audit prompt (sections 1–12, ends inside 12) | full | Governs this audit. |

### 1.2 Written in earlier sessions of this project (drone side): headings re-read, not re-read in full

`IMPLEMENTATION_CHECKPOINT.md`, `IMPLEMENTATION_LOG.md`, `docs/FINAL_REPORT.md`, `docs/drone_checklist.md`, `docs/drone_requirements_audit.md`, `docs/stage1_m0_verification.md`, `docs/api/endpoints.md`, `docs/modules/` (7 files: `drone_ops`, `m8_feasibility`, `m9_coverage`, `m10_simulation`, `m11_scenarios`, `terrain_obstacles`, `weather_open_meteo`), `docs/M22-MEDICAL-RESPONSE.md`. Their subject is the drone API; this audit re-checks that API against its code and OpenAPI instead of against these documents. `docs/FINAL_REPORT.md` §12 still describes the deleted `demo/` viewer.

### 1.3 Referenced but not available

| Missing item | Referenced by | Consequence |
|---|---|---|
| Organizer brief `OEW.pdf` | `docs/cdc_functionality_status.md` | Only the French text in `OWE.md` is in the repository. Whether it is the complete brief cannot be checked. |
| "Master backend prompt (2026-12-04)" | `IMPLEMENTATION_CHECKPOINT.md` ("supersedes `PROJECT_CONTEXT.md` where they conflict") | Chat only, not in the repository. Its precedence cannot be verified from the repository. |
| M22 master implementation prompt; M8–M11 audit prompt; post-merge review prompt | log and checkpoint | Chat only. `docs/M22-MEDICAL-RESPONSE.md` summarizes the M22 one. |
| Frontend specification for the "M7ARI9" cockpit | none | No frontend design or data specification exists in the repository. The only UI requirements are `PROJECT_CONTEXT.md` M12 and this audit prompt. |
| Frontend data dictionary / generated API types | `PROJECT_CONTEXT.md` §6 ("generate OpenAPI and frontend types") | Not done: types are hand-written in `frontend/services/*.ts` and `frontend/types/wildfire.ts`. |
| `backend/app/modules/ingestion/README.md` | `PROGRESS.md` | Missing. M0 is documented in `docs/M0-INGESTION.md`. |
| `app/modules/classification/README.md` under `backend/` | `PROGRESS.md` link | The file is at `app/modules/classification/README.md`. |
| Root `requirements.txt` | `classification-requirements.txt` (`-r requirements.txt`) | Missing; the ThermoSense install command fails as written. |
| ThermoSense feature tables `data/derived/thermal/*` | classification README, `PROGRESS.md`, `STEP17_README.md` | Not in the repository. The classifier and clustering cannot be re-run from the repository alone; their outputs are committed (see 4). |
| `data/ml/improved_v2/organizer_incidents.geojson` | classification README (default output of the incidents CLI) | Not in the repository. |
| `backend/tools/` module `export_thermal_features` | classification README | Not in the repository. |
| Hospital and road datasets for the study area (OSM, Healthsites); an OSRM server | M22 | Not supplied (known; M22 uses SYNTHETIC data only). |
| `contracts.py` link in `docs/M0-INGESTION.md` | that document | Resolves to `docs/contracts.py`; the file is `p2p3/ingestion/contracts.py`. |

### 1.4 Stale or conflicting statements (flagged, not changed)

1. **Website scope vs earlier rules.** The drone and M22 work was done under "backend-only, do not create a frontend" and, for M22, "Do not create React, a frontend, dashboards, CSS, or a separate user interface". This audit prompt (§7) asks to connect the existing website and, where no component exists, add the smallest consistent one. M22 has no website component today. **Adding one needs the user's decision.**
2. **Map library.** `PROJECT_CONTEXT.md` recommends MapLibre GL; the website uses Leaflet (`react-leaflet` 5). The audit prompt says keep the existing architecture, so Leaflet stays.
3. **Two validators for the same raw FIRMS file.** M0 (`p2p3/ingestion`) accepts 15,000 rows and keeps 235 rows with null FRP; the P2/P3 validator (`p2p3/datasets.py`) reports 14,765 valid and 440 rejected (missing or negative FRP rejected). P2/P3 only validates detections (it imports only the geofences), so the numbers do not diverge at runtime, but both are documented.
4. **`docs/cdc_functionality_status.md`** says P1, P2, P3 and the map UI are "not in this repository" and points to `demo/`; all of that changed with the merges (ThermoSense, `p2p3`, `frontend/` present; `demo/` deleted). It also calls `data/clean/` "snapshot A", while the checkpoint records baseline B committed there.
5. **P3 criticality weights** are defined in `docs/P2-P3-ALERT-ENGINE.md` (factor maxima) as configurable prototype choices. `PROJECT_CONTEXT.md` M7 allows "weights are prototype choices"; the organizer brief gives none. Still open in `TODO.md` §4B.
6. **ThermoSense documents** describe commands and paths of the former repository layout (`backend/app/modules/classification`, `backend/tests`, `backend/*-requirements.txt`, `backend.tools`), and the README's relative data links go one directory too high.

## 2. Backend inventory

### 2.1 Services and pipelines

| Unit | Code | How it runs | Port | Storage |
|---|---|---|---|---|
| P2/P3 API (spread, zones, threats, alerts, weather, terrain, camera signaling) | `p2p3/` (FastAPI factory `p2p3.api:create_app`) | `p2p3 serve` (also `init-db`, `validate-data`, `import-data`) | 8000 | SQLite `var/p2p3.sqlite3` |
| Drone API (M8–M11, drone ops, terrain, weather snapshots, M22) | `backend/app/` (`app.main:app`) | uvicorn from `backend/` (the root `app/` package shadows it when started from the repository root) | 8001 | memory, files, M22 SQLite |
| M0 ingestion | `p2p3/ingestion/` | `python -m p2p3.ingestion` (manual CLI) | — | writes `data/clean/` |
| ThermoSense classification, clustering, footprints | `app/modules/classification/` (root `app/`) | manual CLIs; no API | — | reads `data/derived/thermal/*` (absent); outputs committed under `data/ml/` |
| ThermoSense notebook recovery | `recovery/thermosense/` (`run.py`), `training.ipynb`, `recovery/thermosense/training_recovery.ipynb` | manual | — | `data/ml/recovery/` |
| Original M0 (earlier pipeline) | `Desktop/track2_earthwatch/` | gitignored, local copy only; read-only | — | — |

### 2.2 Modules by the prompt's categories

| Category | Where |
|---|---|
| Data ingestion | M0 `p2p3/ingestion/{pipeline,normalize,export,contracts}.py`. P2/P3 `p2p3/datasets.py` (validates the 4 raw files; imports only the geofences). Drone `backend/app/modules/baseline/loader.py` (baseline B from `data/clean`) and `verify_m0.py`. ThermoSense `collect.py` (external archives), `sources.py`, `__main__.py` (feature build), `short_context.py`. M22 `medical/hospitals.py`, `medical/roads.py` (GeoJSON from `$OEW_M22_HOSPITAL_FILES` / `$OEW_M22_ROAD_NETWORK_FILES`), `medical/synthetic.py`. |
| Validation | M0 `normalize.py`; P2/P3 `schemas.py`, `spatial.py`; drone `core/contracts.py`, `modules/incidents/validation.py`, `scenarios/events.py`; M22 `medical/contracts.py`, hospital and road parsers. |
| Calculations and predictions | P2 `propagation.py` (grid spread; OPTIMISTIC / BASELINE / PESSIMISTIC; 1/3/6 h), `threats.py` (intersection, ETI), `weather.py` (IDW), `terrain.py` (slope / aspect), `landcover.py`. P3 `alerts.py`. M8 `feasibility/*` (wind, battery proxy, preliminary, route evaluator, ranking, reachability, adverse). M9 `coverage/*`. ThermoSense `supervised.py` (CatBoost scorer), `behaviour.py`, `incident_clusters.py` (ST-DBSCAN), `incident_geometry.py` (alpha footprint), `polygons.py`, `wildfire_matches.py` (EONET). M22 forecast (P2 engine via `p2_bridge.py`), `road_fire_exposure_analyzer.py`, `route_validation.py`, `ranking.py`, `discovery.py`, `fire_access_point_generator.py`. |
| Simulations | P2 propagation; M10 `simulation/{engine,track,factory}.py`; drone ops `drone_ops/{rtb,sorties,windows}.py`. |
| Scenario injection | M11 `scenarios/*` (events, store, inputs, outputs, graph, diff, persistence, extensions; 16 event types: 9 drone-side and 7 M22). P2/P3 `POST /api/v1/testing/incidents/{id}/inject` (synthetic state changes for P3). |
| Replanning | M11 `scenarios/replan.py` (in-flight) and store re-evaluation; drone ops RTB; M22 `replan` endpoint. |
| Telemetry | M10 engine snapshots; `api/missions.py` REST history and WebSocket. |
| Alerting | P3 `alerts.py` (states, score, dedup, cooldown, lifecycle, audit, metrics), `notifications.py` (`SIMULATED` log adapter; Alertmanager boundary not configured). |
| Background tasks | None scheduled. Only per-connection WebSocket tasks (`api/missions.py:451`) and the camera signaling relay. M0 and ThermoSense are manual CLIs. |
| External integrations | Open-Meteo forecast / archive / elevation (P2/P3 weather and terrain; drone weather snapshots and DEM). Overpass (optional zone import). ESA WorldCover (optional, needs rasterio). NASA FIRMS Area API (opt-in live test only). ThermoSense collector: FIRMS country archives, World Bank flare inventory, Copernicus EMSR533, WorldCover S3, Iowa Mesonet. M22: optional OSRM (`$OEW_M22_OSRM_URL`). Camera: STUN / TURN. |

### 2.3 Data models and schemas

- **P2/P3 SQLite** (`p2p3/database.py`): `schema_version`, `incidents`, `incident_snapshots`, `weather_cache`, `terrain_cache`, `simulation_runs`, `projections`, `protected_zones`, `threat_assessments`, `alerts`, `alert_events`, `suppressions`, `notification_attempts`, `configuration`, `import_rejections`. Matches the architecture document.
- **P2/P3 Pydantic**: `p2p3/schemas.py` (19 classes: weather classification, geometry provenance, scenario, incident state, severity, alert type and lifecycle, GeoJSON geometry, …), plus request models in `api.py` and `camera_signaling.py`.
- **Drone API Pydantic**: `backend/app/core/contracts.py` (34 classes, incl. `DataClassification`, `FeasibilityStatus`, `SimulatedDecision`, `MissionState`, `Provenance`), `modules/medical/contracts.py` (29 classes), `modules/scenarios/events.py`, request / response models in `api/*.py`.
- **M0**: Arrow schemas in `p2p3/ingestion/contracts.py`; field contract in `docs/M0-INGESTION.md`.
- **ThermoSense**: feature dictionary and footprint properties in `app/modules/classification/README.md`.

## 3. API inventory

Source: the live `/openapi.json` of both services on 2026-12-04, matched by method and path against `frontend/services/droneApi.ts`, `cameraStreamingApi.ts` (both used by live pages) and `api.ts` (not reachable from any page), and since the section 2 check also against direct `fetch` calls in components. Two WebSockets are not in OpenAPI:

| WebSocket | Service | Used by |
|---|---|---|
| `/api/v1/missions/{mission_id}/telemetry/ws` | drone API (`api/missions.py:360`) | cockpit (`OewCockpit.tsx:474`) |
| `/api/v1/camera/ws/{session_id}` | P2/P3 (`p2p3/camera_signaling.py:142`) | cockpit camera panel, phone broadcaster page |

- **P2/P3 (port 8000):** 36 operations; called by the live website: 3 (the 2 camera operations and `POST /threats/{incident_id}/assess`, which the cockpit calls directly); called only by unmounted code: 17; called by nothing: 16.
- **Drone API (port 8001):** 66 operations; called by the live website: 18; called only by unmounted code: 0; called by nothing: 48.

#### P2/P3 (port 8000): 36 operations

| Method | Path | Group | Called by the website |
|---|---|---|---|
| POST | `/api/v1/camera/sessions` | camera-streaming | cameraStreamingApi.ts |
| DELETE | `/api/v1/camera/sessions/{session_id}` | camera-streaming | cameraStreamingApi.ts |
| GET | `/health` | - | api.ts (unmounted) |
| GET | `/api/v1/incidents` | incidents | api.ts (unmounted) |
| POST | `/api/v1/incidents` | incidents | api.ts (unmounted) |
| GET | `/api/v1/incidents/{incident_id}` | incidents | — |
| PUT | `/api/v1/incidents/{incident_id}/observed-footprint` | incidents | — |
| POST | `/api/v1/incidents/{incident_id}/assess-state` | incidents | api.ts (unmounted) |
| GET | `/api/v1/weather/incidents/{incident_id}` | weather-terrain | api.ts (unmounted) |
| GET | `/api/v1/weather/point` | weather-terrain | — |
| GET | `/api/v1/terrain/incidents/{incident_id}` | weather-terrain | api.ts (unmounted) |
| GET | `/api/v1/terrain/point` | weather-terrain | — |
| POST | `/api/v1/simulations` | propagation | api.ts (unmounted) |
| GET | `/api/v1/simulations/{incident_id}/projections` | propagation | api.ts (unmounted) |
| GET | `/api/v1/simulations/{incident_id}/compare` | propagation | — |
| GET | `/api/v1/zones` | protected-zones | api.ts (unmounted) |
| POST | `/api/v1/zones` | protected-zones | api.ts (unmounted) |
| GET | `/api/v1/zones/export` | protected-zones | — |
| POST | `/api/v1/zones/import` | protected-zones | — |
| POST | `/api/v1/zones/import-overpass` | protected-zones | — |
| GET | `/api/v1/zones/{zone_id}` | protected-zones | — |
| PATCH | `/api/v1/zones/{zone_id}` | protected-zones | — |
| DELETE | `/api/v1/zones/{zone_id}` | protected-zones | — |
| POST | `/api/v1/threats/{incident_id}/assess` | threats | **live:** `OewCockpit.tsx:806, 847` (direct `fetch` through `/backend`, always `INC-SYN-001`, reply ignored; P2/P3 answers 404 because it holds no incidents); also api.ts (unmounted) |
| GET | `/api/v1/threats/{incident_id}` | threats | api.ts (unmounted) |
| GET | `/api/v1/alerts` | alerts | api.ts (unmounted) |
| GET | `/api/v1/alerts/metrics` | alerts | api.ts (unmounted) |
| GET | `/api/v1/alerts/{alert_id}` | alerts | — |
| GET | `/api/v1/alerts/{alert_id}/history` | alerts | — |
| POST | `/api/v1/alerts/{alert_id}/acknowledge` | alerts | api.ts (unmounted) |
| POST | `/api/v1/alerts/{alert_id}/resolve` | alerts | api.ts (unmounted) |
| POST | `/api/v1/alerts/{alert_id}/reopen` | alerts | — |
| GET | `/api/v1/config` | configuration | api.ts (unmounted) |
| PATCH | `/api/v1/config` | configuration | api.ts (unmounted) |
| POST | `/api/v1/testing/incidents/{incident_id}/inject` | testing | — |
| POST | `/api/v1/testing/validate-datasets` | testing | — |
| WS | `/api/v1/camera/ws/{session_id}` | WebSocket, not in OpenAPI | cameraStreamingApi.ts |

#### Drone API (port 8001): 66 operations

| Method | Path | Group | Called by the website |
|---|---|---|---|
| GET | `/api/v1/health` | feasibility (simulation only) | droneApi.ts |
| GET | `/api/v1/depots` | feasibility (simulation only) | droneApi.ts |
| GET | `/api/v1/incidents` | feasibility (simulation only) | droneApi.ts |
| POST | `/api/v1/feasibility/preliminary` | feasibility (simulation only) | — |
| POST | `/api/v1/feasibility/route` | feasibility (simulation only) | — |
| POST | `/api/v1/depots/{depot_id}/reachability` | feasibility (simulation only) | — |
| POST | `/api/v1/coverage/plan` | coverage (simulation only) | droneApi.ts |
| POST | `/api/v1/coverage/compare` | coverage (simulation only) | — |
| GET | `/api/v1/missions` | missions (simulation only) | — |
| POST | `/api/v1/missions` | missions (simulation only) | droneApi.ts |
| GET | `/api/v1/missions/{mission_id}` | missions (simulation only) | — |
| POST | `/api/v1/missions/{mission_id}/start` | missions (simulation only) | droneApi.ts |
| POST | `/api/v1/missions/{mission_id}/pause` | missions (simulation only) | droneApi.ts |
| POST | `/api/v1/missions/{mission_id}/resume` | missions (simulation only) | droneApi.ts |
| POST | `/api/v1/missions/{mission_id}/abort` | missions (simulation only) | droneApi.ts |
| POST | `/api/v1/missions/{mission_id}/restart` | missions (simulation only) | droneApi.ts |
| POST | `/api/v1/missions/{mission_id}/require-replan` | missions (simulation only) | — |
| POST | `/api/v1/missions/{mission_id}/speed` | missions (simulation only) | droneApi.ts |
| POST | `/api/v1/missions/{mission_id}/step` | missions (simulation only) | — |
| POST | `/api/v1/missions/{mission_id}/run` | missions (simulation only) | droneApi.ts |
| GET | `/api/v1/missions/{mission_id}/telemetry` | missions (simulation only) | droneApi.ts |
| POST | `/api/v1/missions/{mission_id}/replay` | missions (simulation only) | — |
| GET | `/api/v1/missions/{mission_id}/coverage` | missions (simulation only) | — |
| GET | `/api/v1/scenarios/dependency-graph` | scenarios (simulation only) | — |
| GET | `/api/v1/scenarios/compare` | scenarios (simulation only) | — |
| GET | `/api/v1/scenarios/saved` | scenarios (simulation only) | — |
| POST | `/api/v1/scenarios/saved/{scenario_id}/load` | scenarios (simulation only) | — |
| POST | `/api/v1/scenarios/import` | scenarios (simulation only) | — |
| GET | `/api/v1/scenarios` | scenarios (simulation only) | — |
| POST | `/api/v1/scenarios` | scenarios (simulation only) | droneApi.ts |
| GET | `/api/v1/scenarios/{scenario_id}` | scenarios (simulation only) | — |
| GET | `/api/v1/scenarios/{scenario_id}/revisions` | scenarios (simulation only) | — |
| GET | `/api/v1/scenarios/{scenario_id}/revisions/{revision_id}` | scenarios (simulation only) | — |
| GET | `/api/v1/scenarios/{scenario_id}/diff` | scenarios (simulation only) | droneApi.ts |
| POST | `/api/v1/scenarios/{scenario_id}/events` | scenarios (simulation only) | droneApi.ts |
| GET | `/api/v1/scenarios/{scenario_id}/export` | scenarios (simulation only) | — |
| POST | `/api/v1/scenarios/{scenario_id}/save` | scenarios (simulation only) | — |
| POST | `/api/v1/scenarios/{scenario_id}/replay` | scenarios (simulation only) | — |
| GET | `/api/v1/scenarios/{scenario_id}/hotspots` | scenarios (simulation only) | — |
| POST | `/api/v1/scenarios/{scenario_id}/missions` | scenarios (simulation only) | — |
| POST | `/api/v1/weather/open-meteo/snapshots` | weather | — |
| GET | `/api/v1/weather/snapshots` | weather | — |
| GET | `/api/v1/weather/snapshots/{snapshot_id}` | weather | — |
| POST | `/api/v1/weather/sample` | weather | — |
| GET | `/api/v1/terrain/snapshots` | terrain & obstacles (simulation only) | — |
| POST | `/api/v1/terrain/snapshots` | terrain & obstacles (simulation only) | — |
| POST | `/api/v1/terrain/snapshots/bundled/{name}` | terrain & obstacles (simulation only) | — |
| GET | `/api/v1/terrain/snapshots/{snapshot_id}` | terrain & obstacles (simulation only) | — |
| GET | `/api/v1/terrain/snapshots/{snapshot_id}/elevation` | terrain & obstacles (simulation only) | — |
| GET | `/api/v1/terrain/snapshots/{snapshot_id}/keep-out` | terrain & obstacles (simulation only) | — |
| GET | `/api/v1/geofences` | terrain & obstacles (simulation only) | — |
| GET | `/api/v1/terrain/examples` | terrain & obstacles (simulation only) | — |
| POST | `/api/v1/missions/{mission_id}/return-to-base` | drone operations (simulation only) | droneApi.ts |
| POST | `/api/v1/feasibility/launch-windows` | drone operations (simulation only) | droneApi.ts |
| POST | `/api/v1/coverage/sorties` | drone operations (simulation only) | — |
| GET | `/api/v1/medical-response/assessments` | medical response (advisory simulation) | — |
| POST | `/api/v1/medical-response/assessments` | medical response (advisory simulation) | — |
| GET | `/api/v1/medical-response/assessments/{assessment_id}` | medical response (advisory simulation) | — |
| GET | `/api/v1/medical-response/assessments/{assessment_id}/revisions` | medical response (advisory simulation) | — |
| GET | `/api/v1/medical-response/assessments/{assessment_id}/routes` | medical response (advisory simulation) | — |
| GET | `/api/v1/medical-response/assessments/{assessment_id}/road-exposure` | medical response (advisory simulation) | — |
| POST | `/api/v1/medical-response/assessments/{assessment_id}/replan` | medical response (advisory simulation) | — |
| POST | `/api/v1/medical-response/assessments/{assessment_id}/replay` | medical response (advisory simulation) | — |
| GET | `/api/v1/medical-response/forecasts/{forecast_id}` | medical response (advisory simulation) | — |
| GET | `/api/v1/medical-response/datasets` | medical response (advisory simulation) | — |
| GET | `/api/v1/incidents/{incident_id}/medical-response/hospitals` | medical response (advisory simulation) | — |
| WS | `/api/v1/missions/{mission_id}/telemetry/ws` | WebSocket, not in OpenAPI | droneApi.ts |

## 4. Storage inventory

| Store | Kind | Content on 2026-12-04 | Survives a restart |
|---|---|---|---|
| `var/p2p3.sqlite3` | SQLite, P2/P3 (gitignored) | 4 `protected_zones` (GF-01…GF-04); **0** incidents, snapshots, simulation runs, projections, threat assessments and alerts | yes |
| `var/m22_p2_forecasts.sqlite3` | SQLite, M22's own copy of the P2 schema (gitignored) | 1 incident, 1 simulation run, 36 projections (from the live assessment created on 2026-12-04) | yes |
| Drone API process memory | Python objects | baseline B state (depots, weather grid, 15 SYNTHETIC incidents); missions (`api/missions.py` `REGISTRY`); scenarios (`api/scenarios.py` store); weather snapshots (`api/weather.py`); terrain snapshots and geofences (`terrain/obstacles.py`); M22 assessments (`medical/store.py`, optional JSON-lines journal in `$OEW_M22_ASSESSMENT_DIR`, off by default) | no (except saved scenarios and the optional journal) |
| P2/P3 process memory | Python objects | camera sessions (TTL 600 s) | no |
| `data/raw/` | 4 organizer files, tracked, immutable | — | — |
| `data/clean/` | baseline B (21 tracked files incl. `quarantine/`, `quality_report.json`, `manifest.json`) | read by the drone API | — |
| `data/derived/m0_repro_b/` | byte-identical copy of B (untracked) | — | — |
| `data/quarantine/` | 10 CSV ledgers in the older snapshot-A format (untracked) | not read by any service | — |
| `data/synthetic/` | 15 SYNTHETIC incident polygons, their validation report, terrain examples | read by the drone API | — |
| `data/external/dem_kabylie_0p02.json` | Copernicus GLO-90 DEM extract (tracked) | bundled terrain snapshot | — |
| `data/annotations/thermal_labels.csv` | ThermoSense review labels (tracked) | not read by any service | — |
| `data/ml/` | 219 tracked ThermoSense artifacts, incl. `recovery/thermosense_amse/short_history/incidents/footprints/{operational,historical}_fire_footprints.geojson` and `organizer_inference/classified_detections.parquet` | **not read by any service** | — |
| `data/scenarios/` | saved M11 scenarios (`$OEW_SCENARIO_DIR`); `DEMO-2.json` (untracked) | read on load | yes |
| Website | React state only; no `localStorage`, no cache | — | no |

## 5. Website inventory

### 5.1 Routes and navigation

| Route | File | Content |
|---|---|---|
| `/` | `app/page.tsx` | Landing page; two links to `/cockpit`. |
| `/cockpit` | `app/cockpit/page.tsx` → `components/cockpit/OewCockpit.tsx` (1,896 lines) | The operational cockpit. Link back to `/`. |
| `/camera/broadcast/[sessionId]` | `components/camera/MobileCameraBroadcaster.tsx` | Phone camera broadcaster (opened from a QR code). |

Proxy (`next.config.ts`): `/backend/*` → P2/P3 (`BACKEND_URL`, port 8000); `/drone-api/*` → drone API (`DRONE_BACKEND_URL`, port 8001).

### 5.2 Reachable and unreachable code

- **Reached from the routes (22 files):** the 4 route files; `components/cockpit/` (`OewCockpit`, `CockpitMap`, `CockpitMapCanvas`, `CockpitIntelDesktop`, `CockpitModals`, `DroneMissionSidebar`, `CameraStreamPanel`, `MobileCameraConnectModal`); `components/camera/MobileCameraBroadcaster`; `components/landing/MotionShowcase`; `components/cosmic/CosmicBackdrop`; `data/mockAlgeriaData.ts`; `lib/fireSpreadModel.ts`, `lib/i18n.ts`, `lib/utils.ts`; `services/droneApi.ts`, `services/cameraStreamingApi.ts`; `types/wildfire.ts`.
- **Not reached from any route (36 code files):** `components/views/*` (10 views), `components/layout/*` (4), `components/dashboard/*` (4), `components/incidents/*` (3), `components/map/*` (6), `components/prediction/*` (5), `components/analytics/*` (2), `store/useCommandStore.tsx`, `services/api.ts` (the P2/P3 client).

### 5.3 API clients and data fetching

| Client | Reached | Operations | Notes |
|---|---|---|---|
| `services/droneApi.ts` | yes | 18 of 66 drone operations + telemetry WebSocket | `health`, `listDepots`, `planCoverage`, `createMission`, `commandMission` (start / pause / resume / abort / restart / run), `setMissionSpeed`, `getTelemetry`, `wsUrlForMission`, `returnToBase`, `launchWindows`, `createScenarioAndInjectWind` (create + events + diff). |
| `services/cameraStreamingApi.ts` | yes | 2 of 36 P2/P3 operations + camera WebSocket | create / delete camera session. |
| `services/api.ts` | **no** | 18 P2/P3 operations | incidents, zones, simulations, projections, threats, alerts (list, metrics, acknowledge, resolve), config, weather, terrain, `/health`; also seeds zones, incidents and simulations from frontend data. |

Refresh: the cockpit opens the telemetry WebSocket and also polls `GET …/telemetry` while playing (`OewCockpit.tsx:512`). Nothing else is refreshed.

### 5.4 State management

The cockpit keeps everything in local React state in `OewCockpit.tsx` (43 `useState`, 7 `useEffect`). No global store on the live routes; `store/useCommandStore.tsx` (React context) is unreachable.

### 5.5 Where the live cockpit's information comes from

| Information | Source | From a backend? |
|---|---|---|
| Map centre, observed perimeter (`DEFAULT_OBSERVED_PERIMETER` / `DEFAULT_OBSERVED_GEOJSON`), protected zones (`DEFAULT_ZONES`), hotspots (`DEFAULT_HOTSPOTS`), FRP chart series (`frpSeries`, 12h–14h30) | constants in `OewCockpit.tsx` | no |
| Intel panel: incidents, satellite detections, weather by location and its wind / humidity chart | `MOCK_INCIDENTS`, `MOCK_SATELLITE_DETECTIONS`, `MOCK_WEATHER_BY_LOCATION` (`data/mockAlgeriaData.ts`) | no |
| Spread contours +1 h / +3 h / +6 h, rate of spread, zone threats and ETI, place ecology presets | browser model `lib/fireSpreadModel.ts` | no |
| Wind, slope, temperature, humidity, fuel, dryness | operator inputs with hardcoded defaults | no |
| Depots | `DEFAULT_DEPOTS` constant, replaced by `GET /depots` when the drone API answers | yes, with fallback |
| Coverage plan, route, planned covered geometry | `POST /coverage/plan`: by id for `INC-SYN-001`, otherwise with the hardcoded `DEFAULT_OBSERVED_GEOJSON` | yes |
| Mission decision (GO button) | the coverage plan's `feasibility.decision`; the browser forces NO GO above 42 km/h and shows `SIMULATED_GO` when there is no plan (`OewCockpit.tsx:882-885`) | yes, with a constant fallback |
| Coverage bar and battery tile | telemetry, else the coverage plan; 96 % and 24 % when neither exists (`OewCockpit.tsx:863-876`) | yes, with constant fallbacks |
| Mission state, telemetry, drone position | drone API missions + WebSocket; without telemetry a browser timer advances a local flight clock (`OewCockpit.tsx:565`) | yes, with a local fallback |
| Launch windows | `POST /feasibility/launch-windows` with incident `INC-SYN-001` hardcoded | yes |
| Wind change | scenario create + events + diff for `INC-SYN-001`, then a new coverage plan | yes |
| Depot change (modal) | new coverage plan with depot / availability / battery / gust overrides | yes |
| Hotspot injection (modal) | local only: adds `FIRMS-SYN-n` to the map and a point to the FRP chart; not sent to the drone API's NEW_HOTSPOT event | no |
| Phone camera | P2/P3 camera sessions and WebSocket | yes |
| Place alerts ("Alerte automatique envoyée"), signal history, resend | generated in the browser from the browser threat estimate (`OewCockpit.tsx:757-850`); each one also sends `POST /threats/INC-SYN-001/assess` to P2/P3, which answers 404 | no |

### 5.6 Map (`CockpitMapCanvas.tsx`, react-leaflet)

| # | Layer | Data |
|---|---|---|
| 1 | Protected zones | `DEFAULT_ZONES` (constant) |
| 2 | Forecast ellipses +1 h / +3 h / +6 h | browser spread model |
| 3 | Observed / estimated footprint | `DEFAULT_OBSERVED_PERIMETER` (constant) |
| 4 | "Scanned UAV coverage swath" | `coveragePlan.covered_geometry`, the **planned** coverage from the drone API |
| 5 | Satellite hotspots | `DEFAULT_HOTSPOTS` + locally injected points |
| 6 | UAV depots | drone API depots (constant fallback) |
| 7 | Lawnmower route + moving drone | drone API route segments + telemetry position |
| 8 | Wind vector arrows | operator wind input |

Base maps: Esri World Imagery, OpenStreetMap, Esri Dark Gray (external tiles). Map HUD: north arrow, wind dial with numeric inputs, endangered-place controls, impact bar (ROS and +1/+3/+6 h areas), base-map switcher, layer toggles, legend strip.

### 5.7 Panels, charts, tables, modals, forms, filters

- **Panels:** map HUD; `CockpitIntelDesktop` (place and incident intelligence, weather, detections, wind / humidity chart); `DroneMissionSidebar` (mission controls, GO / NO GO, coverage %, return battery, scanned area, telemetry); `CameraStreamPanel`; `MobileCameraConnectModal` (QR code).
- **Charts:** Recharts line charts: wind speed and humidity (`CockpitIntelDesktop.tsx`, mock weather) and FRP (`OewCockpit.tsx`, constant series).
- **Tables:** none. **Pagination:** none. **Filters:** incident selector and layer toggles only.
- **Modals** (`CockpitModals.tsx`): wind, hotspot, depot, diff (before / after).
- **Form controls:** 20 inputs (map HUD 11, modals 8, cockpit 1), 2 selects, about 54 buttons.

### 5.8 Loading, error, empty and stale states

- A `droneBackendOnline` flag and toasts (for example "Backend Drone Ops hors ligne"); the camera panel has its own error state.
- Several calls drop errors silently with `.catch(() => null)` (`OewCockpit.tsx:535, 808, 849, 956, 1728`).
- No loading indicator for planning, feasibility or launch windows; no empty states; no stale-data indicators; no data-source or last-update labels on the cockpit's mock and constant data.

### 5.9 Frontend tests

None. `devDependencies` contain only ESLint, TypeScript, Tailwind and type packages.

## 6. Leads for the next sections (facts only, no fixes)

1. **P1 (M1–M3) exists offline only.** ThermoSense outputs (classified detections, clusters, operational footprints) are committed under `data/ml/` but no API serves them and no service reads them. P2/P3 incidents can only be created through its API, and its database holds none today.
2. **P2 and P3 reach the live website through one call only, and it always fails** (`POST /threats/INC-SYN-001/assess`, reply ignored); everything else goes through unreachable code. The live cockpit shows a browser spread model, constants and browser-made place alerts instead.
3. **The drone API is the only backend behind the live cockpit's operational panels**, and it plans over either `INC-SYN-001` or the hardcoded perimeter.
4. **M22 has no website presence** and needs the decision in 1.4 item 1.
5. **Mock data in the production path:** `data/mockAlgeriaData.ts`, the cockpit constants, the FRP series and the local hotspot injection.
6. **Map layer 4 is labelled "scanned"** but shows the planned coverage.
7. **Silent error handling** at five call sites; no stale or source indicators.
