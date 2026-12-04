"""Before/after comparison of two revisions of one scenario (field by field, no scores).

Inputs are compared per entity (depot patch, incident footprint, mission battery),
per wind layer and per hotspot; outputs per key and per field. An output whose
``computed_in_revision`` is the same in both revisions was carried over, so it
cannot differ; one recomputed with identical values is reported as recomputed
but unchanged.
"""

from __future__ import annotations

import json
from typing import Any

IGNORED_OUTPUT_FIELDS = {"computed_in_revision", "as_of", "key"}
ALWAYS_SHOWN = ("status", "decision")


def _canon(x: Any) -> str:
    return json.dumps(x, sort_keys=True, default=str)


def _dict_field(name: str, a: dict, b: dict) -> list[dict]:
    out = []
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k), b.get(k)
        if _canon(x) != _canon(y):
            out.append({"field": f"{name}.{k}", "change": "added" if x is None else "removed" if y is None
                        else "modified", "before": x, "after": y})
    return out


def _list_field(name: str, a: list, b: list) -> list[dict]:
    ca, cb = [_canon(x) for x in a], [_canon(y) for y in b]
    out = [{"field": name, "change": "removed", "before": x, "after": None} for x, c in zip(a, ca) if c not in cb]
    out += [{"field": name, "change": "added", "before": None, "after": y} for y, c in zip(b, cb) if c not in ca]
    return out


def inputs_diff(a: dict, b: dict) -> list[dict]:
    out = []
    if a.get("as_of") != b.get("as_of"):
        out.append({"field": "as_of", "change": "modified", "before": a.get("as_of"), "after": b.get("as_of")})
    for name in ("depot_patches", "incident_geometries", "mission_battery", "road_closures", "hospital_status",
                 "routing_status", "fire_forecasts", "spread_overrides"):
        out += _dict_field(name, a.get(name) or {}, b.get(name) or {})
    for name in ("wind_layers", "hotspots"):
        out += _list_field(name, a.get(name) or [], b.get(name) or [])
    return out


def outputs_diff(a: dict[str, dict], b: dict[str, dict]) -> list[dict]:
    rows = []
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k), b.get(k)
        if x is None or y is None:
            rows.append({"key": k, "change": "added" if x is None else "removed", "changed": True,
                         "recomputed": True, "changed_fields": [], "before": x, "after": y})
            continue
        fields = sorted(f for f in set(x) | set(y)
                        if f not in IGNORED_OUTPUT_FIELDS and _canon(x.get(f)) != _canon(y.get(f)))
        show = list(dict.fromkeys([*ALWAYS_SHOWN, *fields]))
        rows.append({"key": k, "change": "modified" if fields else "unchanged", "changed": bool(fields),
                     "recomputed": x.get("computed_in_revision") != y.get("computed_in_revision"),
                     "before_computed_in_revision": x.get("computed_in_revision"),
                     "after_computed_in_revision": y.get("computed_in_revision"),
                     "changed_fields": fields,
                     "before": {f: x.get(f) for f in show}, "after": {f: y.get(f) for f in show}})
    return rows


def revision_diff(scenario_id: str, before, after, events_between: list[dict]) -> dict:
    """``before``/``after`` are RevisionRecord objects of the same scenario."""
    ins = inputs_diff(before.inputs.model_dump(mode="json"), after.inputs.model_dump(mode="json"))
    outs = outputs_diff(before.outputs, after.outputs)
    return {
        "scenario_id": scenario_id,
        "before_revision_id": before.revision.revision_id,
        "after_revision_id": after.revision.revision_id,
        "direction": "forward" if after.revision.sequence >= before.revision.sequence else "backward",
        "events_between": events_between,
        "inputs": ins,
        "outputs": outs,
        "summary": {"input_changes": len(ins),
                    "outputs_changed": sum(r["changed"] for r in outs),
                    "outputs_recomputed_unchanged": sum((not r["changed"]) and r["recomputed"] for r in outs),
                    "outputs_carried_over": sum((not r["changed"]) and not r["recomputed"] for r in outs)},
        "method": "field-by-field comparison of revision inputs and outputs; no scores or weights",
        "data_classification": "SIMULATED",
    }
