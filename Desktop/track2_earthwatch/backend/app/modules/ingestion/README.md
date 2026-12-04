# M0 · Organizer data ingestion

M0 builds a reproducible DATASET snapshot for historical replay. Detections feed classification, dated event geometries feed corroboration, grid samples feed weather lookup, and protected zones and depot profiles feed exposure and feasibility. Each consumer can trace a canonical record to a specific organizer file and row.

## Run

Run these commands from the project root with Python 3.12 on Windows.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m backend.app.modules.ingestion --input . --output data/clean
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```

The last two commands work with the local environment created for this run. With an activated environment and the working directory set to `backend`, use `python -m app.modules.ingestion`. CLI defaults resolve to the project root and its `data/clean`, independently of the working directory. Explicit paths are relative to the caller. Dependency installation is the only step that may need network access.

The reader locates each of the four named organizer files directly under `--input` or under its `data/raw`. Missing or ambiguous matches fail the run. Input files stay in place. Inputs and outputs use UTF-8. A UTF-8 BOM is accepted on input. CSV headers must match the source columns exactly in any order. A short or long data row goes to quarantine. Broken file syntax, wrong headers, non-standard JSON numbers or a missing top-level collection fail the build.

## Supplied-file audit

| Collection | Raw | Accepted | Quarantined | Duplicates removed |
|---|---:|---:|---:|---:|
| FIRMS detections | 15,205 | 15,000 | 5 | 200 |
| EONET events | 5,000 | 5,000 | 0 | 0 |
| EONET geometry entries | 5,000 | 5,000 | 0 | 0 |
| Weather samples | 6,000 | 5,773 | 0 | 227 |
| Protected zones | 4 | 4 | 0 | 0 |
| Depot profiles | 2 | 2 | 0 | 0 |

The numeric preliminary audit in PROJECT_CONTEXT.md matches the raw inputs. The five invalid coordinates and five invalid times occur on the same five rows. All 200 FIRMS duplicates repeat the complete source record. The raw counts of missing FRP (122), negative FRP (124), missing confidence (607), missing day/night (1,026), literal UNKNOWN satellite (1,008) and missing satellite (5) are independently reproducible. After reconciliation, 111 missing and 124 negative values yield **235 accepted detections with null FRP**. Reasons on the same row overlap.

Of the accepted detections, 2,770 have a confidence encoding incompatible with their sensor, 785 have a value but an unknown sensor, and 602 have no confidence value. All 4,157 retain a null normalized level. The review rectangle flags 804 accepted detections. EONET contains 3,789 points and 1,211 polygons. For weather, all 227 repeated keys contain different measurement values. All 50 locations have multiple slope values. Their nearest *other grid location* lies 98.196–104.844 km away, and their latest samples are 0–3,600 s old at the snapshot time.

Accepted timestamps span **2026-11-26 23:00:00 UTC through 2026-12-01 23:00:00 UTC**. The manifest binds this audit to the exact source bytes. Per-source time ranges, raw issues, accepted flags, category totals, geometry totals and per-location diagnostics are in the [quality report](../../../../data/clean/quality_report.json). Runtime versions, configuration, source hashes and output hashes are in the [manifest](../../../../data/clean/manifest.json).

## Canonical data contract · m0.1

The cleaned FIRMS and wind/terrain tables also export as [detections.csv](../../../../data/clean/detections.csv) and [weather.csv](../../../../data/clean/weather.csv). Each UTF-8 CSV has the same columns and row order as its Parquet counterpart. Empty cells represent nulls, timestamps use UTC ISO 8601, and nested fields such as `raw`, `provenance`, and `quality_flags` contain JSON. Booleans use lowercase `true` and `false`.

All GeoJSON is two-dimensional WGS84 (EPSG:4326) in longitude, latitude order. Coordinate fields use decimal degrees. All canonical times represent UTC instants. Parquet uses timezone-aware microsecond timestamps and JSON uses ISO 8601 with a trailing `Z`. Numeric measurements use float64 in Parquet. A trailing `?` below denotes a nullable field.

Each canonical row or feature carries the following metadata. GeoJSON stores it under `properties`.

| Fields | Meaning |
|---|---|
| `scenario_id`, `revision`, `model_version` | String `baseline`, integer 0 and transformation version `m0.1`. |
| `as_of?`, `generated_at?` | The last accepted detection, geometry or grid timestamp is the logical snapshot and build time. Both are null for an entirely undated bundle. This replay convention makes byte-for-byte rebuilding possible. Wall-clock ingestion time is unavailable. |
| `source`, `provenance` | Source filename and an object containing `file`, `collection`, and one-based `row`. CSV row numbers count data records after the header. JSON row numbers index the top-level entity array starting at 1. The manifest supplies the file SHA-256. |
| `quality_flags` | Sorted list of applicable issue codes. An empty list means the implemented checks raised no issue. Dataset-wide duplicate and slope flags use the full source and describe snapshot quality. |

| Export | Key and fields |
|---|---|
| `detections.parquet` | Unique string `id`, `lat`, `lon`, `acquired_at`, `frp_mw?` (MW), `confidence_raw?`, `confidence_level?` (low/nominal/high), `satellite?`, `sensor?` (MODIS/VIIRS), `daynight?` (D/N), `scan_m?`, `track_m?` (meters), `synthetic` (bool), `raw` (all eight CSV fields as source strings). |
| `events.parquet` | Unique string `id`, `title`, ordered `categories` list of {id,title}, `sources?` list of {id,url}, `closed?` (UTC). Category entries and ordering are preserved, including an explicitly empty list. |
| `event_geometries.geojson` | FeatureCollection of Point or Polygon features. Join `properties.event_id` to event `id`. The composite key includes the zero-based original `geometry_index`. `valid_at` is the individual geometry timestamp. |
| `weather.parquet` | Unique (`grid_id` string, `valid_at`), `lat`, `lon`, `wind_speed_kmh`, `wind_from_deg` [0,360), `slope_deg?` [0,90], `dryness?` [0,1], `aspect_deg?`, `gust_kmh?`, `altitude_m?`, `fuel_class?`, `forecast_provenance?`, `raw` (all eight source strings). |
| `zones.geojson` | FeatureCollection of Polygons. Feature `id` equals `properties.id` (source zone_id). Strings `name`, `category`, `priority`, and integer `population_estimate?` in people. |
| `depots.json` | Array sorted by string `id` (source depot_id). `name`, `lat`, `lon`, `uav_model`, `max_battery_min` (minutes), `cruise_airspeed_kmh`, `sensor_swath_m`, `max_safe_wind_kmh`, `mandatory_rtb_reserve_pct` [0,100]. Operational fields `available?` (bool), `battery_pct?`, `gust_limit_kmh?` are null. |

The [Arrow schemas](contracts.py) also apply to empty exports. Entity arrays and tables sort by their canonical key. Geometry features sort by event ID and original index. The raw CSV structs preserve blanks. JSON entity provenance locates the complete original object, including any additional keys. Sources are organizer-provided records, and `synthetic=false` denotes baseline ingestion. Organizer IDs are opaque identifiers.

## Validation and policy assumptions

- **Times and coordinates.** An integer epoch is seconds since 1970-01-01 UTC. Text accepts a four-digit year, dash or slash date separators, minutes, optional seconds and up to six fractional digits, optionally followed by `Z` or a numeric `±HH:MM` offset. Naive strings use UTC. Date-only strings and malformed times are rejected. Integer epoch values take precedence over any expectation about the grid's hourly sequence. Latitude must be finite within ±90 and longitude within ±180, inclusive. Required IDs are case-sensitive after trimming whitespace. Valid coincident acquisitions with different IDs survive.
- **AOI.** The default review rectangle is west −9°, south 18°, east 12°, north 38°. It is an approximate Algeria study extent. Its inclusive edges apply to detection, weather and depot point columns. Use `--aoi-bbox WEST SOUTH EAST NORTH` to change it. EONET provides independent regional context, and supplied zone geometry is preserved. The AOI flag never removes a row.
- **Thermal fields.** Zero is valid FRP. Blank, negative, unparseable and nonfinite FRP become null with a specific flag. Day/night accepts case-insensitive D or N. Unrecognized and absent codes become null. Known platform aliases map to MODIS_TERRA (Terra), MODIS_AQUA (Aqua), VIIRS_SNPP (SNPP, S-NPP, Suomi NPP), or VIIRS_NOAA20 (NOAA20, NOAA-20, JPSS-1). Case, spaces and hyphens are normalized for lookup. Unknown platforms leave both platform and sensor null. Measured scan/track dimensions are unavailable.
- **Confidence.** MODIS accepts finite numeric values from 0 through 100. Values below 30 are low, below 80 nominal, and the rest high. VIIRS accepts case-insensitive l/n/h and low/nominal/high. A recognized value in the wrong encoding yields `confidence_sensor_mismatch`. A recognized value with no known sensor yields `confidence_sensor_unknown`. Missing or invalid values get their own flags. Normalized levels are ordinal.
- **Deduplication.** Equality uses the entire parsed source record, including CSV strings and ordered JSON arrays. JSON object key order is immaterial. An exact repeat is counted once as removed even if its first occurrence was rejected. Remaining invalid rows go to quarantine before key selection. Among valid rows sharing a canonical key, the earliest in the immutable source wins. Source order is a reproducibility tie-breaker without a claim of higher accuracy. The collision ledger retains both raw values and source positions. Changing raw order can change a winner and changes the source hash.
- **Events and polygons.** Each accepted event needs an ID, title, a category array with valid entries, and at least one valid dated geometry. If provided, sources require id/url entries and closure requires a valid timestamp. Missing source or closure is unknown. Retain each valid sibling geometry even when another fails. Under a rejected or duplicate parent, all geometry entries inherit its disposition. Points require exactly two finite JSON numbers. Polygons require explicitly closed rings of at least four positions, nonzero area and valid topology, including holes. Winding is standardized to counterclockwise exteriors and clockwise holes. Only organizer zone vertices arrive in latitude, longitude order and are swapped once. Invalid shapes are quarantined with their raw coordinates.
- **Weather.** Wind speed and bearing are required, finite and respectively ≥0 and within [0,360]. The default input convention is meteorological FROM, an explicit assumption because the source is silent. For a TO convention use `--wind-convention to`. Converting TO adds 180° before modulo 360, and 360° becomes 0°. Blank slope and dryness stay null with flags. Present invalid measurements quarantine the row. A grid/time collision uses the same first-valid-row policy even if the coordinates or measurements differ. Slope remains the supplied value. Flag every accepted sample at a coordinate pair with more than one distinct valid slope, including competing samples. Grid-site spacing uses great-circle distance with radius 6,371.0088 km. Site age uses the last accepted timestamp at that site and the logical snapshot time. Query-specific distance and age depend on a later consumer's location and replay time.
- **Assets.** Zone name/category/priority and depot name/model must be nonblank. Categories and priorities retain source case. Battery duration, cruise speed and swath must be positive and finite. Maximum safe wind must be finite and nonnegative. Reserve must be finite within [0,100]. Depot capabilities describe organizer profiles. Availability, battery charge, gust limits, population, fuel class, aspect, altitude, forecast origin and measured pixel sizes have no supplied values.

## Audit files and reruns

The clean directory is one bundle. Its `quarantine/` subdirectory travels with the manifest. Each entity collection has `*_rejected.jsonl` and `*_duplicates.jsonl`. Rejected rows contain raw content, reasons, flags and provenance. Exact duplicates reference their first occurrence. Key collisions additionally carry the first raw record and normalized key. `event_geometries_rejected.jsonl` contains individual invalid children of accepted parents. Geometry errors under rejected parents are stored with the complete event. Empty ledgers are zero-byte files.

For each collection, accepted + rejected + duplicates removed equals raw. For file totals, the mixed asset file sums zones and depots. EONET file totals count events, with geometry entries reconciled separately. Raw issue counters include rejected and duplicate records. Accepted flag counters and per-field null counts cover canonical rows only.

The CLI stages a complete bundle beside the destination. A writer lock serializes publication. An identical verified generation is reused. For a changed generation, the previous directory is renamed, then the staged directory takes its place. Readers may briefly see an absent path between those renames. Publication failures restore the previous generation, and the next run recovers an interrupted rename. Use a dedicated output directory. Locally modified or unrelated files in the destination are protected. A reports-only checkout can regenerate the other files. The manifest hashes every payload and ledger, including the quality report. Its own digest can be calculated separately. Reproducibility applies to the same input bytes, configuration and pinned runtime.
