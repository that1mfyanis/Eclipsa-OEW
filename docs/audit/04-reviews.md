# Audit section 4: functionality reviews

_Started 2026-12-05 on HEAD `3b5c47d8`. One functionality at a time, in the order of the prompt's §12: requirements → backend → API → frontend → matrix → gaps → root cause → fix → tests → website check → status. Each review lists the files it changed; nothing is committed. Field ids (A.1 …) are the rows of [03-traceability-matrix.md](03-traceability-matrix.md); functionality ids (A1 …) are the rows of [02-functionality-inventory.md](02-functionality-inventory.md)._

## A. M0: data ingestion and preparation

### Requirements (prompt §5 A)

- **Review:** FIRMS detections, EONET events, weather, terrain, the area of interest, coordinate systems, timestamp normalisation, validation, duplicates, quality reports, missing data, quarantined records, provenance and dataset update times.
- **The website shows:** source, last update, detection times, coordinates, data quality, confidence or quality indicators, missing or stale data and processing status.
- **Display rule:** relevant information with access to details, and no raw dumps.

### What the backend holds

Baseline B is in `data/clean`. It was read for this review and not changed.

| Item | What M0 stored |
|---|---|
| Snapshot | Schema `m0.1`, scenario `baseline`, revision 0. `as_of` 2026-12-01T23:00Z is M0's logical clock: the last accepted dataset timestamp, not the time of a run. `time_range` runs from 2026-11-26T23:00Z to 2026-12-01T23:00Z. The manifest lists 20 artifacts with their SHA-256 hashes. |
| Sources | The 4 organizer files, each with its SHA-256. The area of interest is a review rectangle W −9, S 18, E 12, N 38, not an administrative boundary. |
| FIRMS detections | 15,205 raw rows give 15,000 accepted, 200 duplicates (quarantined with the row kept first) and 5 rejected rows (invalid coordinates or timestamp, quarantined with reasons). `acquired_at` runs from 2026-11-26 23:07:30Z to 2026-11-30 23:59:56Z. Unknown values stay null (details below the table). Every row has `synthetic=false` and a provenance row number. |
| EONET events | 5,000 events with one geometry each (Point or Polygon), in 4 categories: wildfires 1,288, floods 1,275, severe storms 1,225, dust and haze 1,212. `sources` is null on all 5,000, and the titles read "… Event Sector n". Within ±0.1° of Tizi Ouzou there is 1 event (a flood); the map's box holds 7. |
| Weather | 6,000 rows give 5,773, with 227 duplicate grid–time keys. Gust and fuel class are empty in every row. |
| Zones | 4 organizer geofences: GF-01 Yakouren (CRITICAL), GF-02 Azazga (CRITICAL), GF-03 El Kala (HIGH), GF-04 Ouarsenis (HIGH). |
| Conventions | EPSG:4326. Zone vertices were swapped once; EONET is lon,lat. Naive times are UTC and integer epochs are Unix seconds; raw values are kept unchanged. |
| Quality report | Per collection: counts, null counts, flags, duplicate reasons, raw field issues and time ranges. |

**Unknown detection values that stay null:**
- FRP is null on 235 rows: 111 missing, 124 negative.
- Scan and track are null on all 15,000 rows.
- Confidence level is null on 4,157 rows, where it is unknown or does not match the sensor.
- Satellite is null on 1,008 rows.
- 804 rows lie outside the review rectangle; they are kept and flagged.

Before this review, the drone API read only depots, weather and zones from B, and `GET /health` returned the manifest hash and `as_of`. No service served the detections, the EONET events, the quality report or the quarantine.

### What the website showed before the fix

- **Map layer 5:** 5 constant points `FIRMS-01` … `FIRMS-05` (`DEFAULT_HOTSPOTS`), with invented FRP values and times. They were drawn even when the drone API was offline.
- **Intel "Détections Satellites":** 6 rows of `MOCK_SATELLITE_DETECTIONS`, showing only satellite and FRP.
  - The ids look like FIRMS ids, and the rows are dated 2026-12-04, after the end of the dataset.
  - The mock file sets `isSimulated: true` on them, but the screen never showed it.
- **Source and status:** the health body was discarded. The screen showed no source, update time, quality or processing status.

### Gaps and real causes

| Field | Real cause | Done in this review |
|---|---|---|
| A.1 Detection coordinates and time | API: no endpoint | Fixed: API, map and Intel panel |
| A.2 FRP, confidence, satellite, sensor | API | Fixed on the map and in the Intel panel. The incident panel's "FRP (MW)" chart still shows the constant `frpSeries`; it moves to B (see "Left open") |
| A.3 Quality, duplicates, quarantine | API | Fixed in the API. The Intel panel shows the counts and the map shows each detection's flags. The full report and the quarantine records are available through the API only, under the prompt's "no raw dumps" rule |
| A.4 Source, last update, processing status | Mapping: the health body was discarded | Fixed through the new status endpoint; health stays the online check |
| A.5 Missing or stale weather | Mapping | Moved to C: which weather the P4 decision uses is the open decision C.6 |
| A.6 EONET events | API | API fixed. Not shown yet: the map layer belongs to section 7, and only 7 events lie in the map's box |
| A.7 Weather values | Fetching | Moved to C, for the same C.6 decision |
| A.8 Protected zones | Fetching | Moved to B (explained below) |
| A.9 Coordinate order | — | Complete. Rechecked: the tooltips show the latitude and longitude of the GeoJSON lon/lat |

**Why A.8 moves to B.** The cockpit's zones reuse the organizer ids and names with different shapes, and they mark GF-01 as not critical where the organizer data says CRITICAL. The same zone list drives the place alerts that the browser makes itself (inventory B2). Swapping in the real geometry alone would make the browser report a new "sent" alert for GF-01. It is fixed together with the place alerts in B.

### Changes

**Backend (drone API)**
- **`backend/app/modules/baseline/loader.py`** gains read-only access, cached once per process, to:
  - the detections (newest first) and each detection by id;
  - the EONET events with their geometries;
  - the quality report;
  - the quarantine records and counts;
  - a hash check of every artifact against the manifest.
- **`backend/app/api/baseline.py`** (new, registered in `backend/app/main.py`) adds 6 GET endpoints under `/api/v1/baseline`. Values are served as M0 stored them: unknown stays null.
  - `""` returns status, source, `as_of`, counts, quarantine counts, flags and assumptions.
  - `/quality` returns the stored report.
  - `/quarantine/{collection}?kind=` returns duplicate or rejected records.
  - `/detections` takes `bbox`, `start`, `end`, `limit` ≤ 1000 and `offset`; newest first. `total` counts every match, and `time_range` covers all matches, not only the page.
  - `/detections/{id}` returns one detection with its `raw` source row.
  - `/events` takes `bbox`, `category`, `start` and `end`.
  - Errors use the existing envelope: `INVALID_BBOX`, `INVALID_TIME_RANGE`, `DETECTION_NOT_FOUND`, `UNKNOWN_COLLECTION`.
- **`docs/api/openapi.json` and `docs/api/endpoints.md`** were regenerated with `backend/scripts/export_openapi.py`. Before regenerating I checked that the only difference from the committed spec was the 6 new routes; the diff only adds lines.
- **`backend/tests/test_baseline_api.py`** is new, with 19 tests.

**Frontend (cockpit)**
- **`services/droneApi.ts`:**
  - the `BaselineStatus`, `BaselineDetection` and `BaselineDetectionPage` types;
  - `baselineStatus()` and `listBaselineDetections()`;
  - readable labels for the 8 detection quality flags.
- **`components/cockpit/OewCockpit.tsx`:**
  - `DEFAULT_HOTSPOTS` is removed. The map shows the 300 newest M0 detections in a box around the default view (W 3.86, S 36.465, E 4.56, N 36.965).
  - Hotspots injected by the operator are kept apart and labelled synthetic.
  - When the API is unavailable, no detection is drawn.
- **`components/cockpit/CockpitMapCanvas.tsx`:**
  - A hotspot now carries an unknown FRP (null), confidence, satellite, quality flags and source, and its tooltip shows them.
  - Unknown FRP is drawn grey.
  - The markers are memoized, so the clock and telemetry ticks don't rebuild them.
  - The legend reads "Points chauds · 300 plus récentes sur 4203 (base M0)", or "indisponibles", and adds an "FRP inconnue" key.
