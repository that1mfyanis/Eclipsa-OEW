# ThermoSense recovery results

The local notebook executed 68 cells from Step 18 through the added demonstration. All ten Optuna trials completed and recovered the Colab winning hyperparameters. The final replay loaded cached estimators from disk. There are 50 unique fitted-estimator checkpoints.

| Independent temporal test | Recovery | Colab reference |
|---|---:|---:|
| Observations | 40,163 | 40,163 |
| ROC-AUC | 0.719770 | 0.719874 |
| Average precision | 0.438148 | 0.438106 |
| Log loss | 0.395895 | 0.395730 |
| Sensitive recall | 72.88% | 72.96% |
| High-score precision | 74.60% | 74.47% |

**Priority Optimized** won validation. Its recovered frozen thresholds are 0.13005080244544004 and 0.7120314733377593. The domain discriminator reached ROC-AUC 0.990329. The very high domain AUC shows that historical and organizer records are readily distinguishable in the input features.

Organizer routing matched Colab with 12,417 short-history, 1,561 geographic and 1,022 thermal selections. The recovered decisions are 8,641 fire candidates, 5,190 uncertain and 1,169 low-score observations. The short-history expert's mean organizer score moved from 0.693487 in Colab to 0.707704 locally. Applying the Colab thresholds to the recovered scores yields 8,668 candidates, so the threshold change accounts for 27 fewer candidates in the recovered run. The score shift is concentrated in the retrained expert. The backup records CatBoost 1.2.10, and the recovered Windows run used 1.2.8. Archived scikit-learn and XGBoost fallback models loaded with version warnings. The fallback routes and mean scores reproduced the recorded values to six decimal places.

A controlled refit under CatBoost 1.2.10 on Windows reproduced the local mean and all three local decision counts at the Colab thresholds. The Step 17 backup CSV and current short-context Parquet have identical IDs and identical feature values at float32 precision. These checks narrow the difference to the reproduced short-history fit or its original execution context. The remaining source of the Colab score difference is unresolved. [Version comparison](../../data/ml/recovery_diagnostic/comparison.json) · [Short-context comparison](../../data/ml/recovery_diagnostic/short_context_comparison.json)

Clustering reproduced eight clusters with 11,997 members and 3,003 isolated detections. The incident engine identified three vegetation-fire candidates with 4,197, 2,800 and 1,800 detections. The other five clusters received stationary-source candidate decisions. EONET fusion found 29 possible associations and zero close matches from 1,273 eligible wildfire geometries. EONET input was reconstructed from the M0 outputs with manifest-verified hashes.

The historical and operational layers contain three valid geometries each. The fresh demonstration used 261 observations, formed one cluster and yielded a valid MultiPolygon with area 46.3125 km². Its classification yielded 135 candidates, 117 uncertain and 9 low-score observations. Every exported footprint passed the 1% area-preservation and 1-metre coverage checks. The geometries describe estimated thermal activity. Organizer accuracy and independent incident confirmation remain unverified.

The [recovered notebook](training_recovery.ipynb), [artifact manifest](../../data/ml/recovery/artifact_manifest.json), and [regression comparison](../../data/ml/recovery/thermosense_amse/short_history/recovery_regression.json) give the complete audit. The [execution log](../../data/ml/recovery/execution.log) records the initial missing projection helper and the successful cached replay that restored it.
