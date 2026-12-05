"""Train, compare and load a CatBoost classifier for the two inferred FIRMS classes."""

import argparse
import csv
import hashlib
import io
import json
import platform
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.metrics import (
    accuracy_score, average_precision_score, balanced_accuracy_score, brier_score_loss,
    confusion_matrix, f1_score, log_loss, precision_recall_curve, precision_score,
    recall_score, roc_auc_score,
)


LABEL_MAPPING = {"Stationary thermal source": 0, "Presumed vegetation fire": 1}
BASE = ("frp_mw", "sensor", "confidence_level", "daynight")
V5A = BASE + (
    "hot_days_7d", "hours_since_nearby_detection", "new_cell_fraction",
    "centroid_shift_m", "frp_change_mw", "land_cover", "tree_fraction_9", "crop_fraction_9",
)
CATEGORICAL = ("sensor", "confidence_level", "daynight", "land_cover", "previous_land_cover")
SHORT_CONTEXT = (
    "hours_since_nearby_detection", "detections_6h", "acquisition_times_6h", "satellites_6h",
    "continuity_hours", "new_cells", "new_cell_fraction", "previous_point_count",
    "current_point_count", "centroid_shift_m", "area_change_m2", "frp_change_mw", "comparison_gap_h",
)
LONG_CONTEXT = (
    "hot_days_7d", "hot_days_30d", "last_hot_days_ago", "stationary_baseline_days",
    "envelope_radius_m", "centroid_distance_m", "frp_baseline_mw", "frp_robust_z",
    "centroid_departure_m",
)
GEO_CONTEXT = ("land_cover", "tree_fraction_9", "crop_fraction_9", "previous_land_cover")
METEO_CONTEXT = ("humidity_pct", "humidity_change_24h_pp")
RICH = BASE + SHORT_CONTEXT + LONG_CONTEXT + GEO_CONTEXT + METEO_CONTEXT
FEATURE_SETS = {
    "colab_v1": BASE,
    "colab_v5a": V5A,
    "context": RICH,
    "context_regularized": RICH,
    "short_context": BASE + SHORT_CONTEXT + GEO_CONTEXT,
}
CONFIGS = {
    "colab_v1": {"depth": 6, "auto_class_weights": "Balanced"},
    "colab_v5a": {"depth": 6, "auto_class_weights": "Balanced"},
    "context": {"depth": 7, "scale_pos_weight": 2.0},
    "context_regularized": {"depth": 5, "l2_leaf_reg": 10, "scale_pos_weight": 2.0},
    "short_context": {"depth": 6, "l2_leaf_reg": 6, "scale_pos_weight": 2.0},
}
MODEL_VERSION = "thermosense_catboost_v2"


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def matrix(frame, features, *, guard_history):
    result = frame.reindex(columns=list(features)).copy()
    for name in result:
        if name in CATEGORICAL:
            result[name] = result[name].astype("string").fillna("UNKNOWN").astype(object)
        else:
            result[name] = pd.to_numeric(result[name], errors="coerce").replace([np.inf, -np.inf], np.nan)
    if guard_history and "history_span_days" in frame:
        span = pd.to_numeric(frame["history_span_days"], errors="coerce")
        masks = {
            "hot_days_7d": 7, "hot_days_30d": 30, "last_hot_days_ago": 30,
            **dict.fromkeys(LONG_CONTEXT[3:], 14),
        }
        for name, days in masks.items():
            if name in result:
                result.loc[~(span >= days), name] = np.nan
    return result


@dataclass
class Scorer:
    model: CatBoostClassifier
    features: tuple[str, ...]
    threshold: float
    version: str
    guard_history: bool

    @property
    def model_version(self):
        return self.version

    def score(self, frame):
        if len(frame) == 0:
            return np.empty(0, dtype=float)
        data = matrix(frame, self.features, guard_history=self.guard_history)
        return self.model.predict_proba(data)[:, 1]

    predict_scores = score


