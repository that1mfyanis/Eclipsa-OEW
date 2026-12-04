# M9: Coverage planning (Stage 4, P5)

> **Simulation only.** Coverage is a modeled sensor footprint over a SYNTHETIC incident polygon. It is not evidence of real sensor performance or flight authorization.

## Code
- `backend/app/modules/coverage/`:
  - `config.py`: `MODEL_VERSION = m9-coverage-0.1.0`, `CoverageConfig`
  - `lines.py`: line generation and route operations
  - `planner.py`: candidates, final M8, partial planning, ranking
- API: `backend/app/api/coverage.py`, which provides `POST /api/v1/coverage/plan` and `POST /api/v1/coverage/compare`.
- Contracts: `CoverageCandidate`, `CoverageResult` in `backend/app/core/contracts.py`.
- Tests: `backend/tests/test_m9_coverage.py` (synthetic metric polygons, calm synthetic weather) and `test_m9_api.py` (baseline B with the synthetic incidents).

## Method
1. **Validate, never repair.** Input geometry goes through the Stage 2 validator; invalid or empty geometry raises `CoveragePlanningError`, which the API returns as 422 `COVERAGE_PLANNING_FAILED`. GeoJSON must use lists, as JSON does.
2. **Metric frame.** The planner projects to a local AEQD centred on the incident centroid. Outputs return to EPSG:4326 `[lon, lat]`.
3. **Parameters.**
   - Swath comes from the UAV profile (450 m).
   - Overlap is 20%, so the maximum line spacing is 360 m.
   - Line positions run from `min + swath/2` to `max − swath/2`, evenly spaced so that the actual spacing is ≤ 360 m. A target narrower than the swath gets one centred line.
   - Lines are clipped to the target and extended by `swath/2` at each end by default (`line_extension_m`), so the flat strip caps reach oblique edges.
4. **Candidates.** 12 orientations (0°–165°, step 15°) × 2 start directions gives 24 candidates per depot. The candidate ID is `DEPOT:OOO:±`.
   - Disconnected parts are visited nearest-first from the depot.
   - Lines alternate direction (boustrophedon).
5. **Route.** The route is OUTBOUND → SURVEY / TURN / TRANSIT → RETURN.
   - A TURN joins consecutive lines of the same component. It is modelled as a semicircle on the chord, with `path_length_m = π·chord/2`, `course_end_rad` and `turn_direction` (+1 is clockwise).
   - A TRANSIT joins anything else: clipped pieces, holes, or a different component.
6. **Coverage.** Coverage is the union of flat-capped, mitred buffers of **SURVEY pieces only**, intersected with the target. TURN and TRANSIT segments never count.
   - The planner reports covered area, uncovered area, `gap_count` (polygons in the uncovered part) and the uncovered geometry.
   - `full_coverage` is true only if uncovered area ≤ 1e-3 m² (`numeric_area_tolerance_m2`). Otherwise `coverage_fraction` is strictly below 1.0, so it never reads as a false 100 %.
7. **Final feasibility.** Every candidate's complete route goes through M8 `evaluate_route`, stage FINAL, with full wind, battery and reserve checks. The selected candidate carries the full `FeasibilityResult` and `MissionRoute`.
   - The M8 preliminary lower bound is also returned. It is never GO.
8. **Partial coverage.** Truncation happens only when the failing codes are budget-only: `RETURN_RESERVE_VIOLATED`, `EXCEEDS_BUDGET_EVEN_AT_FULL_BATTERY` or `ENERGY_RESERVE_VIOLATED`.
   - A binary search finds the longest feasible prefix of survey pieces, then the route returns.
   - The result is marked `partial`, `PARTIAL_COVERAGE_ONLY` and `full_coverage = false`.
   - Wind or airspeed violations and unknown inputs are never truncated. UNKNOWN stays UNKNOWN (for example, baseline depots without overrides).
9. **Priority sector.** The optional `priority_geometry` is validated, then intersected with the target.
   - The planner reports priority area, covered area and fraction.
   - If no priority geometry is given, it sets the flag `PRIORITY_SCANNING_UNAVAILABLE_NO_VALID_PRIORITY_GEOMETRY` and the criterion is neutral.

## Ranking (lexicographic, no invented weights)
1. Status: FEASIBLE, then UNKNOWN, then INFEASIBLE.
2. Higher priority coverage fraction, only when a priority geometry is given: the critical sector comes first. Changed on 2026-12-04, at the user's request. Before, priority only broke ties between plans with equal total coverage, so with a short battery a plan could leave most of the critical sector uncovered.
3. Higher coverage fraction.
4. Lower energy (Wh) when a complete energy model exists, otherwise lower total duration.
5. Fewer turns.
6. Candidate ID (deterministic tie-break).

`/compare` orders depots by their selected candidate with the same key. The exact wording is in `RANKING_METHOD` in each result.

## Baseline B smoke matrix (as_of 2026-12-01T23:00Z, overrides available=true, battery 100 %)
12 of the 30 depot–incident pairs are SIMULATION_FEASIBLE:
- **Full coverage:** INC-SYN-001, 002, 011, 014 from DEPOT-TIZI, and 006 from DEPOT-TARF.
- **Partial coverage:** 003 (23 %), 004 (87 %), 007 (1.2 %) and 015 (28 %) from TIZI; 005 (60 %), 010 (69 %) and 012 (32 %) from TARF.

Each plan takes ≤ 0.14 s. Without overrides nothing is GO, because battery and availability are UNKNOWN.

## Limitations
- Turns are geometric semicircles flown at cruise TAS. There is no bank-angle or minimum-radius model.
- The order of disconnected components is greedy nearest-first. It is not an optimal tour.
- Partial plans are prefixes of the planned order. They don't re-optimize which pieces to keep.
- Weather is the nearest-grid ESTIMATED sample (see M8), cached on a 0.01° lattice per plan.
