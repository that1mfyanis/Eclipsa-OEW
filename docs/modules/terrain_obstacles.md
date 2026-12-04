# Real terrain and geofence obstacles (M8 / M9 / M10 extension)

Simulation only. These are never flight authorization, and nothing here is a certified airspace or obstacle database.

## What it adds
- **Terrain (DEM).** A frozen elevation grid (`TerrainSnapshot`, id `TR-…`, content-addressed).
  - The bundled snapshot `data/external/dem_kabylie_0p02.json` is real ground elevation: Copernicus DEM GLO-90 through the Open-Meteo elevation API, a 0.02° grid over Kabylie, 35×27 nodes, 0–2121 m, snapshot `TR-a5698d97853c`.
  - The grid is classified OBSERVED (a measured elevation model). Values between nodes are bilinear interpolation (ESTIMATED).
- **Terrain-following flight (SYNTHETIC parameters).** `TerrainFlightConfig` holds:
  - `ceiling_amsl_m` (required);
  - `height_agl_m` (default 120);
  - climb and descent rates (default 3 and 4 m/s);
  - `lateral_margin_m` (default 100);
  - `sample_spacing_m` (default 100).

  Ground higher than `ceiling − AGL` cannot be overflown, so it becomes a keep-out area. So does any node with missing elevation.
- **Geofences.** These are the baseline zones GF-01..04. They are **protected areas, not no-fly zones**. Treating them as keep-out is off by default, and turning it on (`geofences_as_keep_out=true`) is flagged as an assumption.

## Where it acts
| Module | Effect |
|---|---|
| M8 evaluator | Each segment is sampled along its real path (turn arcs included). New reason codes: HARD `TERRAIN_ABOVE_CEILING` and `ROUTE_ENTERS_GEOFENCE_KEEP_OUT`; UNKNOWN `TERRAIN_DATA_UNAVAILABLE` (route leaves the snapshot). Climb and descent time is added to launch and landing. The result's `obstacles` block holds the profile (≤ 400 points), the terrain config and the segments above the ceiling. |
| M8 preliminary / reachability | Not obstacle-aware (lower bound). This is flagged: `OBSTACLES_IGNORED_IN_LOWER_BOUND`, `OBSTACLES_NOT_MODELED_IN_ENVELOPE`. |
| M9 planner | Plans on the target minus the buffered keep-out. It keeps only the part reachable from the start; `TARGET_PART_UNREACHABLE_AROUND_KEEP_OUT` is flagged. Outbound, return, turns and transits that would cross the keep-out become detours on a visibility graph. Refusals: `TARGET_INSIDE_KEEP_OUT`, `TARGET_UNREACHABLE_AROUND_KEEP_OUT`. A target partly in keep-out is never reported as 100 %. |
| M10 telemetry | `ground_elevation_m` and `altitude_amsl_m` (terrain-following) |

All of it is additive. Requests without `terrain` and without `geofences_as_keep_out` produce exactly the same results and hashes as before.

## API
- `POST /api/v1/terrain/snapshots`: import a grid of responses.
- `POST /api/v1/terrain/snapshots/bundled/{name}`: load the bundled DEM.
- `GET /api/v1/terrain/snapshots[/{id}]`: optional `include_grid` and `include_raw`.
- `GET /api/v1/terrain/snapshots/{id}/elevation`: elevation at one point.
- `GET /api/v1/terrain/snapshots/{id}/keep-out`
- `GET /api/v1/geofences`
- `GET /api/v1/terrain/examples`

## Examples (`data/synthetic/terrain_examples.json`)
The ground is real. The fire polygons, the depot readiness and the ceilings are SYNTHETIC. Each example carries its expected result, and the tests check them all.

| Id | Situation | Expected |
|---|---|---|
| EX-T1 | Valley fire, terrain clear | FEASIBLE |
| EX-T2 | Ridge between the depot and the fire | FEASIBLE, outbound detour (≥ 2 legs) |
| EX-T3 | Hills south-west of the depot | FEASIBLE, detours both ways |
| EX-T4 | Hillside fire partly above the ceiling | FEASIBLE, partial (`TARGET_PARTLY_IN_KEEP_OUT`) |
| EX-T5 | Large ridge fire | INFEASIBLE (`RETURN_RESERVE_VIOLATED`) |
| EX-T6 | Djurdjura crest | 422 `TARGET_INSIDE_KEEP_OUT` |
| EX-T7 | Route leaves the snapshot | UNKNOWN (`TERRAIN_DATA_UNAVAILABLE`) |
| EX-G1 | El Kala geofence as keep-out (assumption) | FEASIBLE, partial |

## Limits
- The grid is 0.02° (about 2 km). Ridges narrower than the grid can be missed, and the lateral margin only partly covers this.
- Keep-out cells are boxes around high nodes. That is conservative, not exact.
- No buildings, lines or masts. Vertical speeds and the ceiling are SYNTHETIC.

Tests: `backend/tests/test_terrain_obstacles.py` (22).
