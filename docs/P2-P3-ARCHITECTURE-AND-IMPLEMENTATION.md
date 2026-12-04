# P2/P3 Architecture and Implementation

## Scope

This repository will contain an independent primitive implementation of P2 (weather/terrain, fire propagation, protected zones, and estimated time to impact) and P3 (stateful alerts, deduplication, acknowledgement, and notification simulation). It deliberately excludes authentication, the final dashboard, and P1/P4/P5/P6.

All fire projections are labelled `SIMULATED`. They are planning hypotheses, not verified burned-area observations or scientifically calibrated probabilities.

## Repository reconnaissance

At the original P2/P3 reconnaissance point the repository contained only `README.md` and four source datasets. Yanis's M0 ingestion branch was subsequently merged and flattened into this project as `p2p3/ingestion`, with immutable inputs under `data/raw` and reports under `data/clean`. There was no pre-existing P2/P3 API, database, GIS service, weather integration, or alert engine to preserve.

### Supplied data

| Dataset | Observed shape and conventions | Validation findings |
|---|---|---|
| `data/raw/firms_thermal_detections_15000.csv` | 15,205 rows; point detections; latitude and longitude in separate columns | M0 reconciles duplicate IDs, invalid coordinates/timestamps, and missing/negative FRP while preserving raw values and audit flags. |
| `data/raw/wind_and_terrain_grid_6000.csv` | 6,000 rows over 50 points; wind direction is meteorological bearing (direction **from** which wind arrives) | Unix timestamps and repeated grid/time keys are normalized by M0; measurements are not independently verified observations. |
| `data/raw/eonet_curated_events_5000.json` | 5,000 EONET-like events; GeoJSON coordinate order `[longitude, latitude]`; 1,288 wildfire-category events | Point and polygon geometry occur; timestamps parse as UTC. Only wildfire-category events are relevant to P2/P3. |
| `data/raw/geofences_and_uav_depots.json` | Four protected geofences and two out-of-scope UAV depots | Geofence pairs are `[latitude, longitude]` and are swapped exactly once. Population is absent. UAV data is retained by M0 but not imported by P2/P3. |

Input timestamps use ISO-8601, slash-separated UTC-like text, minute precision, and Unix seconds. Import normalizes valid timestamps to UTC. Bad timestamps and coordinates are rejected with an import report. Missing values remain missing; no population, weather, fuel, or FRP value is invented.

## Technology stack

Because there was no existing stack, the smallest conventional stack that meets the requirements is selected:

- Python 3.11+ with strong Pydantic request/response models.
- FastAPI and Uvicorn for REST and generated OpenAPI documentation.
- SQLite through the standard-library `sqlite3` driver, with explicit transactions, foreign keys, WAL mode, and uniqueness constraints.
- Shapely for validated geometry operations and pyproj for metric local projections.
- Standard-library HTTP client for Open-Meteo and optional ESA WorldCover COG access through Rasterio when installed.
- PyArrow and tzdata for deterministic M0 canonical exports.
- Pytest for the unified M0/P2/P3 unit, integration, persistence, and API tests.

Business services do not depend on FastAPI and can later be embedded behind another transport.

## Proposed module architecture

```mermaid
flowchart LR
    Client[REST / OpenAPI / test client] --> API[FastAPI transport]
    API --> Facade[P2/P3 service facade]
    Facade --> WT[Weather + terrain]
    Facade --> Sim[Propagation engine]
    Facade --> Zones[Protected-zone service]
    Facade --> Threat[Threat + ETI service]
    Facade --> Alerts[Incident state + alert engine]
    Alerts --> Dedupe[Deduplication / inhibition]
    Alerts --> Notify[Notification adapters]
    WT --> OM[Open-Meteo APIs]
    Sim --> WC[ESA WorldCover adapter]
    WT --> DB[(SQLite)]
    Sim --> DB
    Zones --> DB
    Threat --> DB
    Alerts --> DB
    Notify --> DB
    Import[Validated dataset importer] --> DB
```

