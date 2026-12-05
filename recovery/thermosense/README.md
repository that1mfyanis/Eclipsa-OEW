# ThermoSense notebook recovery

The local runner starts at Step 18, source index 72 of [ml/notebooks/training.ipynb](../../ml/notebooks/training.ipynb). It executes the subsequent research cells in notebook order. The exported notebook uses zero-based indexes. Source index 132 creates `fused_incidents` before index 133 reads it. Index 137 includes the original projection helper and the corrected post-projection repair. Index 138 runs that implementation for historical and recent observations. Index 144 performs fresh inference before clustering. Index 145 generates the demonstration footprint. An additional cell saves the map, four-panel figure, benchmark and regression comparison.

The runner skips the duplicate plot at index 79, Colab dependency commands at 92 and 126, the pre-fusion copy at 131, the superseded footprint definition and loop at 136, and the two failed demonstration attempts at 142 and 143. The training fits, folds, search space, random seeds, and feature definitions come from the original cells. If validation selects a different priority policy, later cells use the recovered policy consistently and the report records the deviation.

Run from the project root with Python 3.12. The existing `.venv` was used for the recovery.

```powershell
.\.venv\Scripts\python.exe -m pip install -r recovery/thermosense/environment.lock.txt
.\.venv\Scripts\python.exe -u -m recovery.thermosense.run
```

Run the same command after an interruption. It replays notebook state using fitted estimators saved individually in `data/ml/recovery/checkpoints/fits`. Checkpoint identity includes the data and notebook hashes, library versions, model parameters and fit inputs. The original seeded Optuna search replays its completed fits and persists the trials table after each completed trial. Intermediate notebook outputs and figures are saved as each cell finishes. Use `--stop-after 72` to check the inputs independently.

The recovered outputs are under `data/ml/recovery/thermosense_amse/short_history`. The earlier five specialist stacks, prior gating models and exported scores are copied from the supplied backup into `data/ml/recovery/previous_amse`. The environment and input provenance are in `data/ml/recovery/environment.json`, and the execution log is `data/ml/recovery/execution.log`. When the raw EONET input is unavailable, the runner reconstructs the required feed from the hash-verified M0 events and geometries.

The test and regression reports evaluate FIRMS-inferred classes. The organizer observations remain unlabeled. GeoJSON boundaries represent estimated thermal footprints. Their records carry domain-shift and evidence limitations for review.
