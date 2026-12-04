# Drone role audit (P4 / P5 / P6) against the organizer files

_2026-12-04. Input: `track2_earthwatch.zip` supplied by the user._

## The zip
It contains the four organizer files, and nothing else:
- `eonet_curated_events_5000.json`
- `firms_thermal_detections_15000.csv`
- `geofences_and_uav_depots.json`
- `wind_and_terrain_grid_6000.csv`

All four are **byte-identical** to `data/raw/`:

| File | SHA-256 |
|---|---|
| EONET | `3e84a33d…` |
| FIRMS | `9e3ebf6e…` |
| assets | `12a6ae79…` |
| weather | `8ab6e97e…` |

These are the inputs that baseline B was built from. Nothing changes and nothing needs re-ingesting. The zip was extracted to a scratch folder only; `data/raw/` was not touched.

## Data that the drone role uses
**`uav_depots`:**
- DEPOT-TIZI (4.0459, 36.7118) and DEPOT-TARF (8.3138, 36.7672);
- both Atlas-Recon-X1: 55 min battery, 65 km/h, 450 m swath, 42 km/h wind limit, 20 % RTB reserve.
- Availability, current battery and gust limit are **not** in the file. They stay UNKNOWN unless a SYNTHETIC override is given.

**`protected_geofences`:**
- GF-01..04, with vertices given as **[lat, lon]**. They are swapped exactly once.
- They are protected zones, not no-fly zones. They are used as keep-out only by explicit assumption.

**Wind grid:**
- `wind_speed_kmh`, `wind_bearing_deg` (assumed FROM, flagged), mixed timestamp formats.
- `terrain_slope_deg` and `fuel_dryness_index` are fire-spread proxies (M5), not drone inputs. Terrain for the drone comes from a real DEM (`docs/modules/terrain_obstacles.md`); the file's slope column is never presented as a DEM.

**FIRMS / EONET:** detection and event inputs for M1–M3, outside the drone role.

## Independent checks
`backend/tests/test_drone_requirements_audit.py` (20 tests) recomputes the expected values from the raw files with its own parsing and geometry (pyproj, shapely), then compares them with the API.

| Requirement (PROJECT_CONTEXT) | Check | Result |
|---|---|---|
| §3.4 depot profile | battery 3300 s, 18.06 m/s, 450 m, 11.67 m/s, reserve 0.20, positions; availability/battery/gust unknown | PASS |
| §3.4 geofence swap once | each polygon equals the raw [lat,lon] swapped; GF-01 at lon ≈ 4.4 | PASS |
| M4 wind lookup | nearest grid by geodesic distance, latest raw row ≤ as_of (3 incidents); u = −s·sin θ, v = −s·cos θ | PASS |
| M8 ground speed | `sqrt(TAS² − cross²) + along` and duration = length / GS for every straight leg; totals add up | PASS |
| M8 battery proxy | 55 × (1 − 0.20) = 44 min at 100 %; 55 × (0.60 − 0.20) at 60 %; 20 % is INFEASIBLE | PASS |
| M8 missing / unavailable | no state → UNKNOWN / UNDETERMINED; unavailable → INFEASIBLE / NO_GO | PASS |
| M8 preliminary then final | both depots evaluated; preliminary never GO (`PRELIMINARY_PASS_FINAL_ROUTE_REQUIRED`) | PASS |
| M8 wind limit | SYNTHETIC wind 0.3 m/s above 42 km/h → INFEASIBLE (wind-limit code); 0.3 m/s below → no wind-limit code | PASS |
| M8 ranking | coverage, then duration or energy, never distance alone | PASS |
| M9 spacing / orientations | 450 × (1 − 0.2) = 360 m; ≥ 24 candidates (12 orientations × 2 ends) | PASS |
| M9 coverage | union of 450 m flat-capped strips on the SURVEY legs ∩ polygon matches `coverage_fraction` within 0.2 % (rectangle, concave, hole, multipolygon, star) | PASS |
| M9 no false 100 % / gaps | all 15 incidents: full plans have 0 gaps; partial plans stay < 1 | PASS |
| M9 route continuity | depot → … → depot, legs joined within 0.5 m | PASS |
| M10 simulation | PLANNED → OUTBOUND → SURVEY → RETURN → COMPLETED; no coverage before the survey; battery never rises; end time, coverage and battery equal the plan | PASS |
| M11 mid-flight wind | replanning options include CONTINUE and EARLY_RETURN, and one is selected | PASS |
| M11 depot loss | coverage output recalculated → INFEASIBLE with `DEPOT_UNAVAILABLE` | PASS |

Return to base, launch windows and multi-sortie coverage are covered by `test_drone_ops.py` (9 tests) and were driven in the demo (tab 4).

## Not built, and why
- **Multi-depot coverage memory** (listed as an extra). The two depots are **381 km** apart. The calm-air radius at full battery is 44 min × 65 km/h / 2 ≈ **23.8 km**, so no fire can be reached from both depots and a handoff could never happen with this data. Each fire is still compared across both depots (`/coverage/compare`), and coverage memory works within a depot: in-flight successors, RTB and sorties.
- **Confidence map / uncertainty-driven sectors.** These need M1–M3, which are outside the drone role. A `priority_geometry` is supported.
- **Wind varying during one flight.** M8 keeps one wind per mission. The baseline has no value after its as_of anyway.
- **`POST /missions/plan` (suggested name).** The same work is done by `POST /api/v1/missions` (plan + create) and `POST /api/v1/coverage/plan`.
