# Audit section 3: data traceability matrix

_2026-12-05, on HEAD `3b5c47d8`. Built from [02-functionality-inventory.md](02-functionality-inventory.md) and the code; every line reference below was read on this HEAD. Read-only: no code, data or configuration was changed. This file is the output of `TODO.md` section 3 and the input for the reviews (section 4) and field-level verification (section 5)._

## How to read it

- **Fields** are the ones the audit prompt says the website must show (§5 A–F), plus the P1 and P2 fields those depend on (G). The functionality id from section 2 is in brackets.
- **Path** follows the prompt's chain, keeping only the stages that exist: source → ingestion → validation → database → service → API → fetch → state → display. **✗** marks where the field stops.
- **Result** uses the wording of the prompt's example table and names the real cause. The real cause is the first layer, counted from the source, where the field is lost, changed or replaced. Fixing a later layer first would still show nothing, or the wrong value.

| Result | Meaning |
|---|---|
| Complete | reaches the screen correctly |
| Fix display | in website state, but not shown, or shown with a wrong label |
| Fix mapping | fetched, but the website drops, renames or mis-maps it |
| Fix input | the website sends a constant or an assumed value instead of the real input |
| Fix fetching | the API serves it; the live website does not call it |
| Fix API | stored or computed, but no endpoint serves it |
| Fix backend | nothing produces it |
| Investigate | a decision or a specification is needed first |

- A row is classified by its main path, when the backend answers. Values the website invents when the backend gives no answer are listed separately in section 3.

## 1. The live chains

The live cockpit receives backend data through seven chains. Everything else on screen comes from constants in `OewCockpit.tsx`, from `data/mockAlgeriaData.ts`, or from browser models.

| Chain | Fetch | Mapping | State | Display |
|---|---|---|---|---|
| Health and depots | `health()` and `listDepots()` once at load (`OewCockpit.tsx:446-461`) | depots typed like the backend `Depot` (`droneApi.ts:1-17`); the health body is discarded | `droneBackendOnline`, `depots` | online flag and toasts; depot markers and tooltips |
| Coverage plan, with feasibility inside | `runCoveragePlan` (`OewCockpit.tsx:415-444`): `INC-SYN-001` by id, otherwise the constant perimeter; depot overrides; no time, weather or scenario | `planCoverage` rebuilds its own object from `selected` (`droneApi.ts:293-321`) | `coveragePlan` | GO button, coverage bar, battery tile, flight timer, depot modal, map layers 4 and 7 |
| Mission and telemetry | `createMission`, commands and speed; WebSocket at `NEXT_PUBLIC_DRONE_WS_URL`, default `ws://127.0.0.1:8001` (`droneApi.ts:146-147`); while playing, the whole history (`since=0`) every 650 ms (`OewCockpit.tsx:509-538`) | part of `TelemetrySnapshot` (`droneApi.ts:58-84`) | `telemetry`, `missionPhase` | sidebar, drone on the map, Intel panel, camera HUD |
| Launch windows | `launchWindows` for `INC-SYN-001`, 6 h, 60 min (`OewCockpit.tsx:1858-1872`) | rows typed with three names the backend does not send | `launchWindows` | depot modal grid |
| Return to base | `returnToBase` | part of `RtbResponse` | — | toast |
| Wind scenario | `createScenarioAndInjectWind`: scenario `cockpit-live` for `INC-SYN-001` (`OewCockpit.tsx:889-912`) | the inject response is dropped; the diff comes back untyped | `scenarioDiffRaw` | diff modal, as raw JSON |
| P2/P3 | camera sessions and WebSocket; `POST /threats/INC-SYN-001/assess` (404, reply ignored) | — | — | camera panel |

The WebSocket default works only when the browser runs on the same machine as the drone API. The 650 ms poll downloads the full telemetry history each time.

## 2. Matrix

### A. M0: data ingestion and preparation

