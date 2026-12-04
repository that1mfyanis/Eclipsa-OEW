# Real API P2/P3 integration test

This opt-in test calls three real interfaces end to end:

1. NASA FIRMS Area API for recent Algeria VIIRS S-NPP detections and real FRP measurements.
2. Open-Meteo current weather for a nine-point spatial field.
3. Open-Meteo Elevation API for a 3×3 Copernicus DEM stencil.

It then exercises the local REST API for incident creation, three propagation scenarios, protected-zone intersection, ETI, `NEW`, `ZONE_THREATENED`, real-FRP `ESCALATED`, repeat suppression, acknowledgement, and metrics.

## Prerequisites

Request a free NASA FIRMS map key from <https://firms.modaps.eosdis.nasa.gov/api/area/>. Do not commit it.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
```

The test requires outbound HTTPS access to `firms.modaps.eosdis.nasa.gov` and `api.open-meteo.com`.

## Run

```bash
RUN_REAL_API_TESTS=1 \
FIRMS_MAP_KEY='your-private-map-key' \
.venv/bin/pytest tests/integration/test_real_p2_p3.py -m real_api -s -v
```

Expected result:

```text
1 passed
```

If recent FIRMS data contains no pair of detections within 15 km and 24 hours where FRP rises by at least 50%, the test reports `SKIPPED` instead of inventing an escalation. Upstream timeouts or quota/authentication failures are real integration failures and should not be replaced with fabricated weather or fire data.

The 300 m initial footprint and 1 km safety zone are explicitly test geometries around a real thermal point. They are not verified burned areas or real protected-zone boundaries. The test's notification adapter remains local and reports `SIMULATED`; it does not deliver an external emergency notification.

