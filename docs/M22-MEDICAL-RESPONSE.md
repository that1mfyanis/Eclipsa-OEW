# M22 — Predictive medical response access and ambulance route planning

Advisory, offline decision support in the drone API (`backend/app`, port 8001). M22 estimates whether
hospitals, staging points and road routes may stay accessible **while a simulated ambulance travels**,
using OEW's existing fire-spread model. It never dispatches anything, never claims a road is safe, and
never turns a forecast into a fact.

> A forecast is not a guarantee, predicted road exposure is not confirmed damage, and a route that
> passes these software checks is not proof of real-world safety.

Status: implemented and tested, 2026-12-04. Sections 1–12 describe the design as built; section 13
lists implementation details that refine it, section 14 the tests and the demo with their results,
section 15 the limitations and section 16 the compatibility evidence.

---

## 1. What already exists (Phase 0 findings)

| Need | Existing component | Used how |
|---|---|---|
| Fire-spread prediction | **P2 `PropagationEngine`** (`p2p3/propagation.py`): cellular arrival-time spread, 100 m cells, 10-min steps, OPTIMISTIC / BASELINE / PESSIMISTIC scenario multipliers, fuel / wind / slope / temperature / humidity / rain factors | Reused unchanged, in process. M22 loads the repo's `p2p3/` package by file location (no install, no `sys.path` change). A small fire with a 120-min horizon runs in about 0.2 s. |
| Prediction revisions | P2 `simulation_runs` + `projections` tables (`run_id`, RUNNING / COMPLETED / FAILED, older runs kept) | Reused: M22 keeps P2 runs in its own P2-format SQLite file; a failed run never replaces a completed one. |
| Spread data structures | P2 `SimulationRequest`, `WeatherRecord`, `TerrainRecord`, `Projection` | Reused as the engine contract. |
| Zone exposure timing | P3 `ThreatAssessmentService` (first intersecting projection = ETI) | Same method applied to roads, hospitals, entrances and staging points (P3 reads its own tables, so it is mirrored, not imported). |
| Metric CRS | `app/core/geo.py` `LocalMetric` (azimuthal equidistant, metres) | All distances, buffers and intersections. |
| Incidents | Drone API registry: 15 SYNTHETIC survey-target polygons (`data/synthetic/incident_polygons.geojson`) + M11 footprint overrides | Usable, flagged: they are test polygons, not observed perimeters. M22 adds its own SYNTHETIC demo incident. |
| Weather | M0 baseline grid (wind only) + M11 SYNTHETIC wind layers | Wind input of P2 runs. P2's own importer classifies the organizer grid as SYNTHETIC; M22 follows that. |
| Scenario injection, revisions, replay | M11 (`app/modules/scenarios`): events, immutable revisions, dependency graph, atomic publish, replay, export / import | Extended with M22 event types and an M22 node; M22 replans after each published event. |
| Hospitals, roads, routing engine | **None in the repository.** The organizer zone GF-02 "Azazga Hospital & Municipality" is a protected-zone geofence, not a facility record. | New providers (GeoJSON files, OSRM adapter) plus a SYNTHETIC demo world. Without data, results stay UNKNOWN. |

No new dependency is needed: shapely, pyproj, numpy, pydantic and fastapi are already used; the
OSRM adapter uses `urllib` like the existing Open-Meteo adapter.

## 2. Architecture

```
incident (current perimeter) ──► fire forecast service ──► forecast revision (P2 run or SYNTHETIC steps)
                                         │
road network ──► road_fire_exposure_analyzer ◄──┤
hospital registry ──► hazard discovery ◄────────┤
                     fire_access_point_generator ◄┘ (staging candidates)
                              │
routing provider (local graph / OSRM) ──► route alternatives (ordered segments, ETAs)
                              │
time-dependent route validation (segment ETA vs predicted fire arrival)
                              │
ranking (deterministic policy, no weights) ──► assessment revision (immutable, atomic publish)
                              ▲
M11 scenario events ── listener ── replanning of affected assessments only
```

Package `backend/app/modules/medical/` (one file per component, separately testable) and router
`backend/app/api/medical_response.py`.

