# OEW — TODO: master audit and full website integration

Source: the "OEW Master Audit & Full Integration Prompt" pasted by the user on 2026-12-04. The paste ends in
section 12 ("…flag it instead of silently choosing"); anything after that point is not captured here.
This list replaced the previous TODO on 2026-12-04 at the user's request (old list: `git show 4c2f393e:TODO.md`).

Legend: `[ ]` to do · `[x]` done and verified · `[!]` blocked · `[?]` needs a decision

Rules for every item (from the prompt):
- Read before changing anything. Never claim to have read a document that is not available.
- A backend function is not a website feature until its data is processed, exposed, fetched and displayed.
- Fix the cause along SOURCE → INGESTION → VALIDATION → DATABASE → SERVICE → API → FETCH → STATE → DISPLAY, not the symptom.
- No redesign, no new frontend framework, no decorative elements without data, no hardcoded mock data outside a labelled demo mode.
- Never turn an unavailable value into zero, false or a fabricated measurement. UNKNOWN is never shown as positive.
- Synthetic data is always labelled. A forecast is never shown as an observation. Forecast road exposure is not road damage. A route that passes software checks is not proof of real-world safety.
- Drone operations stay offline simulation: no physical UAV control, no real dispatch.
- Test results are reported only if the tests actually ran. External services use deterministic fixtures.

## 0. Starting point (facts verified 2026-12-04 on HEAD 3b5c47d8; not the audit itself)
- Live website routes: `/` (landing), `/cockpit` (`components/cockpit/OewCockpit.tsx`), `/camera/broadcast/[sessionId]` (phone camera). Nothing else is mounted.
- Not reachable from any route: `components/layout/DashboardLayout.tsx`, `components/views/*` (10 views), `components/dashboard/*`, `components/incidents/*`, `components/map/FireMap*`, `store/useCommandStore.tsx` and the P2/P3 client `services/api.ts` (full list of 36 files: `docs/audit/01-inventory.md` 5.2).
- The cockpit's incidents (KAB-0412, INC-SYN-001, INC-DZ-2601), zones, spread contours (+1 h / +3 h / +6 h areas) and threat ETIs come from a built-in Kabylie dataset (constants in `OewCockpit.tsx`, mock data in `data/mockAlgeriaData.ts` used by `CockpitIntelDesktop.tsx`) and a browser-side spread model (`lib/fireSpreadModel.ts`), not from P2/P3.
- The scenario before/after comparison uses a hardcoded "before" snapshot (`OewCockpit.tsx:1873-1881`: wind 28 km/h from 315°, battery 100 %, SIMULATED_GO, coverage 96 %, return battery 24 %, ETI "1 h 50 min") instead of the previous revision; the drone API diff is already fetched (`scenarioDiffRaw`).
- The mission button shows "NO GO" for both SIMULATED_NO_GO and SIMULATED_UNDETERMINED (`DroneMissionSidebar.tsx:186-187`): unknown is not shown as positive, but it is not shown as unknown either.
- Website → drone API (`/drone-api` proxy): the client code (`services/droneApi.ts`) uses 18 of the 66 operations in the drone API's OpenAPI list, plus the telemetry WebSocket: health, depots, incidents, coverage plan, launch windows, mission create / start / pause / resume / abort / restart / run / speed / telemetry / return to base, scenario create / events / diff. Not used: 48, including all 11 M22 operations, feasibility preliminary and route, depot reachability, coverage compare and sorties, mission list / detail / step / replay / coverage / require-replan, scenario list / detail / revisions / replay / compare / dependency graph / hotspots / save / load / import / export, weather and terrain snapshots, geofences.
- Website → P2/P3 API (`/backend` proxy): the 2 camera-session operations (create, delete) plus the camera signaling WebSocket, and `POST /threats/{id}/assess`, which the cockpit sends for `INC-SYN-001` whenever it shows a place alert. That call always fails (404: P2/P3 holds no incidents) and its reply is ignored. Not used by the live site: 33 of 36, including incidents, simulations (P2 spread), reading threats, zones, alerts (P3), config, weather and terrain. (Corrected 2026-12-05; section 1 first counted 2.)
- Live check: a simulated mission started from the cockpit streams WebSocket telemetry from the drone API (coverage, battery, speed and scanned area update).
- The drone API must be started from `backend/` (Makefile) or with `--app-dir backend`: the root `app/` package (ThermoSense, `app/modules/classification`) shadows `backend/app` when started from the repository root.
- The test suites have not been run on the merged tree (HEAD 3b5c47d8) yet.