## P2 data flow

1. Create or update an incident with a WGS84 observed footprint (`OBSERVED`) and measurements.
2. Sample multiple points around the incident. Fetch explicitly classified current, forecast, or historical Open-Meteo records and cache them by coordinate/time/classification.
3. Fetch a 3x3 elevation stencil around each terrain location and derive slope and downslope aspect using a DEM gradient. Failed retrieval returns an explicit unavailable result. Missing optional environmental variables use a recorded neutral multiplier of 1.0 in simulation; no numeric observation is imputed.
4. Obtain vegetation codes from ESA WorldCover where configured, or accept explicit/synthetic fuel input. Unknown land cover remains `UNKNOWN`; it is not guessed.
5. Transform the local area to a metric azimuthal-equidistant CRS and run an iterative grid spread model. Wind-from direction is converted to wind-to using `(bearing + 180) % 360`.
6. Persist internal time-step geometries and expose the 1 h, 3 h, and 6 h milestones for baseline, optimistic, and pessimistic scenarios.
7. Intersect observed and simulated geometries with valid protected-zone polygons. The earliest internal step gives scenario ETI; an observed intersection gives ETI 0; no hit gives `OUTSIDE_HORIZON`.

## P3 data flow

1. Persist an incident snapshot and compare it with the preceding snapshot.
2. Produce `NEW`, `ESCALATED`, and independent `ZONE_THREATENED` events only for meaningful changes.
3. Compute an explainable 0–100 criticality score from configurable, capped factors. It is an operational index, not a probability.
4. In a `BEGIN IMMEDIATE` transaction, derive the stable key `incident_id|alert_type|zone_id-or-none|severity` and evaluate existing alert/cooldown state.
5. Unchanged repetitions update the existing alert and append a suppression audit record. A severity increase, significant ETI reduction, new zone, or new critical condition bypasses cooldown immediately.
6. Persist alert transitions, acknowledgement, resolution/reopening, and notification-adapter outcomes. The built-in log adapter records `SIMULATED`, never `DELIVERED`.

## Spatial and unit contracts

- API geometry: GeoJSON in EPSG:4326, coordinate order `[longitude, latitude]`.
- Internal distance/area: metres and square metres in a local metric projection.
- Wind speed/gust: km/h; fire rate of spread: m/min. They are never treated as interchangeable.
- Wind direction input: meteorological degrees clockwise from north, indicating origin (`FROM`). Propagation uses converted destination (`TO`).
- Temperature: degrees Celsius; humidity: percent; precipitation: millimetres; elevation: metres; slope: degrees; aspect: clockwise degrees from north.
- Timestamps: timezone-aware ISO-8601 UTC ending in `Z`.
- Weather classification: exactly one of `CURRENT_OBSERVATION`, `HISTORICAL_REANALYSIS`, `FORECAST`, or `SYNTHETIC`.
- Geometry provenance: `OBSERVED`, `SIMULATED`, or `SYNTHETIC`.

## Database design

SQLite tables are created by versioned bootstrap SQL:

- `incidents`: identity, current observed geometry, lifecycle timestamps.
- `incident_snapshots`: FRP, footprint area, spread rate, weather-danger fields, source, and timestamp.
- `weather_cache`: normalized records keyed by rounded coordinate, requested timestamp, and classification.
- `terrain_cache`: elevation/slope/aspect with source and timestamp.
- `simulation_runs`: scenario configuration and uncertainty metadata.
- `projections`: run/scenario/internal-minute geometry with a uniqueness constraint.
- `protected_zones`: validated geometry, category, criticality, nullable population, source, and timestamps.
- `threat_assessments`: incident/zone/scenario ETI and explanation.
- `alerts`: stable dedup key, score/factors, lifecycle, acknowledgement, notification timestamps, and version.
- `alert_events`: append-only audit transitions and changes.
- `suppressions`: each repetitive notification suppressed and its reason.
- `notification_attempts`: channel and truthful delivery status.
- `configuration`: versioned JSON configuration.
- `import_rejections`: source row/key and validation reason.