| # | Field | Path | Units · time · provenance · missing values | Result |
|---|---|---|---|---|
| A.1 | Detection coordinates and time [A3] | FIRMS CSV → `p2p3/ingestion` (UTC parsing, coordinate and time checks, deduplication, quarantine) → `data/clean/detections.parquet` `lat`, `lon`, `acquired_at` (15,000 rows) → **✗** no service or API | Storage keeps UTC, `source`, `provenance`, `revision` and `quality_flags` on every row; all are lost after storage. The screen shows `DEFAULT_HOTSPOTS` (map layer 5) and `MOCK_SATELLITE_DETECTIONS` with FIRMS-style ids (`FIRMS-KAB-0585`) and no synthetic label | Fix API |
| A.2 | FRP, confidence, satellite, sensor [A3] | same → `frp_mw`, `confidence_raw`, `confidence_level`, `satellite`, `sensor`, `daynight` → **✗** | MW. The 235 rows with no FRP are kept and flagged. The screen shows mock `frpMw` (`CockpitIntelDesktop.tsx:746`) and the constant FRP chart `frpSeries` | Fix API |
| A.3 | Data quality, duplicates, quarantine [A1] | `quality_report.json` (counts, null counts, duplicate reasons, raw field issues) and `quarantine/` → **✗** read by no service | — | Fix API |
| A.4 | Source, last update, processing status [A1] | `manifest.json` (`as_of` 2026-12-01T23:00Z, `generated_at`, `sources`, `counts`, `time_range`) → the drone API loads baseline B and checks its hash → `GET /api/v1/health` returns `baseline_as_of`, `baseline_manifest_sha256`, `revision_id` → fetched at load (`OewCockpit.tsx:451`) → **✗** body discarded | The values reach the browser; only "online" is kept | Fix mapping |
| A.5 | Missing or stale weather [A5, C8] | weather `valid_at` → `GridWeather`: nearest grid cell, never a future value, `age_s`, flags such as `WEATHER_HOURLY_GAP_AT_GRID` → feasibility `weather_quality` (`max_age_s`, `stale`, `too_far`, `missing`, `flags`) → `planCoverage` keeps `max_age_s` (as `weather_age_s`) and the top-level `quality_flags` (`droneApi.ts:316, 319`) → **✗** neither is shown | `stale`, `too_far` and `missing` are dropped | Fix mapping |
| A.6 | EONET events [A4] | EONET JSON → `events.parquet` (5,000 rows), `event_geometries.geojson` → **✗** | `categories`, `sources`, `closed` kept in storage | Fix API |
| A.7 | Weather values: wind, slope, dryness [A5] | `weather.parquet` (5,773 rows; `gust_kmh` and `fuel_class` empty in every row) → `GridWeather` → `POST /weather/sample`, and inside every feasibility result → **✗** the cockpit never calls `/weather/sample` | Storage: km/h and degrees "from". API: m/s and radians. The screen shows operator values (`PLACE_FIRE_ECOLOGY.TIZI`, `OewCockpit.tsx:295-300`) and `MOCK_WEATHER_BY_LOCATION`. See C.6 | Fix fetching |
| A.8 | Protected zones [A6] | organizer geofences → M0 (lat/lon swap corrected) → P2/P3 `protected_zones` (4 rows) and drone `GET /geofences` → **✗** the live site calls neither (`services/api.ts` lists zones but no route reaches it) | The screen shows the `DEFAULT_ZONES` constants (map layer 1) | Fix fetching |
| A.9 | Coordinate order | GeoJSON lon/lat throughout the backend → Leaflet `[lat, lon]` in `geoJsonToLatLonRings` (`CockpitMapCanvas.tsx:234-248`) and `[telemetry.lat, telemetry.lon]` (`OewCockpit.tsx:593`) | Correct wherever data is live; the position is shown as lat, lon with 3 decimals. Holes in polygons come back as separate rings: drawing them is checked in section 7 | Complete |

### B. P3: incident alerting

Every field in this table follows one path:
1. Incidents are created only through the P2/P3 API. Nothing in the repository creates them: the P1 outputs are offline files.
2. They are stored in `incidents` and `incident_snapshots` (0 rows), then evaluated by `alerts.py`.
3. Results go to `alerts`, `alert_events` and `suppressions` (0 rows), and are served by `/api/v1/alerts…`.
4. On the website, `services/api.ts` (no route reaches it) feeds `useCommandStore`, which only unmounted views use.

The live cockpit shows place alerts made in the browser instead (`OewCockpit.tsx:716-850`). GF-02 and GF-03 start out marked "notified", with the time "Auto" (`OewCockpit.tsx:716-735`). GF-02 is also flagged `critical` in the constants, which on its own counts as danger for the automatic alert (`OewCockpit.tsx:762-768`).