- **`components/cockpit/CockpitIntelDesktop.tsx`:** the detection card fetches the 6 newest M0 detections within ±0.1° of the active place.
  - Header: source, scenario, revision, integrity check, `as_of` and processing counts.
  - Each row: UTC time, FRP or "FRP inconnue", satellite, confidence or "inconnue", coordinates and flags.
  - Footer: the total in the box, and how many hours the newest detection is older than `as_of`.
  - Loading, error, offline and empty states.
  - `MOCK_SATELLITE_DETECTIONS` is no longer used by the live site. The unmounted `services/api.ts` still imports it.
- **`lib/i18n.ts`:** 3 legend strings in fr, ar and en.

### Tests (run)

- **New:** `backend/tests/test_baseline_api.py`, 19 passed. They cover:
  - status against the manifest;
  - newest-first order;
  - bbox and time filters against the stored rows, and naive times read as UTC;
  - paging;
  - unknown FRP and confidence staying null;
  - the detail view's raw row;
  - invalid bbox and reversed time range;
  - quarantine reasons;
  - EONET geometry and categories;
  - the quality report;
  - nothing written to `data/clean`;
  - a changed or missing artifact being reported.
- **Drone suite:** `2 failed, 373 passed, 1 warning in 52.51s`, against `2 failed, 354 passed` before. The 2 failures are the known no-frontend guards (the ThermoSense notebook files, `TODO.md` §10).
  - The first run after adding the routes gave `3 failed, 372 passed`.
  - The extra failure was `test_openapi_documents_every_route`, because the committed OpenAPI file was out of date. Regenerating it fixed the failure.
- **Frontend:** `tsc --noEmit` and `npm run lint` both exit 0. The frontend has no test framework (`TODO.md` §10).

### Website check (run, in the app's browser)

**Setup:** the drone API was restarted with the new code; the cockpit was opened at `/cockpit`. All three new calls returned 200: `GET /api/v1/baseline`, the map's detections (300) and the place's detections (6).

**Map:**
- 300 markers: 243 orange, 49 yellow and 8 grey. The API page has the same 8 unknown-FRP rows.
- Known-FRP tooltip: `FIRMS-KAB-02757 · FRP : 135.8 MW • 2026-11-30 17:54 UTC · Confiance : nominal • VIIRS_NOAA20 · 36.6789°N, 4.2854°E · firms_thermal_detections_15000.csv • ligne 4493 • base M0`.
- Unknown-FRP tooltip: `FIRMS-KAB-02077 · FRP : inconnue • 2026-11-30 23:07 UTC · Confiance : inconnue • VIIRS_SNPP · … · Qualité : confiance incompatible avec le capteur • FRP absente`.
- Legend: "Points chauds · 300 plus récentes sur 4203 (base M0)".

**Intel card:**
- Header: "FIRMS • jeu organisateur • base M0 : scénario baseline, révision 0, empreintes vérifiées • données au 2026-12-01 23:00 UTC".
- Counts: "15 000 retenues • 200 doublons écartés • 5 rejetées".
- 6 rows.
- Footer: "6 plus récentes sur 2 352 à ±0,1° (≈ 11 km) • dernière détection 23 h avant l'heure de la base".

**Drone API stopped:**
- No detection marker is drawn.
- Legend: "Points chauds · indisponibles".
- Intel card: "Source : base M0 non disponible" and "API drone hors ligne : détections indisponibles".
- The API was restarted afterwards, and the 300 markers came back.

**Not checked live:** the synthetic-hotspot injection. No control opens its window; see the leads below.

### Status after the review

| Functionality | Before | After |
|---|---|---|
| A1 Canonical organizer bundle (provenance, quality, quarantine, manifest) | `API_MISSING` | `FRONTEND_DISPLAY_MISSING`. Everything is served, and the website shows source, update time, integrity, counts and per-detection flags. The full report and the quarantine records are available through the API only, so the website does not yet give access to detailed records |
| A3 FIRMS detections | `API_MISSING` | `IMPLEMENTED_AND_INTEGRATED` in its two expected places, map layer 5 and the Intel detection list. The incident panel's FRP chart is tracked under B |
| A4 EONET events | `API_MISSING` | `IMPLEMENTED_BUT_NOT_INTEGRATED`: API done, map layer pending (section 7) |
| A5 Weather grid | `IMPLEMENTED_BUT_NOT_INTEGRATED` | Unchanged; moved to C (decision C.6) |
| A6 Protected zones | `IMPLEMENTED_BUT_NOT_INTEGRATED` | Unchanged; moved to B |
| A2 P2/P3 raw-file validation, A7 depot profiles | — | Not changed by this review |

### Left open, with where it goes

- **The incident panel's "FRP (MW)" chart (`frpSeries`, `OewCockpit.tsx:1521-1527`) and its "Preuves : FIRMS + EONET" label are constants.** Both describe the selected incident, and that incident is itself a constant: nothing produces incidents (matrix B.1). They go to B. The hotspot injection also writes into the chart, but no control opens that window.
- **The full quality report and quarantine records are not shown,** only counts and per-detection flags. Whether a details view is needed is a section 6 question.

### Found during the review (leads for later sections)

- **No M0 detection falls inside the cockpit's constant fire outline (D.1).**
  - The outline `DEFAULT_OBSERVED_PERIMETER` spans 36.705–36.721°N and 4.140–4.166°E (`OewCockpit.tsx:73-80`). Not one of the 15,000 detections lies in its bounding box.
  - The 300 newest detections in the map box centre on 36.72°N, 4.30°E, near Azazga. The screen now shows the real detections east of the "Empreinte estimée" outline.
- **No control opens the hotspot, wind or scenario-diff windows.**
  - The only `setActiveModal` calls are `"depot"` (`OewCockpit.tsx:1283`) and `null` (`:1879`), so 3 of the 4 `ActiveCockpitModal` windows are unreachable.
  - Matrix rows E.1–E.9 should be re-read with this in mind (section E).
- **The Intel place cards build `extraNote` and `areaLabel` but never render them** (`CockpitIntelDesktop.tsx`).

## B. P3: incident alerting

### Requirements (prompt §5 B)

- **Review:** new incident alerts, escalation, newly threatened zones, stable incident ids, severity, FRP or footprint changes, geometric intersections, deduplication, suppressed alerts, history, acknowledgement and the audit trail.
- **The website shows:** new and escalated incidents, threatened zones, alert type, severity, creation time, last update, acknowledgement, history and suppression where relevant.
- **Rule:** an unchanged repeated alert never appears as a new incident, and an escalation or a newly threatened zone is never lost to deduplication.
- **Also taken from A:** the protected zones (A.8), the incident panel's FRP chart and its "Preuves" line (A.2).

**Choices made for this review.** The user left three choices to me ("chosse what u find suatable", "u choose", "u chose read the cdc"). Each follows the CDC (`OWE.md`) and `PROJECT_CONTEXT.md` M7:
1. **Where incidents come from:** the P1 ThermoSense operational footprints, labelled as estimated footprints, not verified perimeters.
2. **What makes a zone threatened:** a P2 spread run on the organizer weather, then P2's threat assessment. A zone is threatened when any scenario reaches it within 6 h; a footprint that already overlaps it gives ETI 0.
3. **What the cockpit shows:** P3's alerts only. M7 says "Dashboard alerts only initially; simulated alerts never sent to real emergency channels", so the alerts the browser made up itself are removed.

### What the backend holds

- **The alert engine** (`p2p3/alerts.py`, described in `docs/P2-P3-ALERT-ENGINE.md`) compares each incident snapshot with the previous one:
  - It produces NEW, ESCALATED and ZONE_THREATENED.
  - Dedup key: `incident | type | zone | severity`. Cooldown: 1,800 s. A repeat inside the cooldown writes a `suppressions` row and sends no notification.
  - A higher severity creates a new record, inhibits the lower one and bypasses the cooldown.
  - Every transition goes to `alert_events`. Acknowledgement, resolution and reopening are recorded there.
  - Notifications are logged as `SIMULATED`; nothing is sent.
  - The existing module tests cover this (`test_alerts`, `test_alert_metrics_exact`, `test_persistence`, inventory B2 to B4).
