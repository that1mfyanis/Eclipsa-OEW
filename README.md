# Eclipsa Orbital Earth-Watch

One installable Python project containing:

- M0: deterministic normalization, validation, deduplication, quarantine, canonical exports, and quality manifests for the organizer datasets.
- P2: weather/terrain retrieval, spatial weather fields, anisotropic fire propagation, protected zones, intersections, and estimated time to impact (ETI).
- P3: persistent incident states, explainable alerts, deduplication, cooldown bypass, acknowledgement, resolution, audit history, and simulated notification delivery.

This is not the final website and does not implement authentication, UAV operations, or P1/P4/P5/P6. Simulated fire boundaries are planning hypotheses—not verified burned areas or calibrated probabilities.

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
.venv/bin/python -m p2p3.ingestion
.venv/bin/p2p3 init-db
.venv/bin/p2p3 validate-data
.venv/bin/p2p3 import-data
.venv/bin/p2p3 serve
```

Open `http://127.0.0.1:8000/docs` for the testing interface and generated OpenAPI documentation.

```bash
.venv/bin/pytest
```

## Repository layout

```text
p2p3/             Application package and M0/P2/P3 services
p2p3/ingestion/   Yanis's integrated M0 ingestion pipeline
tests/             Unified automated test suite
data/raw/          Immutable organizer inputs
data/clean/        Versioned M0 quality report and manifest
docs/              Architecture, API, alert, ingestion, and testing guides
```

Configuration uses `P2P3_*` environment variables documented in `.env.example`. SQLite defaults to `var/p2p3.sqlite3`. Install `.[worldcover]` to enable live ESA WorldCover COG sampling; without it, callers must provide an explicit fuel class and unknown fuel remains `UNKNOWN`.

## Documentation

- [Architecture and implementation](docs/P2-P3-ARCHITECTURE-AND-IMPLEMENTATION.md)
- [M0 ingestion](docs/M0-INGESTION.md)
- [Implementation plan](docs/P2-P3-IMPLEMENTATION-PLAN.md)
- [API reference](docs/P2-P3-API-REFERENCE.md)
- [Alert engine](docs/P2-P3-ALERT-ENGINE.md)
- [Testing](docs/P2-P3-TESTING.md)
- [Real API integration test](docs/REAL-API-TEST.md)
