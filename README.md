# Eclipsa Orbital Earth-Watch (FORESTGUARD)

Unified wildfire intelligence platform combining the Python M0/P2/P3 geospatial backend (`p2p3/`) with the **FORESTGUARD** Next.js Command Center interface (`frontend/`).

- **M0**: Deterministic normalization, validation, deduplication, quarantine, canonical exports, and quality manifests for the organizer datasets.
- **P2**: Weather/terrain retrieval, spatial weather fields, anisotropic fire propagation, protected zones, intersections, and estimated time to impact (ETI).
- **P3**: Persistent incident states, explainable alerts, deduplication, cooldown bypass, acknowledgement, resolution, audit history, and simulated notification delivery.
- **Drone simulation (P4–P6, M8–M11)**: `backend/app/`, a second FastAPI service: simulated UAV feasibility (SIMULATION_FEASIBLE / SIMULATION_INFEASIBLE / UNKNOWN), lawnmower coverage, deterministic flight simulation with WebSocket telemetry, synthetic scenario injection and replanning. Offline software simulation only, never a flight authorization.
- **FORESTGUARD Frontend**: Interactive GIS dashboard (React Leaflet, Recharts, Tailwind CSS) proxying `/backend/*` directly to the FastAPI backend.
- **Mobile camera streaming**: QR-paired, token-protected WebRTC video from a phone into the existing drone camera viewport.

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

Or run all three services in separate terminals:

```bash
make backend   # P2/P3 Wildfire API on http://127.0.0.1:8000 (/docs for OpenAPI)
make drone     # Drone & Medical Response API on http://127.0.0.1:8001 (/docs for OpenAPI)
make frontend  # Next.js UI on http://127.0.0.1:3000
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
p2p3/             Wildfire geospatial, propagation, ETI & alert FastAPI service (port 8000)
p2p3/ingestion/   Integrated M0 data cleaning & normalization pipeline
backend/          Drone ops (M8–M11) & medical response (M22) FastAPI service (port 8001)
frontend/         M7ARI9 / FORESTGUARD Next.js Command Center UI (port 3000)
app/              ThermoSense ML classification & ST-DBSCAN clustering modules
ml/               Training notebooks (ml/notebooks/) & model archives (ml/archives/)
recovery/         ThermoSense AMSE notebook recovery & reproducibility runner
requirements/     Optional ML/classification pip requirement files
tools/            Dataset/feature inspection & clustering benchmark CLI scripts
data/             Raw organizer inputs, clean M0 datasets, synthetic polygons & ML models
docs/             Architecture, API specs, pitch PDF, guides & archived dev logs (docs/archive/)
tests/            Root automated test suite
```

Configuration uses `P2P3_*` and `BACKEND_URL` environment variables documented in `.env.example`. SQLite defaults to `var/p2p3.sqlite3`. Install `.[worldcover]` to enable live ESA WorldCover COG sampling; without it, callers must provide an explicit fuel class and unknown fuel remains `UNKNOWN`.

## Documentation

- [Presentation deck (PDF)](docs/M7ARI9%20%E2%80%94%20Orbital%20Earth%20Watch.pdf)
- [Architecture and implementation](docs/P2-P3-ARCHITECTURE-AND-IMPLEMENTATION.md)
- [M0 ingestion](docs/M0-INGESTION.md)
- [Implementation plan](docs/P2-P3-IMPLEMENTATION-PLAN.md)
- [API reference](docs/P2-P3-API-REFERENCE.md)
- [Alert engine](docs/P2-P3-ALERT-ENGINE.md)
- [Testing](docs/P2-P3-TESTING.md)
- [Real API integration test](docs/REAL-API-TEST.md)
- [Medical response (M22)](docs/M22-MEDICAL-RESPONSE.md)
- [Historical dev logs & specs](docs/archive/)
