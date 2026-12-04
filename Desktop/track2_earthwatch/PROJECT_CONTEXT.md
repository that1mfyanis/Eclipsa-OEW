# OEW — Orbital Early Warning | Codex project context

## 0. Instructions for Codex
This document is the working architecture and implementation contract for a four-person hackathon team. Build module by module, starting ONLY with M0 (data cleaning). Do not implement later modules until requested. Inspect the repository and actual inputs before changing code. Preserve existing working interfaces; document deviations, assumptions and missing data. For each module: propose a short plan, implement, run tests, report results and update its README. Never silently invent observations, labels, forecasts or safety guarantees. Do not overwrite raw files. No external API is required for the first end-to-end demo. This is a proposed architecture derived from the team's requirements analysis, not a verbatim official brief.

## 1. Mission and scope
Turn orbital thermal observations into an interactive decision-support and simulated drone reconnaissance platform for Algeria. Detect and distinguish potential vegetation fires from other heat sources, track incidents, estimate their footprint and future spread, identify threatened protected zones and estimated time to impact (ETI), issue meaningful alerts, evaluate UAV feasibility, plan coverage and simulate telemetry. Operators can inject changes and see decisions recomputed. Deliver an integrated demonstration, not disconnected notebooks. This is a prototype, not a certified emergency or aviation system.

| Requirement | Deliverable |
|---|---|
| P1 | Multi-source ingestion, EONET corroboration, noise/agricultural/stationary classification, clustering and approximate footprint |
| P2 | Local weather and terrain, spread at 1/3/6 hours, protected zones, intersection and ETI |
| P3 | New incident, escalation and new-threat notifications without repetition |
| P4 | Depot and drone feasibility, explainable GO/NO-GO for full round trip |
| P5 | Sensor-width coverage planning and live simulated flight telemetry |
| P6 | Inject hotspots, wind and depot changes; immediate affected-module recalculation |
| Transversal | Interactive decision radar, provenance, timeline, reports and clear distinction between observation, estimate, forecast and simulation |

## 2. Architecture decisions
Recommended stack: Python 3.12, FastAPI, Pydantic, Pandas, NumPy, SciPy, scikit-learn, Shapely, PyProj; optional CatBoost and SHAP; PostgreSQL/PostGIS for persistent spatial queries (Parquet/GeoJSON and SQLite are acceptable dataset-first fallback); Next.js/TypeScript, MapLibre GL JS, Tailwind, Recharts. Use a modular monolith and an in-process event dispatcher initially; avoid microservices, Kafka and Redis unless justified. WebSocket or SSE for live updates. Docker Compose optional. All dependencies pinned; secrets in environment variables; no keys committed.

```mermaid
flowchart TD
 A[Raw files / live adapters] --> B[M0 Normalize and validate]
 B --> C[M1 Classification and clustering]
 B --> D[M2 EONET evidence]
 C --> E[M3 Incident tracking and footprint]
 D --> E
 B --> F[M4 Weather and terrain]
 E --> G[M5 Spread simulation]
 F --> G
 B --> H[M6 Protected zones]
 G --> I[M6 Intersection and ETI]
 H --> I
 E --> J[M7 Alert engine]
 I --> J
 E --> K[M8 UAV feasibility]
 F --> K
 B --> K
 K --> L[M9 Coverage planner]
 L --> K
 L --> M[M10 Flight simulator]
 N[M11 Scenario orchestrator] --> B
 N --> F
 N --> K
 E --> O[M12 Decision radar and reports]
 G --> O
 I --> O
 J --> O
 M --> O
 N --> O
```
M8/M9 form an iterative feasibility/planning pair: preliminary feasibility, full route generation, final feasibility. Never issue final GO from straight-line distance alone.

### Operating modes
- DATASET: organizer files; reproducible historical replay, simulated clock, no wall-clock filtering of historical data.
- LIVE: optional FIRMS/EONET/Open-Meteo adapters; retain last valid data and display staleness.
- SCENARIO: fork a baseline snapshot, inject synthetic events, isolate storage and alerts from real observations. Every derived result carries scenario ID and revision.

