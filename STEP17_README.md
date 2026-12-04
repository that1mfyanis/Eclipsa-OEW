# ThermoSense Step 17 — short-context features

This additive patch does not modify existing models or incident modules.
Extract at the repository root (`track2_earthwatch`), retaining the included paths.
The generated CSV and report tables were calculated from the earlier project
archive (204,873 observations, 79 source columns; label and split counts
match the notebook). The current repository may have changed; regenerate
from its own canonical feature table to verify.

In WSL, activate the existing ML environment and run:

```bash
source ~/.venvs/oew_ml/bin/activate
python -m pip install scipy
python -m unittest backend.tests.test_short_context -v
python -m backend.app.modules.classification.short_context
```

The last command reads `data/derived/thermal/all_features.parquet` and writes
`data/derived/thermal/short_context_features.parquet` plus compatibility reports.
It requires pandas >= 2, NumPy, SciPy and pyarrow. A CSV input/output also works:

```bash
python -m backend.app.modules.classification.short_context --input data/derived/thermal/all_features.csv --output data/derived/thermal/short_context_features.parquet
```

Use a one-to-one join on `id`. Do not replace the existing feature table.
Archive observations are grouped by UTC epoch-aligned 96-hour blocks within
dataset/scenario/revision, while organizer replay starts at the first recorded
acquisition in its own stream. Maximum lookback is 72 hours, with strictly
earlier timestamps only. Missing history is null; completed windows with no
recorded activity are zero, not proof of no fire. Same timestamp points are
excluded. The 1 km radius is a prototype parameter. The supplied README states
that as_of represents acquisition UTC time, not live receipt time.

Eight focused tests passed. Full repository tests were not executed against
the latest project because imported modules were not included in the current
upload. The CSV has 204,873 rows and 9 columns. Parquet generation was not run
here because pyarrow was unavailable.

Do not train the sixth specialist yet. Acquisition frequency remains different.
No test performance was evaluated, no models were deserialized, and no
organizer labels were inferred.
