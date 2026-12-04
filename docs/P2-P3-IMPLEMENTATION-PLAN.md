# P2/P3 Implementation Plan

This plan was created after repository and dataset reconnaissance and before implementation code.

## Files to create

| File | Responsibility |
|---|---|
| `pyproject.toml` | Python metadata, narrow runtime dependencies, test dependencies, and CLI entry point. |
| `.env.example` | Document environment variables without secrets. |
| `p2p3/__init__.py` | Package metadata. |
| `p2p3/config.py` | Typed environment settings plus configurable spread, severity, escalation, and cooldown thresholds. |
| `p2p3/schemas.py` | Pydantic API/domain contracts, enums, UTC normalization, coordinate and geometry validation. |
| `p2p3/database.py` | SQLite connection policy, schema migrations/bootstrap, transactions, persistence repositories, and metrics queries. |
| `p2p3/spatial.py` | WGS84 validation, metric transforms, bearings, areas, geometry repair, and GeoJSON conversion. |
| `p2p3/weather.py` | Open-Meteo forecast/historical client, typed classification, cache, sampling grid, IDW interpolation, error and missing-data handling. |
| `p2p3/terrain.py` | Batched elevation retrieval and DEM-derived slope/aspect. |
| `p2p3/landcover.py` | ESA WorldCover tile/class mapping, optional remote sampling, fuel-category mapping, and explicit unknown handling. |
| `p2p3/propagation.py` | Iterative anisotropic grid engine, scenarios, fuel/barrier logic, milestone and internal-step geometry generation. |
| `p2p3/zones.py` | Protected-zone CRUD, validation, point buffering, GeoJSON import/export, and optional Overpass ingestion. |
| `p2p3/threats.py` | Geometry intersections, earliest internal-step ETI, uncertainty range, threat levels, and persisted assessments. |
| `p2p3/alerts.py` | Incident state comparison, explainable scoring, stable keys, transactional deduplication, inhibition, escalation bypass, lifecycle, audits, and metrics. |
| `p2p3/notifications.py` | Adapter protocol and truthful persistent/simulated-log implementations. |
| `p2p3/datasets.py` | Strict parsers/importers for the four supplied datasets and rejection reporting. |
| `p2p3/service.py` | Transport-independent orchestration facade for end-to-end flows and synthetic scenarios. |
| `p2p3/api.py` | Versioned FastAPI routes, exception mapping, OpenAPI tags, and application factory. |
| `p2p3/cli.py` | Database initialization, validated data import, server launch helper, and scenario replay commands. |
| `tests/conftest.py` | Isolated temporary database and reusable geometry/weather fixtures. |
| `tests/test_datasets.py` | Timestamp/coordinate/duplicate/FRP validation and coordinate-order regression tests. |
| `tests/test_weather_terrain.py` | Response classification, wind conversion, interpolation, caching, missing data, and DEM calculations. |
| `tests/test_propagation.py` | Directional spread, scenario ordering, milestones, and water/non-combustible barriers. |
| `tests/test_zones_threats.py` | Zone CRUD/GeoJSON and observed/projected ETI behavior. |
| `tests/test_alerts.py` | Required alert scenarios A–H, scoring, cooldown, independent zones, lifecycle, audit, and metrics. |
| `tests/test_persistence.py` | Scenario I restart persistence and uniqueness/concurrency behavior. |
| `tests/test_api.py` | Core REST contract and validation tests. |
| `docs/P2-P3-API-REFERENCE.md` | Endpoint payloads, status codes, examples, and OpenAPI usage. |
| `docs/P2-P3-ALERT-ENGINE.md` | State machine, scoring factors, thresholds, dedup keys, inhibition, cooldown, and escalation bypass. |
| `docs/P2-P3-TESTING.md` | Installation, execution, datasets, scenarios A–I, test commands, limitations, and manual API checks. |

## Files to modify

| File | Change |
|---|---|
| `README.md` | Replace the placeholder with module scope, safety notice, quick start, API/docs links, and test/import commands. |
| `docs/P2-P3-ARCHITECTURE-AND-IMPLEMENTATION.md` | Maintain as implementation details and verified limitations evolve. |
| `docs/P2-P3-IMPLEMENTATION-PLAN.md` | Mark deviations if a dependency or source contract forces a change. |

## Explicitly unchanged inputs

The four files under `data/raw/` remain immutable source fixtures. Import creates normalized database records and rejection rows; it never rewrites the supplied data. Yanis's M0 implementation now lives in `p2p3/ingestion`, and its tests are part of the shared `tests/` suite.

