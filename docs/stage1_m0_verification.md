# Stage 1 — M0 baseline verification (snapshot B)

**Status: COMPLETE. 81 of 81 checks PASS** (2026-12-04). Awaiting user approval.

- **Baseline:** `Desktop/track2_earthwatch/data/clean/manifest.json`
  - SHA-256 `51f04a4042aed325ac5b2297ab68318b4749648f69f479150508bf08a094c608`
  - schema `m0.1`, scenario `baseline`, revision 0, as_of `2026-12-01T23:00:00Z`
- **Machine-readable report:** [stage1_m0_verification.json](stage1_m0_verification.json)
- **Verifier:** `backend/app/modules/baseline/verify_m0.py`. It is read-only: it never writes into the bundle or `data/raw/`. A test confirms this by hashing both folders before and after.

## 0. How the missing artifacts were restored (user-approved reproduction)
The user chose to reproduce B rather than supply its files.

1. Installed Python **3.12.3** with `py install --target` into `C:\Users\salah\.oew-runtimes\python-3.12.3`. This is not registered, so the default Python and the `py` shortcuts are unchanged.
2. Created `Desktop/track2_earthwatch/.venv` (gitignored) with B's exact pins: numpy 2.2.6, pyarrow 20.0.0, shapely 2.1.1, tzdata 2025.2.
3. Ran the **committed, unmodified** nested M0 CLI with B's default config (AOI `[-9,18,12,38]`, wind `from`) into a separate folder: `data/derived/m0_repro_b/clean` (gitignored). Raw file hashes were the same before and after.
4. **All 20 artifact hashes matched B's manifest byte for byte, and the regenerated `manifest.json` and `quality_report.json` were byte-identical to B's.**
5. Only after the full match, copied the 19 missing files into B's folder with `cp -n`, so nothing existing could be overwritten. B's `manifest.json` and `quality_report.json` were not touched.

The restored files are therefore provably the outputs B's manifest describes, not a new baseline.

## 1. Artifact integrity — 20/20 MATCH
All 20 entries in `output_sha256` exist in B's folder and match:
- 8 data files (Parquet, CSV, GeoJSON, JSON) plus the quality report;
- 11 quarantine ledgers, of which 8 are zero-byte files, as recorded.

## 2. Raw inputs — 4/4 MATCH (SHA-256 and byte size)

## 3. Reconciliation — 6/6 PASS
accepted + rejected + duplicates = raw:

| Collection | Raw | Accepted | Rejected | Duplicates |
|---|---:|---:|---:|---:|
| detections | 15,205 | 15,000 | 5 | 200 |
| events | 5,000 | 5,000 | 0 | 0 |
| event geometries | 5,000 | 5,000 | 0 | 0 |
| weather | 6,000 | 5,773 | 0 | 227 |
| zones | 4 | 4 | 0 | 0 |
| depots | 2 | 2 | 0 | 0 |

## 4. Schema
`detections.parquet`, `events.parquet` and `weather.parquet` exactly equal the Arrow schemas in the nested `contracts.py`. Timestamps are `timestamp[us, tz=UTC]`.

## 5. Row-level checks

| Area | Result |
|---|---|
| **Detections** | All 15,000 rows: the `raw` struct equals the source CSV row (matched by `provenance.row`); lat/lon are unchanged and in range; IDs are unique. `acquired_at` equals an independent UTC parse of the raw value, with epoch values **not shifted** (621 epoch rows). FRP: 235 null, 0 negative; the 124 negative raw values became null, not 0. Confidence levels, sensor and day/night use allowed values only. scan/track are all null; `synthetic` is all false. The recount of confidence-sensor mismatches (2,770) and unknown sensors (785) equals the flags. Flag totals equal the quality report. |
| **Events** | 5,000 unique IDs. Categories preserved in order. `sources` and `closed` are null because they are absent from the raw file. |
| **Event geometries** | 5,000 features (3,789 Point, 1,211 Polygon). Coordinates equal the raw `[lon,lat]`, **not swapped**. All geometries valid. `valid_at` equals the raw date in UTC. |
| **Weather** | 5,773 rows with unique (grid, time). The `raw` struct equals the source row. `valid_at` is the unshifted UTC parse. `wind_from_deg` equals the raw bearing mod 360 (FROM convention). Speed, slope and dryness are in range. Gust, altitude, aspect, fuel class and forecast provenance are null. The duplicate-key ledger has 227 entries; in every case the kept row is the first source row. |
| **Zones** | 4 features. Vertices equal the raw `[lat,lon]` **swapped exactly once**. Polygons valid. Population is null. |
| **Depots** | 2 depots whose profile fields equal the raw file. `available`, `battery_pct` and `gust_limit_kmh` are **null**, so no operational state was invented. |
| **Quarantine** | 5 rejected detections (the `BAD_TS` / 999 coordinate rows), 200 duplicate detections, 227 duplicate-key weather rows |
| **Metadata** | scenario `baseline`, revision 0 and model_version `m0.1` on every row |

## 6. Known limitations (accepted with the choice of B)
- **All 227 weather rows that B drops as duplicate keys have Unix-epoch timestamps.** This was confirmed per row in the ledger. Together with the Stage 0 finding, it strongly indicates that epoch values in these files are 1 h early. Under B's policy:
  - 227 real hourly weather samples are discarded;
  - 621 FIRMS detections keep a timestamp that is probably 1 h early.
- Downstream modules (M4/M8) see some grids with hourly gaps (110–119 of 120 samples) and must report weather age honestly instead of interpolating as if the series were complete.
- **Runtime split:** baseline B lives on Python 3.12.3 (nested `.venv`); new backend code runs on 3.14.2 (`backend/.venv`).
- The nested M0 test `test_supplied_files_end_to_end_via_cli` still expects raw files under `Desktop/track2_earthwatch/data/raw/`, so it remains failing. Not changed.

## 7. Tests
`backend/.venv` → `pytest -q`: **20 passed**. That is 18 polygon tests plus 2 baseline tests, one of which runs the full verifier and asserts that nothing was written.
