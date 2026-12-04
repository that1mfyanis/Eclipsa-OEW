"""M22 jury demo: predictive medical-response access on the SYNTHETIC demo world (offline, advisory).

Runs the public API in-process (FastAPI TestClient: no server, no network, no external service) and tells
three stories with the numbers that justify them:

* Scenario A  pickup ready at T0 (23:00): the shortest open detour has no modeled forecast conflict.
* Scenario B  pickup ready at T0+75 min: the same detour is FORECAST_CONFLICT (the predicted perimeter may
              reach RL-3-02 before the ambulance leaves it); another route is recommended.
* Scenario C  M11 scenario: the wind turns to the south (35 km/h, effective 23:15) -> new P2 forecast revision
              -> automatic replan; then a confirmed road damage report closes the new route -> only
              conditional candidates remain and a human assessment is required.

Everything is SYNTHETIC: the fire, the roads, the facilities, the weather. Fire forecasts come from OEW's
existing P2 engine (``p2p3/propagation.py``), run in a temporary SQLite file. Nothing is written under
``data/`` or ``var/``; ``--out DIR`` additionally writes the assessment revisions as JSON.

    backend\\.venv\\Scripts\\python.exe backend\\scripts\\m22_demo.py [--out DIR]

Exit code 0 when every expected demo outcome holds, 1 otherwise. A forecast is not a guarantee, predicted
road exposure is not confirmed damage, and a route passing these checks is not proof of real-world safety.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

M = "/api/v1/medical-response"
S = "/api/v1/scenarios"
CHECKS: list[tuple[str, bool]] = []


def check(label: str, ok: bool) -> None:
    CHECKS.append((label, bool(ok)))
    print(f"    [{'PASS' if ok else 'FAIL'}] {label}")


def hm(ts: str | None) -> str:
    return ts[11:19] if ts else "--:--:--"


def segs(r: dict) -> list[str]:
    return [s["segment_id"] for s in r["segments"]]


def top(a: dict, key: str, pickup: str | None = None) -> dict | None:
    return next((o for o in a[key] if o["rank"] == 1 and o.get("pickup_id") == pickup), None)


def route(a: dict, rid: str | None) -> dict | None:
    return next((r for r in a["dispatch_routes"] + a["transport_routes"] if r["route_id"] == rid), None)


def show_routes(a: dict, pickup: str, hospital: str) -> None:
    for r in a["transport_routes"]:
        if r["origin"]["ref_id"] != pickup or r["destination"]["ref_id"] != hospital:
            continue
        fc = r["first_potential_conflict"]
        extra = (f"  first conflict {fc['segment_id']}: ambulance leaves {hm(fc['ambulance_exit_at'])}, "
                 f"{'predicted perimeter' if fc['kind'] == 'FORECAST_CONFLICT' else 'envelope'} may arrive from "
                 f"{hm(fc['fire_earliest_possible_arrival_at'])}" if fc else "")
        if r["status"] in ("CURRENTLY_BLOCKED", "BLOCKED_BY_CONFIRMED_ROAD_CLOSURE",
                           "BLOCKED_BY_MODELED_FIRE_EXCLUSION"):
            b = next((s for s in r["segments"] if s["finding"].startswith("BLOCKED")), None)
            extra = f"  blocked at {b['segment_id']} ({b['finding']})" if b else ""
        dur = f"{r['duration_s'] / 60:5.1f} min" if r["duration_s"] is not None else "  unknown"
        print(f"      {r['route_id']}  {r['status']:<30} {dur}  {' > '.join(segs(r))}")
        if extra:
            print(f"      {'':14}{extra}")


def show_timeline(r: dict) -> None:
    print(f"      timeline of {r['route_id']} (departs {hm(r['departure_at'])}, arrives {hm(r['arrival_at'])}):")
    for s in r["segments"]:
        print(f"        {s['segment_id']:<8} {hm(s['entry_at'])}-{hm(s['exit_at'])}  {s['exposure_status']:<30} "
              f"fire may arrive from {hm(s['fire_earliest_possible_arrival_at'])} (central) / "
              f"{hm(s['envelope_earliest_possible_arrival_at'])} (envelope)  -> {s['finding']}")


def show_top(a: dict, pickup: str) -> dict | None:
    t = top(a, "transport_ranking", pickup)
    if t is None:
        print(f"    no ranked transport candidate for {pickup}")
        return None
    r = route(a, t["route_id"])
    print(f"    top transport for {pickup}: {t['hospital_id']} {t['classification']} via "
          f"{' > '.join(segs(r)) if r else '-'} ({t['route_status']})")
    for line in t["explanation"][:2]:
        print(f"      - {line}")
    return t


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, help="directory for the JSON assessment revisions (optional)")
    args = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="oew-m22-demo-"))
    os.environ["OEW_M22_P2_DATABASE"] = str(tmp / "p2_forecasts.sqlite3")
    os.environ["OEW_SCENARIO_DIR"] = str(tmp / "scenarios")
    for k in ("OEW_M22_ASSESSMENT_DIR", "OEW_M22_ROAD_NETWORK_FILES", "OEW_M22_HOSPITAL_FILES", "OEW_M22_OSRM_URL"):
        os.environ.pop(k, None)

    import warnings
    warnings.filterwarnings("ignore", category=DeprecationWarning)
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.medical import DISCLAIMER, synthetic as syn

    c = TestClient(app)
    inc = syn.INCIDENT_ID
    saved: dict[str, dict] = {}

    def assess(**body):
        r = c.post(f"{M}/assessments", json={"incident_id": inc, **body})
        r.raise_for_status()
        a = r.json()
        saved[a["revision_id"]] = a
        return a

    print("OEW M22 - predictive medical response access (SYNTHETIC demo world, offline, advisory)")
    d = c.get(f"{M}/datasets").json()
    net = d["road_networks"][0]
    print(f"  road network {net['network_id']} ({net['classification']}): {net['segments']} segments, "
          f"speeds {net['segments_with_speed']}/{net['segments']} given (SYNTHETIC demo values)")
    print(f"  facilities: {d['hospitals']['SYNTHETIC']['records']} SYNTHETIC, {d['hospitals']['REAL']['records']} REAL")
    print(f"  incident {inc}: SYNTHETIC perimeter observed {syn.T0.isoformat()}, wind 25 km/h from the west")

    # ------------------------------------------------------------------ scenario A
    print("\nScenario A - pickup ready at T0 (23:00), baseline")
    a = assess(pickup_points=[syn.pickup("PICKUP-A", 0)])
    f = a["forecast"]
    print(f"    forecast {f['revision_id']} by {f['provider']} ({f['model_version']}), steps "
          f"{hm(f['step_times'][0])}..{hm(f['step_times'][-1])}, inputs {f['input_quality']}, "
          f"uncertainty = {f['uncertainty']['kind']} (not a probability)")
    show_routes(a, "PICKUP-A", "SYN-H-WEST")
    t = show_top(a, "PICKUP-A")
    if t:
        show_timeline(route(a, t["route_id"]))
    print(f"    staging: {a['staging_status']}; " + ", ".join(
        f"{s['staging_id']} ({s['distance_to_exclusion_m']:.0f} m, {s['status']})" for s in a["staging_candidates"]))
    dt = top(a, "dispatch_ranking")
    if dt:
        print(f"    top dispatch: {dt['hospital_id']} -> {dt['staging_id']} {dt['classification']} "
              f"({dt['duration_s'] / 60:.1f} min)")
    check("A: forecast from the P2 engine, AVAILABLE", f["provider"] == "P2_ENGINE" and f["status"] == "AVAILABLE")
    check("A: SYN-H-WEST recommended via RL-3-02", bool(t) and t["hospital_id"] == "SYN-H-WEST"
          and "RL-3-02" in segs(route(a, t["route_id"])) and t["classification"] == "RECOMMENDED_CANDIDATE")
    check("A: route through the observed perimeter reported CURRENTLY_BLOCKED",
          any(r["status"] == "CURRENTLY_BLOCKED" for r in a["transport_routes"]))
    check("A: maternity clinic not eligible as ambulance origin",
          {o["classification"] for o in a["dispatch_ranking"] if o["hospital_id"] == "SYN-M-NORTH"} == {"NOT_ELIGIBLE"})

    # ------------------------------------------------------------------ scenario B
    print("\nScenario B - pickup ready at T0+75 min (00:15), baseline")
    b = assess(pickup_points=[syn.pickup("PICKUP-B", 75)])
    show_routes(b, "PICKUP-B", "SYN-H-WEST")
    t = show_top(b, "PICKUP-B")
    conflict = next((r for r in b["transport_routes"] if r["destination"]["ref_id"] == "SYN-H-WEST"
                     and r["status"] == "FORECAST_CONFLICT"), None)
    if conflict:
        show_timeline(conflict)
    check("B: the A route now has a FORECAST_CONFLICT on RL-3-02",
          bool(conflict) and conflict["first_potential_conflict"]["segment_id"] == "RL-3-02")
    check("B: a different, conflict-free route is recommended", bool(t) and t["classification"] ==
          "RECOMMENDED_CANDIDATE" and "RL-3-02" not in segs(route(b, t["route_id"])))

    # ------------------------------------------------------------------ scenario C
    print("\nScenario C - M11 scenario M22-DEMO-C (SYNTHETIC events), pickup ready at 00:15")
    c.post(S, json={"scenario_id": "M22-DEMO-C", "targets": []}).raise_for_status()
    cc = assess(scenario_id="M22-DEMO-C", pickup_points=[syn.pickup("PICKUP-B", 75)])
    aid = cc["assessment_id"]
    print(f"    assessment {aid} revision 1: {cc['status']}, forecast {cc['forecast']['revision_id']}")
    events = [("wind turns south, 35 km/h (effective 23:15)",
               {"event_type": "WIND_VECTOR_CHANGE", "effective_at": "2026-12-01T23:15:00Z",
                "payload": {"wind_speed_ms": round(35 / 3.6, 3), "wind_from_deg": 180,
                            "region_bbox": syn.region_bbox()}}),
              ("confirmed damage on RN-S-02 (effective 23:20)",
               {"event_type": "ROAD_CLOSURE", "effective_at": "2026-12-01T23:20:00Z",
                "payload": {"segment_ids": ["RN-S-02"], "closure_kind": "DAMAGED",
                            "reason": "SYNTHETIC damage report"}})]
    revs = []
    for label, body in events:
        r = c.post(f"{S}/M22-DEMO-C/events", json=body)
        r.raise_for_status()
        rep = (r.json().get("consumers") or [{}])[0].get("assessments", [])
        x = next((y for y in rep if y["assessment_id"] == aid), {})
        a_now = c.get(f"{M}/assessments/{aid}").json()
        saved[a_now["revision_id"]] = a_now
        revs.append(a_now)
        print(f"\n    event: {label} -> {x.get('action')} {x.get('revision_id')} ({a_now['status']})")
        for line in a_now["changes"]["summary"]:
            print(f"      - {line}")
        show_routes(a_now, "PICKUP-B", "SYN-H-WEST")
        show_top(a_now, "PICKUP-B")
    r2, r3 = revs
    t2 = top(r2, "transport_ranking", "PICKUP-B")
    check("C: wind change produced forecast revision 2 and replan revision 2",
          r2["forecast"]["revision_id"].endswith(":M22-DEMO-C:2") and r2["revision"] == 2)
    check("C: north detour now FORECAST_CONFLICT, southern route recommended",
          bool(t2) and "RN-S-02" in segs(route(r2, t2["route_id"])) and t2["classification"] == "RECOMMENDED_CANDIDATE")
    seg = next((s for s in r3["road_exposure"] if s["segment_id"] == "RN-S-02"), {})
    check("C: RN-S-02 CONFIRMED_DAMAGED (scenario event), not inferred from the forecast",
          seg.get("status") == "CONFIRMED_DAMAGED" and seg.get("closure", {}).get("source", "").startswith("scenario-event"))
    check("C: only conditional candidates remain; human assessment required",
          r3["status"] == "CONDITIONAL_CANDIDATES_ONLY" and r3["human_assessment_required"] is True)
    check("C: revision 1 is unchanged (immutable history)",
          c.get(f"{M}/assessments/{aid}", params={"revision": 1}).json() == cc)
    check("C: M22 replay reproduces every revision",
          c.post(f"{M}/assessments/{aid}/replay").json()["equivalent"] is True)
    check("C: M11 scenario replay is equivalent", c.post(f"{S}/M22-DEMO-C/replay").json()["equivalent"] is True)

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        for rid, doc in saved.items():
            (args.out / f"{rid.replace(':', '_')}.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
        print(f"\n  wrote {len(saved)} assessment revisions to {args.out}")
    print(f"\n  {DISCLAIMER}")
    failed = [label for label, ok in CHECKS if not ok]
    print(f"\n  {len(CHECKS) - len(failed)}/{len(CHECKS)} demo checks passed" + (f"; FAILED: {failed}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