## 3. Fire forecasts

* **Providers.**
  * `P2_ENGINE` (default): builds a P2 `SimulationRequest` from the incident's current perimeter and the
    inputs that actually exist. Wind speed and direction are essential: without them no forecast is run
    (UNKNOWN). Temperature, humidity and precipitation are passed only when supplied; otherwise P2 applies
    its documented neutral factor and M22 reports REDUCED quality with the missing fields. Fuel type and
    dryness index are taken only from explicit inputs; when absent, P2's `UNKNOWN` fuel coefficient and
    its 0.6 dryness default are used **and flagged as P2 assumptions**. Terrain is not supplied
    (slope factor 1.0, flagged).
  * `SCENARIO_SYNTHETIC`: predicted perimeters supplied by an M11 `FIRE_FORECAST_REVISION` event, always
    SYNTHETIC, validated like incident footprints.
* **Forecast record.** `forecast_id`, incident, `forecast_revision`, model name and version, P2 run id,
  generation time, basis (observation) time, explicit target timestamps per step, input timestamps,
  weather scenario, input quality, spatial resolution (100 m) and time step (10 min), assumptions,
  uncertainty, provenance and classification.
* **Geometry kinds stay separate:** `observed_perimeter` (incident classification), per step
  `predicted_perimeter` (P2 BASELINE, SIMULATED; or SYNTHETIC) and `uncertainty_envelope`
  (P2 PESSIMISTIC; OPTIMISTIC kept as the lower bound). The envelope is a scenario range, **not a
  probability**; P2 states its coefficients are not calibrated, so no probability is ever returned.
* **Revisions.** One immutable revision per distinct input fingerprint (perimeter, weather, fuel,
  dryness, overrides, provider, settings). Identical inputs reuse the revision (cache keyed by
  revisions); a failed run publishes nothing. When the current inputs no longer match the last valid
  forecast and a new one cannot be produced, results are `STALE_DATA`, never silently current.
