"""Run every drone functionality of the brief (questions 04 / 05 / 06, modules M8-M11) one by
one through the public API and report PASS / FAIL with the numbers that justify it.

Cleaned data (``--bundle``, default ``clean``), all baseline B (manifest 51f04a40...):
* ``clean``    ``data/clean``: committed on ``main`` since the flattened layout (P2/P3 merge);
               its manifest is the one of GitHub branch ``yanis``
* ``derived``  ``data/derived/m0_repro_b/clean``: local byte-identical reproduction (alias ``data``)
* ``yanis``    the old nested ``Desktop/track2_earthwatch/data/clean`` when it still has its
               manifest, otherwise ``data/clean``
The cross-checks compare the served bundle with the *other* copy of B. Snapshot A no longer
exists locally (the merge wrote baseline B over the ignored ``data/clean``). Other data used:
* ``data/raw/``                      organizer files (cross-check of the depot / zone values)
* ``data/synthetic/``                SYNTHETIC incident polygons and terrain examples
* ``data/external/``                 real DEM (terrain examples)

Read-only: nothing is written under ``data/``. Simulation only, never flight authorization.

    backend\\.venv\\Scripts\\python.exe backend\\scripts\\drone_checklist.py [--bundle clean|derived|yanis|PATH] [--out FILE]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
_LEGACY = ROOT / "Desktop" / "track2_earthwatch" / "data" / "clean"
BUNDLES = {"clean": DATA / "clean",
           "derived": DATA / "derived" / "m0_repro_b" / "clean",
           "data": DATA / "derived" / "m0_repro_b" / "clean",          # old name of "derived"
           "yanis": _LEGACY if (_LEGACY / "manifest.json").exists() else DATA / "clean"}
YANIS_MANIFEST = "origin/yanis:Desktop/track2_earthwatch/data/clean/manifest.json"
MAIN_MANIFEST = "origin/main:data/clean/manifest.json"
BUNDLE = BUNDLES["clean"]      # set by --bundle in main()


def other_copy() -> Path:
    """The copy of baseline B that is not served, for cross-checks (the served one if there is no other)."""
    for cand in (BUNDLES["derived"], BUNDLES["clean"]):
        if cand.resolve() != BUNDLE.resolve() and (cand / "manifest.json").exists():
            return cand
    return BUNDLE
sys.path.insert(0, str(ROOT / "backend"))

import pyarrow.parquet as pq  # noqa: E402
import shapely  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from shapely.geometry import box, mapping, shape  # noqa: E402

from app.api import state as app_state  # noqa: E402
from app.modules.baseline.loader import Baseline  # noqa: E402

from app.main import app  # noqa: E402
from app.modules.feasibility.wind import ground_speed  # noqa: E402

OV = {"available": True, "battery_pct": 100, "source": "checklist:synthetic"}
READY = [{"event_type": "DEPOT_AVAILABILITY_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "available": True}},
         {"event_type": "BATTERY_STATE_CHANGE", "payload": {"depot_id": "DEPOT-TIZI", "battery_pct": 100}}]
TARGET = [{"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI"}]
K9 = "M9:coverage:INC-SYN-001:DEPOT-TIZI"

ROWS: list[dict] = []
C: TestClient


def check(qid: str, title: str):
    def deco(fn):
        t0 = time.perf_counter()
        try:
            ok, evidence = fn()
        except Exception as exc:                              # a crash is a FAIL, never hidden
            ok, evidence = False, f"error: {exc!r}"
            traceback.print_exc()
        ROWS.append({"q": qid, "title": title, "ok": bool(ok), "evidence": evidence,
                     "s": time.perf_counter() - t0})
        print(f"[{'PASS' if ok else 'FAIL'}] {qid:<7} {title} — {evidence}", flush=True)
        return fn
    return deco


def post(path, body=None, code=200):
    r = C.post("/api/v1" + path, json=body)
    assert r.status_code == code, f"{path} -> {r.status_code} {r.text[:300]}"
    return r.json()


def get(path):
    r = C.get("/api/v1" + path)
    assert r.status_code == 200, f"{path} -> {r.status_code}"
    return r.json()


def plan(inc="INC-SYN-001", dep="DEPOT-TIZI", ov=OV, **kw):
    return post("/coverage/plan", {"incident_id": inc, "depot_id": dep, "overrides": {dep: ov} if ov else {}, **kw})


def scenario(sid, events=(), targets=TARGET):
    return post("/scenarios", {"scenario_id": sid, "events": list(READY) + list(events), "targets": targets})


def new_mission(inc="INC-SYN-001"):
    """Same inputs give the same (deterministic) mission id: restart it if an earlier check flew it."""
    m = post("/missions", {"incident_id": inc, "depot_id": "DEPOT-TIZI", "overrides": OV})
    if m["state"] != "PLANNED":
        m = post(f"/missions/{m['mission']['mission_id']}/restart")
    return m["mission"]["mission_id"]


def pct(f):
    """Like the demo: never print 100.0 % while a gap remains."""
    return "99.9+%" if f < 1 and 100 * f >= 99.95 else f"{100 * f:.1f}%"


def flying(sid=None, steps=700, inc="INC-SYN-001"):
    if sid:
        mid = post(f"/scenarios/{sid}/missions", {"incident_id": inc, "depot_id": "DEPOT-TIZI"})["mission"]["mission_id"]
    else:
        mid = new_mission(inc)
    post(f"/missions/{mid}/start")
    post(f"/missions/{mid}/step", {"steps": steps})
    return mid


def run_all():
    raw = json.loads((DATA / "raw" / "geofences_and_uav_depots.json").read_text(encoding="utf-8"))
    raw_dep = {d["depot_id"]: d for d in raw["uav_depots"]}

    # ================================================================ data
    @check("DATA", "The app serves the chosen cleaned snapshot (baseline B)")
    def _():
        h = get("/health")
        return h["baseline_manifest_sha256"].startswith("51f04a40"), \
            f"{BUNDLE.relative_to(ROOT).as_posix()} · manifest {h['baseline_manifest_sha256'][:8]}… · as_of {h['baseline_as_of']}"

    @check("DATA", "Every data file matches the manifest of GitHub branches yanis and main")
    def _():
        r = subprocess.run(["git", "-C", str(ROOT), "show", YANIS_MANIFEST], capture_output=True)
        if r.returncode != 0:
            return False, f"cannot read {YANIS_MANIFEST} (run git fetch origin first): {r.stderr.decode()[:120]}"
        m = subprocess.run(["git", "-C", str(ROOT), "show", MAIN_MANIFEST], capture_output=True)
        if m.returncode != 0 or m.stdout != r.stdout:
            return False, f"{MAIN_MANIFEST} differs from the yanis manifest or cannot be read"
        man_hash = hashlib.sha256(r.stdout).hexdigest()
        local_man = hashlib.sha256((BUNDLE / "manifest.json").read_bytes()).hexdigest()
        outs = json.loads(r.stdout)["output_sha256"]
        bad = [f for f, h in outs.items()
               if not (BUNDLE / f).exists() or hashlib.sha256((BUNDLE / f).read_bytes()).hexdigest() != h]
        return man_hash == local_man and not bad, (
            f"manifest on origin/yanis = origin/main {man_hash[:8]}… = local {local_man[:8]}…; "
            f"{len(outs) - len(bad)}/{len(outs)} files byte-identical" + (f"; mismatch {bad}" if bad else ""))

    @check("DATA", "Depot profile = data/raw = served bundle = other copy of baseline B")
    def _():
        api = {d["depot_id"]: d for d in get("/depots")}
        a = {d["id"]: {"uav_profile": d} for d in json.loads((other_copy() / "depots.json").read_text(encoding="utf-8"))}
        bad = []
        for k, r in raw_dep.items():
            p = api[k]["profile"]
            got = (p["max_battery_s"] / 60, p["cruise_airspeed_ms"] * 3.6, p["sensor_swath_m"],
                   p["max_sustained_wind_ms"] * 3.6, p["return_reserve_fraction"] * 100)
            exp = (r["max_battery_min"], r["cruise_airspeed_kmh"], r["sensor_swath_m"], r["max_safe_wind_kmh"],
                   r["mandatory_rtb_reserve_pct"])
            ap = a[k]["uav_profile"]
            exp_a = (ap["max_battery_min"], ap["cruise_airspeed_kmh"], ap["sensor_swath_m"], ap["max_safe_wind_kmh"],
                     ap["mandatory_rtb_reserve_pct"])
            if any(abs(x - y) > 1e-9 for x, y in zip(got, exp)) or any(abs(x - y) > 1e-9 for x, y in zip(exp, exp_a)):
                bad.append(k)
            if api[k]["available"] is not None or api[k]["battery_pct"] is not None:
                bad.append(k + ":state-invented")
        r = raw_dep["DEPOT-TIZI"]
        return not bad, (f"both depots: {r['max_battery_min']} min, {r['cruise_airspeed_kmh']} km/h, "
                         f"{r['sensor_swath_m']} m swath, {r['max_safe_wind_kmh']} km/h wind, "
                         f"{r['mandatory_rtb_reserve_pct']} % reserve; availability/battery UNKNOWN") + \
            (f" · mismatch {bad}" if bad else "")

    @check("DATA", "Protected zones: raw [lat,lon] swapped once (same in both copies of B)")
    def _():
        api = {f["properties"]["zone_id"]: shape(f["geometry"]) for f in get("/geofences")["features"]}
        za = {f["properties"]["id"]: shape(f["geometry"])
              for f in json.loads((other_copy() / "zones.geojson").read_text(encoding="utf-8"))["features"]}
        diffs = []
        for z in raw["protected_geofences"]:
            exp = shapely.Polygon([(lon, lat) for lat, lon in z["polygon"]])
            diffs.append(max(api[z["zone_id"]].symmetric_difference(exp).area,
                             za[z["zone_id"]].symmetric_difference(exp).area))
        return max(diffs) < 1e-12, f"GF-01..04 match; Yakouren centroid lon {api['GF-01'].centroid.x:.3f}, lat {api['GF-01'].centroid.y:.3f}"

    @check("DATA", "Wind used by the drone: same value in both copies of B at the mission time")
    def _():
        sel = plan()["selected"]
        seg = sel["feasibility"]["segments"][0]
        as_of = datetime.fromisoformat(get("/health")["baseline_as_of"])
        wa = pq.read_table(other_copy() / "weather.parquet",
                           columns=["grid_id", "valid_at", "wind_speed_kmh", "wind_from_deg"]).to_pylist()
        rows = sorted((r for r in wa if r["grid_id"] == seg["weather_grid_id"] and r["valid_at"] <= as_of),
                      key=lambda r: r["valid_at"])
        a = rows[-1]
        ok = abs(a["wind_speed_kmh"] / 3.6 - seg["wind_speed_ms"]) < 1e-9
        return ok, (f"{seg['weather_grid_id']} at {a['valid_at']:%Y-%m-%d %H:%M}Z: served {seg['wind_speed_ms'] * 3.6:.1f} km/h, "
                    f"{other_copy().relative_to(ROOT).as_posix()} {a['wind_speed_kmh']:.1f} km/h from {a['wind_from_deg']:.0f}°")

    # ================================================================ 04 reach and return (M8)
    @check("04", "UNKNOWN when depot availability / battery are not given")
    def _():
        s = plan(ov=None)["selected"]
        return s["feasibility_status"] == "UNKNOWN" and s["decision"] == "SIMULATED_UNDETERMINED", \
            f"{s['feasibility_status']} / {s['decision']} · {', '.join(s['reason_codes'])}"

    @check("04", "Preliminary distance check of every depot, never a GO")
    def _():
        r = post("/feasibility/preliminary", {"incident_id": "INC-SYN-001",
                                              "overrides": {"DEPOT-TIZI": OV, "DEPOT-TARF": OV}})
        res = {x["depot_id"]: x for x in r["results"]}
        ok = set(res) == set(raw_dep) and all(x["status"] != "SIMULATION_FEASIBLE" for x in res.values())
        return ok, "; ".join(f"{k}: {v['status']} ({v['reason_codes'][0]})" for k, v in sorted(res.items()))

    @check("04", "Final GO on the full round trip (outbound + survey + turns + return)")
    def _():
        s = plan()["selected"]
        d, b = s["feasibility"]["durations"], s["feasibility"]["battery"]
        ok = s["feasibility_status"] == "SIMULATION_FEASIBLE" and s["feasibility"]["stage"] == "FINAL"
        return ok, (f"{s['decision']}: out {d['outbound_s'] / 60:.1f} + survey {d['survey_s'] / 60:.1f} + turns "
                    f"{d['turn_s'] / 60:.1f} + return {d['return_s'] / 60:.1f} = {d['total_s'] / 60:.1f} min ≤ "
                    f"{b['available_s'] / 60:.0f} min; {b['end_battery_pct']:.1f} % left")

    @check("04", "Headwind / tailwind penalty on ground speed (wind triangle)")
    def _():
        segs = plan()["selected"]["feasibility"]["segments"]
        o = next(s for s in segs if s["kind"] == "OUTBOUND")
        r = next(s for s in reversed(segs) if s["kind"] == "RETURN")
        tas = raw_dep["DEPOT-TIZI"]["cruise_airspeed_kmh"] / 3.6
        exp = [math.sqrt(tas ** 2 - s["cross_wind_ms"] ** 2) + s["along_wind_ms"] for s in (o, r)]
        ok = abs(exp[0] - o["ground_speed_ms"]) < 1e-9 and abs(exp[1] - r["ground_speed_ms"]) < 1e-9 and \
            (o["along_wind_ms"] * r["along_wind_ms"] < 0)
        return ok, (f"air {tas:.2f} m/s; outbound along-wind {o['along_wind_ms']:+.2f} → {o['ground_speed_ms']:.2f} m/s, "
                    f"return {r['along_wind_ms']:+.2f} → {r['ground_speed_ms']:.2f} m/s")

    @check("04", "Crosswind stronger than airspeed is infeasible")
    def _():
        g = ground_speed(65 / 3.6, 0.0, 19.0, 0.0)          # course north, 19 m/s wind toward east
        return g.reason == "CROSSWIND_EXCEEDS_AIRSPEED", f"19 m/s crosswind vs 18.06 m/s airspeed → {g.reason}"

    @check("04", "Wind limit 42 km/h from the depot file is enforced")
    def _():
        lim = raw_dep["DEPOT-TIZI"]["max_safe_wind_kmh"] / 3.6
        hi = scenario("CK-WHI", [{"event_type": "WIND_VECTOR_CHANGE",
                                  "payload": {"wind_speed_ms": lim + 0.3, "wind_from_deg": 270}}])["outputs"][K9]
        lo = scenario("CK-WLO", [{"event_type": "WIND_VECTOR_CHANGE",
                                  "payload": {"wind_speed_ms": lim - 0.3, "wind_from_deg": 270}}])["outputs"][K9]
        hit = [c for c in hi["reason_codes"] if "WIND" in c and "LIMIT" in c]
        ok = hi["status"] == "SIMULATION_INFEASIBLE" and hit and not any("LIMIT" in c and "WIND" in c
                                                                          for c in lo["reason_codes"])
        return ok, f"{lim + 0.3:.2f} m/s → {hi['status']} ({hit[0] if hit else '-'}); {lim - 0.3:.2f} m/s → {lo['status']}"

    @check("04", "Gust: no gust data in the file → flagged, not invented")
    def _():
        s = plan()["selected"]
        flags = s["feasibility"]["weather_quality"]["flags"] + s["feasibility"]["quality_flags"]
        g = [f for f in flags if "GUST" in f]
        return bool(g) and s["feasibility_status"] == "SIMULATION_FEASIBLE", ", ".join(sorted(set(g)))

    @check("04", "Battery proxy 55 × (b − 20 %); low battery and reserve → NO-GO")
    def _():
        out = {}
        for pct in (100, 60, 30, 20):
            s = plan(ov={**OV, "battery_pct": pct})["selected"]
            out[pct] = (s["feasibility"]["battery"]["available_s"], s["feasibility_status"], s["reason_codes"])
        ok = abs(out[100][0] - 55 * 60 * 0.8) < 1e-6 and abs(out[60][0] - 55 * 60 * 0.4) < 1e-6 and \
            out[30][1] == "SIMULATION_INFEASIBLE" and out[20][1] == "SIMULATION_INFEASIBLE"
        return ok, (f"100 % → {out[100][0] / 60:.0f} min {out[100][1]}; 60 % → {out[60][0] / 60:.0f} min "
                    f"{out[60][1]}; 30 % → {out[30][1]} ({out[30][2][0]}); 20 % → {out[20][1]}")

    @check("04", "Unavailable depot → NO-GO")
    def _():
        s = plan(ov={**OV, "available": False})["selected"]
        return s["decision"] == "SIMULATED_NO_GO", f"{s['feasibility_status']} / {s['decision']} · {s['reason_codes'][0]}"

    @check("04", "No feasible depot for a far fire → NO-GO, explained")
    def _():
        r = post("/coverage/compare", {"incident_id": "INC-SYN-008",
                                       "overrides": {"DEPOT-TIZI": OV, "DEPOT-TARF": OV}})
        st = {x["depot_id"]: x["selected"] for x in r["results"]}
        ok = all(s["feasibility_status"] == "SIMULATION_INFEASIBLE" for s in st.values())
        return ok, "; ".join(f"{k}: {s['feasibility_status']} ({', '.join(s['reason_codes'][:2])})" for k, s in st.items())

    @check("04", "Depots ranked by status, coverage, duration (not distance)")
    def _():
        r = post("/coverage/compare", {"incident_id": "INC-SYN-001",
                                       "overrides": {"DEPOT-TIZI": OV, "DEPOT-TARF": OV}})
        order = [x["depot_id"] + ":" + x["selected"]["feasibility_status"] for x in r["results"]]
        meth = r["results"][0]["ranking_method"]
        return order[0].startswith("DEPOT-TIZI:SIMULATION_FEASIBLE"), f"{' > '.join(order)} · {meth[0]} → {meth[3][:40]}…"

    @check("04", "Reachability map (modeled envelope, labeled not-a-safe-boundary)")
    def _():
        r = post("/depots/DEPOT-TIZI/reachability", {"overrides": {"available": True, "battery_pct": 100}})
        g = shape(r["geometry"])
        return r["geometry"]["type"] == "Polygon" and r["label"].startswith("MODELED_REACHABILITY"), \
            f"{r['label']} · envelope ≈ {g.bounds[2] - g.bounds[0]:.2f}° wide"

    @check("04", "Adverse-wind robustness (wind × 1.5)")
    def _():
        r = post("/feasibility/preliminary", {"incident_id": "INC-SYN-001", "adverse": {"wind_speed_multiplier": 1.5},
                                              "overrides": {"DEPOT-TIZI": OV, "DEPOT-TARF": OV}})
        a = r["adverse"]["DEPOT-TIZI"]
        return set(r["adverse"]) == set(raw_dep), (
            f"DEPOT-TIZI: {a['baseline']['status']} → {a['adverse']['status']} with wind ×1.5 "
            f"(status changed={a['status_changed']}; added {', '.join(a['added_reason_codes']) or 'none'})")

    @check("04", "Alternative launch window (weather at each launch, none invented)")
    def _():
        r = post("/feasibility/launch-windows", {"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI",
                                                 "overrides": OV, "horizon_h": 6, "step_min": 60})
        st = [w["launch_at"][11:16] + "=" + ("GO" if w["status"] == "SIMULATION_FEASIBLE" else w["status"])
              for w in r["windows"]]
        return r["outcome"] == "GO_WINDOW_FOUND", f"{r['outcome']}, first {r['first_go_launch_at'][11:16]}Z: {' '.join(st)}"

    # ================================================================ 05 sweep + live telemetry (M9, M10)
    @check("05", "Lawnmower: spacing 450 × (1 − 20 %) = 360 m, 12 orientations × 2 ends")
    def _():
        r = plan()
        s = r["selected"]
        return s["line_spacing_m"] == 360 and len(r["candidates"]) >= 24, \
            f"{len(r['candidates'])} candidates; selected {s['orientation_deg']}°, {s['line_count']} lines, {s['turn_count']} turns"

    @check("05", "Every incident shape is planned (concave, hole, multipolygon, star, sliver)")
    def _():
        res = []
        for inc in get("/incidents"):
            rr = C.post("/api/v1/coverage/plan", json={"incident_id": inc["incident_id"], "depot_id": "DEPOT-TIZI",
                                                       "overrides": {"DEPOT-TIZI": OV}})
            res.append((inc["incident_id"][-3:], rr.status_code,
                        rr.json()["selected"]["feasibility_status"][:10] if rr.status_code == 200 else rr.json()["code"]))
        bad = [x for x in res if x[1] != 200]
        return not bad, " ".join(f"{i}:{s}" for i, _, s in res)

    @check("05", "Route continuous depot → survey → depot, return included")
    def _():
        segs = plan("INC-SYN-006")["selected"]["route"]["segments"]
        gaps = [math.hypot(a["end"]["lon"] - b["start"]["lon"], a["end"]["lat"] - b["start"]["lat"])
                for a, b in zip(segs, segs[1:])]
        kinds = [s["kind"] for s in segs]
        return max(gaps) < 1e-7 and kinds[0] == "OUTBOUND" and kinds[-1] == "RETURN", \
            f"{len(segs)} legs: {kinds.count('SURVEY')} survey, {kinds.count('TURN')} turns, " \
            f"{kinds.count('TRANSIT')} transits; max joint gap {max(gaps):.1e}°"

    @check("05", "Coverage = sensor strips ∩ area; never a false 100 %")
    def _():
        out = []
        for inc in ("INC-SYN-001", "INC-SYN-004", "INC-SYN-007"):
            s = plan(inc)["selected"]
            ok = s["full_coverage"] == (s["coverage_fraction"] == 1.0) and (s["gap_count"] == 0 or not s["full_coverage"])
            out.append((inc[-3:], ok, f"{100 * s['coverage_fraction']:.1f}%{' partial' if s['partial'] else ''}"))
        return all(o[1] for o in out), " · ".join(f"{i} {t}" for i, _, t in out)

    @check("05", "Critical (priority) sector flown first when one battery cannot cover all")
    def _():
        # put the priority sector in the part a one-battery plan leaves uncovered
        base = plan("INC-SYN-004")
        g = shape(next(i for i in get("/incidents") if i["incident_id"] == "INC-SYN-004")["geometry"])
        p = shape(base["uncovered_geometry"]).representative_point()
        pri = mapping(box(p.x - 0.004, p.y - 0.004, p.x + 0.004, p.y + 0.004).intersection(g))
        r = plan("INC-SYN-004", priority_geometry=pri)
        s = r["selected"]
        best = max((c["priority_coverage_fraction"] or 0) for c in r["candidates"]
                   if c["feasibility_status"] == "SIMULATION_FEASIBLE")
        ok = s["priority_coverage_fraction"] >= best - 1e-9
        why = ("critical sector ranked before total coverage" if ok
               else "ranking puts total coverage before priority")
        return ok, (f"priority sector covered {pct(s['priority_coverage_fraction'])} (total {pct(s['coverage_fraction'])}, "
                    f"was {pct(base['selected']['coverage_fraction'])} without priority); best feasible "
                    f"candidate {pct(best)}: {why}")

    @check("05", "Whole area swept over several sorties (coverage memory)")
    def _():
        r = post("/coverage/sorties", {"incident_id": "INC-SYN-004", "depot_id": "DEPOT-TIZI", "overrides": OV,
                                       "include_routes": False})
        cum = [pct(x["cumulative_coverage_fraction"]) for x in r["sorties"] if x["flown"]]
        return r["outcome"] == "FULL_COVERAGE", f"{r['outcome']} in {r['sorties_flown']} sorties: {' → '.join(cum)}"

    @check("05", "Real terrain (DEM in data/external) avoided on the route")
    def _():
        post("/terrain/snapshots/bundled/dem_kabylie_0p02")
        ex = {e["id"]: e for e in get("/terrain/examples")["examples"]}["EX-T2"]
        s = post("/coverage/plan", ex["request"])["selected"]
        n_out = sum(1 for x in s["route"]["segments"] if x["kind"] == "OUTBOUND")
        t = s["feasibility"]["obstacles"]["terrain"]
        return s["feasibility_status"] == "SIMULATION_FEASIBLE" and n_out >= 2 and not t["segments_above_ceiling"], \
            f"EX-T2: {n_out} outbound legs around the ridge, highest ground {t['max_terrain_m']:.0f} m < limit {t['ground_threshold_m']:.0f} m"

    @check("05", "Simulated flight: states, coverage only in survey, battery falls, matches plan")
    def _():
        s = plan()["selected"]
        mid = new_mission()
        post(f"/missions/{mid}/start")
        post(f"/missions/{mid}/run")
        tel = get(f"/missions/{mid}/telemetry")
        states = [t["state"] for t in tel]
        order = [x for i, x in enumerate(states) if i == 0 or x != states[i - 1]]
        bats = [t["battery_pct"] for t in tel]
        last = tel[-1]
        ok = order[-4:] == ["OUTBOUND", "SURVEY", "RETURN", "COMPLETED"] and \
            all(t["covered_area_m2"] == 0 for t in tel if t["state"] in ("PLANNED", "OUTBOUND")) and \
            all(b <= a + 1e-9 for a, b in zip(bats, bats[1:])) and \
            abs(last["elapsed_s"] - s["total_duration_s"]) <= 1 and \
            abs(last["coverage_fraction"] - s["coverage_fraction"]) < 1e-6
        return ok, (f"{' → '.join(order)}; {len(tel)} snapshots; {last['elapsed_s'] / 60:.1f} min (plan "
                    f"{s['total_duration_s'] / 60:.1f}); coverage {100 * last['coverage_fraction']:.1f}%; "
                    f"battery {last['battery_pct']:.1f}%")

    @check("05", "Live telemetry over WebSocket")
    def _():
        mid = new_mission()
        with C.websocket_connect(f"/api/v1/missions/{mid}/telemetry/ws") as ws:
            hello = ws.receive_json()
            first = ws.receive_json()
            post(f"/missions/{mid}/start")
            post(f"/missions/{mid}/step", {"steps": 60})       # snapshots are emitted every few sim seconds
            n = len(get(f"/missions/{mid}/telemetry")) - 1     # already received the first one
            nxt = [ws.receive_json() for _ in range(n)]       # read exactly what exists: never blocks
        ok = hello["type"] == "hello" and first["type"] == "telemetry" and all(m["type"] == "telemetry" for m in nxt)
        return ok, f"hello ({hello['data_classification']}) then {1 + len(nxt)} telemetry messages, last state {nxt[-1]['data']['state']}"

    @check("05", "Pause / resume / speed / abort / restart / deterministic replay")
    def _():
        mid = flying(steps=50)
        seq = [post(f"/missions/{mid}/pause")["state"], post(f"/missions/{mid}/resume")["state"],
               post(f"/missions/{mid}/speed", {"speed": 300})["speed"], post(f"/missions/{mid}/abort")["state"]]
        rep = post(f"/missions/{mid}/replay")
        seq.append(post(f"/missions/{mid}/restart")["state"])
        ok = seq[0] == "PAUSED" and seq[1] in ("OUTBOUND", "SURVEY") and seq[2] == 300 and seq[3] == "ABORTED" \
            and seq[4] == "PLANNED" and rep["equivalent"]
        return ok, f"pause→{seq[0]}, resume→{seq[1]}, speed→×{seq[2]}, abort→{seq[3]}, replay equivalent={rep['equivalent']}, restart→{seq[4]}"

    # ================================================================ 06 mid-crisis changes (M11, RTB)
    @check("06", "Wind vector injected mid-flight → reroute options compared, one selected")
    def _():
        scenario("CK-RR")
        mid = flying("CK-RR")
        r = post("/scenarios/CK-RR/events", {"event_type": "WIND_VECTOR_CHANGE",
                                             "payload": {"wind_speed_ms": 9, "wind_from_deg": 90}})
        rp = next(e for e in r["revision"]["mission_effects"] if e["action"] == "REPLANNED")["replanning"]
        opts = ", ".join(f"{o['kind'].split('_')[0]}={o['status'].replace('SIMULATION_', '')}" for o in rp["options"])
        return rp["selected_option"] is not None, f"{opts} → selected {rp['selected_option']}; parent {rp['parent_state_after']}"

    @check("06", "Only affected outputs recomputed (wind far away → carried over)")
    def _():
        scenario("CK-FAR")
        r = post("/scenarios/CK-FAR/events", {"event_type": "WIND_VECTOR_CHANGE",
                                              "payload": {"wind_speed_ms": 15, "wind_from_deg": 0,
                                                          "region_bbox": [8.0, 36.5, 8.6, 37.0]}})
        rev = r["revision"]
        return K9 not in rev["recalculated_outputs"] and K9 in str(rev["carried_over_outputs"]), \
            f"wind over El Tarf only: recalculated {rev['recalculated_outputs'] or 'none'}; {len(rev['carried_over_outputs'])} carried over"

    @check("06", "Strong wind mid-flight with no safe return → aircraft grounded (simulated failure)")
    def _():
        scenario("CK-GND")
        mid = flying("CK-GND", steps=900)
        r = post("/scenarios/CK-GND/events", {"event_type": "SUSTAINED_WIND_CHANGE", "payload": {"wind_speed_ms": 15}})
        rp = next(e for e in r["revision"]["mission_effects"] if e["action"] == "REPLANNED")["replanning"]
        st = get(f"/missions/{mid}")["state"]
        return rp["outcome"] == "NO_MODELED_RETURN_FEASIBLE" and st == "SIMULATED_MISSION_FAILURE", \
            f"{rp['outcome']} / {rp['decision']}; mission → {st}"

    @check("06", "Depot becomes unavailable → launch grounded (start refused)")
    def _():
        scenario("CK-GATE")
        mid = post("/scenarios/CK-GATE/missions", {"incident_id": "INC-SYN-001", "depot_id": "DEPOT-TIZI"})["mission"]["mission_id"]
        r = post("/scenarios/CK-GATE/events", {"event_type": "DEPOT_AVAILABILITY_CHANGE",
                                               "payload": {"depot_id": "DEPOT-TIZI", "available": False}})
        eff = r["revision"]["mission_effects"][0]
        s = C.post(f"/api/v1/missions/{mid}/start")
        return eff["launch_blocked"] and s.status_code == 409, \
            f"{eff['action']}: {eff['simulated_launch_decision']}; start → HTTP {s.status_code} {s.json()['code']}"

    @check("06", "New depot limit (reserve 70 %) → mission recomputed NO-GO")
    def _():
        scenario("CK-LIM")
        r = post("/scenarios/CK-LIM/events", {"event_type": "DEPOT_OPERATIONAL_LIMIT_CHANGE",
                                              "payload": {"depot_id": "DEPOT-TIZI", "return_reserve_fraction": 0.7}})
        out = get("/scenarios/CK-LIM")["outputs"][K9]
        return K9 in r["revision"]["recalculated_outputs"] and out["status"] == "SIMULATION_INFEASIBLE", \
            f"{out['status']} · {', '.join(out['reason_codes'][:2])}"

    @check("06", "Battery drop of the flying drone → replanned from its position")
    def _():
        out = []
        for sid, b in (("CK-BAT60", 60), ("CK-BAT35", 35)):
            scenario(sid)
            mid = flying(sid)
            r = post(f"/scenarios/{sid}/events", {"event_type": "BATTERY_STATE_CHANGE",
                                                  "payload": {"mission_id": mid, "battery_pct": b}})
            eff = r["revision"]["mission_effects"][0]
            rp = eff.get("replanning") or {}
            out.append((b, eff["action"], rp.get("outcome"), rp.get("selected_option")))
        ok = all(o[1] == "REPLANNED" for o in out) and out[0][3] is not None
        return ok, "; ".join(f"{b} % → {o} ({s or 'no safe option: grounded'})" for b, _, o, s in out)

    @check("06", "Synthetic detection (hotspot) injected → stored, honest about missing M1–M3")
    def _():
        scenario("CK-HOT")
        r = post("/scenarios/CK-HOT/events", {"event_type": "NEW_HOTSPOT",
                                              "payload": {"hotspot_id": "H-CK", "lon": 4.1, "lat": 36.7}})
        h = get("/scenarios/CK-HOT/hotspots")
        uns = r["revision"]["unsupported_outputs"]
        return h["hotspots"][0]["hotspot_id"] == "H-CK" and uns, \
            f"stored ({h['data_classification']}); not propagated: {', '.join(uns[:2])}…"

    @check("06", "Operator return to base mid-flight (RTB checked by FINAL M8)")
    def _():
        mid = flying(steps=800)
        r = post(f"/missions/{mid}/return-to-base")
        succ = post(f"/missions/{r['successor_mission_id']}/run")
        parent = get(f"/missions/{mid}")["state"]
        return r["accepted"] and succ["state"] == "COMPLETED" and parent == "ABORTED", \
            f"{r['outcome']} at {r['battery_pct']:.1f}% → home with {succ['latest']['battery_pct']:.1f}%; parent {parent}"

    @check("06", "Before/after comparison and deterministic replay of a scenario")
    def _():
        d = get("/scenarios/CK-LIM/diff")
        rep = post("/scenarios/CK-LIM/replay")
        return rep["equivalent"] and d["summary"]["outputs_changed"] >= 1, \
            f"diff {d['before_revision_id']} → {d['after_revision_id']}: {d['summary']['outputs_changed']} output(s) changed; replay {rep['revisions']} revisions identical"


def write_md(path: Path):
    n_ok = sum(r["ok"] for r in ROWS)
    lines = ["# Drone functionality checklist (generated)", "",
             f"_Generated by `backend/scripts/drone_checklist.py` on {datetime.now():%Y-%m-%d %H:%M}. "
             f"Cleaned data: `{BUNDLE.relative_to(ROOT).as_posix()}` (baseline B, checked against the manifest of GitHub "
             f"branches `yanis` and `main`); cross-check copy `{other_copy().relative_to(ROOT).as_posix()}`; also `data/raw`, "
             f"`data/synthetic`, `data/external`. Simulation only._", "",
             f"**{n_ok} / {len(ROWS)} PASS**", "",
             "| # | Brief | Functionality | Result | Evidence |", "|---|---|---|---|---|"]
    for i, r in enumerate(ROWS, 1):
        ev = r["evidence"].replace("|", "/")
        lines.append(f"| {i} | {r['q']} | {r['title']} | {'PASS' if r['ok'] else '**FAIL**'} | {ev} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    global C
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Windows consoles default to cp1252
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "drone_checklist.md"))
    ap.add_argument("--bundle", default="clean",
                    help="clean (data/clean), derived (data/derived/m0_repro_b/clean), yanis (old nested path) or a path")
    args = ap.parse_args()
    global BUNDLE
    BUNDLE = BUNDLES.get(args.bundle, Path(args.bundle)).resolve()
    # serve the API from that snapshot; Baseline() refuses anything that is not baseline B
    app_state.load_baseline = lambda *a, **k: Baseline(BUNDLE)
    app_state.get_state.cache_clear()
    with TestClient(app) as client:
        C = client
        run_all()
    write_md(Path(args.out))
    n_ok = sum(r["ok"] for r in ROWS)
    print(f"\n{n_ok}/{len(ROWS)} PASS · report: {args.out}")
    return 0 if n_ok == len(ROWS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
