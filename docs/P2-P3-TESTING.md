# P2/P3 Testing and Operation

## Install and run

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
cp .env.example .env  # optional; export values with your preferred env loader
.venv/bin/p2p3 init-db
.venv/bin/p2p3 validate-data
.venv/bin/p2p3 import-data
.venv/bin/p2p3 serve --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs`. The database and WorldCover cache directories are created as needed. The optional live WorldCover sampler requires `.venv/bin/pip install -e '.[worldcover]'`.

## Automated suite

```bash
.venv/bin/pytest
```

Coverage includes:

- supplied-data timestamp variants, duplicate/invalid FIRMS rows, and geofence coordinate swap;
- weather classification, caching, missing fields, circular wind interpolation, and wind-from to wind-to conversion;
- Horn slope/aspect calculation and elevation parsing;
- anisotropic scenario ordering, 1/3/6-hour milestones, `SIMULATED` provenance, and water barriers;
- zone CRUD/GeoJSON, observed ETI 0, simulated internal-step ETI, and `OUTSIDE_HORIZON`;
- alert scenarios A–I, audits, lifecycle, suppression metrics, unique dedup constraint, and process restart;
- core REST behavior and invalid WGS84 geometry.

## Required scenarios

| Scenario | Automated assertion |
|---|---|
| A — New incident | First snapshot creates one `NEW`; repeat does not create another. |
| B — FRP escalation | Threshold crossing creates/updates `ESCALATED` and notifies. |
| C — Footprint expansion | Configured increase changes score and triggers escalation. |
| D — New zone | Independent `ZONE_THREATENED` record and immediate notification. |
| E — Unchanged repeat | Existing alert retained; suppression audit increments. |
| F — Critical in cooldown | New critical record immediately bypasses cooldown; lower alert remains historical. |
| G — Different zone | A second zone gets a different condition/dedup key and alert. |
| H — Acknowledgement | Operator/timestamp persisted; alert remains active; future escalation is allowed. |
| I — Restart | A new service instance using the same SQLite file retains alerts, snapshots, cooldown, and dedup behavior. |

Use `/api/v1/testing/incidents/{id}/inject` to reproduce A–H manually by changing FRP, footprint, spread rate, dangerous wind, ETI, and `threatened_zone_ids`. Scenario I is reproduced by stopping and restarting `p2p3 serve` with the same `P2P3_DATABASE_PATH`.

## Supplied-data audit

The current fixture audit reports:

- FIRMS: 15,205 rows; 14,765 valid under strict first-error-per-row validation; 440 rejected (200 duplicate IDs, 111 missing FRP, 124 negative FRP, 5 invalid latitude). Unix timestamps are valid and normalized.
- Weather/terrain grid: 6,000 valid rows, including 236 Unix timestamps. It lacks gust, temperature, humidity, and precipitation; those fields remain missing and simulation records a neutral effect instead of inventing measurements.
- EONET: 5,000 structurally valid events, 1,288 wildfire-category events, standard GeoJSON `[longitude, latitude]`.
- Geofences: four valid closed rings stored as source `[latitude, longitude]` and deliberately converted during import; two UAV depots are ignored because they are outside P2/P3.

`validate-data --persist-rejections` stores rejected source keys/reasons without modifying fixture files.

## External integration checks

Open-Meteo is an upstream network dependency. Unit tests use representative API contracts, so they are deterministic. A live smoke test from the implementation environment on 2026-12-04 timed out both through the application and direct `curl`; no fallback value was fabricated. Retry in a network environment that can reach `api.open-meteo.com`.

ESA WorldCover runtime sampling is optional because Rasterio is a heavier dependency and remote COG access depends on HTTP range support. Without it, simulations require an explicit default/provider fuel and record that assumption.

## Known limitations

- The spread model is a directional grid MVP, not ELMFIRE or a validated operational fire model.
- Coefficients and severity weights need local fire-science and emergency-management calibration.
- Open-Meteo and GLO-90 resolution cannot represent all local wind/topography effects.
- Remote WorldCover describes 2021 land cover and can be stale.
- OSM/Overpass data and public endpoint availability vary; imported point buffers are operator-configurable.
- Population remains null unless supplied by an operator, OSM tag, or future WorldPop provider.
- SQLite provides durable local serialization, not distributed multi-node coordination.
- No external channel is delivered in this version; notification status is honestly `SIMULATED`.

