# Earthwatch project progress

**Updated 4 December 2026**

Earthwatch can now take organizer detections through data cleaning, feature engineering, ThermoSense scoring, spatiotemporal clustering, incident analysis, and GeoJSON footprint export. The recovered pipeline runs locally from the Step 18 notebook. Connecting that pipeline to the propagation and UAV trajectory modules is the next integration milestone.

## Data cleaning and features

- **M0 ingestion is complete.** The cleaner accepted 15,000 FIRMS detections after removing 200 duplicates and quarantining five invalid rows. It accepted 5,773 weather samples after resolving 227 duplicate keys, 5,000 EONET events and geometries, four protected zones, and two depot profiles. The canonical bundle includes cleaned CSVs, quarantine records, and source and output hashes. [Quality report](data/clean/quality_report.json) · [Manifest](data/clean/manifest.json) · [M0 documentation](backend/app/modules/ingestion/README.md)
- **Feature engineering is complete.** The full table holds 204,873 observations with thermal, recurrence, growth, geographic, and weather features. The short-context table has the same unique IDs and adds 72-hour activity and persistence features. Both inputs passed the Step 18 join checks. [Full feature table](data/derived/thermal/all_features.parquet) · [Short-context table](data/derived/thermal/short_context_features.parquet) · [Feature dictionary](backend/app/modules/classification/README.md)
- **The supervised task is binary.** Class `0` is **Stationary thermal source** (154,638 historical rows) and class `1` is **Presumed vegetation fire** (34,192 historical rows). Training excludes the 1,043 unlabeled historical rows. The 15,000 organizer detections are also unlabeled. The positive class comes from weak FIRMS labels and can include agricultural burning.

## ThermoSense training and recovery

The local notebook ran **68 cells** from Step 18 through the completed demonstration. It recovered chronological out-of-fold predictions, CatBoost/XGBoost/LightGBM base models, logistic stacking, domain-shift and domain-adaptation experiments, limited-context gating, priority routing, and all **10 Optuna trials**. The recovery saved **50 unique fitted-estimator checkpoints** and verified **153 artifacts**. It preserved the original notebook and recovered the Colab winning hyperparameters.

The selected policy is **Priority Optimized**. It uses the optimized short-history CatBoost expert with geographic stacking and thermal stacking fallbacks. The locally selected thresholds are **0.13005080244544004** and **0.7120314733377593**.

| Independent temporal test | Recovered result |
|---|---:|
| Observations | 40,163 |
| ROC-AUC | 0.719770 |
| Average precision | 0.438148 |
| Log loss | 0.395895 |
| Sensitive recall | 72.88% |
| High-score precision | 74.60% |

On the organizer data, the recovered run produced **8,641 fire candidates**, **5,190 uncertain**, and **1,169 low-score** detections. The routing counts matched Colab exactly. The fire-candidate count exceeded the Colab reference of 8,277. A controlled refit with Colab's CatBoost version reproduced the local counts, and the two short-context snapshots agreed at float32 precision. The remaining cause of the score difference is unresolved. Domain-discriminator ROC-AUC of **0.990329** indicates substantial distribution shift. [Recovery report](recovery/thermosense/RECOVERY_REPORT.md) · [Regression comparison](data/ml/recovery/thermosense_amse/short_history/recovery_regression.json) · [Organizer predictions](data/ml/recovery/thermosense_amse/short_history/organizer_inference/classified_detections.parquet)

A separate local CatBoost experiment is saved under `data/ml/improved_v2`. Its stricter geographic-and-temporal test improved average precision over the reproduced V5-A baseline (0.651 vs 0.600). On the broader temporal test, average precision was lower (0.554 vs 0.575), while vegetation F1 was higher (0.442 vs 0.429). These results describe the local experiment. The recovered notebook output uses Priority Optimized. [Local CatBoost evaluation](data/ml/improved_v2/report.json)

## Incidents and footprint outputs

The recovered ST-DBSCAN run grouped **11,997 observations into eight clusters** and retained **3,003 isolated observations**. Its settings were a 2,000 m spatial radius, a six-hour time radius, and a minimum of eight observations. Incident intelligence identified three vegetation-fire candidates and five stationary-source candidates. EONET supplied 29 possible associations and zero close matches. [Clustered detections](data/ml/recovery/thermosense_amse/short_history/incidents/clustered_detections.parquet) · [Incident intelligence](data/ml/recovery/thermosense_amse/short_history/incidents/incident_intelligence.csv) · [EONET associations](data/ml/recovery/thermosense_amse/short_history/incidents/eonet_matches.csv)

| Candidate | Detections | Historical footprint | Operational footprint |
|---|---:|---:|---:|
| CLUSTER-0001 | 4,197 | 186.1834 km² | 46.3125 km² |
| CLUSTER-0007 | 2,800 | 83.6501 km² | 34.0169 km² |
| CLUSTER-0008 | 1,800 | 59.8353 km² | 27.6333 km² |

All six footprints are valid WGS84 GeoJSON Polygon or MultiPolygon features with coordinates ordered as longitude, latitude. They passed the post-reprojection topology checks, the 1% area-change limit, and the 1 m observation-coverage tolerance. They represent estimated thermal extent. [Historical GeoJSON](data/ml/recovery/thermosense_amse/short_history/incidents/footprints/historical_fire_footprints.geojson) · [Operational GeoJSON](data/ml/recovery/thermosense_amse/short_history/incidents/footprints/operational_fire_footprints.geojson)

The fresh demonstration reran inference and clustering on 261 observations and generated one valid 46.3125 km² MultiPolygon. [Demonstration GeoJSON](data/ml/recovery/thermosense_amse/short_history/demonstration/demo_fire_footprints.geojson) · [Four-panel figure](data/ml/recovery/thermosense_amse/short_history/demonstration/demo_pipeline.png) · [Interactive map](data/ml/recovery/thermosense_amse/short_history/demonstration/demo_map.html) · [Benchmark](data/ml/recovery/thermosense_amse/short_history/demonstration/demo_benchmark.csv)

## Handoff

1. Use the **operational GeoJSON** as the candidate footprint input for propagation and UAV trajectory planning. Carry through incident ID, snapshot time, scenario, revision, and quality flags.
2. Integrate the recovered scoring and incident pipeline into the backend and verify the interface against both downstream consumers. The recovery deliverables themselves are local notebook and research artifacts.
3. Use independently attributed fire events and matching perimeters to evaluate organizer classification and footprint accuracy. Those evaluations remain open.

The recovery runner can resume from saved estimator checkpoints. [Executed notebook](recovery/thermosense/training_recovery.ipynb) · [Reproduction instructions](recovery/thermosense/README.md) · [Deployment configuration](data/ml/recovery/thermosense_amse/short_history/final_selection/deployment_config.json) · [Environment lock](recovery/thermosense/environment.lock.txt) · [Artifact manifest](data/ml/recovery/artifact_manifest.json) · [Execution log](data/ml/recovery/execution.log)