### Suggested repository layout (adapt to existing repo)
```
PROJECT_CONTEXT.md
backend/
  app/
    main.py
    core/                 # config, clock, events, contracts, provenance
    modules/
      ingestion/ classification/ evidence/ incidents/ weather/
      propagation/ exposure/ alerts/ feasibility/ coverage/
      telemetry/ scenarios/ reports/
    api/                  # routes and streaming
    repositories/         # storage interfaces
  tests/                  # unit, integration, fixtures
  pyproject.toml
frontend/                 # Next.js app, map layers, panels, typed API client
data/
  raw/                    # immutable organizer files
  clean/                  # canonical datasets and manifest
  quarantine/             # rejected rows and reasons
  derived/                # reproducible outputs
  scenarios/
docs/                     # module READMEs, assumptions, API contracts
```

## 3. Organizer data and M0 cleaning contract (FIRST TASK)
The four supplied files were inspected. Their raw schemas below are source-derived. Counts and quality findings are preliminary audit findings from the prior analysis; reproduce them in the cleaning report rather than hardcoding them. Files may be placed at project root or data/raw; discover explicitly.

### 3.1 firms_thermal_detections_15000.csv
Raw columns: `detection_id, latitude, longitude, acq_time, frp_mw, confidence, satellite, daynight`.
Prior audit: 15,205 rows, 200 exact duplicates, 5 invalid coordinates, 5 unparseable dates (may overlap), 122 missing FRP, 124 negative FRP, 607 missing confidence, 1,026 missing daynight, 1,008 UNKNOWN satellite, 5 missing satellite. Expected roughly 15,000 unique valid-location/time rows; verify. IDs include KAB, KAL, CHL, FLR, NSE; their apparent semantics are hypotheses, not verified labels. Never use ID or prefix as a model feature.
- Parse ISO UTC, naive date strings with dashes/slashes, and Unix seconds (e.g. 1795856247). Explicitly assume UTC for naive times in this dataset; record assumption. Preserve raw values. Output timezone-aware UTC ISO 8601.
- Validate finite lat [-90,90], lon [-180,180], timestamp and ID. Quarantine invalid location/time. Flag out-of-AOI rather than deleting valid coordinates.
- Exact deduplication; for conflicting same IDs preserve raw rows and resolve via documented deterministic policy or quarantine conflicts. Never collapse distinct satellite acquisitions solely because locations coincide.
- FRP MW: negative/nonfinite -> null + quality flag; missing stays null, not zero. Retain records with valid geometry/time.
- Confidence: retain raw; normalize MODIS numeric 0–29 low, 30–79 nominal, 80–100 high; VIIRS categorical l/n/h or low/nominal/high. Handle inconsistent sensor/value combinations explicitly, flag unknown; never interpret categories as calibrated probability.
- Satellite: normalize known aliases; derive sensor family only when known. Day/night D/N, unknown nullable. No invented sensor or day/night.
- Scan/track absent. Store null; nominal MODIS 1000 m / VIIRS 375 m may be used downstream as explicitly approximate pixel dimensions, not measured geometry. Unknown sensor gets configurable conservative assumption or excluded from footprint with warning.

### 3.2 eonet_curated_events_5000.json
Root `title`, `events[]`; event `id,title,categories[{id,title}],geometry[{date,type,coordinates}]`. Point and Polygon GeoJSON order [lon,lat]. 5,000 events in prior audit; wildfire, flood, severe storm, dust/haze categories. No sources/closed fields in supplied file. Validate geometry and dates; preserve all categories and geometries; normalize to event table and geometry table. Invalid geometry quarantine or explicitly documented repair. Missing source/closure remains unknown.

### 3.3 wind_and_terrain_grid_6000.csv
Raw `grid_id,lat,lon,timestamp,wind_speed_kmh,wind_bearing_deg,terrain_slope_deg,fuel_dryness_index`. Prior audit: 6,000 rows, 50 locations, 227 repeated grid/time keys after timestamp normalization. Verify. Validate nonnegative wind, bearing [0,360] (360 -> 0), slope [0,90], dryness [0,1]. Resolve duplicate keys deterministically; preserve conflict report, use vector averaging only if intentionally aggregating equivalent samples. Slope varies over time at same location; retain raw value and flag inconsistency, optionally derive a static median proxy for simulation, never call it verified DEM. Wind bearing convention is not specified by file: assume meteorological FROM only as explicit configurable assumption. Missing gust, altitude, aspect, fuel class and weather forecast provenance remain unknown. Grid is coarse; report nearest distance and age.