* **Staleness.** Weather older than `max_input_age_s` (default 3 h, M8's `max_weather_age_s`) at the
  assessment time → STALE.
* **Limits of the reused model** (documented, not hidden): one weather field per run (wind changes over
  time are handled by a new forecast revision when an event arrives), 100 m / 10-min quantization, no
  spotting, no suppression, uncalibrated coefficients.

## 4. Road exposure (`road_fire_exposure_analyzer`)

Per road segment (full LineString vs Polygon / MultiPolygon in the metric CRS, STRtree prefilter):
currently inside the observed perimeter, inside the configured exclusion area, first forecast step whose
predicted perimeter intersects it (and the previous step = earliest possible arrival at that time
resolution), first envelope intersection, confirmed closure or damage (verified source or explicit
SYNTHETIC scenario event), and the forecast revision used.

| Status | Meaning |
|---|---|
| `CONFIRMED_DAMAGED` / `CONFIRMED_CLOSED` | Only from a verified source or an explicit SYNTHETIC scenario event. Never inferred from a forecast. |
| `INSPECTION_REQUIRED` | The segment intersects the current observed perimeter; its condition is unknown. |
| `FORECAST_FIRE_EXPOSED` | A predicted perimeter intersects it within the horizon. |
| `FORECAST_POTENTIAL_DISRUPTION` | Only the uncertainty envelope or the exclusion buffer reaches it. |
| `NO_MODELED_FORECAST_EXPOSURE` | No modeled geometry reaches it within the horizon. |
| `UNKNOWN` | No usable forecast, or invalid segment geometry. |

Physical damage is never assessed: there is no validated road-vulnerability model, so every segment
carries `damage_assessment = NOT_ASSESSED_NO_VALIDATED_IMPACT_MODEL`.

**Road impact policy** (configurable, recorded in every assessment): `CONSERVATIVE` — a segment the
predicted fire may reach before the ambulance has passed it (plus the configured lead-time margin) is a
forecast conflict and the route is never positively recommended. The exclusion buffer defaults to 0 m and
the margin to 0 s: no safety distance is invented.

## 5. Hospitals

* Record: internal id, source and source record id, name, location, geometry, address, facility type,
  emergency department, emergency capabilities, specialities, operational status, capacity status (only
  when supplied), emergency entrance, attribution, last verification time, freshness. Each uncertain
  attribute carries `VERIFIED`, `NOT_VERIFIED`, `NOT_PROVIDED` or `UNKNOWN`. Listing in a dataset never
  means "operating" or "accepting patients".
* Providers: GeoJSON file (OEW fields or OSM / Healthsites tags: `amenity`, `healthcare`, `emergency`,
  `addr:*`, `healthcare:speciality`), configured by path; the SYNTHETIC demo set.
* Ingestion: coordinate and geometry validation, idempotent re-ingestion (same source record → same
  record), possible duplicates across sources flagged (not merged), provenance, quality report.
* REAL and SYNTHETIC records live in separate registries; an assessment only uses the registry matching
  its incident (a SYNTHETIC incident never sees real facilities and the reverse).

Discovery: hospitals within `search_radius_m` of the perimeter, distance from the boundary, current
exposure (observed perimeter / exclusion area) and forecast exposure of the facility geometry and of the
emergency entrance separately (first forecast time). Forecast exposure never closes a hospital.

## 6. Staging points (`fire_access_point_generator`)

Candidates are road-network nodes (segment ends: junctions and road ends) within
`staging.search_ring_m` (default 5 km) of the modeled exclusion area, never the polygon centroid. Points
sampled along segments (in the first design) are not generated: the local router works node to node, so
a mid-segment point would need its segment split, while a node needs no snapping. Nodes whose adjacent
segments are all blocked or access-restricted are skipped. Each remaining node is classified:

| Status | Rule |
|---|---|
| `REJECTED_IN_EXCLUSION_AREA` | inside the observed perimeter or the exclusion buffer |
| `REJECTED_FORECAST_EXPOSED` | a predicted perimeter reaches it within the horizon |
| `CANDIDATE_ENVELOPE_EXPOSED` | only the uncertainty envelope reaches it (kept, ranked after `CANDIDATE`) |
| `CANDIDATE` | no modeled geometry reaches it before the horizon end |
| `UNKNOWN` | no usable forecast, so exposure was not checked |

The nearest acceptable node of each angular sector (`staging.sectors`, default 8) is kept, up to
`staging.max_candidates` (default 4), with its node, usable segments, distance to the exclusion area and
reasons; the nearest rejected node of each sector is listed for the explanation. Overall status:
`CANDIDATES_FOUND`, `NO_VALID_STAGING_POINT`, `UNKNOWN_NO_USABLE_FORECAST` or `UNKNOWN_NO_ROAD_NETWORK`.
A candidate is a planning option, never a certified safe location.

## 7. Routing

`RoutingProvider` contract: origin, destination, departure time → status (`OK`, `NO_ROUTE`, `FAILED`,
`UNAVAILABLE`) and alternatives with ordered segments (id, geometry, length, duration or null), totals,
provider, data revision and freshness. Never a straight line, never a fabricated route on failure.

* `LOCAL_GRAPH` (default): Dijkstra weighted by travel time when every usable segment has a speed from
  the data source (OEW `speed_kmh` or OSM `maxspeed`), otherwise by distance (durations then stay
  unknown where a speed is missing); Yen's k shortest loopless paths (`max_route_alternatives`, default
  3; at most 200 spur searches per request); one-way segments respected, access-restricted segments
  never used; endpoints snapped to the nearest node within `max_snap_distance_m` (default 250 m).
  Alternatives, deduplicated, each recording the variants that produced it: `SHORTEST_ON_FULL_NETWORK`,
  `K_SHORTEST_AVOIDING_BLOCKED:i` (without verified closures and segments in the current perimeter or
  exclusion area) and `SHORTEST_AVOIDING_FORECAST_EXPOSED` (also without forecast-exposed segments).
  An endpoint with no node within the snap distance gives no route
  (`ENDPOINT_NOT_SNAPPED_TO_ROAD_NETWORK`), which ranking reports as unknown road access, not as a
  blocked road.
