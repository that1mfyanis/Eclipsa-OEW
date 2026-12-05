# P2/P3 API Reference

Run `.venv/bin/p2p3 serve`, then use the interactive OpenAPI UI at `http://127.0.0.1:8000/docs`. All business endpoints are under `/api/v1`; `/health` reports process/database status.

GeoJSON is EPSG:4326 with `[longitude, latitude]`. All timestamps must include a timezone and are normalized to UTC. Wind is km/h; fire spread is m/min; distance is metres; ETI is minutes.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Database and schema health. |
| POST / GET | `/api/v1/incidents` | Create or list incidents. |
| GET | `/api/v1/incidents/{id}` | Incident, observed footprint, state, and metric area. |
| PUT | `/api/v1/incidents/{id}/observed-footprint` | Replace the observed footprint with a timestamped WGS84 polygon. |
| POST | `/api/v1/incidents/{id}/assess-state` | Persist a snapshot and evaluate meaningful alert transitions. |
| GET | `/api/v1/weather/point` | Fetch explicitly classified current, forecast, or historical weather. |
| GET | `/api/v1/weather/incidents/{id}` | Fetch the nine-point spatial weather field around an incident. |
| GET | `/api/v1/terrain/point` | Fetch elevation and DEM-derived slope/aspect. |
| GET | `/api/v1/terrain/incidents/{id}` | Terrain at incident centroid. |
| POST | `/api/v1/simulations` | Run selected scenarios, return 1/3/6-hour milestones, and automatically calculate threats/ETI for stored zones. |
| GET | `/api/v1/simulations/{id}/projections` | Retrieve latest/specified run projections; set `milestones_only=false` for internal steps. |
| GET | `/api/v1/simulations/{id}/compare` | Compare metric area at 1/3/6 hours across scenarios. |
| POST / GET | `/api/v1/zones` | Create or list protected zones. Point creation requires `point_buffer_m`. |
| GET / PATCH / DELETE | `/api/v1/zones/{id}` | Read, edit, or delete a protected zone. |
| POST / GET | `/api/v1/zones/import`, `/api/v1/zones/export` | GeoJSON FeatureCollection import/export. |
| POST | `/api/v1/zones/import-overpass` | Bounded optional OSM import for supported categories. |
| POST | `/api/v1/threats/{id}/assess` | Intersect observed/internal projection steps with every zone. |
| GET | `/api/v1/threats/{id}` | Latest scenario ETIs and threatened zones. |
| GET | `/api/v1/alerts` | Alerts, optionally filtered with `incident_id` and `scenario_id`, newest first. It defaults to the operational `baseline` scenario. Each alert carries `suppressed_repetitions` (unchanged repetitions suppressed for it) and `last_suppressed_at`. |
| GET | `/api/v1/alerts/metrics` | Generation, suppression, bypass, acknowledgement, and critical metrics. |
| GET | `/api/v1/alerts/{id}` | Alert lifecycle and score detail, with `suppressed_repetitions` and `last_suppressed_at`. |
| GET | `/api/v1/alerts/{id}/history` | Append-only transition audit. |
| POST | `/api/v1/alerts/{id}/acknowledge` | Record operator acknowledgement without resolving. |
| POST | `/api/v1/alerts/{id}/resolve` | Resolve while preserving history. |
| POST | `/api/v1/alerts/{id}/reopen` | Reopen an alert. |
| GET / PATCH | `/api/v1/config` | Inspect or update spread/score/alert thresholds; changes are persisted. |
| POST | `/api/v1/testing/incidents/{id}/inject` | Inject synthetic FRP, footprint, spread, wind, ETI, and zone changes. |
| POST | `/api/v1/testing/validate-datasets` | Validate supplied files without rewriting them. |

## Core examples

Create an observed incident:

```json
{
  "id": "INC-DEMO-1",
  "observed_at": "2026-12-04T10:00:00Z",
  "source": "operator",
  "provenance": "OBSERVED",
  "observed_geometry": {
    "type": "Polygon",
    "coordinates": [[[4.299,36.699],[4.301,36.699],[4.301,36.701],[4.299,36.701],[4.299,36.699]]]
  }
}
```

Fetch forecast weather around it:

```text
GET /api/v1/weather/incidents/INC-DEMO-1?at=2026-12-04T12:00:00Z&classification=FORECAST&radius_km=5
```

Run a synthetic/offline simulation:

```json
{
  "incident_id": "INC-DEMO-1",
  "weather": [{
    "latitude": 36.7,
    "longitude": 4.3,
    "timestamp": "2026-12-04T10:00:00Z",
    "wind_speed_kmh": 30,
    "wind_direction_from_deg": 270,
    "wind_gusts_kmh": 40,
    "temperature_c": 32,
    "relative_humidity_pct": 20,
    "precipitation_mm": 0,
    "source": "synthetic-test",
    "classification": "SYNTHETIC"
  }],
  "default_fuel": "GRASSLAND",
  "dryness_index": 0.8,
  "scenarios": ["OPTIMISTIC", "BASELINE", "PESSIMISTIC"],
  "hypothetical_base_ros_m_min": 4
}
```

The simulation response includes `eti_by_zone`. Each protected zone maps to `OPTIMISTIC`, `BASELINE`, and `PESSIMISTIC`, with `eti_minutes`, `status`, `threat_level`, and `intersects_observed`. Starting the service through `p2p3 serve` idempotently imports the organizer GF-01 through GF-04 zones from `data/raw`; existing operator edits are not overwritten.

`p2p3 serve` then imports, in a background thread, the P1 operational fire footprints (`data/ml/recovery/thermosense_amse/short_history/incidents/footprints/operational_fire_footprints.geojson`). `p2p3 import-incidents` does the same once and prints the counts as JSON (`--footprints`, `--weather` and `--detections` override the paths). Only `VEGETATION_FIRE_CANDIDATE` footprints become incidents; each is labelled an estimated footprint, not a verified burn perimeter. For each one the import picks the nearest `data/clean/weather.parquet` grid point within 75 km and its latest record no later than the observation end and at most 3 h old (classified SYNTHETIC, as P2 does for that grid), runs a P2 spread simulation and threat assessment, and feeds P3 one snapshot: a zone is threatened when any scenario reaches it (ETI 0 when the footprint already overlaps it). With no usable weather, only direct overlaps count and the reason is stored in the snapshot measurements. `frp_mw` stays null, because no incident FRP aggregate is specified; the FRP of the clustered detections in the observation window is kept in the measurements. The import is idempotent: an incident that already has a snapshot, or that came from another source, is left alone.

Inject a state change:

```json
{
  "timestamp": "2026-12-04T11:00:00Z",
  "frp_mw": 180,
  "footprint_area_m2": 500000,
  "spread_rate_m_min": 4.2,
  "dangerous_wind_kmh": 45,
  "minimum_eti_minutes": 50,
  "threatened_zone_ids": ["GF-02"],
  "source": "SYNTHETIC"
}
```

## Errors and truthfulness

- `404`: requested incident, zone, simulation context, or alert does not exist.
- `422`: invalid coordinate order/range, geometry, timestamp, classification, or payload.
- Upstream weather/terrain errors are explicit and do not generate substitute values.
- `notification_attempts.status=SIMULATED` means only a local log/persistence adapter ran; it never means an email, SMS, webhook, or Alertmanager delivery occurred.