def load_model(folder):
    folder = Path(folder)
    schema = json.loads((folder / "schema.json").read_bytes())
    model_path = folder / "classifier.cbm"
    if file_hash(model_path) != schema["model_sha256"]:
        raise ValueError("Classifier file does not match its schema hash")
    model = CatBoostClassifier()
    model.load_model(str(model_path))
    features = tuple(schema["features"])
    threshold = float(schema["threshold"])
    if (tuple(model.feature_names_) != features or list(model.classes_) != [0, 1]
            or not 0 <= threshold <= 1 or schema["label_mapping"] != LABEL_MAPPING):
        raise ValueError("Model and schema have incompatible features, classes or threshold")
    return Scorer(model, features, threshold, schema["model_version"], schema["guard_history"])


def audit_partitions(frame, strict=False):
    limits = {"train": ("2023-01-01", "2024-01-01"), "validation": ("2024-02-01", "2024-07-01"),
              "test": ("2024-08-01", "2025-01-01")}
    eligible = frame[(frame["dataset"] == "archive") & frame["label"].isin(LABEL_MAPPING)].copy()
    if eligible["id"].isna().any() or not eligible["id"].is_unique:
        raise ValueError("Historical labeled rows need unique IDs")
    eligible["target"] = eligible["label"].map(LABEL_MAPPING).astype(int)
    eligible["as_of"] = pd.to_datetime(eligible["as_of"], utc=True, errors="raise")
    partitions = {}
    block_sets = {}
    audit = {}
    for name, (lo, hi) in limits.items():
        use = (eligible["as_of"] >= pd.Timestamp(lo, tz="UTC")) & (
            eligible["as_of"] < pd.Timestamp(hi, tz="UTC"))
        if strict:
            use &= eligible["split"] == name
        subset = eligible.loc[use].sort_values(["as_of", "id"], kind="stable")
        if set(subset["target"].unique()) != {0, 1}:
            raise ValueError(f"{name} has insufficient labeled examples")
        partitions[name] = subset
        block_sets[name] = set(zip(np.floor(subset["lat"]), np.floor(subset["lon"]), strict=True))
        audit[name] = {
            "rows": len(subset), "positives": int(subset["target"].sum()),
            "start": subset["as_of"].min().isoformat(), "end": subset["as_of"].max().isoformat(),
            "one_degree_blocks": len(block_sets[name]),
            "ordered_id_sha256": hashlib.sha256("\n".join(subset["id"]).encode()).hexdigest(),
        }
    overlaps = {f"{a}/{b}": len(block_sets[a] & block_sets[b])
                for a, b in (("train", "validation"), ("train", "test"), ("validation", "test"))}
    if strict and any(overlaps.values()):
        raise ValueError("Strict geographic blocks overlap")
    return partitions, {"partitions": audit, "spatial_overlap": overlaps}


def metrics(target, scores, threshold):
    pred = scores >= threshold
    return {
        "accuracy": accuracy_score(target, pred),
        "balanced_accuracy": balanced_accuracy_score(target, pred),
        "macro_f1": f1_score(target, pred, average="macro", zero_division=0),
        "vegetation_precision": precision_score(target, pred, zero_division=0),
        "vegetation_recall": recall_score(target, pred, zero_division=0),
        "vegetation_f1": f1_score(target, pred, zero_division=0),
        "roc_auc": roc_auc_score(target, scores),
        "average_precision": average_precision_score(target, scores),
        "log_loss": log_loss(target, scores, labels=[0, 1]),
        "brier": brier_score_loss(target, scores),
        "confusion_matrix_0_1": confusion_matrix(target, pred, labels=[0, 1]).tolist(),
        "threshold": float(threshold),
    }


def threshold_for(target, scores, min_recall=0.75):
    precision, recall, thresholds = precision_recall_curve(target, scores)
    valid = np.flatnonzero(recall[:-1] >= min_recall)
    # Precision first, then protect recall in tied operating points.
    best = max(valid, key=lambda i: (precision[i], recall[i], thresholds[i]))
    return float(thresholds[best])


def degrade_context(frame, rng):
    """Simulate short replay history and some missing input channels, with prior points preserved."""
    masked = frame.copy()
    masked["history_span_days"] = 4
    masked.loc[:, list(LONG_CONTEXT)] = np.nan
    for fields, fraction in [
        (("confidence_level",), 0.28), (("sensor",), 0.07), (("daynight",), 0.07),
        (("frp_mw",), 0.016), (METEO_CONTEXT, 0.15),
    ]:
        masked.loc[rng.random(len(masked)) < fraction, list(fields)] = None
    return masked