| # | Field | Backend field · endpoint | Live screen today | Result |
|---|---|---|---|---|
| B.1 | New and escalated incidents [B1, B2] | `AlertRecord.alert_type` NEW / ESCALATED; incident `current_state` · `GET /alerts`, `GET /incidents` | incident selector with constants (`KAB-0412`, `INC-SYN-001`); `MOCK_INCIDENTS`, all 6 of which the mock file marks `provenance: "OBSERVED"` | Fix backend: with no incidents, a connected website would still show nothing; then fetching |
| B.2 | Threatened zones [B2, G9] | `ZONE_THREATENED` alerts with `protected_zone_id`; `ThreatAssessment` · `GET /alerts`, `GET /threats/{id}` | browser estimate (`gf01Threat`, `gf02Threat`: "CRITIQUE", "MENACÉE") | Fix backend, then fetching |
| B.3 | Alert type, severity, score, explanation [B2] | `alert_type`, `severity`, `score`, `factors`, `explanation` · `GET /alerts/{id}` | place alert: zone name, AUTO or RELANCE, attempt number | Fix backend, then fetching |
| B.4 | Creation time, last update [B2] | `created_at`, `updated_at`, `last_notification_at` (UTC) · `GET /alerts` | browser local time, `toLocaleTimeString("fr-FR")` (`OewCockpit.tsx:772`), not UTC | Fix backend, then fetching |
| B.5 | Acknowledgement [B3] | `acknowledged`, `acknowledged_by`, `acknowledged_at` · `POST /alerts/{id}/acknowledge` | none live; `acknowledgeAlert` is used only by the unmounted `ActivityFeed` and `Topbar` | Fix backend, then fetching |
| B.6 | Alert history and audit [B3] | `alert_events` · `GET /alerts/{id}/history` | none; no client function calls the endpoint, not even in `api.ts` | Fix backend, then fetching |
| B.7 | Suppression [B2, B4] | `suppressions` rows (`reason`, `suppressed_at`); only a count leaves the API (`total_suppressed_repetitions`, `GET /alerts/metrics`) | none | Fix API: suppressed repetitions are not served per alert |

### C. P4: UAV mission feasibility