### 3.4 geofences_and_uav_depots.json
Root `protected_geofences[]` and `uav_depots[]`. Zone fields `zone_id,name,category,priority,polygon`. IMPORTANT: supplied polygon vertices are [lat,lon], convert exactly once to [lon,lat]; do not apply this swap to EONET. Four zones: GF-01 Yakouren Cedar Forest Reserve, GF-02 Azazga Hospital & Municipality, GF-03 El Kala Biosphere & Wetlands, GF-04 Ouarsenis Cedar Sanctuary. Validate closed rings and valid polygons. Depot fields `depot_id,name,lat,lon,uav_model,max_battery_min,cruise_airspeed_kmh,sensor_swath_m,max_safe_wind_kmh,mandatory_rtb_reserve_pct`. DEPOT-TIZI and DEPOT-TARF both Atlas-Recon-X1: 55 min, 65 km/h, 450 m swath, 42 km/h wind limit, 20% reserve. Availability, current battery and gust limit not provided; simulation defaults configurable and labeled (e.g. available=true, battery=100%, gust limit unknown). Do not present as real UAV specifications.

### 3.5 M0 outputs and acceptance
Produce `detections.parquet`, `events.parquet`, `event_geometries.geojson`, `weather.parquet`, `zones.geojson`, `depots.json`, quarantine files, `quality_report.json`, `manifest.json` (source SHA256, schema version, counts, config, assumptions, time range, output hashes). Canonical schema documented with nullable fields and units. CLI e.g. `python -m app.modules.ingestion --input data/raw --output data/clean`. Deterministic sorting and repeatable results; raw files unchanged; row reconciliation per input (accepted + rejected + duplicates removed = raw count); field-level issues may overlap. Tests: mixed timestamps, invalid coords, duplicate IDs, missing FRP, confidence variants, weather duplicate keys, coordinate swap, valid GeoJSON, rerun idempotence. No model training or API fetching in M0. Commit cleaning code and report, not large derived files unless team agrees.

## 4. Shared contracts and conventions
All spatial output GeoJSON EPSG:4326 [lon,lat]; distance/area/buffer operations in suitable local metric CRS (UTM zone per incident, or local azimuthal equidistant). Never buffer degrees as meters. Units explicit: meters, m², seconds, km/h, MW, degrees. UTC everywhere. All outputs carry `scenario_id, revision, as_of, generated_at, provenance, quality_flags, model_version`. Distinguish acquisition time from ingestion time; no future observations in replay. Use nullable unknowns, never fake zero.

Canonical entities (suggested fields):
- Detection: id, lat, lon, acquired_at, frp_mw?, confidence_raw?, confidence_level?, satellite?, sensor?, daynight?, scan_m?, track_m?, source, synthetic, flags.
- Incident: stable id, first_seen, last_seen, status, detection_ids, class_scores?, evidence_ids, centroid, footprint_revision, frp_summary, uncertainty_flags.
- Footprint: incident_id, geometry, area_m2, method, uncertainty_geometry?, timestamp, detection_ids.
- WeatherSample: grid_id, lat, lon, valid_at, wind_speed_kmh, wind_from_deg?, u_ms?, v_ms?, slope_deg?, aspect_deg?, dryness?, source, flags.
- Spread: incident_id, run_id, horizon_s, geometry, scenario_variant, assumptions, uncertainty.
- Zone: id, name, category, priority, geometry, population_estimate?, provenance.
- Threat: incident_id, zone_id, eti_s?, status (ALREADY_INTERSECTED/PROJECTED/OUTSIDE_HORIZON/UNKNOWN), intersection_geometry?, scenario_range?, exposed_population?.
- Alert: id, incident_id, zone_id?, type, severity, reason_codes, evidence, created_at, acknowledged_at?, dedup_key.
- Depot: id, location, UAV profile, available?, battery_pct?, limits.
- Mission: id, incident_id, depot_id, route, planned_coverage_pct, time_budget_s, estimated_duration_s, decision, reason_codes, revision.
- Telemetry: mission_id, sim_time, position, altitude_m?, speed_kmh, battery_pct, phase, covered_geometry, coverage_pct.
- ScenarioEvent: id, scenario_id, sequence, effective_at, type, payload, synthetic=true.

## 5. Module architecture and implementation plan

