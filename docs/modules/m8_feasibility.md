# M8 — Simulated UAV launch-condition and mission feasibility (P4)

> Offline software simulation only. This is not flight authorization or a safety assessment, and it sends no commands to any aircraft.

**Code:** `backend/app/modules/feasibility/`. Shared contracts are in `backend/app/core/contracts.py`; HTTP endpoints are in `backend/app/api/feasibility.py`.

## Outputs
- **Canonical status:** `SIMULATION_FEASIBLE` / `SIMULATION_INFEASIBLE` / `UNKNOWN`
- **Decision label:** `SIMULATED_GO` / `SIMULATED_NO_GO` / `SIMULATED_UNDETERMINED`
- **Traceability:** every result carries `scenario_id`, `revision_id`, `generated_at` (the logical replay clock, which defaults to `as_of`), `provenance`, `data_classification=SIMULATED`, `quality_flags`, `model_version` (`m8-feasibility-0.1.0`) and `config_version` (a hash of the config).

## Units and conventions
- **Internal units:** m, m/s, s, m² and radians. Organizer km/h, minutes and percentages are converted once, in `app.modules.baseline.loader`.
- **Course:** radians clockwise from true north.
- **Wind direction:** the meteorological **FROM** bearing θ, as produced by M0 (`wind_from_deg`, an explicit assumption of the source data).
- **Wind vector (direction the air moves TO):** `u_east = −s·sin θ`, `v_north = −s·cos θ`.
- **Ground speed along course c:** with `d = (sin c, cos c)`, along-track `a = w·d` and signed crosswind `x = u·cos c − v·sin c`:
  `forward ground speed = sqrt(TAS² − x²) + a`.
  A segment is rejected if |x| ≥ TAS or the ground speed is ≤ 0.

## Battery-time proxy (not an energy model)
```
battery_fraction             = current_battery_percentage / 100.0
available_simulation_minutes = 55.0 * max(0.0, battery_fraction - 0.20)    # 44 min at 100 %
```
The 55 min and 20 % values come from the depot profile. No Wh value is derived from this proxy.

**Optional synthetic Wh model** (`FeasibilityConfig.energy_model`):
- It is used only when capacity, reserve %, power for every segment kind, `model_version` and provenance are all supplied.
- Energy per segment: `energy_Wh = power_W × duration_s / 3600`.
- Otherwise the result reports `ENERGY_PARAMETERS_MISSING:…` (or `ENERGY_MODEL_NOT_CONFIGURED`) and the time proxy alone decides.

## Inputs that stay UNKNOWN
In baseline B, depot `available`, `battery_pct` and `gust_limit_kmh` are null and weather gusts are absent.
- **Availability and battery** come only from the depot record or an explicit `SimulationOverrides` (labelled SYNTHETIC, with the source recorded in `inputs_used`). They are never assumed.
- **Gust:**
  - With the default `require_gust_check=false`, a missing gust limit or observation only adds the `GUST_LIMIT_UNKNOWN` / `GUST_NOT_EVALUATED` flags.
  - With `true`, it makes the result `UNKNOWN`.
  - When a gust limit **and** a gust value exist, the limit is enforced.

## Status precedence
1. **Hard violation → INFEASIBLE.** This holds even if other inputs are unknown. Hard violations are:
   - the depot is unavailable;
   - sustained wind, gust, crosswind, no-forward-progress, ground-speed or airspeed limit;
   - a malformed route (empty, discontinuous, not starting or ending at the depot, no RETURN);
   - `EXCEEDS_BUDGET_EVEN_AT_FULL_BATTERY`: battery can't exceed 100 %, so this holds whatever the unknown battery state.
2. **Missing required input → UNKNOWN.** That is availability, battery, or usable weather (`WEATHER_UNAVAILABLE` / `WEATHER_STALE` / `WEATHER_TOO_FAR`).
3. **Budget failure → INFEASIBLE.** That is `RETURN_RESERVE_VIOLATED`, `NO_USABLE_BATTERY_ABOVE_RESERVE` or `ENERGY_RESERVE_VIOLATED`.
4. **Otherwise → FEASIBLE**, with `ALL_MODELED_CHECKS_PASSED`.

The whole route is checked against the budget: outbound + survey + turns + transit + return, with the return reserve already excluded from the budget.