* `OSRM` (optional, `$OEW_M22_OSRM_URL`): HTTP adapter (`alternatives`,
  `annotations=distance,duration,nodes`). Each returned route is split into its geometry pieces (ids
  `osm-node:<a>-<b>` when node annotations are present, otherwise `osrm:<route>:<piece>`). Per-piece
  durations come from the annotations; without them only the total is known (`TOTAL_ONLY_LIMITED`).
  Pieces are checked against the forecast by their own geometry, and against confirmed closures by
  matching them to closed network segments within `closure_match_tolerance_m` (default 5 m). Timeouts,
  connection errors, bad JSON and codes other than `Ok` → `FAILED`; `NoRoute` / `NoSegment` →
  `NO_ROUTE`. Not verified against a live server; mocked in tests.
* Provider status from the M11 `ROUTING_PROVIDER_STATUS_CHANGE` event: `DEGRADED` drops per-segment
  durations (totals only, `TOTAL_ONLY_LIMITED`); `UNAVAILABLE` gives no route, so results are UNKNOWN.
* Two directions: `HOSPITAL → STAGING_POINT` (dispatch) and `PICKUP_POINT → HOSPITAL` (transport).
* No live traffic; durations are estimates from the data source.

## 8. Time-dependent route validation

For every alternative: segment entry and exit times from the departure time and cumulative durations;
predicted fire arrival per segment (earliest possible = previous forecast step); conflict when that
arrival is before the ambulance's exit from the segment plus the margin; envelope-only conflicts are
uncertain; segments reached after the forecast horizon are uncertain. With only a total duration, the
whole journey window is used (`TOTAL_ONLY_LIMITED`); with no duration, timing is `UNKNOWN`.

Route statuses: `NO_MODELED_FORECAST_CONFLICT`, `FORECAST_CONFLICT`, `CURRENTLY_BLOCKED`,
`BLOCKED_BY_CONFIRMED_ROAD_CLOSURE`, `BLOCKED_BY_MODELED_FIRE_EXCLUSION`, `FORECAST_UNCERTAIN`,
`NO_ROUTE`, `UNKNOWN`, `STALE_DATA`. The destination (hospital entrance or facility, staging point) is
checked at the estimated arrival time.

As built: times are cumulative from the departure time and rounded up to the whole second, so the
arrival equals the last segment's exit. Each segment gets one finding, checked in this order:

| Finding | Rule | Route status it leads to |
|---|---|---|
| `BLOCKED_CONFIRMED_CLOSURE` | verified closure or damage (data source or SYNTHETIC event) | `BLOCKED_BY_CONFIRMED_ROAD_CLOSURE` |
| `UNVERIFIED_CLOSURE_REPORT` | an unconfirmed closure report (inspection required) | `UNKNOWN` |
| `BLOCKED_CURRENT_FIRE_PERIMETER` | inside the current observed perimeter | `CURRENTLY_BLOCKED` |
| `BLOCKED_MODELED_EXCLUSION` | inside the exclusion buffer | `BLOCKED_BY_MODELED_FIRE_EXCLUSION` |
| `FORECAST_UNAVAILABLE` / `TIMING_UNKNOWN` | no usable forecast / segment travel time unknown | `UNKNOWN` |
| `FORECAST_CONFLICT` | earliest possible predicted-perimeter arrival before exit + margin | `FORECAST_CONFLICT` |
| `ENVELOPE_CONFLICT` | the same for the uncertainty envelope | `FORECAST_UNCERTAIN` |
| `BEYOND_FORECAST_HORIZON` | exit + margin after the forecast horizon end | `FORECAST_UNCERTAIN` |
| `NONE` | no modeled conflict | `NO_MODELED_FORECAST_CONFLICT` |

The route takes the most severe outcome: blocked, then `FORECAST_CONFLICT`, then `STALE_DATA` (stale
forecast inputs), `UNKNOWN`, `FORECAST_UNCERTAIN`, `NO_MODELED_FORECAST_CONFLICT`. Every route reports
its first potential conflict: segment, ambulance entry and exit, earliest possible fire arrival, the
forecast step that predicts it, lead time and margin.