### M1 — Classification and spatiotemporal clustering (P1)
Input clean detections up to simulated clock; optional land cover and historical archive. Pipeline: feature extraction -> rule baseline -> optional classifier -> spatial/temporal clustering. Use DBSCAN in metric coordinates with temporal window or ST-DBSCAN; tune radius/time by sensor resolution and validation, not hardcoded truth. Retain isolated candidates. Features FRP, confidence category, sensor, day/night, historical recurrence per H3 cell, distinct detection days, FRP distribution, spatial dispersion, land cover and industrial proximity if available. Persistence denominator requires valid observation opportunities; otherwise report counts only. Output class candidates vegetation fire, stationary, agricultural, noise, unknown; no automatic deletion of agricultural or isolated detections. Rules and uncertainty explanations mandatory. Optional CatBoost only with confirmed or explicitly weak labels; organizer prefixes not ground truth. Historical FIRMS science-quality type 0 vegetation, 1 volcano, 2 static land, 3 offshore can provide weak labels, not agricultural/noise truth. Split by geography/incident/time, never random near-duplicate split; no future leakage. Report precision, recall, PR-AUC, confusion matrix and limitations. Innovation: thermal fingerprint, stationary-source anomaly escape, SHAP and abstention. Test recurring stationary source, expanding cluster, isolated hotspot, missing features, deterministic clustering.

### M2 — EONET evidence (P1)
Spatial index + time window + category filter; point distance or polygon intersection in metric CRS; rank candidates with transparent spatial/temporal factors. Keep EONET and FIRMS independent records; link evidence rather than blindly merge. No match is not evidence of no fire; shared provenance may not be independent. Output links with distance, time delta, score, reasons. Innovation: evidence graph and provenance-aware corroboration. Tests near/far, wrong category, future event excluded, polygon overlap.

### M3 — Incident lifecycle and footprint (P1)
Associate clusters across time using spatial overlap/distance and temporal continuity; stable incident IDs, explicit merge/split lineage. States candidate/active/stale/closed (stale does not imply extinguished). Build approximate footprint from union of pixel buffers or adaptive concave hull; handle single/collinear points, disconnected polygons, invalid geometries. Pixel sizes from measured scan/track or labeled nominal fallback. Maintain versioned footprint and geometric uncertainty band; do not claim burned area or confirmed perimeter. FRP aggregate compare like sensor/time windows, account for coverage. Test stable IDs, split/merge, single point, valid polygons, metric areas.

### M4 — Weather and terrain service (P2/P4)
Dataset adapter, spatial index and time lookup; use nearest or inverse-distance interpolation with distance/time flags. Interpolate wind vectors, not angles. Meteorological FROM bearing theta: east u=-speed*sin(theta), north v=-speed*cos(theta), convert km/h to m/s. No future leakage in observed replay; forecasts only if issued by as_of. Optional Open-Meteo forecast/historical/elevation, DEM and ESA WorldCover. Terrain slope/aspect from metric DEM if available; supplied slope/dryness are proxies. Expose sample(point,time) and field(bounds,time). Tests 359/1 degree wrap, missing data, stale data, vector direction.

### M5 — Spread simulator (P2)
Input footprint, weather field, slope/aspect, fuel class and dryness where available. MVP grid cellular propagation or anisotropic front expansion. Use configurable hypothetical base rate of spread in m/s, directional wind alignment, uphill factor if aspect known, fuel and dryness factors; clamp rates and document coefficients. Wind speed is NOT fire speed. Grid resolution and time step configurable; arrival-time algorithm or stable time stepping; no jumps through noncombustible cells when barriers known. Produce cumulative polygons at 1h/3h/6h and fine steps (e.g. 5 min) or arrival-time raster for ETI. Ensemble low/base/high scenarios with varied wind/fuel/rate, uncertainty envelope, not calibrated probability. If fuel/terrain missing use neutral factor and flag. Historical replay comparison to later detections is proxy validation, not true perimeter validation. Tests zero wind symmetry, directional wind, monotonic cumulative area, barriers, missing inputs, deterministic seed.

### M6 — Protected zones and ETI (P2)
Load organizer geofences, optional operator CRUD and OSM imports with configurable buffers for point assets. Spatial intersection of each cumulative projection with zone; first intersection time relative to as_of is ETI, zero if initial footprint intersects, null + OUTSIDE_HORIZON if no intersection in 6h, UNKNOWN if model unavailable. Fine step or arrival raster, not only 1/3/6h. Distinguish earliest/latest scenario impact and scenarios without impact. Rank by urgency, zone priority, optional WorldPop raster exposure (not whole-zone population automatically). Test initial overlap, first impact, no impact, missing projection, polygon holes.

### M7 — Alert engine (P3)
Consume incident and threat revisions. Event types NEW, ESCALATED, ZONE_THREATENED, optional URGENCY_INCREASED/RESOLVED. Independent event types can coexist. Configurable thresholds, absolute floor and relative change, comparable FRP observations, hysteresis and cooldown. Dedup by scenario/incident/type/zone and meaningful transition; new critical threat bypasses cooldown. Persistent audit and acknowledgment. Explainable weighted criticality from intensity, spread, urgency, exposure/priority; weights are prototype choices, missing factors flagged. Dashboard alerts only initially; simulated alerts never sent to real emergency channels. Tests repeated events, simultaneous threats, cooldown bypass, restart persistence, scenario isolation.

