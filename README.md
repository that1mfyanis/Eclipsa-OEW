# Eclipsa Orbital Earth-Watch (FORESTGUARD)

Unified wildfire intelligence platform combining the Python M0/P2/P3 geospatial backend (`p2p3/`) with the **FORESTGUARD** Next.js Command Center interface (`frontend/`).

- **M0**: Deterministic normalization, validation, deduplication, quarantine, canonical exports, and quality manifests for the organizer datasets.
- **P2**: Weather/terrain retrieval, spatial weather fields, anisotropic fire propagation, protected zones, intersections, and estimated time to impact (ETI).
- **P3**: Persistent incident states, explainable alerts, deduplication, cooldown bypass, acknowledgement, resolution, audit history, and simulated notification delivery.
- **Drone simulation (P4–P6, M8–M11)**: `backend/app/`, a second FastAPI service: simulated UAV feasibility (SIMULATION_FEASIBLE / SIMULATION_INFEASIBLE / UNKNOWN), lawnmower coverage, deterministic flight simulation with WebSocket telemetry, synthetic scenario injection and replanning. Offline software simulation only, never a flight authorization.
- **FORESTGUARD Frontend**: Interactive GIS dashboard (React Leaflet, Recharts, Tailwind CSS) proxying `/backend/*` directly to the FastAPI backend.

Simulated fire boundaries are planning hypotheses—not verified burned areas or calibrated probabilities.

## Quick start (Unified Full-Stack)

### 1. Backend setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
.venv/bin/python -m p2p3.ingestion
.venv/bin/p2p3 init-db
.venv/bin/p2p3 validate-data
.venv/bin/p2p3 import-data
```

### 2. Frontend setup

```bash
cd frontend
npm install
cd ..
```

### 3. Run both backend and frontend together

```bash
make dev
```

Or run them in separate terminals:

```bash
make backend   # FastAPI on http://127.0.0.1:8000 (/docs for OpenAPI)
make frontend  # Next.js on http://127.0.0.1:3000
```

## Verification

```bash
make test        # P2/P3 + M0 pytest suite (tests/)
make test-drone  # drone backend pytest suite (backend/tests/)
make lint   # Next.js ESLint check
make build  # Next.js TypeScript & production build
```

## Repository layout

```text
p2p3/             Backend application package and M0/P2/P3 services
p2p3/ingestion/   Integrated M0 ingestion pipeline
backend/          Drone simulation service (P4–P6): app/, tests/, scripts/ (make drone, port 8001)
demo/             Standalone drone demo viewer (python demo/serve_demo.py)
frontend/         FORESTGUARD Next.js Command Center UI
tests/            Backend automated test suite
data/raw/         Immutable organizer inputs
data/clean/       Versioned M0 quality report and manifest
docs/             Architecture, API, alert, ingestion, and testing guides
```

Configuration uses `P2P3_*` and `BACKEND_URL` environment variables documented in `.env.example`. SQLite defaults to `var/p2p3.sqlite3`. Install `.[worldcover]` to enable live ESA WorldCover COG sampling; without it, callers must provide an explicit fuel class and unknown fuel remains `UNKNOWN`.

## Documentation

- [Architecture and implementation](docs/P2-P3-ARCHITECTURE-AND-IMPLEMENTATION.md)
- [M0 ingestion](docs/M0-INGESTION.md)
- [Implementation plan](docs/P2-P3-IMPLEMENTATION-PLAN.md)
- [API reference](docs/P2-P3-API-REFERENCE.md)
- [Alert engine](docs/P2-P3-ALERT-ENGINE.md)
- [Testing](docs/P2-P3-TESTING.md)
- [Real API integration test](docs/REAL-API-TEST.md)
- Drone backend: [final report](docs/FINAL_REPORT.md), [API endpoints](docs/api/endpoints.md), [modules](docs/modules/), [drone checklist](docs/drone_checklist.md), [CDC status](docs/cdc_functionality_status.md)
