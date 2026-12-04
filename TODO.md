# OEW — TODO roadmap

Legend: `[x]` done and verified · `[ ]` pending · `[!]` blocked

## Stage 0 — Repository inspection
- [x] Inspect repository, git state, raw data and both M0 snapshots (read-only)

## Stage 0.5 — M0 baseline
- [x] User selected snapshot B (nested `Desktop/track2_earthwatch/data/clean`)

## Stage 1 — M0 verification (read-only)
- [x] Partial checks without artifacts: raw hashes, quality-report hash, reconciliation, raw recounts
- [x] Reproduce B byte-identically (Python 3.12.3 + pins; 20/20 hashes match); restore the 19 missing files with no overwrite
- [x] Verify SHA-256 of every artifact against B's manifest (20/20)
- [x] Schema checks against the nested `contracts.py` Arrow schemas
- [x] Row reconciliation
- [x] UTC timestamps; GeoJSON `[lon,lat]`; zone swap applied once; EONET not swapped
- [x] Null preservation, provenance, quality flags, depot nulls (81/81 PASS)
- [x] User approval of Stage 1 (2026-12-04)

## Stage 2 — Incident polygon
- [x] Generate 15 SYNTHETIC incident polygons (user request; none supplied)
- [x] Read-only validator plus report (15/15 valid, no repairs)
- [x] Tests: 18 passed
- [x] User approval of Stage 2 (2026-12-04)

## Stage 3 — Shared contracts and M8 (P4)
- [x] Python 3.14 kept; FastAPI / Pydantic / uvicorn / httpx installed and pinned (2026-12-04)
- [x] Typed contracts (all 16 listed in the master prompt, plus supporting ones) in `app/core/contracts.py`
- [x] Atlas-Recon-X1 profile from baseline B; separate sustained-wind and gust limits; gust stays unknown unless configured
- [x] Battery-time proxy: 55 × max(0, b − 0.20)
- [x] Optional synthetic Wh model with missing-parameter fallback
- [x] Wind-vector ground speed (FROM convention, crosswind / headwind / tailwind)
- [x] Preliminary (lower bound) and final feasibility; depot comparison; reason codes; UNKNOWN on missing inputs
- [x] Reachability geometry and adverse-wind scenario
- [x] M8 API endpoints and error envelope
- [x] P4 tests: 69/69 total passing
- [x] User approval of Stage 3 (2026-12-04)

## Stage 4 — M9 coverage (P5)
- [x] Lawnmower survey at 12 orientations × 2 starting directions; 360 m spacing; strip union; gaps; ranking; partial coverage
- [x] Complete routes (OUTBOUND / SURVEY / TURN / TRANSIT / RETURN) with final M8 per candidate; priority sector; M9 API
- [x] M9 tests: 32 new (synthetic polygons + baseline B API); 101/101 total passing
- [x] User approval of Stage 4 (2026-12-04)

## Stage 5 — M10 simulation (P5)
- [x] State machine, fixed-step deterministic sim, telemetry, WebSocket, coverage only during survey
- [x] Replay from the command log; real-time runner (speed paces wall time only); modeled-failure state; mission REST API
- [x] M10 tests: 43 new; 144/144 total passing
- [x] User approval of Stage 5 (2026-12-04)

## Stage 6 — M11 scenarios (P6)
- [x] Synthetic event injection, dependency graph (existing modules only), revisions, atomic publish, replanning
- [x] Ground-state launch gate; in-flight replanning (continue / modify / reduce / early return / no modeled return) with successor missions; scenario API
- [x] M11 tests: 40 new; 184/184 total passing
- [x] User approval of Stage 6 (2026-12-04)

## Stage 7 — Integration and final verification
- [x] End-to-end tests (8; full chain on baseline B + §17 invariants)
- [x] OpenAPI export and endpoint docs (`docs/api/`)
- [x] Final report (`docs/FINAL_REPORT.md`); 192/192 tests, M0 81/81
- [x] User final review: Stage 7 approved (2026-12-04)