Foreign keys are enabled. Active alert creation and deduplication occur in one immediate write transaction. The stable dedup key is unique, preventing concurrent duplicate creation.

## API design

The API is versioned under `/api/v1` and grouped as follows:

- `/incidents`: create/retrieve incidents, snapshots, states, and synthetic changes.
- `/weather`: point weather, incident sampling fields, and terrain.
- `/simulations`: run, list projections, and compare scenarios.
- `/zones`: CRUD plus GeoJSON import/export.
- `/threats`: run assessment, list threatened zones, and retrieve ETI.
- `/alerts`: list/detail/history, acknowledge, resolve, reopen, and metrics.
- `/config`: retrieve/update alert and spread thresholds.
- `/testing`: import fixtures, inject changes, and replay named scenarios.
- `/health`: process/database status.

The generated `/docs` and `/openapi.json` are the primitive testing interface. No full frontend is added.

## Key data contracts

Weather records include coordinate, UTC timestamp, six requested variables, source, classification, and missing-field list. Simulation outputs include incident/run/scenario, UTC projection time, GeoJSON, weather/fuel assumptions, parameters, uncertainty, and `SIMULATED` provenance. Threat output includes incident/zone, intersection status, per-scenario ETI, threat level, nullable exposed population, criticality, explanation, and assessment timestamp. Alerts include lifecycle and acknowledgement separately, plus an explainable score factor map and triggering measurements.

## Dependencies and external integrations

- Open-Meteo forecast, historical, and elevation endpoints are called independently and their classifications remain distinct.
- ESA WorldCover 2021 v200 uses published 3x3-degree COG tiles and class codes. Raster access is optional at runtime; explicit fuel grids support offline and synthetic testing.
- OpenStreetMap/Overpass is an optional protected-zone importer with bounded queries and source attribution.
- WorldPop is represented only by a future population-provider protocol. No estimate is fabricated in this version.
- A notification-adapter protocol prepares web/email/SMS/webhook/Alertmanager integrations. Only persistent in-app and simulated log adapters ship now.

## Implementation roadmap

1. Add project packaging, configuration, logging, schemas, and transactional database bootstrap.
2. Add validation/import tooling and capture rejection reports for all supplied data.
3. Implement Open-Meteo weather/elevation clients, cache, spatial sampling/interpolation, timestamp normalization, and DEM slope/aspect.
4. Implement WorldCover mapping and the configurable anisotropic grid propagation engine.
5. Implement protected-zone CRUD/import/export and spatial validation.
6. Implement intersection assessment and internal-step ETI ranges.
7. Implement state comparison, explainable scoring, deduplication, escalation bypass, alert lifecycle, audits, and metrics.
8. Implement notification abstractions and truthful simulated outcomes.
9. Expose and document REST endpoints.
10. Add required scenarios A–I, spatial/unit tests, API tests, and restart/concurrency persistence tests.

## Assumptions and limitations

- This is a deterministic planning MVP inspired by directional spread concepts, not ELMFIRE and not an operational fire-behaviour model. Configurable coefficients require domain calibration before safety-critical use.
- Open-Meteo weather and GLO-90 elevation have finite resolution; interpolation does not create measured local observations.
- WorldCover 2021 describes historic land cover and can be stale. Runtime remote COG sampling depends on network/range-request support.
- The supplied weather file lacks gust, temperature, humidity, and precipitation. Those fields remain unavailable; simulation records a neutral effect for them rather than inventing measurements.
- FIRMS point clustering is intentionally primitive and configurable. An imported detection is not itself a verified perimeter.
- SQLite is suitable for this independent primitive module, not high-volume distributed writes. `BEGIN IMMEDIATE` protects local concurrent writers.
- Population is nullable until a real provider or operator value is supplied.
- Public Overpass services can throttle or fail; imports are optional and never block local CRUD.

