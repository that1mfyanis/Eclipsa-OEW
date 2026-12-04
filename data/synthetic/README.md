# Synthetic incident polygons (SYNTHETIC test fixtures)

`incident_polygons.geojson` holds 15 **synthetic** incident survey-target polygons for testing M8 (feasibility), M9 (coverage), M10 (simulation) and M11 (scenarios). They are not observations, burned-area products or fire perimeters, and they are not protected zones.

No real incident polygon was supplied. The user asked for this sample on 2026-12-04.

- **Format:** GeoJSON FeatureCollection, EPSG:4326, `[longitude, latitude]`. Exteriors run counterclockwise and holes clockwise (RFC 7946).
- **Generator:** `backend/app/modules/incidents/synthetic.py` (version `synthetic-incidents-0.1.0`). It is deterministic, with no randomness, and reruns produce byte-identical output.
- **Anchors:** each case is an offset in metres from a depot in `data/raw/geofences_and_uav_depots.json`, or from a fixed coordinate. Shapes are built in a local azimuthal equidistant projection.
- **Labels:** every feature has `data_classification = "SYNTHETIC"`, `synthetic = true` and the quality flag `SYNTHETIC_FIXTURE_NOT_OBSERVED`.
- **`design_intent`:** describes why a test case exists. It is **not** a feasibility result. M8 and M9 compute feasibility.
- **Validation:** `incident_polygons_validation.json` is the Stage 2 report produced by `app.modules.incidents.validation`. All 15 features are valid, and nothing was repaired.

## Cases

Distances run from the polygon centroid to the depot (WGS84 geodesic). Zone overlaps are computed against the organizer geofences after the lat/lon swap.

| ID | Case | Area (km²) | Nearest depot (km) | Overlaps zone |
|---|---|---:|---|---|
| INC-SYN-001 | simple rectangle | 3.00 | TIZI 8.0 | – |
| INC-SYN-002 | rotated rectangle (35°) | 3.00 | TIZI 9.2 | – |
| INC-SYN-003 | concave L shape | 5.76 | TIZI 16.4 | – |
| INC-SYN-004 | wind-elongated ellipse (64 vertices) | 7.06 | TIZI 9.8 | – |
| INC-SYN-005 | polygon with hole | 7.02 | TARF 10.4 | – |
| INC-SYN-006 | MultiPolygon, 2 components | 2.90 | TARF 10.4 | – |
| INC-SYN-007 | large, intended partial coverage | 42.80 | TIZI 20.7 | – |
| INC-SYN-008 | far from depots | 4.00 | TIZI 60.4 | – |
| INC-SYN-009 | remote (Ouarsenis) | 6.76 | TIZI 229.3 | GF-04 |
| INC-SYN-010 | 12-spike concave star | 5.03 | TARF 10.3 | – |
| INC-SYN-011 | tiny, narrower than one swath | 0.075 | TIZI 5.0 | – |
| INC-SYN-012 | MultiPolygon with hole | 5.98 | TARF 14.9 | GF-03 |
| INC-SYN-013 | straddles protected zones | 5.00 | TIZI 28.1 | GF-01, GF-02 |
| INC-SYN-014 | thin sliver, 4 km × 200 m | 0.80 | TIZI 9.4 | – |
| INC-SYN-015 | three interior holes | 8.50 | TIZI 15.6 | – |

## Regenerate and test

Run from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m app.modules.incidents.synthetic
.\.venv\Scripts\python.exe -m pytest -q tests/test_incident_polygons.py
```