## Post-review additions (requested 2026-12-04)
- [x] Live playback-speed change (REST + WebSocket)
- [x] Before/after diff between revisions of one scenario
- [x] Scenario save/load to JSON (hash-verified replay)
- [x] Open-Meteo weather adapter (frozen FORECAST snapshots; offline tests; one live format check)
- [x] Tests (22 new; 214/214), OpenAPI (41 paths), docs
- [x] Demo viewer in `demo/` (visual page, run with `demo/serve_demo.py`); 216/216 tests
- [x] Real terrain (DEM) obstacles, optional geofence keep-out, 8 examples, demo tab 3; 238/238 tests
- [x] Drone ops: return to base, launch windows, multi-sortie coverage memory; 247/247 tests, OpenAPI 52 paths
- [x] Demo tab 4 "Drone ops" (RTB, launch windows, sorties), checked in the browser pane
- [x] Independent drone audit against the organizer zip (20 checks, `docs/drone_requirements_audit.md`)
- [x] CDC checklist one by one on `data/` (`backend/scripts/drone_checklist.py`): 36/37 PASS
- [x] Priority sector flown first when the battery is short (M9 ranking; approved and done 2026-12-04); checklist 37/37
- [x] Read-only M8–M11 audit (verdict IMPLEMENTED_BUT_NOT_FULLY_VERIFIED); corrections G1, G3, G4 applied after approval; 275/275 tests
- [ ] G2 (decision): keep missing gust as a flag only, or make it UNKNOWN (`require_gust_check`)
- [ ] G5 (optional): normalize the remaining area before validation in `replan` (as `sorties._plannable_ll`)
- [ ] G6 (optional): start sortie k of `/coverage/sorties` as an M10 mission
- [ ] User review of the additions and the demo
- [ ] Not possible without M1–M3: confidence map, uncertainty-driven sector scanning

## Housekeeping (low priority, needs user OK)
- [ ] Nested M0 e2e test expects raw files under `Desktop/track2_earthwatch/data/raw/`
- [ ] Root `README.md` run instructions
- [ ] Remove the empty `backend/tools/` directory

## Post-merge review (2026-12-04)
- [x] Review the merge of origin/main into salah; restore `PROJECT_CONTEXT.md`, drone `.gitignore` entries, M0 schema checks, checklist on `data/clean`, frontend exclusions in drone tests, exact P3 metrics test
- [x] Decision: restore `data/clean` to exact B bytes from `data/derived/m0_repro_b/clean` and add `data/clean/** -text` to `.gitattributes`
- [x] Frontend scenario calls now use the drone API contract (`event_type`, m/s) in `frontend/services/droneApi.ts`; no backend change
- [ ] Specification: P3 score weights and thresholds (teammate-owned)
- [ ] Unresolved requirement: Darija note on the route / priority sector (clarify with the team before implementing)
- [x] Commit the merge (Salah only as author): `860fa0ed`, local only (salah 9 commits ahead of origin/salah)

- [x] Integration: alert metrics mapped to the Settings counters in `frontend/services/api.ts`
- [x] Integration: simulation calls get a 60 s timeout (`SIMULATION_TIMEOUT_MS`)
- [ ] Not verified: the time limit of the Next.js `/backend` rewrite proxy (Next 16.5 not installed)
- [ ] P2 (teammate): live weather / terrain return 500 instead of a clear error when Open-Meteo is unreachable
- [ ] Not verified: frontend UI itself (no `node_modules`), live Open-Meteo calls, both servers running together

## M22 — Predictive medical response access (2026-12-04, master implementation prompt)
- [x] Phase 0 inspection and design (`docs/M22-MEDICAL-RESPONSE.md`)
- [x] Fire forecasts from the existing P2 engine: timestamped steps, scenario envelope, immutable revisions, UNAVAILABLE / REDUCED / STALE, SYNTHETIC scenario forecasts
- [x] Road networks (GeoJSON, OSM tags), exposure analyzer with the seven statuses, closures only from verified sources or SYNTHETIC events
- [x] Hospital registries (REAL and SYNTHETIC apart, explicit attribute states), discovery, staging candidates (`NO_VALID_STAGING_POINT`)
- [x] Routing (local graph with Yen alternatives; OSRM adapter, mocked), time-dependent segment validation, ranking without weights
- [x] Assessment revisions (compare-and-set, failure log, replay, change explanations), M11 events and consumer hooks
- [x] API (11 operations, no dispatch), OpenAPI regenerated (62 paths), 81 tests (356/356), SYNTHETIC demo 13/13
- [ ] User review of M22
- [ ] Not verified: a live OSRM server; real road and facility datasets (none in the repository)
- [ ] Optional: reload assessments from the JSON-lines journal at startup (in memory today)
- [ ] Commit M22 (Salah only as author), when asked
