# Weather sources: baseline grid or Open-Meteo snapshot

> Open-Meteo values are numerical **weather-model output**, labelled `FORECAST`. They are not observations. Every UAV result computed with them is still an offline simulation, not flight authorization.

## Code
- `backend/app/modules/weather/open_meteo.py`: request building, HTTP fetch (Python standard library only, no new dependency), response checks, the frozen `OpenMeteoSnapshot`, and `OpenMeteoWeather`.
  - `OpenMeteoWeather` is a weather provider with the same call signature as the baseline `GridWeather`.
- `backend/app/api/weather.py`: snapshot endpoints and `resolve_weather(weather_snapshot_id)`.
- Tests: `backend/tests/test_open_meteo.py`, 8 tests.
  - They never reach the network: the real fetcher is replaced by one that fails the test.

## How it is used
1. **Create a snapshot.** `POST /api/v1/weather/open-meteo/snapshots` fetches the data once, or imports saved raw responses, and returns a `snapshot_id`.
2. **Use it in a request.** Pass `"weather_snapshot_id": "<id>"` to any of these endpoints:
   - `POST /api/v1/feasibility/preliminary`
   - `POST /api/v1/feasibility/route`
   - `POST /api/v1/depots/{id}/reachability`
   - `POST /api/v1/coverage/plan` and `/compare`
   - `POST /api/v1/missions`
3. **Default.** Without `weather_snapshot_id`, every endpoint uses the baseline B grid exactly as before.

Scenarios (M11) keep using the baseline grid plus their synthetic wind layers.

## Snapshot request
| Field | Default | Meaning |
|---|---|---|
| `points` | `[]` | Extra `{point_id, lon, lat}` |
| `include_depots` | `true` | One point per baseline depot (`depot:<id>`) |
| `include_incidents` | `true` | One point per synthetic incident centroid (`incident:<id>`) |
| `lattice` | none | `{bbox, spacing_deg ≥ 0.05}` regular points (`lattice:i:j`) |
| `start_date` / `end_date` | baseline `as_of` date − 1 day / baseline `as_of` date | Hourly range (UTC) |
| `responses` | none | Raw Open-Meteo responses, in point order. Imports without network. |

There is a limit of 50 points per snapshot.

The request sent to Open-Meteo is one call for all points:
`/v1/forecast?latitude=..&longitude=..&hourly=wind_speed_10m,wind_direction_10m,wind_gusts_10m&wind_speed_unit=ms&timeformat=unixtime&timezone=GMT&start_date=..&end_date=..`.
- Only coordinates and dates are sent.
- The base URL is `app.api.weather.OPEN_METEO_URL` (default `https://api.open-meteo.com/v1/forecast`).

## Rules
- **Frozen snapshots.** A snapshot is never refreshed in place.
  - Its id is `OM-` + SHA-256 of the request and the raw responses, so the same data always gives the same id.
  - `GET /api/v1/weather/snapshots/{id}?include_raw=true` returns the raw responses so the same snapshot can be imported again later.
- **Units.** Units are checked against `hourly_units` (m/s, °, unixtime). Any other unit is rejected (`OPEN_METEO_UNEXPECTED_UNITS`); nothing is converted by guess.
- **Missing values stay missing:**
  - an hour with no speed or no direction is skipped;
  - a missing gust stays `None`, with the flag `GUST_OBSERVATION_UNAVAILABLE`;
  - per point, the snapshot reports `usable_hours`, `missing_hours` and `gust_missing_hours`.
- **Lookup.** The provider takes the nearest point, measured to the model grid point Open-Meteo returns, not the requested point. It then uses the latest usable hour with `valid_at ≤ as_of`, so later values are never used.
  - M8's existing limits apply: `max_weather_age_s` and `max_weather_distance_m`. Route points too far from every snapshot point are `WEATHER_TOO_FAR`, so the result is UNKNOWN. Add points or a lattice to avoid this.
- **Gust.** Open-Meteo gives gusts, so the gust check runs whenever the depot profile has a gust limit. Baseline depots have none, so gust stays flagged, not blocking.
- **Labels on every sample:**
  - classification `FORECAST`;
  - flags `WEATHER_NUMERICAL_MODEL_OUTPUT_NOT_OBSERVATION`, `WEATHER_WIND_10M_ABOVE_GROUND`, and `WEATHER_HOURLY_GAP_AT_POINT` when the age is over 1 h;
  - provenance `open-meteo:forecast-api` with the snapshot id, point id, response hash and fetch time.

  These flags reach the M8 `weather_quality` of every result.
- **Errors:**
  - network or HTTP failure: 502 `OPEN_METEO_UNAVAILABLE` / `OPEN_METEO_REQUEST_REJECTED`;
  - malformed response: 502 `OPEN_METEO_RESPONSE_INVALID`;
  - unknown snapshot: 404 `WEATHER_SNAPSHOT_NOT_FOUND`.

## Verified
- **Offline tests (8 passed):** parsing, units, missing hours and gusts, nearest lookup with no future values, content-addressed ids, default points, re-import without fetching, and API wiring.
  - Calm wind gives a feasible plan and a completed mission. Wind at 40 m/s gives `WIND_LIMIT_EXCEEDED`.
- **One manual live request (2 points, 2026-11-30 → 2026-12-01):**
  - 48 hourly values per point, none missing;
  - units m/s and °;
  - model grid points returned about 2–4 km from the requested points.

## Limitations
- Snapshots live in process memory. Keep the `include_raw` output to re-import a snapshot after a restart.
- Point samples, not a field: nearest point only, with no interpolation and no terrain.
- 10 m wind is used as the flight-level wind.
- Wind is constant along each leg: M8 samples each segment midpoint at `as_of`.