### M8 — UAV feasibility (P4)
Evaluate all depots using organizer profile and scenario overrides. Preliminary distance check then M9 full route check. Compute per-segment wind-aware ground speed: desired unit direction d, wind vector w, crosswind component; forward speed = sqrt(airspeed²-crosswind²)+dot(w,d), infeasible if crosswind exceeds airspeed or forward speed <=0. Check wind limit along route/time, gust limit if available, availability, battery, outbound + survey + turns + return, reserve. At 100% battery nominal 55*(1-0.20)=44 min available; for partial battery use 55*max(0,battery_fraction-0.20) as simplified time proxy. Not real energy model. GO/NO-GO/UNKNOWN with reason codes; missing safety inputs explicitly flagged; simulated GO not flight authorization. Rank feasible depots by margin/coverage/robustness, not distance alone. Innovation: scenario robustness, reachability map, alternative launch window. Tests headwind return, crosswind infeasible, unavailable depot, insufficient battery, no feasible route.

### M9 — Coverage path planning (P5)
Project footprint into metric CRS. Generate parallel lawnmower lines at spacing = swath*(1-overlap_fraction), e.g. 450m and configurable 20% overlap -> 360m. Clip to polygon, handle holes/multipolygons, connect alternating segments and include turns, outbound and return. Try orientations (e.g. every 15 degrees) and starting ends; rank by estimated duration/energy, turns and coverage. Union sensor strips intersect footprint; coverage = covered area / target area. Verify gaps and add passes if feasible. Final M8 check entire route. If full coverage impossible, return explicit partial mission or NO-GO; never silently claim full coverage. Prioritize uncertain/critical sectors, preserve coverage memory for replanning. Real airspace/terrain/obstacles not modeled unless data supplied. Tests rectangular/concave/hole geometry, overlap, route continuity, return included, partial coverage and no false 100%.

### M10 — Flight and telemetry simulator (P5)
Simulated clock and mission state machine PLANNED -> OUTBOUND -> SURVEY -> RETURN -> COMPLETED; optional ABORTED/REPLAN_REQUIRED. Interpolate along route by segment speed and elapsed simulation time; update battery proxy, position, heading, coverage from actually traversed survey segments. Emit telemetry via SSE/WebSocket; pause/resume/speed/replay. Replan on wind/battery/footprint revision from current position with remaining budget and safe return. If infeasible, simulate abort/return or mark no safe plan, never guarantee safe return. Test deterministic ticks, no coverage before survey, monotonic battery, pause, completion and abort.

### M11 — Scenario injection and orchestration (P6)
API/form inject hotspot, wind vector override (scope/time), depot availability or battery/limits. Validate payload, label synthetic, timestamp and sequence. Fork baseline state; persist ordered events, initial snapshot, seed and model/config versions. Dependency graph: hotspot -> M1/M2/M3 -> M5/M6/M7/M8/M9; wind -> M4/M5/M6/M7/M8/M9; depot -> M8/M9/M10. Recompute affected outputs only, publish consistent revision atomically; cancel or discard stale computations. Show pending status and errors. Baseline vs modified comparison, deterministic replay and stress tests. Test isolated scenario, event ordering, wind changes ETI/mission, no stale revision overwrites, replay same result.

### M12 — Decision radar and reporting (transversal)
MapLibre map with independent layers: observations (hotspots), estimated footprint, dashed forecast horizons, uncertainty, geofences, wind, depots, planned/actual UAV path, covered/uncovered areas, synthetic markers. Layer legend uses color AND style/text. Incident panel with evidence, FRP trend, classification reasons, data freshness, threats/ETI, alert history, mission decision and telemetry. Timeline separates historical observations from forecast and scenario clock. Scenario controls and before/after view. PDF report from frozen revision: executive summary, map, observed/estimated/forecast labels, ETI, exposure, alerts, UAV plan, sources and assumptions. HTML template + Playwright/WeasyPrint optional. French UI first, Arabic RTL optional. Optional copilot reads structured internal results and cites provenance; never calculates or invents safety decisions. Offline cache with stale indicator and licensed tiles; optional 3D DEM. Tests layer toggles, time slider, scenario isolation, reconnect, report consistency, accessibility.