- **Before the fix, P3 held no incident.** Nothing created incidents from detections or from P1, so the alert, spread and threat endpoints all returned empty lists (matrix B.1 to B.6, section 3's main finding).
- **Suppressions were only counted.** The API gave a global count (`total_suppressed_repetitions`) and nothing per alert (B.7).
- **P1 input.** `operational_fire_footprints.geojson` (ThermoSense, committed under `data/ml/recovery/…/footprints/`) holds 3 footprints, all `VEGETATION_FIRE_CANDIDATE`. Each has an observation window, the number of observations and an alpha-shape area. The clustered detections of each footprint are in `clustered_detections.parquet`.

### What the website showed before the fix

- **Place alerts made in the browser** (inventory B2, `OewCockpit.tsx:773-909` at HEAD):
  - When its own threat estimate on the constant perimeter crossed a level, the browser showed "Alerte automatique envoyée → zone".
  - It added an AUTO entry to a "signal history" in local time. "Signaler encore" buttons added RELANCE entries.
  - Each time it posted to `/backend/api/v1/threats/INC-SYN-001/assess`. That incident does not exist in P3, so the call could only fail. The screen still said the alert was sent.
- **Zones:** `DEFAULT_ZONES` had only GF-01 and GF-02. They used the organizer ids and names with other shapes, and marked GF-01 as not critical (the organizer says CRITICAL).
- **Threats:** "CRITIQUE / MENACÉE / SURVEILLÉE" and the ETI came from the browser spread model (`lib/fireSpreadModel.ts`) on the constant perimeter. Nothing said so.
- **Incident panel:** the "FRP (MW)" chart drew the constant `frpSeries` (36 → 84 MW, 12h–15h). "Preuves" always read "FIRMS + EONET".
- **Not shown at all:** P3 alerts, severity, score, acknowledgement, history and suppression. The client functions existed only in the unmounted `services/api.ts`.

### Gaps and real causes

| Field | Real cause | Done in this review |
|---|---|---|
| B.1 New and escalated incidents | Backend: no producer | Fixed: P1 footprints are imported into P3, and the Intel panel lists the alerts. The incident selector stays a constant (D) |
| B.2 Threatened zones | Backend, then fetching | Fixed: P2 spread and threats feed P3. The map, the zones card and the alerts show them |
| B.3 Type, severity, score, explanation | Fetching | Fixed: shown per alert, with the score's parts and P3's explanation |
| B.4 Creation, last update | Fetching (the browser used local time) | Fixed: created, notified and observed times, all UTC |
| B.5 Acknowledgement | Fetching | Fixed: an "Acquitter" button calls P3 and the card shows who and when |
| B.6 History and audit | Fetching | Fixed: "Détails" loads `/alerts/{id}/history` |
| B.7 Suppression | API: only a global count | Fixed: each alert carries `suppressed_repetitions` and `last_suppressed_at` |
| A.8 Protected zones | Fetching | Fixed: P2/P3's organizer zones, all 4 with their organizer criticality, or the drone API's M0 copy when P2/P3 is down |
| A.2 FRP chart, "Preuves" | Constants | Fixed: M0 detections and EONET events for the displayed perimeter |

### Changes

**Backend (P2/P3)**
- **`p2p3/incident_import.py` (new)** imports the P1 operational footprints. For each `VEGETATION_FIRE_CANDIDATE`:
  1. **Incident.** It creates a P3 incident: provenance OBSERVED, observed at the end of the window. The source line names the file and its revision and says "estimated from FIRMS detections, not a verified burn perimeter".
  2. **Weather.** It takes the nearest `data/clean/weather.parquet` grid point within 75 km. From that point it takes the latest record that is not after the end of the observation and is at most 3 h old (the drone API uses the same limits). The record is classified SYNTHETIC, as P2's own loader does for this grid.
  3. **Spread and threats.** It runs a P2 spread simulation with the grid's dryness, then P2's threat assessment. A zone counts when it has an IMPACT in any scenario, and the incident's ETI is the earliest one.
  4. **Without usable weather,** only footprints that already overlap a zone count (ETI 0), and the snapshot keeps the reason.
  5. **Snapshot.** It gives P3 one snapshot:
     - footprint area, wind speed, ETI and threatened zones;
     - measurements: the footprint file with its hash and `verified_perimeter: false`, the chosen weather record (grid, distance, age, wind, dryness), the spread run id, the threat rule, and the window's FRP statistics.
     - `frp_mw` stays null, because no incident FRP aggregate is specified.
  6. **Idempotent.** An incident that already has a snapshot, or that came from another source, is left alone. An incident left without a snapshot by an interrupted import is completed.
- **`p2p3/cli.py`:**
  - `p2p3 serve` runs the import in a background thread after the geofence import. The first start takes about 75 s for the 3 spread runs. The API answers meanwhile.
  - New `p2p3 import-incidents` command (`--footprints`, `--weather`, `--detections`) prints the counts as JSON.
- **`p2p3/alerts.py`:** alert list and detail add `suppressed_repetitions` and `last_suppressed_at`. Fields were only added; nothing was renamed.
- **`tests/test_incident_import.py`** is new, with 6 tests.
- **`docs/P2-P3-API-REFERENCE.md`** documents the 2 alert fields, the import and the command.
- The incidents live in P2/P3's own database, `var/p2p3.sqlite3`, which git ignores. Nothing in `data/` was written.

**Frontend (cockpit)**
- **`services/p3Api.ts` (new):**
  - P3 types and calls: alerts, metrics, history, acknowledge, zones, incidents and latest threats.
  - French labels for type, severity, event, scenario and category.
  - Zone status helpers that pick each zone's earliest P2 impact, the same rule P3 uses.
- **`components/cockpit/OewCockpit.tsx`:**
  - Every 30 s it reads zones, incidents, alerts, metrics and each incident's threats together.
  - A toast announces only alerts that appear after the first read.
  - When P2/P3 is down, the previous lists stay and the zones come from the drone API (`GET /api/v1/geofences`).
  - Acknowledgement calls P3 as "Opérateur cockpit"; the cockpit has no login.
  - The place-alert code, the auto toasts, the resend buttons and the `INC-SYN-001/assess` posts are removed.
  - The "Menaces" table now uses the organizer zones and says what it is: "Estimation navigateur sur le périmètre constant (non observé). Menaces P2/P3 : panneau Intel."
  - The FRP chart draws the M0 detections inside the displayed perimeter, one point per detection, or says there are none. "Preuves" counts those detections and the EONET events in the perimeter's box, or says they are unavailable.
- **`components/cockpit/CockpitIntelDesktop.tsx`:**
  - The place-notification card is replaced by **Zones protégées**: every organizer zone with its criticality and P2/P3 status ("Menacée • ETI … (scénario …) • incident", "Pas d'impact prévu sur 6 h (P2)" or "Non évaluée par P2"), plus whether a P3 alert is active.
  - The signal history is replaced by **Alertes P3**:
    - metrics, then one card per alert: type and zone, severity, incident, score, created, notified and observed times, suppressed repeats;
    - "Acquitter", or who acknowledged and when;
    - **Détails:** the score's parts, P3's explanation, the footprint and weather lines, and the history.
    - The card says notifications are logged as simulated and nothing is sent.
  - Loading, offline and empty states.
- **`components/cockpit/CockpitMapCanvas.tsx`:**
  - The zone strip "Notifié / Signaler" is removed.
  - Zone tooltips show the organizer criticality and the P2/P3 status, with the browser estimate below, labelled "Estimation navigateur (périmètre constant, non observé)".
  - A new layer draws the P3 incident footprints, dashed orange, with id, state, "Emprise estimée (P1), pas un périmètre vérifié", last observation, area and active alerts.
- **`lib/i18n.ts`:** the legend gains "Emprises estimées P1 (P3, non vérifiées)". The constant perimeter is relabelled "Périmètre KAB-0412 (constant, non observé)" in fr, ar and en.
- **`lib/utils.ts`:** `pointInRing`.
- **`services/droneApi.ts`:** `listGeofences` and `listBaselineEvents`.

### Tests (run)

- **New:** `tests/test_incident_import.py`, 6 passed:
  - fire candidates become incidents with a spread run, threats and alerts, and the weather pick skips stale, future and farther records;
  - with no weather within 75 km, only overlaps count and the reason is kept;
  - a second import changes nothing;
  - an interrupted import is completed, and an operator's incident with the same id is left alone;
  - each alert reports its suppressed repeats through the API;
  - the committed footprints overlap the organizer zones: CLUSTER-0001 → GF-01, GF-02; CLUSTER-0007 → GF-03; CLUSTER-0008 → none.
- **Root suite:** `40 passed, 1 skipped, 1 warning, 7 errors in 28.24s`. The 7 errors are the ThermoSense test files that fail to collect, as before this review.
- **Drone suite:** `2 failed, 373 passed, 1 warning in 54.92s`, the same as after A. The 2 failures are the known no-frontend guards.
- **Frontend:** `tsc --noEmit` and `npm run lint` both exit 0.

### Website check (run, in the app's browser)

**P2/P3 restarted with the new code.** The background import logged the 3 incidents. P3 then held 7 alerts, the same as the dry run:

| Incident | Footprint | Weather used | Alerts (score) |
|---|---|---|---|
| CLUSTER-0001 | 4,631 ha, 2 parts | WIND-45 at 22.6 km, 38 km/h | NEW, ZONE_THREATENED GF-01 and GF-02, ETI 0 (40: ETI 30 + criticality 10, VIGILANCE) |
| CLUSTER-0007 | 3,402 ha | WIND-49 at 45.7 km, 46.7 km/h | NEW, ZONE_THREATENED GF-03, ETI 0 (41.67, VIGILANCE) |
| CLUSTER-0008 | 2,763 ha | WIND-42 at 63.0 km, 26.3 km/h | NEW, ZONE_THREATENED GF-04, pessimistic ETI 4 h 40 (13.33, INFO) |

All weather records are from 2026-11-30 23:00 UTC, under 1 h before the end of the observations.

**`/cockpit`:** every P3 call returned 200 and the console showed no errors.
- **Map:** 4 dashed footprint shapes (3 incidents, one in 2 parts). Tooltip: "CLUSTER-0001 • état P3 : ZONE_THREATENED | Emprise estimée (P1), pas un périmètre vérifié | Dernière observation : 2026-11-30 23:59 UTC | 4 631 ha • 3 alerte(s) P3 active(s)".
- **Zone tooltips:** all 4 zones, for example "Azazga Hospital & Municipality | CRITIQUE | P2/P3 : Menacée • ETI 0 min (l'emprise la recoupe déjà) • CLUSTER-0001", then the labelled browser estimate.
- **Zones protégées card:** the 4 zones with their criticality and status, each with "Alerte P3 active".
- **Alertes P3 card:** "7 générées • 0 répétitions supprimées • 0 acquittées • 0 critiques non résolues", then the 7 alerts.
  - The plurals were wrong for 0 and 1 ("1 acquittées"). I fixed them after this check, and the page now reads "0 répétition supprimée • 1 acquittée".
  - **Détails of the CLUSTER-0008 NEW alert:** "Indice P3 : ETI 6.67 + criticité de la zone 6.67 = 13.33", P3's explanation, the footprint line, the weather line and "Créée".
- **Acknowledgement:** "Acquitter" on that alert showed the toast "Alerte acquittée dans P3". The metrics went to 1 acknowledged alert, the card read "Acquittée par Opérateur cockpit • 2026-12-05 02:20 UTC", and the history gained "Acquittée". This acknowledgement stays in the local P3 store.
- **Incident panel:** "Preuves : 0 détection(s) FIRMS • 0 événement(s) EONET" and "Aucune détection M0 dans ce périmètre". Both are true for the constant perimeter (see A's leads). The Menaces table shows the organizer GF-02 and GF-01 with their label line.

**P2/P3 stopped, page reloaded:**
- Both cards read "P2/P3 hors ligne : … indisponibles". No footprint is drawn.
- The 4 zones come from the drone API's M0 copy, each with "Menace P2/P3 : non disponible".

**P2/P3 restarted:**
- The import logged "0 imported, 3 already in P3". The 7 alerts and the acknowledgement were still there.
- The open page recovered on its next read without a reload. No toast fired, because the alerts were not new.

**Not checked live:** the toast for a genuinely new alert, and ESCALATED alerts. Making one would mean injecting a synthetic change into the P3 store (`/testing/incidents/{id}/inject`). The engine's escalation and suppression are covered by the existing module tests.

### Status after the review

| Functionality | Before | After |
|---|---|---|
| B1 Incident records and footprints | `IMPLEMENTED_BUT_NOT_INTEGRATED`, `DATA_MISSING` | `IMPLEMENTED_AND_INTEGRATED` for P1 incidents: map footprints, zones and alerts. The incident selector and the incident panel still describe the constant KAB-0412 (D) |
| B2 Alert generation | `IMPLEMENTED_BUT_NOT_INTEGRATED` | `IMPLEMENTED_AND_INTEGRATED`. The browser-made alerts are gone |
| B3 Alert list, detail, history, acknowledgement | `IMPLEMENTED_BUT_NOT_INTEGRATED` | `IMPLEMENTED_AND_INTEGRATED` for list, detail, history and acknowledgement. Resolve and reopen have no control; M7 asks only for acknowledgement |
| B4 Alert metrics | `IMPLEMENTED_BUT_NOT_INTEGRATED` | `IMPLEMENTED_AND_INTEGRATED` (Intel card header) |
| B5 Configuration, B6 synthetic injection | `IMPLEMENTED_BUT_NOT_INTEGRATED` | Unchanged; they belong to section E and the settings question in section 6 |
| A6 Protected zones | `IMPLEMENTED_BUT_NOT_INTEGRATED` | `IMPLEMENTED_AND_INTEGRATED` |

### Decisions needed (spec conflicts, nothing changed)

- **A CRITICAL zone already reached by a fire shows VIGILANCE.** On a first snapshot the FRP, footprint and spread increase factors are 0, because there is no previous snapshot. The score can therefore reach at most 55 (ETI 30 + population 10 + criticality 10 + weather 5).
  - CRITICAL (≥ 75) cannot be reached on a first observation. HIGH (≥ 50) needs population data, and the organizer zones have none.
  - So GF-01 and GF-02, both CRITICAL and already overlapped (ETI 0), score 40: VIGILANCE.
  - M7 asks that a "new critical threat bypasses cooldown" and calls the weights "prototype choices". Your audit rules say a score needs explicitly defined factors and no arbitrary weights. Here the factors are defined (`docs/P2-P3-ALERT-ENGINE.md`), but the result reads as low for a critical zone.
  - Options: keep it as it is, or derive severity from the zone's criticality when a zone is reached (for example, ETI 0 on a CRITICAL zone ⇒ CRITICAL). This is P3 code by a teammate; it is your call.
- **M7 asks that missing factors be flagged.** P3 gives missing population a 0 contribution, and neither the score nor the explanation says it is missing.
- **M7 asks for dedup "by scenario/incident/type/zone".** P3's key has no scenario, and P3 has no scenario isolation. That belongs with section E (M11).

### Left open, with where it goes

- **Incident ids are not stable across ThermoSense runs** (lead G6). A new footprint revision would come in as new incidents, and the old ones would never update. Until P1 gives stable ids, the import only adds incidents it does not know.
- **Incident FRP:** `frp_mw` stays null until an aggregate is specified. Because of that, P3's FRP-increase escalation cannot fire for imported incidents. The window's statistics are kept in the snapshot.
- **The incident selector (KAB-0412, INC-SYN-001, INC-DZ-2601) and the constant perimeter stay** (section D). The P3 incidents are on the map and in the Intel panel, but cannot be selected as the active incident.
- **The browser spread model stays, now labelled,** in the Menaces table, the zone tooltips and the Intel place cards (G). Its "ETI" for far zones reads like "18 j 6 h" (El Kala, 378 km away).
- **Acknowledgement identity:** with no login, every acknowledgement is "Opérateur cockpit".
- **P3 is read every 30 s,** not pushed.
- **Only the first part of a multi-part zone is drawn.** The 4 organizer zones are single polygons.

### Found during the review (leads for later sections)

- **The footprints are large:** 2,763 to 4,631 ha, from about 6 h of detections across all sensors. Their quality is a P1 question (G).
- **`services/api.ts` (unmounted) still posts to `/threats/{id}/assess` and `/incidents/{id}/assess-state`** for mock incidents. It is not used by the live site (section 8 cleanup).

## C. P4: UAV mission feasibility

### Requirements (prompt §5 C)

- **Review:** the synthetic profile, autonomy, airspeed, swath, wind and gust limits, battery reserve, depot availability and battery, the outbound, survey, turn and return durations, weather freshness, the wind calculations, and preliminary and final feasibility.
- **The website shows:** profile, depot, battery, available simulated flight time, weather, wind direction and speed, gusts, outbound, survey and return times, reserve, status, reasons for infeasibility and missing inputs.
- **Rule:** statuses and decisions are shown as the backend returns them. UNKNOWN is never shown as positive, and is shown as unknown.
- **Also taken from A:** the weather values and freshness (A.5, A.7), after decision C.6.

**Choice made for this review (C.6, which wind and time the decision uses).** The user left design choices to me ("u chose read the cdc"). I chose:
- **The decision shown is the drone API's.** It is computed with the M0 weather grid at the M0 time (2026-12-01T23:00Z), and the screen now shows that wind, its direction, the grid point, its distance and that time.
- **The operator's wind (the wind HUD) feeds only the browser spread model.** It no longer changes the decision on screen, and the toast says so.
- **Routing an operator wind into the decision** goes through M11 scenario events, which is review E.

The reason: a decision must be traceable to the inputs it used. Before, the screen showed one wind and decided with another. This choice is reversible: if you want the operator's wind to drive the decision, E can send it as a scenario event and re-plan.

### What the backend holds

- **Profile** (`depots.json`, baseline B; both depots): Atlas-Recon-X1, 55 min autonomy, 65 km/h cruise airspeed, 450 m swath, 42 km/h wind limit, 20 % reserve. `gust_limit_kmh`, `available` and `battery_pct` are empty.
- **Inputs** (`feasibility/evaluator.py`, `resolve_inputs`): availability and battery are never assumed. An empty value stays unknown, and an operator override is recorded in `inputs_used` with its source.
- **Without overrides,** the plan for the cockpit's perimeter from DEPOT-TIZI is `UNKNOWN` / `SIMULATED_UNDETERMINED` with `DEPOT_AVAILABILITY_UNKNOWN` and `BATTERY_STATE_UNKNOWN`.
- **Weather:** the M0 grid at or before the M0 time. For that route it is WIND-45, 9.19 m/s (33 km/h) from 283°, 38.3 km away, age 0.
- **Durations:** outbound 315 s, survey 689 s, turns 142 s, return 1,143 s, total 2,288 s (38:08).
- **With a simulated available depot and 100 % battery:** `SIMULATION_FEASIBLE` / `SIMULATED_GO`. Available 2,640 s (55 min less the 20 % reserve), margin 352 s, 30.67 % left at landing.
- **Gusts:** the grid has no gust values, so the result carries `GUST_OBSERVATION_UNAVAILABLE` as a flag and the decision does not change (gust policy approved at Stage 3).
- **The mission engine refuses** a mission that is not feasible unless `allow_non_feasible` is set.
- **`POST /api/v1/weather/sample`** gives the weather record M8 uses for a point and time, with the wind direction in degrees (`source_wind_from_deg`).
- **Launch windows** after 02:00Z are `UNKNOWN` with `WEATHER_STALE`, because the grid ends at the M0 time and records older than 3 h are stale.

### What the website showed before the fix

- **An assumed GO.** The cockpit started with availability `true` and battery `100` and sent them as operator overrides at page load (`OewCockpit.tsx:290-291, 457-461` at HEAD). The backend therefore decided for a full, available drone, and the GO button did not say so. The depot file says both are unknown (matrix C.3).
- **A decision made in the browser.** Above 42 km/h of operator wind the browser showed NO GO. With no plan it showed "GO (simulé)". It showed `UNDETERMINED` as NO GO everywhere but the depot modal (C.10).
- **Wind and time not shown.** The screen showed the operator's wind and a browser clock. Neither had been used by the decision (C.6, C.14).
- **Battery mislabelled.** The battery left at landing was labelled "Marge batterie". Without a plan the tile showed 24 %. A margin of exactly 0 showed nothing (C.4, C.5).
- **Dropped by the mapping:** status, gusts, durations other than the total, reasons in words, missing inputs, and weather freshness (C.7–C.9, C.11–C.13).
- **Launch windows read fields the backend never sends,** and were always computed for `INC-SYN-001` (C.15).
- **The profile on screen was partly fixed text.** "ATLAS-RECON-X1" and "42 km/h" were typed in, and the offline depot copy (`DEFAULT_DEPOTS`) held an invented availability and battery (C.1).

### Gaps and real causes

| Field | Real cause | Done in this review |
|---|---|---|
| C.1 Profile | Display; offline copy with invented values | Fixed: the depot window lists autonomy, cruise speed, swath, wind limit, gust limit and reserve from the API. The model name comes from the depot. The offline copy has availability and battery unknown and is labelled as a local copy |
| C.2 Selected depot | — | Unchanged (was complete) |
| C.3 Availability and battery | Input: assumed values sent as operator input | Fixed: both start unknown. The operator can set them in the depot window, labelled "valeur simulée", and only set values are sent |
| C.4 Battery at landing, reserve | Mapping (wrong name, reserve dropped) | Fixed: "Batterie à l'arrivée", reserve and whether it holds, with a note that no Wh value is used |
| C.5 Flight time, time budget | Mapping (two quantities, 0 hidden) | Fixed: available, required and margin in the details. The sidebar tile says "à l'arrivée • marge" or "en vol", and 0 shows |
| C.6 Wind | Investigate (decision C.6) | Fixed per the choice above: the decision's wind with direction, grid point, distance and time |
| C.7 Gusts | Mapping | Fixed: the gust limit, whether it was checked, and "signalé, ne bloque pas la décision" when the grid has no gust |
| C.8 Durations | Display | Fixed: outbound, survey, turns, transit, return, total |
| C.9 Status | Display | Fixed: shown in words in the sidebar, the details and the launch windows |
| C.10 Decision | Browser logic | Fixed: the backend's decision only. `UNDETERMINED` reads "NON DÉTERMINÉ". No plan reads "Décision indisponible". The browser 42 km/h rule is removed |
| C.11 Reasons | Display (codes) | Fixed: each code in words, with the code kept in a tooltip |
| C.12 Missing inputs | Mapping | Fixed: each input with its source ("fichier dépôt vide", "fichier dépôt", "saisie opérateur, valeur simulée") |
| C.13 Weather freshness | Mapping | Fixed: grid points, distance, age, and the stale, too-far and missing flags |
| C.14 Decision time | Mapping | Fixed: "Calculée pour … (heure des données M0)" |
| C.15 Launch windows | Input, then mapping | Fixed: the backend's field names, the displayed perimeter, and the simulated overrides and gust limit |

### Changes

All in the frontend. **The backend is unchanged.**

**`services/droneApi.ts`**
- **`DroneFeasibilityView`:** the plan's feasibility as the backend returns it:
  - status, decision, reasons, stage (final, preliminary or none), `generated_at`, quality flags;
  - durations, battery budget, wind, gusts and weather quality, each null when absent;
  - `inputs_used`.
- **Overrides:** `overridesBody` sends an override only when it is set, as `source: "cockpit_operator_input"`, `data_classification: "SYNTHETIC"`. `planCoverage`, `createMission`, `launchWindows` and `createScenarioAndInjectWind` take availability and battery as `boolean | null` and `number | null`.
- **Launch windows:** `LaunchWindowRow` and `LaunchWindowsResponse` use the backend's names.
- **`sampleWeather`** calls `POST /weather/sample`.
- **Labels and helpers:** decision and status in French, reasons in words, input sources, compass points, and `p4WindLine`. For example: "33 km/h du ONO (283°) • WIND-45 à 38.3 km • 2026-12-01 23:00 UTC".

**`components/cockpit/OewCockpit.tsx`**
- Availability and battery start null, and so does the offline depot copy.
- The first plan sends only the depot. After the plan, the cockpit samples the weather at the first segment's midpoint at the plan's time. It keeps the sample only if its grid id matches the one the plan used.
- `missionDecision` is the plan's decision or null.
- The wind HUD no longer re-plans, and its toast says the P4 decision keeps the M0 weather.
- The start button: with the drone API online and no GO, it does not start and says why, for example "Mission non lancée : NON DÉTERMINÉ (disponibilité du dépôt inconnue, état de la batterie inconnu)".
- The battery tile shows telemetry in flight, the plan's battery at landing before, and "—" when unknown. The minutes are the telemetry's remaining time or the plan's margin, 0 included.
- Launch windows use the displayed perimeter (`planTarget`) instead of `INC-SYN-001`.

**`components/cockpit/DroneMissionSidebar.tsx`**
- The decision button shows the label, coloured by decision.
- A new **Faisabilité P4** block shows:
  - the status;
  - the reasons in words;
  - "Vent utilisé : …";
  - "Calculée pour … (heure des données M0)";
  - a "Détails et entrées" button that opens the depot window.
- When the drone API is down, the block says "API drone hors ligne : pas de décision P4".

**`components/cockpit/CockpitIntelDesktop.tsx`:** the decision chip uses the same labels and colours, the model name comes from the depot, and an unknown battery shows "—".

**`components/cockpit/CockpitModals.tsx` (depot window)**
- **Availability:** "Inconnue (fichier dépôt)", "Disponible (valeur simulée)" or "Indisponible (valeur simulée)".
- **Battery:** a "valeur simulée" checkbox with its slider, otherwise "Inconnue (fichier dépôt)". The gust limit is also labelled simulated.
- **The profile block.**
- **`FeasibilityDetails`:**
  - decision, status, time, reasons;
  - inputs with their sources;
  - durations;
  - battery (no Wh);
  - wind with limit, crosswind and minimum ground speed;
  - weather freshness, gusts, coverage and assumptions.
- **Launch windows:** horizon and step, the outcome in words, start time, target and first GO. Cells read GO, NO GO or ND, with the reasons in a tooltip.

**`components/cockpit/CockpitMapCanvas.tsx`:** the depot tooltip adds availability and battery, and says whether it comes from the drone API or from the local copy.

### Tests (run)

- **Drone suite:** `2 failed, 373 passed, 1 warning in 155.75s`, the same counts as after B. The 2 failures are the known no-frontend guards.
- **Frontend:** `tsc --noEmit` and `npm run lint` both exit 0 (re-run after the last wording fix).
- **No new tests:** the backend did not change, and the frontend has no test runner.

### Website check (run, in the app's browser)

**Default (drone API online, no operator input):**
- The decision reads **NON DÉTERMINÉ**, with "Inconnu : données manquantes" and the reasons "disponibilité du dépôt inconnue • état de la batterie inconnu".
- "Vent utilisé : 33 km/h du ONO (283°) • WIND-45 à 38.3 km • 2026-12-01 23:00 UTC", then the M0 time. On the first read the line had no direction yet, because the sample arrives a few seconds after the plan. It was there on the next read.
- The battery reads "—" and "inconnue".
- The start button showed the toast "Mission non lancée : NON DÉTERMINÉ (…)" and started nothing.

**Details window:**
- inputs, for example "disponibilité : inconnue (fichier dépôt vide)";
- "Durées : aller 05:15 • relevé 11:29 • virages 02:22 • retour 19:03 • total 38:08";
- the battery budget: start unknown, reserve 20 %, required 38:08, margin "—", "réserve non vérifiable", and the no-Wh note;
- the wind line with "limite 42 km/h • travers max 33 km/h • vitesse sol min 32 km/h";
- "Fraîcheur météo : âge max 0 min • distance max 38.5 km" (the farthest segment's grid point);
- gusts "non vérifiées (aucune rafale observée dans la grille) … signalé, ne bloque pas la décision", and the profile with "Rafale max : non configurée".

**With simulated inputs (available, 100 %):**
- **GO (simulé)**, "Faisable en simulation".
- Battery 31 % at landing, margin 6 min.
- The details list both inputs as "saisie opérateur, valeur simulée".

**Launch windows (6 h, 60 min, from 23:00Z):** 23:00–02:00Z GO, 03:00–05:00Z ND with "météo périmée". That is the end of the M0 grid, as expected.

**Start:** "Mission MSN-ac1ce5945c94e666 démarrée". The battery tile read 99 % "en vol" with 44 min, and the speed and phase came from telemetry.

**Drone API stopped, page reloaded:**
- "Décision indisponible" and "API drone hors ligne : pas de décision P4"; the Intel chip "Décision P4 indisponible"; battery "—".
- Depot tooltips: "Disponibilité : inconnue • Batterie : inconnue | API drone hors ligne : copie locale du fichier dépôt".

The drone API was restarted afterwards. The simulated mission from this check lived in the API's memory and ended with that restart.

### Status after the review

| Functionality | Before | After |
|---|---|---|
| C1 Profile and launch state | `FRONTEND_DISPLAY_MISSING` | `IMPLEMENTED_AND_INTEGRATED`: profile, availability, battery and gust limit, unknown until the operator sets a simulated value |
| C3 Final route feasibility | `BROKEN_INTEGRATION` | `IMPLEMENTED_AND_INTEGRATED`: decision, status, reasons, durations, battery, wind, gusts, weather quality, inputs, time |
| C7 Launch windows | `BROKEN_INTEGRATION` | `IMPLEMENTED_AND_INTEGRATED` for the displayed perimeter |
| C2 Preliminary, C4 comparison and ranking, C5 reachability, C6 adverse wind | `IMPLEMENTED_BUT_NOT_INTEGRATED` | Unchanged. The plan shows the preliminary stage when the final one is missing, but the preliminary endpoint, compare, reachability and adverse are not called |
| C8 Open-Meteo weather source | `IMPLEMENTED_BUT_NOT_INTEGRATED` | Unchanged (the decision uses the M0 grid, per C.6) |
| C9 Terrain and geofence obstacles | `IMPLEMENTED_BUT_NOT_INTEGRATED` | Unchanged (section 7) |

### Decisions

- **C.6 decided (by me, as above):** the decision shows the M0 weather and time it used, and the operator's wind stays in the browser model. Reversible in E.
- **Gust policy:** already decided at Stage 3 (flag, not block). The screen now says so. TODO's [?] on it is closed.

### Left open, with where it goes

- **The operator's wind does not reach the decision.** It would go in through M11 scenario events and a re-plan (E). `createScenarioAndInjectWind` still names `INC-SYN-001`, and M11 outputs only cover registered incidents (D.1).
- **The wind window is unreachable** and still says "Limite Atlas-Recon-X1: 42 km/h" and "recalcule la faisabilité UAV" (E).
- **The sidebar's constants:** speed 65 km/h, altitude 410 m, coverage 96 % and flight time 17:38 when no telemetry or plan is there (D).
- **Offline, the start button still animates the browser flight** with no P4 decision. The sidebar says the decision is unavailable at the same time (D, telemetry).
- **The decision is always at the M0 time** (2026-12-01T23:00Z). Later windows are stale by design of the grid.
- **Not shown:** the preliminary endpoint, depot compare and ranking, reachability, and the adverse-wind check (C2, C4–C6).
- **The Open-Meteo snapshots are unused** by the cockpit (C8).

### Found during the review (leads for later sections)

- **The incident selector:** the plan target is INC-SYN-001's geometry when that incident is selected, otherwise the constant perimeter. Neither is a P3 incident (D).
- **Scenario injection** expects a registered incident id. The cockpit's perimeter has none, so the E work starts from D.1.

## D. P5 coverage planning and simulated telemetry

The M9 planner validates incident geometry and computes the union of survey swaths in metric coordinates. M10 clips flown strips to the target. Turns and transit add no survey area, and pause freezes elapsed time. The backend coverage, simulation and API tests ran with the baseline suite (97 passed).

The cockpit had a second route generator, an elapsed clock starting at 1058 seconds, a moving marker and fallback readings. It now derives displayed flight position, elapsed time and scanned hectares from telemetry. Before a mission it shows planned coverage; during a mission the map requests the flown geometry. The area layer retains interior rings. Plan details expose target, covered and remaining area and gap count. Missing candidate values stay unknown.

Verified in Edge: P1 Polygon planning, synthetic INC-SYN-006 with two visible polygon parts, delayed response rejection, and INC-SYN-001 simulated flight from launch through survey, pause, deterministic replay, resume and reset. FIRMS containment respects holes and EONET uses the selected bounds. Replay checks server equivalence. The demo browser spread layer only appears on KAB-0412.

### Follow-up checks on the resumed checkout

A: verified the full quality disclosure and quarantine pagination in Edge. Selected weather duplicates and read page two of 227 records. The EONET layer fetched every page for the cockpit extent and displayed all seven event geometries.

B: retained the configurable severity thresholds after reviewing OWE.md and M7. Entries missing from the score inputs are recorded in triggering measurements and shown in alert details. The alert, metrics and import suites passed 11 tests, including the unknown and known-zero population regression.

## E. P6 / M11 scenario injection and replanning (website part)

**Starting point.** The teammates' commits after review C had already done the backend prerequisites (inline P1 or demo targets with classification and provenance, `expected_revision_id`, 409 `STALE_REVISION`, scenario isolation in P3). The cockpit already sent the wind for registered synthetic incidents (INC-SYN-*) and showed a revision diff. Three gaps were left on the website:
- **The operator's wind did not reach the P4 decision.** The revision was created, but the sidebar kept the M0 plan, and missions were created outside the scenario.
- **P1 footprints and the demo perimeter had no scenario:** "Scénario M11 indisponible pour cette emprise".
- **The diff and wind windows:**
  - the diff window showed raw event types and no synthetic label or disclaimer;
  - the unreachable wind window still said "Limite Atlas-Recon-X1: 42 km/h" and described a `wind_override` event that does not exist.

**Changes (frontend only):**
- **`services/droneApi.ts`:**
  - the plan mapping moved into `toPlanResult`, so the M0 plan and a scenario plan read the same way;
  - new `scenarioCoveragePlan` (`POST /scenarios/{id}/coverage-plan` with `expected_revision_id`) and `createScenarioMission` (`POST /scenarios/{id}/missions` with `expected_revision_id`);
  - `createScenarioAndInjectWind` takes an inline target (geometry, `ESTIMATED` for a P1 footprint or `SYNTHETIC` for the demo perimeter, provenance);
  - `m11EventLabel` gives the backend's event types in words.
- **`OewCockpit.tsx`:**
  - a committed wind creates the SYNTHETIC revision, then re-plans under it;
  - the sidebar and the depot window then show that plan. The decision note reads "révision M11 … • vent synthétique X km/h du D°" in place of "heure des données M0";
  - "Revenir au plan M0" drops the scenario plan;
  - the start button creates the mission through the scenario, at that revision.
- **`DroneMissionSidebar.tsx`, `CockpitModals.tsx`:**
  - the note is shown;
  - the diff window gains "événements SYNTHÉTIQUES", the revision pair, the summary counts, events in words and the disclaimer;
  - the wind window's text now describes WIND_VECTOR_CHANGE, with the limit read from the depot profile.

This replaces decision C.6's "the operator's wind stays in the browser model". The M0 plan is still the default until a wind is committed.

**Tests (run):** `tsc --noEmit` and `npm run lint` exit 0. No backend change, so the drone suite was not re-run.

**Website check (run):**
- **CLUSTER-0008 (P1 footprint), wind set to 50 km/h on the map's wind control:**
  - scenario created, event, diff and coverage-plan calls all returned 200;
  - the sidebar read "Vent utilisé : max 50 km/h • grille SCENARIO:WIND-43, SCENARIO:WIND-42", with the note "révision M11 cockpit-…:1 • vent synthétique 50 km/h du 315°";
  - the reasons gained "vent au-delà de la limite du drone".
- **Diff window:** revision :0 → :1, "Vent modifié · 2026-12-01 23:00 UTC · EVT-0001", M8 preliminary and M9 coverage both "Modifié" with the reasons before and after.
- **"Revenir au plan M0"** brought back "max 25 km/h • grille WIND-43, WIND-42 … (heure des données M0)".
- **INC-SYN-001 with simulated "available" and battery, wind 20 km/h:**
  - "Faisable en simulation", note "révision M11 cockpit-…:3";
  - Play created mission MSN-d6ffbca723c2cdf6. The drone API reports scenario cockpit-…, revision cockpit-…:3, state SURVEY.

**Hotspot injection (done after the first part, same day):**
- A "Point chaud synthétique (M11)" control now opens the hotspot window. It is shown when a footprint is selected and the drone API is online.
- The window sends a SYNTHETIC `NEW_HOTSPOT` event (id `HS-SYN-…`, FRP, position offset from the footprint's first vertex) to the footprint's scenario, as a new revision. The map marker is labelled with that revision and "non propagé : M1–M3 absents".
- The drone API records hotspots but does not propagate them (`NOT_PROPAGATED_M1_M3_MISSING`), so plans are carried over unchanged, and the window and the toast say so. If a wind plan of that scenario is active, it is re-planned at the new revision so that Play is not refused as stale.
- **Checked live (CLUSTER-0001):**
  - toast "Point chaud HS-SYN-a83ce138 ajouté à la révision M11 cockpit-…:1 (sans effet sur le plan)";
  - diff :0 → :1, "Point chaud synthétique · 2026-12-01 23:00 UTC · EVT-0001", both outputs "Repris de la révision précédente";
  - `GET /scenarios/{id}/hotspots` lists it as SYNTHETIC, 118 MW.
- `tsc` and lint exit 0.

**Other events, revision list and replay (done the same day):**
- **Panel button:** "Scénario M11 : événements et révisions" now opens the scenario window whenever a footprint is selected and the drone API is online.
- **Event controls:** gusts (`GUST_CHANGE`), the depot wind limit (`DEPOT_WIND_LIMIT_CHANGE`) and the depot return reserve (`DEPOT_OPERATIONAL_LIMIT_CHANGE`). Each sends one SYNTHETIC event and re-plans the P4 decision under the new revision.
- **Decision note:** a scenario plan without a wind change reads "révision M11 … • météo M0 • événements synthétiques".
- **Revision list:** sequence, triggering event, time, and the number of outputs recalculated or carried over.
- **"Rejouer et vérifier"** calls `POST /scenarios/{id}/replay` and states whether every revision recomputes identically.
- **Code:** the hotspot and the new events share one cockpit function, `injectScenarioEvent`.
- **Checked live (INC-SYN-001):**
  - a depot wind limit of 20 km/h gave the toast "Limite de vent du dépôt : révision M11 cockpit-…:1, décision P4 recalculée (NO GO (simulé))", and the sidebar added "vent au-delà de la limite du drone";
  - the window listed "0 · base M0 … recalculés 2" and "1 · EVT-0001 … recalculés 2".
- **The replay text was not seen on screen.** The user was using the same tab, and the window closed. The UI's replay request returned 200, and the same call made directly returned `equivalent: true` for 2 revisions.
- **The gust and reserve controls were not sent live.** They use the same code path.

**Left open:**
- **The footprint change (`INCIDENT_FOOTPRINT_CHANGE`) has no control,** because the cockpit has no geometry drawing tool.
- **Saved scenarios (save, list, load, import) have no screen.**
- **A revision is not refreshed** when another client changes the same scenario. The backend rejects a stale mission (409) and the toast shows its message.

## E (end) and C (rest): saved scenarios, depot comparison, reachability

- **Saved scenarios:** the scenario window can save the current scenario (no overwrite), list the saved files, and load one. When a file is loaded, the drone API replays its events and verifies each revision hash.
  - Checked through the cockpit proxy: the list showed DEMO-2.json, and loading it gave revision DEMO-2:3 for INC-SYN-001/DEPOT-TIZI.
  - Not checked on screen, because the user was using the tab.
  - The save folder `data/scenarios/` is gitignored.
- **Depot comparison** (depot window, "Comparer les dépôts"):
  - the preliminary M8 check for every depot, ranked, each with its reasons and the adverse-wind result (× 1.5, with any added reasons);
  - labelled as a straight-line lower bound, never a final GO;
  - checked live on CLUSTER-0008: both depots NO GO, unchanged under × 1.5.
- **Reachability** ("Zone atteignable (carte)"): the depot's modelled envelope, drawn dashed cyan, with the tooltip "pas une limite de vol sûre". Without a battery value the API returns UNKNOWN with no geometry, and the cockpit now says why instead of drawing nothing. Checked through the proxy (37-point polygon with simulated inputs).
- **Open-Meteo stays off the website on purpose:** the decision uses the M0 grid (C.6).
- **Invented values removed from the incident panel:**
  - "Indice feu" (a formula with invented weights) is replaced by the M0 wind at the plan's grid point, or the plan's maximum;
  - "Rafales" (wind × 1.35) is now the M0 gust, "non fournies" for this grid;
  - temperature and humidity are labelled as browser-model assumptions (M0 has neither);
  - the Intel place cards are labelled as demonstration data.
- **WebSocket:** no longer fixed to `127.0.0.1`. It uses the page's host on port 8001, unless `NEXT_PUBLIC_DRONE_WS_URL` is set.

## F. M22: predictive medical response (website part)

**Decision.** M22 on the website conflicted with the earlier M22 rule "no frontend". The user's "do them all" (2026-12-05) is taken as the go-ahead, and only the smallest addition was made: one Intel card. The backend is unchanged (81 M22 tests, 2026-12-04).

**What M22 has.** Its roads and hospitals are only the SYNTHETIC demo world:
- 1 road network (`m22-synthetic-grid`), 0 REAL hospitals, 5 SYNTHETIC hospitals near 2.9°E 36.3°N;
- 1 demo incident, `M22-SYN-FIRE-01`.

So, for the cockpit's footprints:
- the drone API's synthetic incidents (e.g. INC-SYN-001) get a P2 forecast and 0 hospitals within 30 km;
- the P1 footprints are unknown to M22 (404).

**Changes (frontend only):**
- **`services/m22Api.ts`:** types and calls for the incident's hospitals and for assessments, plus labels.
- **`components/cockpit/MedicalResponseCard.tsx`, in the Intel panel ("Accès médical (M22, consultatif)"):**
  - **Selected footprint:**
    - forecast status, provider, classification and horizon;
    - the hospital dataset's classification and count;
    - each hospital within the radius: distance to the perimeter, exposure, operational status and its verification;
    - the incident flags;
    - "aucun établissement connu… seulement le monde de démonstration SYNTHÉTIQUE" when there is none;
    - "M22 ne connaît pas …" for a footprint M22 does not hold.
  - **"Évaluation de démonstration (M22-SYN-FIRE-01, SYNTHÉTIQUE)"** creates an assessment and lists:
    - status, classification, time, and whether a human assessment is required;
    - the staging status;
    - the hospital → staging ranking (no weights): classification, duration, distance, route status and what was verified;
    - the missing information;
    - the disclaimer.
  - Nothing is dispatched.

**Checked live:**
- CLUSTER-0001: "M22 ne connaît pas CLUSTER-0001 : HTTP 404".
- Demo assessment MRA-0002 r1: "recommended candidates available • SYNTHETIC". It ranked 4 options, from SYN-HC-EAST → STG-98a1c28e99 (01:21, 0.9 km, "no modeled forecast conflict") down, with the verified checks.
- `tsc` and lint exit 0.

**Left open (F):**
- **No map layers** for hospitals, staging points or routes, and no route alternatives, closures or pickup → hospital transport on screen. The demo world lies outside the cockpit's Kabylie map area, so map layers would show nothing for the real incidents.
- **Real road network and hospital files for the AOI, and an OSRM server** are an external dependency (still BLOCKED).
- **Assessment revisions and replanning after an M11 event** have no screen.
- **The labels for M22 codes are mechanical** (codes lower-cased).

## G and §5–§10: functions outside the list, field checks, states, layers, data status, API, tests (2026-12-05)

### G. In the repository but not in the prompt's list
- **ThermoSense (M1–M3).** It covers clustering (ST-DBSCAN), incident footprints (alpha shapes) and the vegetation-fire classifier. The website's `CLUSTER-xxxx` polygons already come from its output: P2/P3 imports `operational_fire_footprints.geojson`. It is an offline batch, so M11 hotspots stay `NOT_PROPAGATED`.
- **Camera streaming.** The panel is mounted in the drone sidebar. A session request through the website proxy returns 201, and `tests/test_camera_signaling.py` passes. WebRTC uses Google's public STUN server.
- **Drone ops.**
  - Return to base and launch windows were already on the site.
  - **Added** multi-sortie planning (`POST /coverage/sorties`), shown as "Plusieurs sorties (P7, simulation)" in the depot window. It shows the outcome, coverage %, each sortie, and the SYNTHETIC turnaround assumptions.
  - Live result for CLUSTER-0001: `STOPPED (SORTIE_1_SIMULATION_INFEASIBLE)`, 0 sorties. An unknown battery stays UNKNOWN.
- **Terrain and weather snapshots: kept API-only.**
  - Terrain needs a ceiling that no specification gives, and the bundled DEM covers Kabylie only.
  - Weather snapshots fetch live Open-Meteo, whereas the approved weather is M0.
- **Browser spread model.** It runs only for the synthetic demonstration incident and is labelled. Real incidents now show P2's projections instead.
- **Unmounted dashboard.** No page imports it. It was not deleted (files of uncertain purpose stay); the user decides.
- **P2/P3 data on the site.**
  - Zones, incidents, alerts, metrics and threats were already read live (review B).
  - **Added** P2 spread projections: BASELINE horizons as dotted orange outlines, never filled, with a "SIMULATED : périmètre modélisé, pas observé" tooltip. CLUSTER-0008 shows 3 horizons.
- **FRP aggregate (§4B).** Blocked: no specification defines one. `frp_sum_mw` and `frp_max_mw` stay in the snapshot.

### §5 Field-level check
A script compared every exported TS interface (`droneApi.ts`, `p3Api.ts`, `m22Api.ts`) with live responses from 15 endpoints:

| Interface | Endpoint | Required field missing | Untyped backend fields |
|---|---|---|---|
| DroneDepot | GET /depots | none | data_classification, provenance |
| DroneGeofenceCollection | GET /geofences | none | note |
| BaselineStatus | GET /baseline | none | mode, time_ranges, aoi_bbox, … |
| P3Alert / P3AlertMetrics / P3Zone / P3Incident | P2/P3 lists | none | dedup_key, version, created_at, … |
| P3Threat | GET /threats/{id} | none | id, run_id, exposed_population |
| P2Projection | GET /simulations/{id}/projections | none | weather_inputs, fuel_assumptions, … |
| LaunchWindowsResponse | POST /feasibility/launch-windows | none | model_version, weather_source, disclaimer |
| DroneSortiePlan | POST /coverage/sorties | none | geometries, quality_flags |
| DronePreliminaryComparison | POST /feasibility/preliminary | none | results |
| M22IncidentHospitals / M22Assessment | M22 | none | scenario ids, config |

The website does not need any of the untyped fields. Problems found by reading the cockpit:
- The threats table said "Zones indisponibles (P2/P3 et API drone hors ligne)" for every real incident while both APIs were online. Its rows come only from the browser's demo estimate. **Fixed.**

### §6 Integration states
| Card | Loading | Error / offline | Empty | Stale / refresh |
|---|---|---|---|---|
| Incident panel | "Lecture des zones…" | offline texts | demo-only note | P2/P3 poll 30 s |
| P3 alerts (Intel) | "Chargement des alertes P3…" | "P2/P3 hors ligne : alertes indisponibles" | "Aucune alerte P3" | keeps last list, "ne répond plus", "lu à HH:MM" |
| Drone mission sidebar | "Calcul en cours…" | "API drone hors ligne : pas de décision P4" | no plan, no footprint | re-plan on every M11 revision |
| Depot window (M8, P7) | busy buttons | error message shown | UNKNOWN with reasons | recomputed on demand |
| M11 scenario window | busy buttons | error messages | empty revision list | revision list re-read |
| M22 card | "Lecture M22…" | "API drone hors ligne : M22 indisponible" | "M22 ne connaît pas X : …" | freshness per hospital |
| P2 forecast (incident panel) | "lecture…" | "P2/P3 hors ligne" or the HTTP error | "aucune projection P2 pour cet incident" | re-read per incident |

Mock data that remains is labelled (place cards: "données de démonstration"; browser model and wind arrows: demonstration incident only).

### §7 Map layers
All layers are WGS84 GeoJSON, converted once from [lon, lat] to [lat, lon] (`geoJsonPolygons`, `geometryRingsLatLon`), and each one follows its "Couches" toggle.

| Layer | Source | Label |
|---|---|---|
| Incident footprints | P2/P3 (ThermoSense) | estimated, not verified perimeter |
| Thermal detections | M0 via drone API | observed |
| Protected zones | P2/P3, else M0 copy | source named |
| Predicted perimeters (P2) **new** | P2 projections | SIMULATED, dotted |
| Browser forecast ellipses | browser model | demonstration only |
| Wind arrows **fixed** | browser value | demonstration only (was drawn for every incident) |
| Depots | drone API | launch state UNKNOWN said |
| Survey lanes, coverage, drone position | drone API plan / telemetry | simulated |
| Reachability | M8 | "pas une limite de vol sûre"; UNKNOWN not drawn |
| Events (EONET) | M0 | observed |
| Hospitals, staging, roads, closures, road exposure, routes | not drawn | M22 has only its synthetic world; OSRM blocked |

### §8 Data status
The website uses the existing metadata (provenance or data_classification, timestamps, revision_id, quality_flags, freshness, status) and adds no new fields. It distinguishes these states:
- loaded;
- partial (baseline quality, coverage %);
- no data;
- not yet processed;
- source unavailable (P2/P3 now returns 503);
- stale;
- UNKNOWN (never a GO);
- synthetic.

### §9 API
- P2/P3 weather and terrain returned 500 when Open-Meteo failed. A connection reset is an `OSError`, not a `URLError`, so it escaped the handlers.
- **Fixed:**
  - both clients catch `OSError` and `HTTPException`;
  - `api.py` maps `WeatherUnavailable` and `TerrainUnavailable` to 503 `{code: SOURCE_UNAVAILABLE, source: open-meteo}`.
- No API has authentication (a prototype limit). Pagination and sorting were not reviewed endpoint by endpoint.

### §10 Tests
- **New:** `tests/test_p2p3_source_unavailable.py` (3 tests) and `tests/test_p2p3_api_endpoints.py` (5 tests). Result: 8 passed.
- **P2/P3 root suite:** 47 passed, 1 skipped, without the 7 ThermoSense files. Those files are blocked by a missing module and uninstalled ML libraries.
- **Frontend:** `tsc --noEmit` and `npm run lint` exit 0.
- **Still for the user to decide:**
  - frontend test framework;
  - the 2 drone guard tests;
  - ThermoSense installs.