## 9. Ranking (deterministic, no weights)

1. Exclude confirmed-blocked destinations and routes. 2. Exclude forecast-conflict routes (conservative
policy). 3. Verified emergency capability before unknown. 4. Confirmed operational before unknown.
5. Destination not forecast-exposed before uncertain. 6. Known shorter road travel time. 7. Shorter
distance. 8. Identifier tie-break. Classifications: `RECOMMENDED_CANDIDATE` (everything required is
verified and no modeled conflict), `CONDITIONAL_CANDIDATE` (no modeled conflict but something unknown
or uncertain), `NOT_ELIGIBLE`, `BLOCKED`, `FORECAST_EXPOSED`, `UNKNOWN`. Unknown never counts as
positive. If nothing is recommended or conditional: `NO_MODELED_RELIABLE_ROUTE`, human assessment
required.

As built, each option (direction, origin, destination, best route) is classified in this order:

1. facility verified closed, verified full or verified without an emergency department (transport), or
   verified not to host ambulances (dispatch) → `NOT_ELIGIBLE`;
2. dispatch origin inside the modeled hazard → `BLOCKED`; no road route → `BLOCKED`, except a failed or
   unavailable provider or an endpoint without road access → `UNKNOWN`;
3. blocked route or destination inside the hazard → `BLOCKED`;
4. forecast-conflict route or forecast-exposed destination → `FORECAST_EXPOSED`;
5. stale or unknown route assessment → `UNKNOWN`;
6. `RECOMMENDED_CANDIDATE` only when the route has no modeled conflict with segment-level timing, the
   destination is not reached by any modeled geometry, the forecast is AVAILABLE with COMPLETE inputs,
   the facility is VERIFIED OPERATIONAL and fresh (`facility_status_max_age_s`, default 24 h), the
   emergency department (transport) or ambulance station (dispatch) is VERIFIED and (dispatch) the
   staging point is not reached by the envelope; otherwise `CONDITIONAL_CANDIDATE`.

The rules are returned with every assessment (`policy.ranking_method`). Each direction gets an
assessment status, `RECOMMENDED_CANDIDATES_AVAILABLE`, `CONDITIONAL_CANDIDATES_ONLY`, `UNKNOWN` or
`NO_MODELED_RELIABLE_ROUTE` (in increasing severity). Transport is assessed per pickup point and the
worst pickup counts (`direction_status` lists each `PICKUP_TO_HOSPITAL:<pickup_id>`). The overall status
is the most severe direction, and `human_assessment_required` is true unless it is
`RECOMMENDED_CANDIDATES_AVAILABLE`.

## 10. Assessments and revisions

Each assessment revision references the incident geometry revision, forecast revision, road-network and
routing revision, hospital dataset revision, scenario id / revision / triggering event, configuration,
hospitals, staging candidates, road exposure, routes with segment timelines, validation results,
rankings with explanations, missing or stale information and provenance. Publication is prepare + atomic
compare-and-set (as in M11); a failed recalculation keeps the previous valid revision and is logged.
Each new revision explains what changed (forecast revision, route statuses, first conflicts, hospital
classifications, top recommendation) and why. Optional append-only JSON journal
(`OEW_M22_ASSESSMENT_DIR`); no database migration.

As built, `changes` on every revision after the first holds `forecast_changed`,
`route_status_changes` (with first conflicts), `classification_changes`, `top_recommendation_changes`
(before, after and the reason: the option is no longer generated, its new classification and rank, its
route's new status and first conflict, or "no longer produced by the router" with the segment that now
blocks or conflicts), `road_exposure_changes`, `staging_changed`, the status before and after and a
plain-text `summary`. The summary's first line names the trigger: the scenario event (id, type,
effective time, why this assessment was affected) or a manual replan. Replay recomputes every revision
from its recorded inputs and compares hashes; P2 run ids are left out of the hash because P2 makes them
random.

## 11. API (drone API, `/api/v1`)