| # | Field | Path | Units · time · provenance · missing values | Result |
|---|---|---|---|---|
| C.1 | Drone profile: model, autonomy, airspeed, swath, wind and gust limits, reserve [C1] | `depots.json` (baseline B) → `Depot.profile` (`UAVProfile`) → `GET /api/v1/depots` → `listDepots` → `depots` → depot tooltip: model, maximum battery, maximum safe wind, RTB reserve (`CockpitMapCanvas.tsx:1425-1440`). **✗** Airspeed, swath and gust limit are not shown | Units converted correctly (s → min, m/s → km/h, fraction → %). Fixed text elsewhere: "ATLAS-RECON-X1" (`CockpitIntelDesktop.tsx:656`), "42 km/h" (`CockpitModals.tsx:222`). Without the API, `DEFAULT_DEPOTS` is shown with no label | Fix display |
| C.2 | Selected depot [C1] | `selectedDepotId` → request `depot_id` → depot modal list (`CockpitModals.tsx:283-284`) and map marker | — | Complete |
| C.3 | Depot availability and battery [C1] | `available` and `battery_pct` are empty (unknown) for both depots in `depots.json` → the cockpit starts with `true` and `100` (`OewCockpit.tsx:290-291`) and plans with them at load (`OewCockpit.tsx:457-461`), sent as SYNTHETIC operator overrides → the backend decides for a full, available drone | The depot modal labels the availability override "Override synthétique" (`CockpitModals.tsx:293`). The GO button and the sidebar do not say the decision rests on assumed values, and the depot's unknown state never reaches the screen | Fix input |
| C.4 | Battery at the end of the mission, reserve [C3] | `BatteryBudget` (`initial_battery_pct`, `reserve_fraction`, `available_s`, `required_s`, `margin_s`, `end_battery_pct`, `reserve_satisfied`) → `planCoverage` maps `end_battery_pct` to a field it names `battery_margin_pct` (`droneApi.ts:313`) and drops `reserve_fraction` and `reserve_satisfied` → the depot modal shows it as "Marge batterie" (`CockpitModals.tsx:361-365`). The sidebar "Batterie" tile shows it before flight and the live `battery_pct` in flight (`OewCockpit.tsx:871-876`) | The battery left at landing is labelled as a margin; the reserve is not shown | Fix mapping |
| C.5 | Available simulated flight time, remaining time budget [C3, D5] | plan `available_s`, `margin_s`; telemetry `battery_time_remaining_s` → `planCoverage` maps `margin_s` to `battery_remaining_s` (`droneApi.ts:312`) and drops `available_s` → sidebar minutes next to the battery: telemetry value in flight, the plan's margin before (`OewCockpit.tsx:1738-1745`) | Two different quantities share one unlabelled "m" figure. A margin of exactly 0 shows nothing, because the code tests it as false | Fix mapping |
| C.6 | Weather conditions, wind direction and speed [C3, C8] | weather grid → `GridWeather` → per-segment wind, `weather_quality.max_wind_speed_ms` → `planCoverage` maps it to `wind_speed_ms` (`droneApi.ts:314`); `wind_from_rad` is typed but never filled → **✗** neither is shown. The plan request carries no wind and no scenario (`CoverageRequest`, `api/coverage.py:24-35`), so the backend uses the baseline grid. The screen shows the operator's wind (`OewCockpit.tsx:295-296`), and the browser turns that wind above 42 km/h into NO GO (`OewCockpit.tsx:882-884`) | Backend m/s and radians; operator km/h and degrees. The decision on screen cannot be traced to the wind on screen | Investigate: decide which wind is the input — show the backend's, or send the operator's as a scenario input the plan uses |
| C.7 | Gust information [C3] | `gust_kmh` empty in the grid → `GridWeather` sets no gust and flags `GUST_OBSERVATION_UNAVAILABLE`. The operator gust limit is sent as `max_gust_ms` (km/h ÷ 3.6, `OewCockpit.tsx:435`) → `gust_constraints` → **✗** not mapped | A missing gust stays a flag (gust policy G2 is still open, `TODO.md` §4C) | Fix mapping |
| C.8 | Outbound, survey, turn and return times [C3] | `DurationBreakdown` (`outbound_s`, `survey_s`, `turn_s`, `transit_s`, `return_s`, `total_s`) → passed through as `durations`, whose type has no `transit_s` → only `total_s` is shown: "Temps de vol" (`CockpitModals.tsx:366-367`) and the flight timer total | Seconds formatted as a duration. Without a plan, the total is a browser estimate: route length ÷ cruise speed, at least 60 s (`OewCockpit.tsx:547-560`) | Fix display |
| C.9 | Feasibility status [C3] | `status` (`SIMULATION_FEASIBLE` / `SIMULATION_INFEASIBLE` / `UNKNOWN`) → mapped, falling back to the preliminary status and then to `UNKNOWN` (`droneApi.ts:306-307`) → **✗** shown nowhere | — | Fix display |
| C.10 | Simulated decision [C3] | `decision` → mapped, falling back to `SIMULATED_UNDETERMINED` (`droneApi.ts:308-309`) → `missionDecision` (`OewCockpit.tsx:882-885`): NO GO above 42 km/h of operator wind, otherwise the plan's decision, otherwise `SIMULATED_GO` → "GO (simulé)" / "NO GO" in the sidebar (`DroneMissionSidebar.tsx:187`), "GO" / "NO" next to the incident code (`OewCockpit.tsx:1699-1704`), "GO" / "NO GO" in the Intel panel (`CockpitIntelDesktop.tsx:637-642`). Only the depot modal shows the raw value, in three colours (`CockpitModals.tsx:349-357`) | `UNDETERMINED` is shown as NO GO outside the modal; GO is shown when there is no plan | Fix display |
| C.11 | Reasons for infeasibility [C3] | `reason_codes` → mapped → raw codes in the depot modal (`CockpitModals.tsx:370-372`) | Codes, not words | Fix display |
| C.12 | Missing inputs [C3] | `inputs_used` (each input and where it came from), `weather_quality.missing`, `UNKNOWN` reason codes → `planCoverage` drops `inputs_used` and `missing` → **✗** | — | Fix mapping |
| C.13 | Weather freshness [C3, C8] | `weather_quality.max_age_s`, `stale`, `too_far` → `max_age_s` mapped as `weather_age_s` (`droneApi.ts:316`), the two flags dropped → **✗** not shown | seconds | Fix mapping |
| C.14 | Time the decision is computed for [C3] | the plan request has no `as_of`, so the backend uses the baseline time, 2026-12-01T23:00Z (`api/coverage.py:60`) → the result's `generated_at` is not mapped → **✗** | The header shows a browser clock that starts at 12:00 UTC (`OewCockpit.tsx:855-861`), not the time the decision used | Fix input |
| C.15 | Launch windows [C7] | backend rows (`windows.py:50-56`): `launch_at`, `status`, `decision`, `coverage_fraction`, `total_duration_s`, `battery_margin_s`, `max_wind_ms`, `weather_max_age_s`, `reason_codes` → `LaunchWindowRow` instead expects `battery_margin_pct`, `wind_speed_ms` and `weather_age_s` (`droneApi.ts:99-108`), names the backend never sends → the grid shows `outcome`, the time and GO / NO GO / UNK (`CockpitModals.tsx:378-412`) | UTC. `UNDETERMINED` is shown as "UNK". The incident is always `INC-SYN-001` | Fix input, then mapping |

