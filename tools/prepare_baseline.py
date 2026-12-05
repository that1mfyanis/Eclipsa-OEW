
from pathlib import Path
import pandas as pd
import json

SOURCE = Path("data/derived/thermal/all_features.csv")
OUTPUT = Path("data/ml/baseline_v1")

OUTPUT.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "frp_mw",
    "sensor",
    "confidence_level",
    "daynight"
]

CATEGORICAL = [
    "sensor",
    "confidence_level",
    "daynight"
]

LABEL_MAPPING = {
    "Stationary thermal source": 0,
    "Presumed vegetation fire": 1
}

print("Loading dataset...", flush=True)

df = pd.read_csv(
    SOURCE,
    usecols=["id", "split", "label"] + FEATURES,
    low_memory=False
)

# Encode target labels
df["target"] = df["label"].map(LABEL_MAPPING)

# Normalize categorical missing values
for col in CATEGORICAL:
    df[col] = df[col].fillna("UNKNOWN").astype(str)

# Preserve missing numerical values for CatBoost
df["frp_mw"] = pd.to_numeric(
    df["frp_mw"], errors="coerce"
)

print("\nPreparing supervised partitions...")

for split in ["train", "validation", "test"]:

    subset = df[
        (df["split"] == split) &
        (df["target"].notna())
    ].copy()

    subset["target"] = subset["target"].astype(int)

    assert subset["target"].nunique() == 2
    assert subset["id"].is_unique

    subset = subset[
        ["id"] + FEATURES + ["target"]
    ]

    subset.to_parquet(
        OUTPUT / f"{split}.parquet",
        index=False
    )

    print(f"\n{split.upper()}: {len(subset):,} rows")
    print(subset["target"].value_counts().to_string())

# Prepare unlabeled organizer data
inference = df[df["split"] == "inference"].copy()

assert inference["target"].isna().all()

inference = inference[["id"] + FEATURES]

inference.to_parquet(
    OUTPUT / "inference.parquet",
    index=False
)

print(f"\nINFERENCE: {len(inference):,} rows")

# Save model feature contract
schema = {
    "model_version": "baseline_v1",
    "features": FEATURES,
    "categorical_features": CATEGORICAL,
    "target": "target",
    "label_mapping": LABEL_MAPPING
}

with open(OUTPUT / "schema.json", "w") as f:
    json.dump(schema, f, indent=4)

print("\nDATASET PREPARATION SUCCESSFUL")
print(f"Output directory: {OUTPUT}")