## 6. Proposed API contract
Version prefix `/api/v1`; scenario_id and as_of explicit for reads. Pagination for detections, bbox/time filters, GeoJSON FeatureCollections for layers. Error format `{code,message,details,revision}`. Suggested endpoints (not yet implemented):
- GET /health, /datasets/quality, /detections, /events, /incidents, /incidents/{id}, /incidents/{id}/footprint
- GET /weather, /incidents/{id}/projections, /zones, /incidents/{id}/threats, /alerts; POST /alerts/{id}/ack
- GET /depots; POST /missions/plan; GET /missions/{id}; POST /missions/{id}/start|pause|resume|abort
- POST /scenarios; POST /scenarios/{id}/events; GET /scenarios/{id}/comparison; POST /scenarios/{id}/replay
- GET /stream (SSE) or WS /ws; event envelope `{type,scenario_id,revision,sequence,occurred_at,payload}`
- GET /incidents/{id}/report?revision=... (PDF optional)
Generate OpenAPI and frontend types; agree schemas before parallel development. For MVP use local seeded demo and simple repository abstraction; migrate to PostGIS without changing contracts.

## 7. Team execution and acceptance
Suggested ownership: A ingestion/classification/evidence/footprint; B weather/spread/exposure/alerts; C UAV feasibility/coverage/telemetry; D frontend/scenarios/integration/reports. First agree shared schemas, clock, fixture incident and API contracts; then parallelize using mocks clearly labeled. Integration checkpoints: clean data -> one incident -> spread/ETI -> alert -> complete UAV plan -> telemetry -> scenario injection -> report. Keep main branch runnable; small PRs and tests. Prioritize all P1–P6 and radar before extras. Highest-value extras: explainable evidence, uncertainty-aware spread/ETI, multi-depot coverage memory, baseline vs what-if comparison, report. Defer 3D, offline, LLM and elaborate infrastructure until core works.

Demo: replay KAB or KAL organizer records, classify and cluster, show approximate footprint, forecast 1/3/6h, identify threatened zone and ETI, alert, compare depots, plan and simulate survey, inject wind change and show recomputed threat/mission, export report. Select a reproducible fixture that actually exhibits these transitions; if necessary explicitly inject synthetic events. Do not hardcode demo outcomes. Test no-threat and no-feasible-drone cases too.

Definition of done: reproducible clean build; raw files unchanged; documented assumptions; module unit tests plus end-to-end scenario; no unlabeled synthetic data; no unhandled missing inputs; no fake claims of confirmed fire, calibrated prediction or actual flight; demo works without external APIs; README with run commands.

## 8. Reference sources (team-provided; optional integrations)
- NASA FIRMS: https://firms.modaps.eosdis.nasa.gov/map/ and https://firms.modaps.eosdis.nasa.gov/api/area/
- NASA EONET: https://eonet.gsfc.nasa.gov/docs/v3
- FEDS Fire Atlas: https://earth-information-system.github.io/fireatlas/docs/data.html
- Open-Meteo: https://open-meteo.com/en/docs ; https://open-meteo.com/en/docs/historical-weather-api ; https://open-meteo.com/en/docs/elevation-api
- ESA WorldCover: https://esa-worldcover.org/en/data-access
- ELMFIRE: https://elmfire.io/user_guide.html (reference, not required integration)
- OSM Overpass: https://overpass-turbo.eu/ ; Shapely: https://shapely.readthedocs.io/ ; WorldPop: https://www.worldpop.org/
- Alertmanager: https://prometheus.io/docs/alerting/latest/alertmanager/
- PX4 safety: https://docs.px4.io/main/en/config/safety ; failure injection: https://docs.px4.io/main/en/debug/failure_injection
- QGroundControl survey: https://github.com/mavlink/qgroundcontrol/blob/master/docs/en/qgc-user-guide/plan_view/pattern_survey.md
- MapLibre: https://maplibre.org/maplibre-gl-js/docs/

## 9. First Codex prompt
Read PROJECT_CONTEXT.md completely. Inspect the existing repository and the four organizer datasets. Implement M0 only: reproducible normalization, validation, deduplication, quarantine, canonical exports, quality report and manifest, with tests. Recompute the audit counts from actual files and document discrepancies. Preserve raw inputs and unknown values. Show the proposed file changes before implementation if repository conventions are unclear. Run tests and the cleaning CLI, summarize outputs and remaining issues. Do not start classification, simulation, frontend or external API integration yet.
