import pandas as pd
import numpy as np

print("Reading dataset header...", flush=True)

path = "data/derived/thermal/all_features.csv"

columns = pd.read_csv(path, nrows=0).columns.tolist()

print(f"\nTotal columns: {len(columns)}")

for i, col in enumerate(columns, 1):
    print(f"{i:2}. {col}")

features = [
    "frp_mw",
    "sensor",
    "confidence_level",
    "daynight",
    "hot_days_30d",
    "history_span_days",
    "last_hot_days_ago",
    "detections_6h",
    "acquisition_times_6h",
    "satellites_6h",
    "continuity_hours",
    "new_cells",
    "centroid_shift_m",
    "area_change_m2_h",
    "frp_change_mw",
    "comparison_gap_h",
    "land_cover",
    "tree_fraction_9",
    "crop_fraction_9",
    "humidity_pct",
]

available = [f for f in features if f in columns]

print("\nLoading selected features...", flush=True)

df = pd.read_csv(
    path,
    usecols=available + ["label", "split"],
    low_memory=False
)

train = df[
    (df["split"] == "train") &
    (df["label"].isin([
        "Presumed vegetation fire",
        "Stationary thermal source"
    ]))
]

inference = df[df["split"] == "inference"]

print("\nTraining rows:", len(train))
print("Inference rows:", len(inference))

report = []

for feature in available:
    report.append({
        "feature": feature,
        "train_available_%": round(
            train[feature].notna().mean() * 100, 2
        ),
        "inference_available_%": round(
            inference[feature].notna().mean() * 100, 2
        ),
        "train_unique": train[feature].nunique(),
        "inference_unique": inference[feature].nunique()
    })

report = pd.DataFrame(report)

print("\nFEATURE COMPATIBILITY REPORT")
print(report.to_string(index=False))

print("\nNUMERICAL FEATURE MEDIANS")

for feature in available:
    if pd.api.types.is_numeric_dtype(train[feature]):
        print(
            f"{feature:30} "
            f"Train: {train[feature].median():12.2f} "
            f"Inference: {inference[feature].median():12.2f}"
        )