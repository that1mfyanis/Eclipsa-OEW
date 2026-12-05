"""OEW backend (modular monolith). Run from backend/:

    .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --reload

OpenAPI: /docs and /openapi.json. All UAV outputs are offline simulation only.
"""

from fastapi import FastAPI

from app.api import errors
from app.api.baseline import router as baseline_router
from app.api.coverage import router as coverage_router
from app.api.drone_ops import router as drone_ops_router
from app.api.feasibility import router as feasibility_router
from app.api.medical_response import router as medical_response_router
from app.api.missions import router as missions_router
from app.api.scenarios import router as scenarios_router
from app.api.terrain import router as terrain_router
from app.api.weather import router as weather_router
from app.core.contracts import SIMULATION_DISCLAIMER

app = FastAPI(title="OEW — Orbital Early Warning backend", version="0.1.0",
              description=SIMULATION_DISCLAIMER)
errors.install(app)
app.include_router(feasibility_router)
app.include_router(coverage_router)
app.include_router(missions_router)
app.include_router(scenarios_router)
app.include_router(weather_router)
app.include_router(terrain_router)
app.include_router(drone_ops_router)
app.include_router(medical_response_router)
app.include_router(baseline_router)