## Weather
`app.modules.weather.sampler.GridWeather` finds the nearest grid point (WGS84 geodesic) and takes its latest sample with `valid_at ≤ as_of`, so no future values are used.
- **Reported:** distance and age.
- **Classification:** ESTIMATED, with the flags `WEATHER_SOURCE_OBS_OR_FORECAST_UNKNOWN`, `GUST_OBSERVATION_UNAVAILABLE` and `WEATHER_HOURLY_GAP_AT_GRID`.
- **Sampling:** each segment is sampled at its midpoint, and wind is assumed constant during the mission (flagged).
- **Prototype limits:** age ≤ 3 h and distance ≤ 75 km. The grid spacing is about 100 km, so the nearest grid point is at most about 70 km away.

## Two-step feasibility
- **Preliminary** (`evaluate_preliminary`) is an optimistic **lower bound** built on a virtual route that is never flown:
  - depot → nearest point of the polygon;
  - a survey of length `area / swath` (no overlap, no turns), flown half each way along the orientation that is fastest in the sampled wind (15° steps);
  - straight back to the depot.

  If even this fails, the result is NO_GO. If it passes, the result is `UNKNOWN` / `SIMULATED_UNDETERMINED` with `PRELIMINARY_PASS_FINAL_ROUTE_REQUIRED`: **a GO is never issued from a straight-line estimate.** An informational full-survey estimate (360 m spacing plus turns, no wind) is attached.
- **Final** (`evaluate_route`) evaluates a complete `MissionRoute`, which M9 will generate in Stage 4. TURN segments with `course_end_rad` and `turn_direction` are integrated over their heading sweep.

## Depot comparison
`rank_depots` uses a lexicographic order with no invented weights:
1. status;
2. preliminary pass;
3. battery-time margin;
4. Wh margin;
5. end-of-mission battery %;
6. weather distance, then age;
7. total duration;
8. adverse-scenario robustness;
9. `depot_id`.

## Reachability and adverse scenario
- **Reachability:** `reachability()` builds an out-and-back envelope. For each course c, the radius R satisfies `R/gs(c) + R/gs(c+π) = T`, using one wind vector sampled at the depot. It is labelled `MODELED_REACHABILITY_NOT_A_SAFE_FLIGHT_BOUNDARY` and lists its limitations. If the inputs can't support it, it returns no geometry and `UNKNOWN`.
- **Adverse comparison:** `compare_adverse()` re-runs any evaluation with a SYNTHETIC wind perturbation. Defaults are wind speed × 1.5, optional extra wind and bearing shift, and an optional gust value. It reports status changes, the margin delta and added or removed reason codes.

## Baseline B behaviour at `as_of = 2026-12-01T23:00Z`
Evaluated with explicit overrides (available = true, battery = 100 %).
- **Wind:** the nearest grid points give 33 km/h at TIZI and 24 km/h at TARF. The sustained limit is 42 km/h, so the default adverse ×1.5 makes TIZI wind-limited.
- **Preliminary passes (7 of 30 depot–incident pairs):**
  - via TIZI: INC-SYN-001, 002, 004, 011 and 014;
  - via TARF: INC-SYN-005, 006 and 010.
- **Lower-bound failures:** all the others. These include the large incident (007, about 99 min short), the far one (008) and the remote one (009).
- **Without overrides:** every result is UNKNOWN or INFEASIBLE, and never GO.

## HTTP endpoints (OpenAPI at `/docs`)
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/health` | baseline manifest hash, `as_of`, disclaimer |
| GET | `/api/v1/depots` | depots with UNKNOWN operational state |
| POST | `/api/v1/feasibility/preliminary` | `incident_id` or a GeoJSON geometry (validated, never repaired), plus per-depot `overrides`, optional `adverse`, optional `config` → results, ranking, adverse comparisons |
| POST | `/api/v1/feasibility/route` | final check of a complete `MissionRoute` |
| POST | `/api/v1/depots/{id}/reachability` | modeled reachability envelope |

Errors use the envelope `{code, message, details, revision}`.

## Limitations
- The simplified wind triangle has no climb, acceleration, payload or temperature effects.
- Turns are modeled only when M9 supplies them.
- There is no terrain, obstacle or airspace model.
- The weather grid is coarse, and the source doesn't say whether values are observed or forecast.
- B's epoch timestamps are probably 1 h early, which leaves hourly gaps at some grids (see Stage 1).