def fit_one(name, train, val, *, threads):
    features = FEATURE_SETS[name]
    guard = not name.startswith("colab_")
    x = matrix(train, features, guard_history=guard)
    xv = matrix(val, features, guard_history=guard)
    y = train["target"]
    if guard and any(f in features for f in LONG_CONTEXT):
        rng = np.random.default_rng(42)
        aug = train.iloc[rng.choice(len(train), size=len(train)//3, replace=False)]
        # Duplicate a deterministic subset with unavailable channels, preserving the labels.
        x = pd.concat([x, matrix(degrade_context(aug, rng), features, guard_history=True)], ignore_index=True)
        y = pd.concat([y, aug["target"]], ignore_index=True)
    model = CatBoostClassifier(
        iterations=550 if guard else 500,
        learning_rate=0.05,
        loss_function="Logloss",
        eval_metric="PRAUC" if guard else "AUC",
        early_stopping_rounds=55 if guard else 50,
        cat_features=[c for c in CATEGORICAL if c in features],
        random_seed=42,
        thread_count=threads,
        verbose=False,
        allow_writing_files=False,
        **CONFIGS[name],
    )
    model.fit(x, y, eval_set=(xv, val["target"]), use_best_model=True)
    scores = model.predict_proba(xv)[:, 1]
    score_threshold = threshold_for(val["target"], scores)
    return Scorer(model, features, score_threshold, MODEL_VERSION, guard)


def compare_archive(path, val):
    with ZipFile(path) as source:
        scores = pd.read_parquet(io.BytesIO(source.read("external_validation_scores.parquet")))
        leaderboard = list(csv.DictReader(io.StringIO(source.read("amse_v2_comparison.csv").decode())))
    keyed = scores.set_index("id", verify_integrity=True).reindex(val["id"])
    if len(scores) != len(val) or not np.array_equal(keyed["target"].to_numpy(), val["target"].to_numpy()):
        raise ValueError("Supplied Colab validation scores do not match the current temporal validation IDs and targets")
    measured = {}
    for col in ("amse_hard", "amse_soft", "amse_average"):
        p = keyed[col].to_numpy()
        measured[col] = {
            "at_0_5": metrics(val["target"], p, 0.5),
            "recall_operating_point": metrics(val["target"], p, threshold_for(val["target"], p)),
        }
    return {"zip_sha256": file_hash(path), "joined_by_id": measured,
            "recorded_validation_only": leaderboard,
            "note": "Original AMSE scores use an exact ID/target join. AMSE++ and Holistic table values are notebook-supplied validation summaries."}


def write_snapshot(output, scorer, report):
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as tmp:
        stage = Path(tmp)
        model_path = stage / "classifier.cbm"
        scorer.model.save_model(str(model_path))
        schema = {
            "model_version": scorer.version,
            "threshold": scorer.threshold,
            "guard_history": scorer.guard_history,
            "features": list(scorer.features),
            "categorical_features": [name for name in scorer.features if name in CATEGORICAL],
            "label_mapping": LABEL_MAPPING,
            "model_sha256": file_hash(model_path),
        }
        for name, payload in [("schema.json", schema), ("report.json", report)]:
            (stage / name).write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        checked = load_model(stage)
        if checked.version != scorer.version:
            raise RuntimeError("Classifier version round-trip failed")
        for name in ("classifier.cbm", "report.json", "schema.json"):
            (stage / name).replace(output / name)


def train(source, archive_zip, output, *, threads=4):
    source_columns = sorted(set(RICH) | {"dataset", "id", "split", "label", "as_of", "lat", "lon", "history_span_days"})
    frame = pd.read_parquet(source, columns=source_columns)
    parts, audit = audit_partitions(frame)
    train_rows, val, test = (parts[name] for name in ("train", "validation", "test"))
    stress = degrade_context(val, np.random.default_rng(100))
    experiments = {}
    candidates = {}
    for name in CONFIGS:
        model = fit_one(name, train_rows, val, threads=threads)
        candidates[name] = model
        validation = metrics(val["target"], model.score(val), model.threshold)
        stress_metrics = metrics(val["target"], model.score(stress), model.threshold)
        experiments[name] = {
            "parameters": CONFIGS[name],
            "features": list(model.features),
            "trees": model.model.tree_count_,
            "validation_at_0_5": metrics(val["target"], model.score(val), 0.5),
            "validation": validation,
            "masked_validation": stress_metrics,
        }
        print(f"{name}: validation AP={validation['average_precision']:.4f}, "
              f"short-history stress AP={stress_metrics['average_precision']:.4f}", flush=True)
    # Average precision (positive-class ranking) selects the recipe. Ties retain masked AP.
    chosen = max(candidates, key=lambda k: (experiments[k]["validation"]["average_precision"],
                                            experiments[k]["masked_validation"]["average_precision"]))
    champion = candidates[chosen]
    print(f"Selected {chosen}. Evaluating held-out test.", flush=True)
    names_for_comparison = list(dict.fromkeys(("colab_v1", "colab_v5a", chosen)))
    test_metrics = {}
    for name in names_for_comparison:
        model = candidates[name]
        prob = model.score(test)
        test_metrics[name] = {"operational": metrics(test["target"], prob, model.threshold),
                              "at_0_5": metrics(test["target"], prob, 0.5)}
    strict_parts, strict_audit = audit_partitions(frame, strict=True)
    strict_metrics = {}
    for name in names_for_comparison:
        model = fit_one(name, strict_parts["train"], strict_parts["validation"], threads=threads)
        prob = model.score(strict_parts["test"])
        strict_metrics[name] = metrics(strict_parts["test"]["target"], prob, model.threshold)
    organizers = frame[frame["dataset"] == "organizer"]
    organizer_scores = champion.score(organizers)
    report = {
        "model_version": MODEL_VERSION, "selected_recipe": chosen,
        "label_mapping": LABEL_MAPPING, "source_sha256": file_hash(source),
        "versions": {"python": platform.python_version(), **{p: version(p)
                      for p in ("catboost", "scikit-learn", "pandas", "numpy", "pyarrow")}},
        "model_selection": "Highest expanded validation average precision. Masked validation AP breaks ties.",
        "threshold_selection": "Maximum validation precision subject to recall >= 0.75, with higher recall on ties.",
        "temporal_audit": audit, "experiments": experiments, "heldout_temporal_test": test_metrics,
        "strict_audit": strict_audit, "heldout_strict_test": strict_metrics,
        "colab_archive_comparison": compare_archive(archive_zip, val),
        "organizer_inference": {
            "rows": len(organizers), "candidates": int((organizer_scores >= champion.threshold).sum()),
            "score_quantiles": dict(zip(("p10", "p50", "p90"), np.quantile(organizer_scores, [0.1, 0.5, 0.9]))),
            "history_days_range": [float(organizers["history_span_days"].min()),
                                   float(organizers["history_span_days"].max())],
        },
        "limitations": [
            "Targets are standard archive inferences. Scores concern presumed vegetation heat, including possible agricultural burning.",
            "The temporal report matches the Colab calendar slices and permits spatial overlap.",
            "Strict diagnostics train separate models on disjoint one-degree block partitions.",
            "Organizer rows are unlabeled and come from a different feature-coverage regime. Their candidate rate does not measure accuracy.",
            "Mask stress tests approximate missing channels while preserving observed short-term features and labels.",
        ],
    }
    report["selected_feature_importance"] = dict(sorted(
        zip(champion.features, map(float, champion.model.feature_importances_), strict=True),
        key=lambda item: -item[1]))
    write_snapshot(output, champion, report)
    print(json.dumps({"selected": chosen, "threshold": champion.threshold, "temporal_test": test_metrics,
                      "strict_test": strict_metrics}, indent=2), flush=True)
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--features", type=Path, default=Path("data/derived/thermal/all_features.parquet"))
    cli.add_argument("--colab-archive", type=Path, default=Path("ml/archives/thermosense_amse.zip"))
    cli.add_argument("--output", type=Path, default=Path("data/ml/improved_v2"))
    cli.add_argument("--threads", type=int, default=4)
    args = cli.parse_args()
    train(args.features, args.colab_archive, args.output, threads=args.threads)


if __name__ == "__main__":
    main()