| Method | Path | Purpose |
|---|---|---|
| POST | `/medical-response/assessments` | Create an assessment (revision 1) in the baseline or an M11 scenario |
| GET | `/medical-response/assessments` | Summaries of all assessments |
| GET | `/medical-response/assessments/{id}` | Current revision (or `?revision=n`) |
| GET | `/medical-response/assessments/{id}/revisions` | Revision summaries: status, trigger, change summary, hash |
| GET | `/medical-response/assessments/{id}/routes` | Alternatives, segment timelines, findings, first conflict (`?direction=`) |
| GET | `/medical-response/assessments/{id}/road-exposure` | Segment exposure, counts and the forecast revision used (`?status=`) |
| POST | `/medical-response/assessments/{id}/replan` | Recalculate with current inputs (`expected_revision` = compare-and-set) |
| POST | `/medical-response/assessments/{id}/replay` | Recompute every revision from its recorded inputs and compare hashes |
| GET | `/medical-response/forecasts/{forecast_id}` | A forecast revision: steps, envelope, assumptions, provenance |
| GET | `/medical-response/datasets` | Road networks, facility registries (REAL and SYNTHETIC apart), incidents, providers |
| GET | `/incidents/{incident_id}/medical-response/hospitals` | Facilities with current and forecast exposure (`?scenario_id=`) |

Create request: `incident_id`, optional `scenario_id`, `as_of` and `departure_at` (timezone-aware ISO 8601,
rejected otherwise), up to 10 `pickup_points` (unique `pickup_id`, optional timezone-aware `ready_at`),
optional `hospital_ids`, `road_network_id`, `routing_provider` (`LOCAL_GRAPH` by default, or `OSRM`) and
a full `config` override. Invalid input gets the API's standard 422 body (`REQUEST_VALIDATION_FAILED`).
No dispatch endpoint exists, and nothing sends a command to an ambulance or a dispatch system.

## 12. M11 integration

New event types (all SYNTHETIC): `ROAD_CLOSURE`, `ROAD_REOPENING`, `HOSPITAL_OPERATIONAL_STATUS_CHANGE`,
`HOSPITAL_CAPACITY_STATUS_CHANGE`, `ROUTING_PROVIDER_STATUS_CHANGE`, `FIRE_FORECAST_REVISION`,
`FIRE_SPREAD_RATE_CHANGE` (P2's own `hypothetical_base_ros_m_min`). Existing `WIND_VECTOR_CHANGE`
(wind / direction change) and `INCIDENT_FOOTPRINT_CHANGE` (fire expansion) also reach M22. The
dependency graph gains an `M22` node; scenario inputs gain M22 layers that stay out of the revision
fingerprint while empty, so existing saved scenarios keep their hashes. Real road data is never altered:
closures live only in the scenario layer. After each published event, M22 replans only the assessments
the event can affect and records the scenario revision and event it used.

As built: consumers attach to one scenario store through `app/modules/scenarios/extensions.py`
(`STORE_HOOKS`). Only the API's store gets the M22 consumer, so stores built in tests or tools behave
exactly as before. A consumer runs after a live injection has been published (never during replay or
import); its failure never undoes the published revision and is reported instead. `InjectResponse`
gains an optional `consumers` field with each consumer's report (assessments replanned, skipped and
why). M22 event payloads are validated against the ids M22 knows (road segments, hospitals,
incidents). An assessment is replanned only when the event touches it: segments of its road network,
one of its hospitals, its routing provider, its incident, or a wind region covering the incident.

## 13. Implementation notes (as built)

