"""Bridge to OEW's existing fire-spread model: the P2 ``PropagationEngine`` (``p2p3/propagation.py``).

The engine, its request / projection schemas and its run store (``simulation_runs`` + ``projections``)
are reused unchanged. The drone API does not install the ``p2p3`` package: when ``import p2p3`` fails,
the package is loaded from this repository's ``p2p3/`` directory by file location (no install, no
change to ``sys.path``). If that fails too, forecasts are UNAVAILABLE; no other spread model is used.

M22 keeps its P2 runs in its own SQLite file (P2 schema, P2 ``Database`` class), never in the P2/P3
service database: ``$OEW_M22_P2_DATABASE`` or ``<repo>/var/m22_p2_forecasts.sqlite3`` (gitignored).
"""

from __future__ import annotations

import importlib
import importlib.util
import json
import os
import sys
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_DATABASE = REPO_ROOT / "var" / "m22_p2_forecasts.sqlite3"
_LOAD_LOCK = threading.Lock()


class P2Unavailable(Exception):
    """The P2 package could not be loaded."""


@dataclass(frozen=True)
class P2Modules:
    version: str
    origin: str
    config: ModuleType
    database: ModuleType
    propagation: ModuleType
    schemas: ModuleType


def load_p2() -> P2Modules:
    """Return the P2 modules: the installed package if importable, else the repository copy."""
    with _LOAD_LOCK:
        mod = sys.modules.get("p2p3")
        if mod is None:
            try:
                mod = importlib.import_module("p2p3")
            except ImportError:
                init = REPO_ROOT / "p2p3" / "__init__.py"
                if not init.is_file():
                    raise P2Unavailable(f"P2 package not found: {init.parent} does not exist")
                spec = importlib.util.spec_from_file_location("p2p3", init,
                                                              submodule_search_locations=[str(init.parent)])
                mod = importlib.util.module_from_spec(spec)
                sys.modules["p2p3"] = mod
                try:
                    spec.loader.exec_module(mod)
                except Exception as exc:
                    sys.modules.pop("p2p3", None)
                    raise P2Unavailable(f"P2 package failed to load: {type(exc).__name__}: {exc}") from exc
        try:
            return P2Modules(version=str(getattr(mod, "__version__", "unknown")),
                             origin=str(Path(mod.__file__).resolve().parent),
                             config=importlib.import_module("p2p3.config"),
                             database=importlib.import_module("p2p3.database"),
                             propagation=importlib.import_module("p2p3.propagation"),
                             schemas=importlib.import_module("p2p3.schemas"))
        except Exception as exc:
            raise P2Unavailable(f"P2 modules failed to import: {type(exc).__name__}: {exc}") from exc


class P2Engine:
    """Runs the P2 engine on one perimeter and keeps every run (COMPLETED or FAILED) in P2's run store."""

    def __init__(self, database_path: Optional[Path | str] = None):
        self.database_path = Path(database_path or os.environ.get("OEW_M22_P2_DATABASE") or DEFAULT_DATABASE)
        self._db = None
        self._lock = threading.Lock()

    def fuel_classes(self) -> list[str]:
        return sorted(load_p2().config.SpreadSettings().base_ros_m_min)

    def run(self, *, p2_incident_id: str, geometry: dict, observed_at: datetime, provenance: str,
            weather: list[dict], terrain: list[dict], default_fuel: str, dryness_index: Optional[float],
            hypothetical_base_ros_m_min: Optional[float], horizon_minutes: int) -> dict[str, Any]:
        p2 = load_p2()
        with self._lock:
            if self._db is None:
                db = p2.database.Database(self.database_path)
                db.initialize()
                self._db = db
            ts = observed_at.isoformat()
            with self._db.transaction() as conn:
                # one P2 incident row per distinct forecast input (the id carries the input fingerprint)
                conn.execute(
                    "INSERT OR IGNORE INTO incidents (id,observed_geometry_json,observed_at,source,provenance,"
                    "current_state,created_at,updated_at) VALUES (?,?,?,?,?,'NEW',?,?)",
                    (p2_incident_id, json.dumps(geometry), ts, "oew-m22-forecast-bridge", provenance, ts, ts))
            body: dict[str, Any] = {"incident_id": p2_incident_id, "weather": weather, "terrain": terrain,
                                    "default_fuel": default_fuel,
                                    "hypothetical_base_ros_m_min": hypothetical_base_ros_m_min}
            if dryness_index is not None:
                body["dryness_index"] = dryness_index
            request = p2.schemas.SimulationRequest.model_validate(body)
            settings = p2.config.SpreadSettings(max_horizon_minutes=horizon_minutes)
            projections = p2.propagation.PropagationEngine(self._db, settings).run(request)
            run = self._db.one("SELECT status FROM simulation_runs WHERE id=?", (projections[0].run_id,))
        return {
            "run_id": projections[0].run_id,
            "run_status": run["status"] if run else None,
            "projections": [p.model_dump(mode="json") for p in projections],
            "p2_version": p2.version,
            "p2_origin": p2.origin,
            "dryness_index_used": request.dryness_index,
            "settings": {"cell_size_m": settings.cell_size_m, "step_minutes": settings.step_minutes,
                         "max_horizon_minutes": settings.max_horizon_minutes,
                         "scenario_multipliers": dict(settings.scenario_multipliers),
                         "base_ros_m_min": dict(settings.base_ros_m_min),
                         "wind_coefficient": settings.wind_coefficient,
                         "slope_coefficient": settings.slope_coefficient,
                         "minimum_ros_m_min": settings.minimum_ros_m_min},
        }
