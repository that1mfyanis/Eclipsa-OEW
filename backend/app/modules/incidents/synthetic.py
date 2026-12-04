"""Deterministic generator of SYNTHETIC incident (survey-target) polygons.

These are test fixtures, not observations. No polygon here comes from a
satellite, a field survey or a footprint model. Every feature is labelled
``data_classification = "SYNTHETIC"`` and ``synthetic = true``.

Shapes are defined in metres in a local azimuthal-equidistant projection
centred on an anchor (a depot location read from the organizer asset file, or
a fixed coordinate), then projected to EPSG:4326 ``[lon, lat]``. Nothing is
random, so reruns are byte-identical.

The ``design_intent`` property states why a case exists (e.g. "far from both
depots"). It is a test intent, NOT a computed feasibility result.

Run from ``backend/``::

    python -m app.modules.incidents.synthetic --assets ../data/raw/geofences_and_uav_depots.json \
        --output ../data/synthetic/incident_polygons.geojson
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from pyproj import Transformer
import numpy as np
import shapely
from shapely.geometry import MultiPolygon, Polygon, mapping
from shapely.geometry.polygon import orient

from .validation import validate_feature_collection

GENERATOR_VERSION = "synthetic-incidents-0.1.0"
# Logical timestamp aligned with the selected M0 baseline (snapshot B) as_of.
# Follows the M0 convention of a logical, not wall-clock, build time so the
# fixture is byte-reproducible.
DEFAULT_AS_OF = "2026-12-01T23:00:00Z"
COORD_DECIMALS = 6  # ~0.1 m at this latitude


# ---------------------------------------------------------------- primitives (metres)
def rect(w, h, rot_deg=0.0, cx=0.0, cy=0.0):
    pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    return _place(pts, rot_deg, cx, cy)


def ellipse(a, b, n=64, rot_deg=0.0, cx=0.0, cy=0.0):
    pts = [(a * math.cos(2 * math.pi * i / n), b * math.sin(2 * math.pi * i / n)) for i in range(n)]
    return _place(pts, rot_deg, cx, cy)


def star(r_out, r_in, spikes, rot_deg=0.0, cx=0.0, cy=0.0):
    pts = []
    for i in range(2 * spikes):
        r = r_out if i % 2 == 0 else r_in
        t = math.pi * i / spikes
        pts.append((r * math.cos(t), r * math.sin(t)))
    return _place(pts, rot_deg, cx, cy)


def _place(pts, rot_deg, cx, cy):
    c, s = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in pts]


def poly(shell, holes=()):
    return Polygon(shell, list(holes))


# ---------------------------------------------------------------- cases
# (incident_id, test_case, anchor, (dx_m, dy_m), builder, description, design_intent)
def _cases():
    return [
        ("INC-SYN-001", "simple_rectangle", "DEPOT-TIZI", (8000, 0),
         lambda: poly(rect(2000, 1500)),
         "Axis-aligned 2.0 x 1.5 km rectangle.",
         "Baseline happy path close to DEPOT-TIZI."),
        ("INC-SYN-002", "rotated_rectangle", "DEPOT-TIZI", (6000, -7000),
         lambda: poly(rect(3000, 1000, rot_deg=35)),
         "3.0 x 1.0 km rectangle rotated 35 degrees.",
         "Exercises survey-orientation search (best angle is not 0/90)."),
        ("INC-SYN-003", "concave_l_shape", "DEPOT-TIZI", (14000, 5000),
         lambda: poly([(0, 0), (3000, 0), (3000, 1200), (1200, 1200), (1200, 3000), (0, 3000)]),
         "L-shaped concave polygon, 3 x 3 km bounding box with a 1.8 km notch.",
         "Survey lines must be clipped into several segments."),
        ("INC-SYN-004", "wind_elongated_ellipse", "DEPOT-TIZI", (-9000, -4000),
         lambda: poly(ellipse(2500, 900, n=64, rot_deg=60)),
         "64-vertex ellipse 5.0 x 1.8 km elongated along 60 degrees.",
         "Many-vertex smooth boundary typical of a wind-driven head fire shape."),
        ("INC-SYN-005", "polygon_with_hole", "DEPOT-TARF", (10000, -3000),
         lambda: poly(rect(3000, 2500), [rect(800, 600, cx=500, cy=300)]),
         "3.0 x 2.5 km rectangle with an off-centre 0.8 x 0.6 km interior hole.",
         "Hole (e.g. unburned island) must be excluded from target area."),
        ("INC-SYN-006", "multipolygon_two_components", "DEPOT-TARF", (-6000, -8000),
         lambda: MultiPolygon([poly(ellipse(900, 700, n=32, cx=-1700)),
                               poly(ellipse(600, 500, n=32, cx=1300, cy=400))]),
         "Main fire plus a spot fire about 1.5 km apart.",
         "Disconnected components need a transit leg between them."),
        ("INC-SYN-007", "large_partial_coverage", "DEPOT-TIZI", (18000, -10000),
         lambda: poly([(-4500, -1500), (-2000, -3000), (3000, -3000), (4500, 0),
                        (2500, 3000), (-3000, 2800)]),
         "Irregular hexagon about 9 x 6 km.",
         "Intended to exceed a single-sortie survey budget (partial coverage case)."),
        ("INC-SYN-008", "far_from_depots", "DEPOT-TIZI", (55000, -25000),
         lambda: poly(rect(2000, 2000, rot_deg=10)),
         "2 x 2 km square about 60 km from DEPOT-TIZI.",
         "Intended to be beyond a single-sortie round trip from both depots."),
        ("INC-SYN-009", "remote_ouarsenis", "FIXED:1.6000,36.1100", (0, 0),
         lambda: poly(ellipse(1800, 1200, n=40, rot_deg=-20)),
         "40-vertex ellipse overlapping the southern part of the Ouarsenis protected zone (GF-04).",
         "No depot nearby; expected no-candidate-depot case."),
        ("INC-SYN-010", "star_concave_many_vertices", "DEPOT-TARF", (5000, 9000),
         lambda: poly(star(1800, 900, spikes=12, rot_deg=7)),
         "24-vertex 12-spike star, radius 0.9-1.8 km.",
         "Highly concave boundary with many clipping events."),
        ("INC-SYN-011", "tiny_sub_swath", "DEPOT-TIZI", (4000, 3000),
         lambda: poly(rect(300, 250)),
         "300 x 250 m rectangle, narrower than one 450 m sensor swath.",
         "A single pass should cover it; coverage must not exceed 100%."),
        ("INC-SYN-012", "multipolygon_with_hole", "DEPOT-TARF", (14000, 6000),
         lambda: MultiPolygon([poly(rect(2500, 2000, cx=-1000), [rect(600, 500, cx=-1000)]),
                               poly([(1500, -800), (3000, -800), (2200, 900)])]),
         "Two components; the larger has an interior hole. Overlaps GF-03 El Kala.",
         "Combines MultiPolygon handling with hole exclusion."),
        ("INC-SYN-013", "overlaps_protected_zones", "FIXED:4.3600,36.7250", (0, 0),
         lambda: poly(rect(2500, 2000, rot_deg=-15)),
         "2.5 x 2.0 km polygon straddling GF-01 Yakouren and GF-02 Azazga.",
         "Incident geometry intersecting protected zones; must stay distinct from them."),
        ("INC-SYN-014", "thin_sliver", "DEPOT-TIZI", (-5000, 8000),
         lambda: poly(rect(4000, 200, rot_deg=80)),
         "4.0 km x 200 m sliver oriented 80 degrees.",
         "Narrow target; orientation choice strongly changes line count."),
        ("INC-SYN-015", "polygon_with_three_holes", "DEPOT-TIZI", (10000, 12000),
         lambda: poly(rect(3000, 3000), [rect(400, 400, cx=-800, cy=-800),
                                         ellipse(300, 200, n=24, cx=700, cy=-600),
                                         rect(500, 300, rot_deg=30, cx=0, cy=900)]),
         "3 x 3 km square with three interior holes.",
         "Multiple holes must all be excluded from target and coverage area."),
    ]


def _anchors(assets_path: Path) -> dict[str, tuple[float, float, str]]:
    data = json.loads(assets_path.read_text(encoding="utf-8-sig"))
    out = {}
    for d in data.get("uav_depots", []):
        # Depot lat/lon are explicit scalar fields in the organizer file (no swap).
        out[d["depot_id"]] = (float(d["lon"]), float(d["lat"]),
                              f"{assets_path.name}:uav_depots[{d['depot_id']}]")
    return out


def _resolve_anchor(name, anchors):
    if name.startswith("FIXED:"):
        lon, lat = (float(v) for v in name[6:].split(","))
        return lon, lat, "fixed coordinate chosen for the test case"
    if name not in anchors:
        raise ValueError(f"anchor {name} not found in asset file")
    return anchors[name]


def _round_geom(g):
    return shapely.transform(g, lambda c: np.round(c, COORD_DECIMALS))


def _project(g, transformer):
    return shapely.transform(g, lambda c: np.column_stack(transformer.transform(c[:, 0], c[:, 1])))


def build_feature_collection(assets_path: Path, as_of: str = DEFAULT_AS_OF) -> dict:
    anchors = _anchors(assets_path)
    features = []
    for fid, case, anchor, (dx, dy), build, desc, intent in _cases():
        lon0, lat0, anchor_src = _resolve_anchor(anchor, anchors)
        aeqd = f"+proj=aeqd +lat_0={lat0} +lon_0={lon0} +datum=WGS84 +units=m +no_defs"
        inv = Transformer.from_crs(aeqd, "EPSG:4326", always_xy=True)
        local = build()
        local = shapely.transform(local, lambda c: c + np.array([dx, dy], dtype=float))
        if local.geom_type == "Polygon":
            local = orient(local, 1.0)  # CCW exterior, CW holes (RFC 7946)
        else:
            local = MultiPolygon([orient(p, 1.0) for p in local.geoms])
        geo = _round_geom(_project(local, inv))
        features.append({
            "type": "Feature",
            "id": fid,
            "geometry": mapping(geo),
            "properties": {
                "incident_id": fid,
                "test_case": case,
                "description": desc,
                "design_intent": intent,
                "design_intent_is_not_a_feasibility_result": True,
                "anchor": anchor,
                "anchor_offset_m": {"east": dx, "north": dy},
                "anchor_source": anchor_src,
                "data_classification": "SYNTHETIC",
                "synthetic": True,
                "scenario_id": "baseline",
                "revision": 0,
                "as_of": as_of,
                "generated_at": as_of,
                "model_version": GENERATOR_VERSION,
                "provenance": {
                    "generator": "app.modules.incidents.synthetic",
                    "generator_version": GENERATOR_VERSION,
                    "method": "deterministic metric shape in local AEQD projected to EPSG:4326",
                    "source_assets_file": assets_path.name,
                },
                "quality_flags": ["SYNTHETIC_FIXTURE_NOT_OBSERVED"],
            },
        })
    return {
        "type": "FeatureCollection",
        "name": "oew_synthetic_incident_polygons",
        "metadata": {
            "data_classification": "SYNTHETIC",
            "description": "Synthetic incident survey-target polygons for M8-M11 testing. "
                           "Not observations, not burned-area or perimeter products.",
            "crs": "EPSG:4326",
            "coordinate_order": "[longitude, latitude]",
            "generator_version": GENERATOR_VERSION,
            "as_of": as_of,
            "feature_count": len(features),
        },
        "features": features,
    }


def dumps(obj) -> str:
    return json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv=None):
    backend = Path(__file__).resolve().parents[3]
    root = backend.parent
    ap = argparse.ArgumentParser(description="Generate synthetic incident polygons (SYNTHETIC test fixtures)")
    ap.add_argument("--assets", type=Path, default=root / "data/raw/geofences_and_uav_depots.json")
    ap.add_argument("--output", type=Path, default=root / "data/synthetic/incident_polygons.geojson")
    ap.add_argument("--report", type=Path, default=None,
                    help="validation report path (default: <output stem>_validation.json)")
    ap.add_argument("--as-of", default=DEFAULT_AS_OF)
    args = ap.parse_args(argv)

    fc = build_feature_collection(args.assets, args.as_of)
    text = dumps(fc)
    report = validate_feature_collection(json.loads(text))
    report["input"] = {"file": args.output.name,
                       "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
    report_path = args.report or args.output.with_name(args.output.stem + "_validation.json")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8", newline="\n")
    report_path.write_text(dumps(report), encoding="utf-8", newline="\n")
    print(json.dumps(report["summary"]), report["status"])
    return 0 if report["status"] == "VALID" else 1


if __name__ == "__main__":
    raise SystemExit(main())
