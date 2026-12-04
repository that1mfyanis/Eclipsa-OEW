"""Explicit dependency graph over the modules that actually exist in this repository.

A module is recalculated only if it exists, its input exists and recalculation is
implemented. Everything else is reported, never fabricated: a synthetic hotspot
does not trigger M1–M3 (they do not exist), so nothing downstream of them runs.
"""

from __future__ import annotations

MODULES: dict[str, dict] = {
    "M0": {"name": "Baseline ingestion (snapshot B)", "exists": True, "recalculation": False,
           "note": "read-only baseline; scenarios never recompute, mutate or relabel it"},
    "M1": {"name": "Classification and spatiotemporal clustering", "exists": False, "recalculation": False},
    "M2": {"name": "EONET evidence", "exists": False, "recalculation": False},
    "M3": {"name": "Incident lifecycle and footprint", "exists": False, "recalculation": False},
    "M4": {"name": "Weather and terrain service", "exists": True, "recalculation": True,
           "note": "only the minimal nearest-grid wind lookup exists; scenario wind is applied as a "
                   "SYNTHETIC override layer on top of it (no terrain, no forecast model)"},
    "M5": {"name": "Spread simulator", "exists": False, "recalculation": False},
    "M6": {"name": "Protected zones and ETI", "exists": False, "recalculation": False},
    "M7": {"name": "Alert engine", "exists": False, "recalculation": False},
    "M8": {"name": "UAV feasibility", "exists": True, "recalculation": True},
    "M9": {"name": "Coverage path planning", "exists": True, "recalculation": True},
    "M10": {"name": "Flight and telemetry simulator", "exists": True, "recalculation": True,
            "note": "planned missions are re-evaluated (launch gate); in-flight missions are replanned"},
    "M11": {"name": "Scenario injection and orchestration", "exists": True, "recalculation": True},
    "M12": {"name": "Decision radar and reporting", "exists": False, "recalculation": False},
    "M22": {"name": "Predictive medical response access (advisory)", "exists": True, "recalculation": True,
            "note": "replans the medical-response assessments linked to the scenario after a live injection; "
                    "fire forecasts reuse the P2 spread engine (p2p3), which is outside this API's M5 slot"},
}

# input -> (direct modules, modules reached only through an upstream module)
EDGES: dict[str, dict] = {
    "HOTSPOT": {"direct": ["M1", "M2", "M3"], "via": {"M3": ["M5", "M6", "M7", "M8", "M9", "M10"]}},
    "WIND": {"direct": ["M4", "M5", "M6", "M7", "M8", "M9", "M10"], "via": {}},
    "GUST": {"direct": ["M4", "M8", "M9", "M10"], "via": {}},
    "DEPOT": {"direct": ["M8", "M9", "M10"], "via": {}},
    "BATTERY": {"direct": ["M8", "M9", "M10"], "via": {}},
    "INCIDENT_FOOTPRINT": {"direct": ["M8", "M9", "M10"], "via": {}},
    "ROAD": {"direct": ["M22"], "via": {}},
    "HOSPITAL": {"direct": ["M22"], "via": {}},
    "ROUTING": {"direct": ["M22"], "via": {}},
    "FIRE_FORECAST": {"direct": ["M22"], "via": {}},
    "SPREAD_RATE": {"direct": ["M22"], "via": {}},
}

# Consumers added after the revision-hash format was fixed. Their rows are kept out of ``EDGES`` so the
# affected dependencies (and therefore the hashes) of existing event types do not change; they are reported
# here and in the injection response instead.
EXTENSION_CONSUMERS: dict[str, list[str]] = {"WIND": ["M22"], "INCIDENT_FOOTPRINT": ["M22"]}

EVENT_INPUT = {
    "NEW_HOTSPOT": "HOTSPOT",
    "WIND_VECTOR_CHANGE": "WIND",
    "SUSTAINED_WIND_CHANGE": "WIND",
    "GUST_CHANGE": "GUST",
    "DEPOT_AVAILABILITY_CHANGE": "DEPOT",
    "DEPOT_OPERATIONAL_LIMIT_CHANGE": "DEPOT",
    "DEPOT_WIND_LIMIT_CHANGE": "DEPOT",
    "BATTERY_STATE_CHANGE": "BATTERY",
    "INCIDENT_FOOTPRINT_CHANGE": "INCIDENT_FOOTPRINT",
    "ROAD_CLOSURE": "ROAD",
    "ROAD_REOPENING": "ROAD",
    "HOSPITAL_OPERATIONAL_STATUS_CHANGE": "HOSPITAL",
    "HOSPITAL_CAPACITY_STATUS_CHANGE": "HOSPITAL",
    "ROUTING_PROVIDER_STATUS_CHANGE": "ROUTING",
    "FIRE_FORECAST_REVISION": "FIRE_FORECAST",
    "FIRE_SPREAD_RATE_CHANGE": "SPREAD_RATE",
}


def dependencies(event_type: str) -> list[dict]:
    """One row per (input, module): exists / input available / implemented / status."""
    inp = EVENT_INPUT[event_type]
    e = EDGES[inp]
    rows = []
    for m in e["direct"]:
        info = MODULES[m]
        ok = info["exists"] and info["recalculation"]
        rows.append({"input": inp, "module": m, "module_name": info["name"], "module_exists": info["exists"],
                     "input_available": True, "recalculation_implemented": ok,
                     "status": "RECALCULATE" if ok else "UNSUPPORTED_MODULE_MISSING"})
    for up, downs in e["via"].items():
        up_ok = MODULES[up]["exists"]
        for m in downs:
            info = MODULES[m]
            ok = up_ok and info["exists"] and info["recalculation"]
            rows.append({"input": inp, "module": m, "module_name": info["name"], "module_exists": info["exists"],
                         "input_available": up_ok, "via": up, "recalculation_implemented": ok,
                         "status": "RECALCULATE" if ok else (
                             "UNSUPPORTED_UPSTREAM_MODULE_MISSING" if not up_ok else "UNSUPPORTED_MODULE_MISSING")})
    return rows


def split(event_type: str) -> tuple[list[str], list[str]]:
    rows = dependencies(event_type)
    req = [r["module"] for r in rows if r["status"] == "RECALCULATE"]
    uns = [f'{r["module"]}:{r["status"]}' + (f':via_{r["via"]}' if r.get("via") else "") for r in rows
           if r["status"] != "RECALCULATE"]
    return req, uns


def describe() -> dict:
    return {"modules": MODULES, "edges": EDGES, "event_inputs": EVENT_INPUT,
            "per_event": {t: dependencies(t) for t in EVENT_INPUT}, "extension_consumers": EXTENSION_CONSUMERS}