## 1. Read everything first (no code changes)
Done 2026-12-04 (read-only): output in `docs/audit/01-inventory.md`.
- [x] Root docs: README.md, OWE.md, PROJECT_CONTEXT.md, PROGRESS.md, STEP17_README.md, IMPLEMENTATION_CHECKPOINT.md, IMPLEMENTATION_LOG.md (the checkpoint and log are kept by this work; headings re-read)
- [x] docs/: FINAL_REPORT.md, M0-INGESTION.md, P2-P3-ARCHITECTURE-AND-IMPLEMENTATION.md, P2-P3-API-REFERENCE.md, P2-P3-ALERT-ENGINE.md, P2-P3-IMPLEMENTATION-PLAN.md, P2-P3-TESTING.md, REAL-API-TEST.md, M22-MEDICAL-RESPONSE.md, MOBILE-CAMERA-STREAMING.md, cdc_functionality_status.md, drone_checklist.md, drone_requirements_audit.md, stage1_m0_verification.md, api/endpoints.md, modules/*.md (7 files) (teammate documents in full; the drone-side documents written in earlier sessions: headings re-read)
- [x] Other READMEs: app/modules/classification/README.md, recovery/thermosense/README.md, data/synthetic/README.md, frontend/AGENTS.md
- [x] List every specification that is referenced but not in the repository (for example the M22 master prompt and the organizer CDC) and say so in the report
- [x] Backend inventory: `p2p3/` (P2 spread, P3 threats and alerts, ingestion, weather, terrain, zones, camera signaling), `backend/app` (M8–M11, drone ops, terrain, weather, M22), root `app/modules/classification` (ThermoSense), the M0 pipeline (nested `Desktop/track2_earthwatch`, read-only)
- [x] API inventory from the live OpenAPI of both services (P2/P3 36 operations, drone API 66 operations), plus the WebSockets, which OpenAPI does not list (mission telemetry, camera signaling)
- [x] Storage inventory: P2/P3 SQLite (`var/p2p3.sqlite3`), M22 forecast database, in-memory stores (missions, scenarios, assessments), scenario files (`data/scenarios`), baseline B (`data/clean`)
- [x] Website inventory: routes, components, API clients (`services/droneApi.ts`, `services/api.ts`, `services/cameraStreamingApi.ts`), state (`store/useCommandStore.tsx`, cockpit local state), map layers, tables, charts, panels, filters, loading / error / empty states, forms, navigation
- [ ] Found while reading: stale or broken documentation (README and Makefile still use the deleted `demo/`; `docs/cdc_functionality_status.md`; `docs/FINAL_REPORT.md` §12; links and run commands in `PROGRESS.md`, `STEP17_README.md` and the ThermoSense README; missing root `requirements.txt`). Several are teammate documents: fix only with the user's OK (inventory 1.3 and 1.4)

## 2. Functionality inventory (deliverable)
Done 2026-12-05 (read-only): output in `docs/audit/02-functionality-inventory.md` (64 functionalities; test baseline in §10).
- [x] One row per functionality: name, purpose, inputs, processing, backend module, data models, endpoints, outputs, expected website location, implemented, connected, displayed data complete, tests pass
- [x] Classify each one: IMPLEMENTED_AND_INTEGRATED · IMPLEMENTED_BUT_NOT_INTEGRATED · PARTIALLY_IMPLEMENTED · API_MISSING · DATA_MISSING · FRONTEND_DISPLAY_MISSING · BROKEN_INTEGRATION · NOT_IMPLEMENTED · UNKNOWN · BLOCKED_BY_EXTERNAL_DEPENDENCY
- [x] Keep the inventory as a persistent audit checklist file

## 3. Data traceability matrix (deliverable)
Done 2026-12-05 (read-only): output in `docs/audit/03-traceability-matrix.md` (75 fields, each with the layer of its real cause).
- [x] For every important field: source → ingestion → validation → storage → service → API → fetch → state → display
- [x] Per field: origin, transformations, storage, API, fetched, mapped correctly, displayed, units and format, timestamps and provenance kept, missing values handled
- [x] Locate the real cause of each gap (backend, API, fetching, mapping or display)

## 4. Functionality reviews (one at a time)
Output: `docs/audit/04-reviews.md`, one part per functionality. Reviews A, B and C done 2026-12-05 (code changed, not committed).

### A. M0 — data ingestion and preparation
- [x] Review FIRMS detections, EONET events, weather, terrain, AOI, coordinate systems, timestamp normalisation, validation, duplicates, quality reports, missing data, quarantined records, provenance, dataset update times
- [x] Website shows: source, last update, detection times, coordinates, data quality, confidence or quality indicators where they exist, missing or stale data, processing status (relevant information, with access to details; no raw dumps)
  - Done 2026-12-05: the drone API serves baseline B read-only (`/api/v1/baseline`: status, quality, quarantine, detections, detection detail, EONET events; 19 tests).
  - The map's detections and the Intel detection card now show the real M0 detections: time, coordinates, FRP or "inconnue", confidence, satellite, quality flags, source and row. They also show the source, `as_of`, the integrity check and the counts. Nothing is drawn when the API is unavailable.
  - Follow-up: report and paginated quarantine details are now connected in the Intel detection card. Verified in Edge on /cockpit: expanded the report, selected weather duplicates and advanced from 1–10 to 11–20 of 227. The section 7 EONET layer rendered seven geometries.
- [x] Moved out of A: weather values and freshness (A.5, A.7) to C, after decision C.6; the protected zones (A.8) to B, with the place alerts

### B. P3 — incident alerting
- [x] Review new incident alerts, escalation, newly threatened zones, stable incident ids, severity, FRP or footprint changes, geometric intersections, deduplication, suppressed alerts, history, acknowledgement, audit trail
- [x] Website shows: new and escalated incidents, threatened zones, alert type, severity, creation time, last update, acknowledgement, history, suppression where relevant
  - Done 2026-12-05. Root cause: nothing created P3 incidents. New `p2p3/incident_import.py` turns the 3 P1 operational footprints into P3 incidents, runs P2 spread and threats, and gives P3 one snapshot each. It runs at `p2p3 serve` (background) and as `p2p3 import-incidents`; 6 tests.
  - P3 now gives `suppressed_repetitions` and `last_suppressed_at` per alert.
  - The cockpit reads zones, incidents, threats, alerts and metrics every 30 s:
    - **Map:** dashed P1 footprints, and zone tooltips with the P2/P3 status.
    - **Intel cards:** "Zones protégées" and "Alertes P3", with acknowledgement, details and history.
  - Checked live: 7 alerts, acknowledgement, offline fallback, restart.
  - Not checked live: ESCALATED and the new-alert toast (they would need a synthetic injection into the store).
- [x] An unchanged repeated alert never appears as a new incident; an escalation or newly threatened zone is never lost to deduplication (per-zone keys, severity rise bypasses the cooldown; module tests, plus the new per-alert suppression test; a second import changes nothing)
- [x] P3 severity decision (2026-12-05, delegated). Keep the configurable score thresholds. OWE.md requires immediate notification for a newly crossed geofence. PROJECT_CONTEXT.md M7 specifies explainable weighted criticality. Each new zone already creates an independent alert. Zone criticality remains a separate visible input. Four alert and metrics tests passed.
- [x] M7 missing score inputs: triggering measurements record missing inputs and affected zone ids. Intel alert details read them. The persistence regression covers unknown vs zero population on two independent zone alerts and a repeated assessment.
- [x] M7 deduplicates by scenario (2026-12-05): snapshots, comparisons, repeat suppression, condition keys and alert keys include `scenario_id`; non-baseline evaluations cannot overwrite baseline incident state. Schema v2 migrates existing rows to `baseline` atomically and preserves alerts, acknowledgements, history and suppressions. The alert API defaults to baseline and accepts an explicit scenario filter. Forty-four runnable P2/P3 regressions pass.
- [ ] Incident FRP: `frp_mw` stays null for imported incidents (no aggregate specified), so FRP-increase escalation cannot fire for them; the window's FRP statistics are kept in the snapshot
- [x] The cockpit's place alerts ("Alerte automatique envoyée", signal history, resend) are made in the browser from its own threat estimate and reported as sent; no P3 alert stands behind them (inventory B2). Removed 2026-12-05, with their `INC-SYN-001/assess` posts
- [x] Zones (from review A, A.8): the cockpit now draws the 4 organizer zones from P2/P3 with their organizer criticality, or the drone API's M0 copy when P2/P3 is down
- [x] The incident panel's "FRP (MW)" chart and "Preuves" now come from M0: the detections inside the displayed perimeter and the EONET events in its box (both 0 for the constant perimeter, and the screen says so)

### C. P4 — UAV mission feasibility
- [x] Review the synthetic profile, autonomy, airspeed, swath, wind and gust limits, battery reserve, depot availability and battery, outbound / survey / turn / return durations, weather freshness, wind calculations, preliminary and final feasibility
- [x] Website shows: profile, depot, battery, available simulated flight time, weather, wind direction and speed, gusts, outbound / survey / return times, reserve, status, reasons for infeasibility, missing inputs
  - Done 2026-12-05, frontend only (the backend is unchanged). Root cause: the cockpit sent an assumed available depot and a full battery as operator input, so the backend returned GO. The browser also made its own decision.
  - Now availability and battery start unknown, and the operator can set them as labelled simulated values.
  - The decision is the backend's. The sidebar's "Faisabilité P4" block and the depot window's details show status, reasons in words, the wind with direction, grid point and distance, the time, durations, battery budget, gusts, weather freshness and each input with its source.
  - Launch windows use the backend's fields and the displayed perimeter.
  - Checked live: default NON DÉTERMINÉ, simulated GO, launch windows, mission start, drone API offline.
- [x] Statuses as returned (SIMULATION_FEASIBLE / SIMULATION_INFEASIBLE / UNKNOWN; decisions SIMULATED_GO / SIMULATED_NO_GO / SIMULATED_UNDETERMINED); UNKNOWN is never shown as positive and is shown as unknown ("NON DÉTERMINÉ", "Inconnu : données manquantes"; "Décision indisponible" with no plan). The start button does not start a mission without a GO, and says why
- [x] The decision button reads "GO (simulé)" when there is no backend decision and "NO GO" for UNDETERMINED; the browser also forces NO GO above 42 km/h (`OewCockpit.tsx:882-885`, inventory C3). Fixed 2026-12-05: the browser rule is removed
- [x] Which wind and time the decision uses. Decided 2026-12-05 (my choice, per the CDC; reversible in E):
  - The decision shown is the backend's, made with the M0 weather at the M0 time (2026-12-01T23:00Z). The screen shows that wind (speed, direction, grid point, distance) and that time.
  - The operator's wind feeds only the browser spread model, and its toast says so. Sending it into the decision goes through M11 scenarios (section E).
- [x] Weather on the website (from review A, A.5 and A.7): the values and freshness the backend used (`weather_quality`: `max_age_s`, `stale`, `too_far`, `missing`) are shown in the depot window's details
- [x] Gust policy: decided at Stage 3 (flag, not block). The screen now says "signalé, ne bloque pas la décision"
- [ ] Not on the website: the preliminary endpoint, depot compare and ranking, reachability, the adverse-wind check (C2, C4–C6) and the Open-Meteo snapshots (C8)
- [ ] The wind window (unreachable) still says "Limite Atlas-Recon-X1: 42 km/h" and "recalcule la faisabilité UAV" (with section E)

### D. P5 — coverage planning and simulated telemetry
Review D verified on 2026-12-05. The active incident, evidence, coverage plan, launch windows and mission share the same target. Browser verification covered a P1 footprint, a registered synthetic Polygon and MultiPolygon, a delayed superseded plan and a simulated flight through pause, replay, resume and reset.
- [x] Review the incident polygon, survey target, Polygon / MultiPolygon support, orientation, lanes, overlap, covered and uncovered area, gaps, outbound and return routes, turns, duration, telemetry, mission states, pause / resume, replay, simulation speed, remaining area, battery budget
- [x] Website shows: survey target, planned geometry, covered and uncovered area, coverage %, remaining area, progress, current position, current segment, speed, battery, remaining time budget, mission state, telemetry timestamps, simulation revision
- [x] Outbound, return, paused and turning segments never count as survey coverage; verified with M9/M10 tests including test_no_coverage_outside_survey_legs and test_no_coverage_or_time_during_pause. Missing coverage is shown as unknown.
- [x] P5 defaults to the first available P1 incident. KAB-0412 remains an explicit synthetic demo. Coverage comes from the plan or active mission; missing coverage is unknown.
- [x] Speed, elapsed time, altitude and position come from mission telemetry. Missing readings are shown as unknown; a local flight is never started.
- [x] FIRMS evidence is queried for the selected footprint, paged and filtered across polygon parts and holes. EONET evidence uses the same bounds.
- [x] P3 incidents and registered synthetic drone targets are selectable. Selection is locked during an active or paused mission. The planned and flown route uses the corresponding API geometry.

### E. P6 / M11 — scenario injection and replanning
- [x] Backend prerequisite for the live website (2026-12-05): a scenario can use a validated inline P1/demo footprint with explicit provenance and OBSERVED / ESTIMATED / SYNTHETIC classification, without changing the baseline; traceability is all-or-none and duplicate conflicts are rejected. `POST /scenarios/{id}/coverage-plan` returns the full M9 plan for an exact `expected_revision_id`; scenario mission creation is target-scoped and revision-locked too. Export, import and replay preserve the target. The focused M11 API/scenario/persistence suite passes 59 tests.
- [ ] Review every scenario type (synthetic hotspot, fire expansion, wind, gust, battery, depot availability, weather), provenance, event ids, revisions, recalculation, replanning, deterministic replay, stale-result rejection, historical revisions
- [ ] Website shows: active scenario, type, real / synthetic label, timestamp, previous and current revision, affected modules, result changes, updated feasibility and coverage plan, updated route or telemetry, replanning explanation
- [ ] Replace the hardcoded "before" snapshot with the previous revision (see section 0)
- [ ] Synthetic data is never mixed with observations without a clear label
- [x] The operator's wind (wind HUD) does not reach the P4 decision (decision C.6). Done 2026-12-05: a committed wind creates a SYNTHETIC M11 revision for any selected footprint (inline target for P1 and demo), the plan is recomputed under that revision and shown with a note, "Revenir au plan M0" drops it, and Play creates the mission through the scenario at that revision. Checked live on CLUSTER-0008 and INC-SYN-001
- [x] The diff window shows the synthetic label, revisions, summary, events in words and the disclaimer; the wind window's false text is fixed (review E)
- [x] The hotspot window is unreachable and only adds a local browser marker. Done 2026-12-05: a "Point chaud synthétique (M11)" control sends a SYNTHETIC `NEW_HOTSPOT` revision, and the marker and toast say it is recorded but not propagated (M1–M3 missing). Checked live on CLUSTER-0001
- [x] Controls for gust, depot wind limit and depot reserve (each re-plans under the new revision); revision list; replay check. Done 2026-12-05; the depot wind limit and the revision list were checked live. The replay was confirmed through the API: its on-screen text was not seen, because the window closed while the user used the tab
- [ ] No control for `INCIDENT_FOOTPRINT_CHANGE` (no drawing tool) and no screen for saved scenarios (save, list, load, import)
- [ ] No control opens the hotspot, wind or scenario-diff windows: `setActiveModal` is only called with "depot" (`OewCockpit.tsx:1283`) and null. Re-read matrix rows E.1–E.9 with this in mind (review A)

### F. M22 — predictive medical response and ambulance routing
- [ ] Review hospital ingestion (OSM and Healthsites tags, validation, coordinates, emergency entrances, capabilities, operational status, freshness), fire polygon, P2 forecasts, predicted hospital exposure, staging points, road network, routing and alternatives, closures, forecast road exposure, ambulance ETA vs predicted fire arrival, time-dependent validation, ranking, scenario replanning
- [ ] Website shows: nearby hospitals (name, location, distance to the fire boundary, capabilities, unknown fields, source, update time, current and predicted exposure), staging points, hospital → staging and pickup → hospital routes with alternatives, distances, durations, closures, predicted road exposure, first forecast conflict time, ranking with an explanation for every recommendation, forecast revision
- [ ] Keep apart: observed fire, predicted fire, forecast uncertainty, confirmed closure, forecast road exposure, confirmed damage, synthetic scenarios
- [ ] Current state: backend done (11 endpoints, 81 tests), nothing in the website calls it; its only road and hospital data is the SYNTHETIC demo world, so the cockpit's Kabylie incidents would get UNKNOWN results
- [?] Real road network and hospital files for the AOI and an OSRM server (BLOCKED_BY_EXTERNAL_DEPENDENCY until supplied)

### G. In the repository but not in the prompt's list
- [ ] Incident classification (ThermoSense: root `app/modules/classification`, `recovery/thermosense`): check whether it covers M1–M3 (clustering, incident geometry, classification), which the drone stages treated as missing, and whether incident polygons should come from it
  - Since review B its operational footprints feed P3. Its incident ids are not stable across runs (G6), so a new revision would arrive as new incidents. The footprints are large: 2,763–4,631 ha, from about 6 h of detections.
- [ ] Mobile camera streaming (P2/P3 camera signaling ↔ cockpit camera panel and phone broadcaster page)
- [ ] Drone ops: return to base, launch windows, multi-sortie coverage
- [ ] Terrain obstacles and weather snapshots (drone API)
- [ ] Cockpit browser-side spread model (`lib/fireSpreadModel.ts`): replace with P2 output or label it as a demonstration model (it duplicates the backend's fire prediction)
  - Since review B it is labelled "Estimation navigateur (périmètre constant, non observé)" in the Menaces table and zone tooltips, next to the P2/P3 status. Its ETI for far zones reads like "18 j 6 h".
- [ ] Unmounted dashboard (section 0): decide whether its views are reconnected through the cockpit or removed
- [ ] P2 weather and terrain, fire spread, threatened zones and ETI, zone management (`p2p3/weather.py`, `terrain.py`, `propagation.py`, `threats.py`, `zones.py`): implemented and module-tested, not on the live site; they feed P3 and M22. The cockpit's only live P2/P3 call, `POST /threats/INC-SYN-001/assess`, always fails (404) and its reply is ignored (inventory G7–G12)
- [?] The Intel panel's "FWI" is a browser formula with invented weights (`OewCockpit.tsx:1765-1770`). Decide whether to remove it or to replace it with a value that has a specified source; the organizer weather's `dryness` column reaches no screen today (matrix G.6)

## 5. Field-level verification (every functionality)
- [ ] Compare backend response schemas with frontend types and check: renamed fields, wrong nested access, ignored arrays, nulls that hide components, partial mapping, first-page-only pagination, filters removing valid records, state overwritten by another request, data fetched once and never refreshed, unprocessed WebSocket messages, swallowed API errors, loading states hiding data, data stored but never requested, data returned but never rendered, wrong units, wrong UTC display, reversed coordinates, wrong polygon conversion, stale cache shown as current, no refresh after a backend recalculation
- [ ] The `planCoverage` mapping (`droneApi.ts:293-321`) renames `end_battery_pct` to `battery_margin_pct` and `margin_s` to `battery_remaining_s`. It drops `available_s`, the reserve (`reserve_fraction`, `reserve_satisfied`), weather `stale` / `too_far` / `missing`, `gust_constraints`, `inputs_used`, the uncovered geometry and `gap_count`. `durations` is passed through, but its type has no `transit_s`. Missing coverage and area values become 0 (matrix C.4, C.5, C.7, C.8, C.12, C.13, D.4, D.5)
- [ ] `LaunchWindowRow` expects `battery_margin_pct`, `wind_speed_ms`, `weather_age_s`; the backend sends `battery_margin_s`, `max_wind_ms`, `weather_max_age_s` (matrix C.15)
- [ ] Telemetry: `remaining_survey_area_m2` is not typed. PAUSED, ABORTED, REPLAN_REQUIRED and SIMULATED_MISSION_FAILURE never reach the screen; they only stop playback. `sim_time`, the segment and the revision are typed but not shown (matrix D.6, D.9, D.13–D.15)

## 6. Website integration (existing architecture only)
- [ ] For each functionality: existing page or component, endpoints, every required field mapped, loading / error / empty / stale states, refresh on new data, update after scenario injection or replanning
- [ ] Only where a page or component genuinely does not exist (M22 today): the smallest addition consistent with the site
- [?] M22 on the website conflicts with the earlier M22 rule "Do not create React, a frontend, dashboards, CSS, or a separate user interface": the user decides before any M22 website work (inventory 1.4 item 1)
- [ ] Remove hardcoded mock data from the production path; synthetic data only in a labelled demo mode
- [ ] Values invented when the backend gives none: `SIMULATED_GO`, 96 %, 24 %, 65 km/h, 410 m, a fallback route and flight time, a browser-timed flight, `DEFAULT_DEPOTS`, pre-sent place alerts. Mock data that looks real: the 6 `MOCK_INCIDENTS` are marked `provenance: "OBSERVED"`, and `MOCK_SATELLITE_DETECTIONS` use FIRMS-style ids (`FIRMS-KAB-0585`) with no synthetic label (matrix §3, A.1, B.1). Review A removed `DEFAULT_HOTSPOTS` and the live cockpit's use of `MOCK_SATELLITE_DETECTIONS` (the unmounted `services/api.ts` still imports it)
- [ ] Telemetry: the cockpit polls the whole history (`since=0`) every 650 ms, and the WebSocket defaults to `ws://127.0.0.1:8001` (matrix §1)

## 7. Map and geospatial layers
- [ ] Audit each layer: fire perimeter, thermal detections, protected areas, incident zones, weather, depots, survey target, survey lanes, coverage, simulated drone position, hospitals, staging points, road network, current closures, predicted perimeters, forecast road exposure, alternative routes
- [ ] Per layer: CRS, lon/lat order, geometry validity, feature ids, styling and visibility, refresh, observed / predicted / synthetic label, no fake geometry for missing information
- [x] EONET events layer (verified seven rendered paths in Edge on /cockpit): the API exists (`GET /api/v1/baseline/events`, bbox / category / time); 7 events lie in the cockpit's map box (review A)

## 8. Data completeness and status
- [ ] Use the existing schema metadata (source, generated / updated / observed times, forecast time, revision, quality, status, synthetic flag, missing fields) before adding new fields
- [ ] Website distinguishes: loaded, partially loaded, no data, not yet processed, source unavailable, stale, unknown, synthetic

## 9. API and backend completeness
- [ ] Each endpoint against its service: response schemas, missing fields, serialisation, pagination, filters, sorting, error handling, permissions, query completeness, relations, documentation
- [ ] Expose values the website needs in the correct existing response; no duplicate endpoints; one agreed schema
- [ ] P2/P3 live weather and terrain return 500 instead of a clear error when Open-Meteo is unreachable (carried over)
- [ ] P3 serves suppressed repetitions only as a count (`GET /alerts/metrics`), not per alert (matrix B.7)

## 10. Tests (whole data flow)
- [x] Baseline: run every suite on the merged tree (drone, P2/P3 including the new ThermoSense tests, frontend lint) and record exact results. 2026-12-05: drone `2 failed, 354 passed, 1 warning`; root `34 passed, 1 skipped, 1 warning, 7 errors, 5 subtests passed` with `--continue-on-collection-errors` (without it, collection stops and nothing runs); frontend lint and `tsc --noEmit` clean (details: `docs/audit/02-functionality-inventory.md`)
- [x] After review A (2026-12-05): drone `2 failed, 373 passed, 1 warning in 52.51s` (19 new tests in `test_baseline_api.py`; same 2 guard failures); frontend `tsc --noEmit` and lint exit 0
- [?] The 2 drone failures are the no-frontend guards (`test_no_frontend_code_in_repository`, `test_no_frontend_files_introduced`) finding 11 ThermoSense notebook files under `data/ml/recovery/` (a map HTML, a CatBoost Jupyter widget bundle): exclude `data/` artifacts in the guards or remove the files (user decision; the guards are not changed without approval)
- [ ] The 7 ThermoSense test files cannot load: they import `backend.app.modules.classification` (moved to `app/modules/classification`) and `backend.tools.export_thermal_features` (not in the repository); SciPy, scikit-learn, CatBoost, XGBoost and LightGBM are not installed (installing needs approval)
- [ ] P2/P3 endpoints with no test that ran: weather, terrain, simulations, threats, zones, incident `assess-state` and observed footprint, alert history / resolve / reopen, `/config` (only the opt-in live test calls them)
- [ ] Backend tests (ingestion, validation, calculations, simulations, persistence, API responses) and API integration tests (records, complete fields, nested structures, pagination, errors, missing data)
- [ ] Frontend integration tests: fetching, mapping, state updates, null / empty / loading / error states, refresh
- [ ] End-to-end: incident ingestion → display, alert → display, feasibility → display, coverage → display, telemetry → display, scenario injection → website update, M22 assessment → display, fire-spread revision → road exposure → route replanning
- [ ] Deterministic fixtures for external services (Open-Meteo, FIRMS / EONET, OSRM)
- [?] The frontend has no test framework installed: adding one is a new dev dependency (needs approval)

## 11. Way of working
- [ ] One functionality at a time: requirements → backend → API → frontend → matrix → gaps → root cause → fix → tests → website check → status → next
- [ ] Keep the audit checklist current; report exactly what remains for anything incomplete
- [ ] Flag conflicts between this prompt and approved specifications instead of choosing silently