| Topic | As built |
|---|---|
| Package | `backend/app/modules/medical/`: `config`, `contracts`, `p2_bridge`, `forecast`, `roads`, `road_fire_exposure_analyzer`, `hospitals`, `discovery`, `fire_access_point_generator`, `routing`, `route_validation`, `ranking`, `assessment`, `store`, `service`, `scenario_link`, `synthetic`. Router `backend/app/api/medical_response.py`, registered in `app/main.py`. |
| Configuration | `MedicalResponseConfig`, recorded in every assessment with its content hash. Defaults: search radius 30 km, exclusion buffer 0 m, horizon 120 min (multiple of P2's 10-min step), margin 0 s, 3 alternatives, 10 nearest facilities routed (`max_hospitals_routed`, a performance bound), snap 250 m, closure match 5 m, input age 3 h (M8's weather age), facility status age 24 h. |
| Environment | `OEW_M22_P2_DATABASE` (P2 run database; default `var/m22_p2_forecasts.sqlite3`, gitignored), `OEW_M22_ROAD_NETWORK_FILES`, `OEW_M22_HOSPITAL_FILES` (path lists), `OEW_M22_OSRM_URL`, `OEW_M22_ASSESSMENT_DIR` (journal). None is required; nothing is hardcoded. |
| P2 envelope | At high spread the PESSIMISTIC envelope can equal the BASELINE perimeter once cells saturate the 100 m grid; both are reported as computed, nothing is widened. |
| Wind changes | P2 takes one weather field per run, so a wind event produces a new forecast revision computed from the perimeter basis time with the new wind (noted in the forecast's assumptions). |
| Pickup points | The transport departure is the later of `ready_at` (timezone-aware) and the assessment's `departure_at` (default: the assessment time). Transport status is per pickup. |
| Dispatch capability | Dispatch origins are facilities; `ambulance_station` must be VERIFIED true for a recommendation, and VERIFIED false makes the option NOT_ELIGIBLE. |
| Validation errors | Request validators raise `PydanticCustomError`, so the shared 422 handler can serialise them (a plain `ValueError` there led to a 500 during development; the shared handler was not changed). |

## 14. Tests and demo (results)

Run on 2026-12-04 (Windows, Python 3.14.2 in `backend/.venv`); no network access is needed.

| File | Tests | What it covers |
|---|---|---|
| `test_m22_forecast.py` | 10 | P2 loaded from the repository without installation, M22's own P2 database, timestamped steps and scenario envelope, revision reuse and new revisions, missing wind (UNAVAILABLE, previous revision kept), missing secondary inputs listed (REDUCED, not imputed), stale inputs, failed or rejected runs publish nothing, no engine means no substitute, SYNTHETIC scenario forecasts labelled and checked |
| `test_m22_roads_exposure.py` | 10 | declared classification and source, OSM tags without invented values, split at shared vertices, REAL and SYNTHETIC networks apart, exposure statuses and timing, forecast exposure never a damage or closure claim, closures need verification, dataset closures keep their verification state, no forecast gives UNKNOWN (current fire and buffer still count), stale forecast marked |
| `test_m22_hospitals.py` | 7 | explicit attribute states, VERIFIED needs a source and a time, OSM / Healthsites tags stay NOT_VERIFIED, idempotent ingestion, duplicates flagged not merged, REAL and SYNTHETIC registries apart, facility and entrance exposure separate, freshness and scenario overrides |
| `test_m22_routing.py` | 19 | deterministic shortest and k alternatives, blocked segments avoided while the full-network route is still reported, one-way and access restrictions, no invented route, distance weighting with unknown durations, early passage / envelope / perimeter conflicts, lead-time margin, total-only and unknown timing, beyond the horizon, missing or stale forecast, closures, current fire and exclusion, OSRM pieces matched to closures, OSRM failures (parametrized, mocked) and missing annotations |
| `test_m22_staging_ranking.py` | 17 | staging nodes outside modeled areas, `NO_VALID_STAGING_POINT`, UNKNOWN without forecast or network, nodes with only blocked roads skipped, recommended only when everything required is verified (parametrized), uncertain routes and destinations conditional (parametrized), stale facility verification, exclusions, blocks and forecast exposure, routing failures UNKNOWN, dispatch rules, ranking without weights |
| `test_m22_api.py` | 18 | scenarios A, B and C end to end, every endpoint, request validation, no dispatch or command endpoint, compare-and-set replan, failed recalculation keeps the previous revision, hospital, routing, forecast and footprint events, M22 event validation, consumer only on the API store, scenario hashes and a scenario saved before M22, OSRM failures, drone-registry incident stays UNKNOWN, identical requests give identical assessments |
| **Total** | **81** | external services mocked; P2 runs go to a temporary database |

Results (exact output):

| Command | Result |
|---|---|
| `cd backend; $env:PYTHONPATH="."; .venv\Scripts\python.exe -m pytest -q -p no:cacheprovider -W ignore::DeprecationWarning` | `356 passed, 1 warning in 61.95s (0:01:01)` (275 existing + 81 M22) |
| `backend\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -rs` (repository root, P2/P3) | `32 passed, 1 skipped, 1 warning, 5 subtests passed in 67.40s (0:01:07)`; the skip is the live external-API test (`RUN_REAL_API_TESTS=1`) |
| `backend\.venv\Scripts\python.exe backend\scripts\m22_demo.py` | `13/13 demo checks passed`, exit code 0 |

The warning is the existing Starlette `TestClient` deprecation notice.

Type checks and linting could not be run: no Python type checker or linter is installed (none was installed, per the no-new-dependency rule). Instead, a standard-library check compiled all 39 new and modified Python files and listed unused imports: 5 in M22 files were removed (tests rerun afterwards); 1 that existed before M22 (`keys` in `scenarios/store.py`) was left unchanged.

**Jury demo** (`backend/scripts/m22_demo.py`, fully SYNTHETIC, in process, temporary databases;
`--out DIR` also writes every assessment revision as JSON):

* **A, pickup at T0:** the P2 forecast is AVAILABLE; SYN-H-WEST is recommended via RL-3-02 with no
  modeled forecast conflict; the full-network route through the observed perimeter is reported
  `CURRENTLY_BLOCKED`; the maternity clinic is not eligible as an ambulance origin.
* **B, pickup 75 min later:** the same route now has a `FORECAST_CONFLICT` on RL-3-02 (the ambulance
  would leave it after the predicted perimeter may arrive); a different, conflict-free route is
  recommended.
* **C, M11 events:** a SYNTHETIC wind change produces forecast revision 2 and assessment revision 2, in
  which the north detour conflicts and the southern route is recommended; a confirmed SYNTHETIC damage
  event on RN-S-02 then leaves only conditional candidates, and human assessment is required.
  Revision 1 is unchanged, M22 replay reproduces every revision, and M11 scenario replay is equivalent.

## 15. Limitations

* **Fire model.** P2 coefficients are not calibrated (P2's own statement); 100 m cells and 10-min steps;
  one weather field per run; no spotting, suppression or terrain unless supplied. Predicted perimeters
  are model output, never observations, and the envelope is a scenario range, not a probability.
* **Data.** The repository has no real road network or facility dataset; the demo world is SYNTHETIC.
  Real GeoJSON files can be loaded through the environment variables above, but no real dataset was
  tested. Without data, results stay UNKNOWN.
* **Routing.** Durations are free-flow estimates from the data (no live traffic, no turn costs). The
  OSRM adapter was tested only against mocked responses.
* **Road impact.** No validated road-vulnerability model exists, so physical damage is never assessed;
  forecast exposure is never converted into a closure or damage claim.
* **Storage.** Assessments live in process memory, so a restart loses them. The optional JSON-lines
  journal keeps a copy of every published revision but is not reloaded at startup. P2 runs persist in
  the M22 P2 database.
* **Scope.** Advisory, offline simulation. No dispatch endpoint, no connection to emergency systems,
  no claim that a road, route or staging point is safe.

## 16. Compatibility evidence

* M11 scenarios saved before M22 import unchanged and keep their hashes:
  `backend/tests/fixtures/m11_scenario_saved_before_m22.json` (a pre-M22 SYNTHETIC export with
  4 revisions) is imported and re-hashed in `test_m22_api.py`. Empty M22 layers stay out of the
  revision fingerprint (`hash_dump`).
* OpenAPI (`docs/api/openapi.json`, regenerated with `backend/scripts/export_openapi.py`): additive
  only. 10 new paths (11 operations) and 30 new schemas; the only change to an existing schema is the
  optional `consumers` field of `InjectResponse`.
* Existing behaviour: the 275 tests that existed before M22 run unchanged and pass; the P2/P3 suite
  is unaffected (M22 loads P2 by file location and writes only to its own database).