### D. P5: coverage planning and simulated telemetry

| # | Field | Path | Units · time · provenance · missing values | Result |
|---|---|---|---|---|
| D.1 | Survey target [D1] | the incident polygon is `INC-SYN-001` by id (the drone API's synthetic incident), otherwise the cockpit's constant `DEFAULT_OBSERVED_GEOJSON` (`OewCockpit.tsx:429-431`); the default incident `KAB-0412` uses the constant → `target_area_m2` mapped, with 0 when missing (`droneApi.ts:297`) → shown only inside "Zone scannée"; map layer 3 draws the constant perimeter | m² → ha | Fix input |
| D.2 | Planned survey geometry [D1] | `selected.route.segments` (OUTBOUND, SURVEY, TURN, TRANSIT, RETURN) → mapped → map layer 7 (`OewCockpit.tsx:540-545`); `survey_lines_geometry` is not mapped | lon/lat converted | Complete |
| D.3 | Covered area [D1, D6] | planned: `covered_geometry` → mapped (`droneApi.ts:299`) → map layer 4, labelled "Scanned UAV Coverage Swath". Flown: `GET /missions/{id}/coverage` → **✗** not called; telemetry `covered_area_m2` is typed but not shown | The planned area carries a "scanned" label | Fix fetching (flown coverage), then display (label) |
| D.4 | Uncovered area and gaps [D1] | `uncovered_geometry`, `uncovered_area_m2`, `gap_count` → only `uncovered_area_m2` is mapped, with 0 when missing → **✗** not shown | — | Fix mapping |
| D.5 | Coverage percentage [D1, D5] | plan `coverage_fraction`, 0 when missing (`droneApi.ts:295`); telemetry `coverage_fraction` → `displayCoveragePct`: telemetry, otherwise plan, otherwise 96 (`OewCockpit.tsx:863-869`) → sidebar bar and percentage, Intel panel, diff modal | Fraction → %. A missing value becomes 0 % or 96 % | Fix mapping |
| D.6 | Remaining area [D5] | telemetry `remaining_survey_area_m2` → not in `DroneTelemetrySnapshot` → **✗** | — | Fix mapping |
| D.7 | Mission progress [D5] | telemetry `elapsed_s`, plan `durations.total_s` → flight timer: elapsed, total, remaining (`DroneMissionSidebar.tsx:327-336`) | Seconds formatted. Without telemetry a browser timer runs the clock (`OewCockpit.tsx:562-576`) | Complete |
| D.8 | Current simulated position [D5] | telemetry `lon`, `lat` → `[lat, lon]` (`OewCockpit.tsx:593`) → drone on the map, sidebar "Position" | Without telemetry the drone is moved along the route in the browser | Complete |
| D.9 | Current mission segment [D5] | telemetry `segment_index`, `segment_kind` → typed, never read → **✗** | — | Fix display |
| D.10 | Simulated speed [D5] | telemetry `speed_ms` → × 3.6 → "Vitesse" in km/h (`DroneMissionSidebar.tsx:72`) and the Intel panel | 65 km/h when there is no telemetry | Complete |
| D.11 | Battery status [D5] | telemetry `battery_pct` → "Batterie" tile in flight (`OewCockpit.tsx:871-872`) | % (before flight, the tile shows C.4) | Complete |
| D.12 | Remaining time budget [D5] | see C.5 | — | (C.5) |
| D.13 | Mission state [D4] | telemetry and mission `state` (9 states) → the phase follows only PLANNED, OUTBOUND, SURVEY, RETURN, COMPLETED (`OewCockpit.tsx:518-526`; type at `OewCockpit.tsx:259-264`) → PAUSED, ABORTED, REPLAN_REQUIRED and SIMULATED_MISSION_FAILURE only stop playback (`OewCockpit.tsx:527-533`) | Four states never reach the screen | Fix mapping |
| D.14 | Telemetry timestamp [D5] | `sim_time` (UTC) → typed, never read → **✗** | The header shows a browser clock (`OewCockpit.tsx:855-861`) | Fix display |
| D.15 | Simulation revision [D4] | `mission.revision_id`, `mission.scenario_id`, telemetry `revision_id` → typed in `DroneMissionView`, never shown → **✗** | — | Fix display |
| D.16 | Altitude [D5] | telemetry `altitude_amsl_m` → "Alt … m" in the Intel panel and camera HUD (`OewCockpit.tsx:1781-1785`, `DroneMissionSidebar.tsx:73-75`) | The label does not say AMSL. 410 m is shown when the value is missing or 0 | Fix display |

### E. P6 / M11: scenario injection and replanning

The only live scenario path: the wind modal → `createScenarioAndInjectWind`. It creates scenario `cockpit-live` for `INC-SYN-001`, with depot availability and battery events, then posts `WIND_VECTOR_CHANGE`. All events are SYNTHETIC, with provenance `cockpit_operator_input` (`droneApi.ts:140-143, 431-482`). Then `GET /scenarios/{id}/diff` → `scenarioDiffRaw` → the diff modal prints it with `JSON.stringify`, beside a hardcoded "before" column.

| # | Field | Path | Units · time · provenance · missing values | Result |
|---|---|---|---|---|
| E.1 | Active scenario [E1] | `scenario_id`, always `cockpit-live` (`OewCockpit.tsx:896`) → only inside the raw JSON | — | Fix display |
| E.2 | Scenario type, real or synthetic [E1] | `event_type`, `data_classification: SYNTHETIC` → diff `events_between` → raw JSON | The wind modal says "synthétique" but names the event `wind_override` (`CockpitModals.tsx:204`); the API event is `WIND_VECTOR_CHANGE` | Fix display |
| E.3 | Scenario timestamp [E2] | `effective_at` → raw JSON only | UTC | Fix display |
| E.4 | Previous and current revision [E2] | `before_revision_id`, `after_revision_id`, `current_revision_id` → raw JSON only. The "before" column is hardcoded (`OewCockpit.tsx:1873-1881`) | — | Fix display |
| E.5 | Affected modules [E3] | inject response `recalculated` and revision `affected_dependencies`, `recalculated_outputs` → `createScenarioAndInjectWind` discards the inject response (`droneApi.ts:463-477`); the diff's `outputs` reach the raw JSON | — | Fix mapping |
| E.6 | Changes in results [E2] | diff `inputs`, `outputs`, `summary` → raw JSON | — | Fix display |
| E.7 | Updated feasibility and coverage plan [E1] | after a wind change the cockpit reruns `POST /coverage/plan` (`OewCockpit.tsx:908`). That request has no scenario and no wind (`api/coverage.py:24-35`), so the "updated" plan ignores the injected wind | — | Fix input |
| E.8 | Updated route or telemetry, replanning explanation [E4] | the cockpit creates missions with `POST /missions`, outside any scenario, so injections never replan them; `mission_effects` and `ReplanningResult` (`options`, `reason_codes`) are never produced for them → **✗** | — | Fix input |
| E.9 | Synthetic hotspot [E1] | hotspot modal → local only (`FIRMS-SYN-n`, `OewCockpit.tsx:1812-1813`) → **✗** never sent as `NEW_HOTSPOT` | The modal says "synthétique" | Fix fetching |

### F. M22: predictive medical response and ambulance routing

One path for every field:
1. Source: hospital and road GeoJSON. Only the SYNTHETIC demo files exist; real files for the study area have not been supplied (F8).
2. Processing: `medical/hospitals.py` and `roads.py` handle validation and attribute states.
3. Storage: the in-memory store and the M22 forecast SQLite (`var/m22_p2_forecasts.sqlite3`: 1 incident, 1 run, 36 projections).
4. API: the 11 operations.
5. **✗** Nothing in `frontend/` calls `/medical-response`.

The API already serves every field the prompt lists:

| # | Field | Served as · endpoint | Result |
|---|---|---|---|
| F.1 | Nearby hospitals: names, locations | `HospitalRecord.name`, `lon`, `lat` · `GET /incidents/{id}/medical-response/hospitals` | Fix fetching |
| F.2 | Distance to the fire boundary | `HospitalCandidate.distance_to_perimeter_m` · same | Fix fetching |
| F.3 | Emergency capabilities and unknown information | `emergency_capabilities`, `operational_status`, `capacity_status`, `emergency_entrance` as attributes with `status` (UNKNOWN kept explicit) and `source` · same | Fix fetching |
| F.4 | Hospital data source and update time | `source`, `source_record_id`, `HospitalCandidate.freshness` · same | Fix fetching |
| F.5 | Current and predicted hazard exposure | `facility_exposure`, `entrance_exposure`, `exposure_status`; `ExposureTiming` (`in_observed_perimeter`, `first_forecast_exposure_at`) · same | Fix fetching |
| F.6 | Candidate staging points | `StagingCandidate` (`lon`, `lat`, `distance_to_exclusion_m`, `status`, `exposure`) · `GET /medical-response/assessments/{id}` | Fix fetching |
| F.7 | Hospital-to-staging and pickup-to-hospital routes, alternatives | `dispatch_routes`, `transport_routes`, `RouteAssessment.alternative_source` · `GET /medical-response/assessments/{id}/routes` | Fix fetching |
| F.8 | Route distances and estimated durations | `RouteAssessment.distance_m`, `duration_s` · same | Fix fetching |
| F.9 | Road closures | `RoadSegment.closure_status`, `closure_source`, `closure_verified`; `SegmentExposure.closure` · `GET /medical-response/assessments/{id}/road-exposure` | Fix fetching |
| F.10 | Predicted road exposure | `SegmentExposure.status` · same | Fix fetching |
| F.11 | First potential forecast conflict time | `RouteAssessment.first_potential_conflict`; `RouteSegmentTiming.fire_first_forecast_at` · routes | Fix fetching |
| F.12 | Hospital and route ranking, explanation | `RankedOption` (`rank`, `ranking_keys`, `unknown`, `explanation`), `dispatch_ranking`, `transport_ranking` · assessments | Fix fetching |
| F.13 | Forecast revision; observed and predicted fire | `FireForecast.forecast_revision`, `revision_id`, `observed_perimeter`, `observed_perimeter_classification`; assessment `revision_id`, `previous_revision_id`, `scenario_revision_id` · `GET /medical-response/forecasts/{id}`, assessments | Fix fetching |

These rows wait on two things. First, the M22 website decision (`TODO.md` §6). Second, the data: until real files are supplied, anything shown would be the SYNTHETIC demo world, and the cockpit's Kabylie incidents would get UNKNOWN results.

### G. P1 and P2 fields that A–F depend on

| # | Field | Path | Units · time · provenance · missing values | Result |
|---|---|---|---|---|
| G.1 | Observed fire perimeter [G4, B1] | P1 offline → `operational_fire_footprints.geojson` (committed) → **✗** no service. P2/P3 `incidents.observed_geometry` has 0 rows. The drone API serves its synthetic incident at `GET /api/v1/incidents`; `listSyntheticIncidents` (`droneApi.ts:202`) is never called. Map layer 3 draws the constant `DEFAULT_OBSERVED_PERIMETER` | — | Fix API |
| G.2 | Detection class: vegetation fire or stationary source [G2] | `classified_detections.parquet` (committed) → **✗** | — | Fix API |
| G.3 | Spread projections at +1, +3 and +6 h [G8] | P2 `Projection` (`scenario`, `horizon_minutes`, `geometry`, `uncertainty`, `provenance`) → `projections` (0 rows) → `POST /simulations`, `GET /simulations/{id}/projections` → `api.ts` (unreachable) → **✗**. Map layer 2 and the impact bar use the browser model `lib/fireSpreadModel.ts` | — | Fix backend: no incident to simulate; then fetching |
| G.4 | Threatened zones and ETI [G9] | P2 `ThreatAssessment` (`eti_minutes`, `eti_status`, `threat_level`, `explanation`) → `POST /threats/{id}/assess`, which the cockpit calls for `INC-SYN-001` (404, reply ignored, `OewCockpit.tsx:806, 847`), and `GET /threats/{id}` (unreachable client) → **✗**. The screen shows the browser estimate | Minutes on the backend side; browser labels on screen | Fix backend, then input and fetching |
| G.5 | Weather for spread: temperature, humidity, gusts, precipitation [G7] | P2 `WeatherRecord` (with `missing_fields` and `classification`) → `GET /weather/point` (no client), `GET /weather/incidents/{id}` (`api.ts`, unreachable) → **✗**. The Intel panel shows `MOCK_WEATHER_BY_LOCATION` | P2/P3 returns 500 when Open-Meteo is unreachable (`TODO.md` §9) | Fix fetching |
| G.6 | Fire danger index shown as "FWI" | no backend source → browser formula `(T × 0.8 + wind × 0.75 + (100 − RH) × 0.45) × 0.65` (`OewCockpit.tsx:1765-1770`) → shown as "FWI" with thresholds 30 and 45 (`CockpitIntelDesktop.tsx:317, 418-426`); El Tarf uses the mock `fireWeatherIndex` | Invented weights under the name of a real index. The organizer weather's `dryness` column reaches no screen | Investigate |
| G.7 | Population exposed [G12] | `ThreatAssessment.exposed_population` → always empty: no population provider | — | Fix backend |

## 3. Gaps by real cause

| Real cause | Fields | Where the work is |
|---|---|---|
| **Backend**: nothing produces the data | B.1–B.6, G.3, G.4, G.7 | No producer creates P2/P3 incidents from detections or P1 outputs, so P3 alerts, P2 spread and threats have nothing to work on. Population is not implemented |
| **API**: stored or computed, never served | A.1, A.2, A.3, A.6, B.7, G.1, G.2 | M0 detections, quality report and EONET; P1 classification and footprints; P3 suppression records |
| **Input**: the website sends a constant or an assumption | C.3, C.14, C.15, D.1, E.7, E.8 | Assumed depot availability and battery; no decision time; `INC-SYN-001` and the constant perimeter; plans and missions created outside the scenario |
| **Fetching**: served, never called | A.7, A.8, D.3, E.9, G.5, F.1–F.13 | Weather sample, zones and geofences, flown coverage, NEW_HOTSPOT, P2 weather, all of M22 |
| **Mapping**: fetched, then lost or changed in `droneApi.ts` or `OewCockpit.tsx` | A.4, A.5, C.4, C.5, C.7, C.12, C.13, D.4, D.5, D.6, D.13, E.5 | End battery renamed to a margin; margin renamed to remaining time; dropped: weather flags, gust constraints, inputs used, uncovered geometry, remaining area, inject response, health body; missing values turned into 0; four mission states never mapped |
| **Display**: in state, not shown or shown wrong | C.1, C.8–C.11, D.9, D.14–D.16, E.1–E.4, E.6 | Status, partial durations, the decision's UNDETERMINED, raw reason codes, segment, telemetry time, revision, altitude label, the raw-JSON diff and its hardcoded "before" |
| **Decision needed** | C.6, G.6 | Which wind the decision uses and shows; whether an "FWI" may be shown without a specification |

**Values the website invents when the backend gives none.** None of them is labelled as invented:

| Value shown | Where in the code |
|---|---|
| `SIMULATED_GO` | `OewCockpit.tsx:885` |
| 96 % coverage | `OewCockpit.tsx:869` |
| 24 % battery | `OewCockpit.tsx:876` |
| 65 km/h | `DroneMissionSidebar.tsx:72` |
| 410 m | `DroneMissionSidebar.tsx:75` |
| A lawnmower route around the map centre | `OewCockpit.tsx:544` |
| A total flight time computed from the route length | `OewCockpit.tsx:547-560` |
| A browser-timed flight | `OewCockpit.tsx:562-576` |
| The `DEFAULT_DEPOTS` list | `OewCockpit.tsx:181` |
| Pre-sent place alerts | `OewCockpit.tsx:716-735` |

## 4. Counts

| Result | Fields |
|---|---:|
| Complete | 7 |
| Fix display | 14 |
| Fix mapping | 12 |
| Fix input | 6 |
| Fix fetching | 18 |
| Fix API | 7 |
| Fix backend | 9 |
| Investigate | 2 |
| **Total** | **75** (D.12 is counted under C.5) |

Of the 75 fields, 7 reach the screen correctly: the planned route, four telemetry values, the selected depot and the coordinate order.

## 5. What this means for the next sections

1. **A decision on screen cannot be traced to its inputs today (C.6, C.14, C.3).** The backend decides with the dataset's wind, the dataset's time and an assumed full, available drone. The screen shows the operator's wind and a browser clock, and the browser overrides the decision above 42 km/h. This is the first thing to settle, because it decides what every P4 / P5 display means.
2. **P3 cannot be fixed from the website side (B.1–B.6).** The real cause is upstream: nothing turns detections or P1 outputs into P2/P3 incidents. Connecting `api.ts` alone would show empty lists.
3. **The client layer holds most of the quick fixes (12 mapping rows).** `planCoverage` renames battery fields, drops the weather flags, gust constraints and inputs used, and turns missing values into 0. `LaunchWindowRow` uses three field names the backend never sends. Fixing these changes no backend contract.
4. **M22 needs only fetching and display (F.1–F.13),** once the website decision is made. Its data is SYNTHETIC until real files are supplied.
5. **Section 4 (reviews) and section 5 (field checks) can start from these rows.** Each one names the file and line where the field stops.
