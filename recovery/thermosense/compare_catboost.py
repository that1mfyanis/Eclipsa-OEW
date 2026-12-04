"""Isolate the deployed short-history fit under Colab's CatBoost version."""

import json
import sys
from pathlib import Path

from .run import FitCheckpoints, LOCAL_NOTEBOOK, OUTPUT_ROOT, atomic_json


def main():
    sys.path.insert(0, str(OUTPUT_ROOT / "version_diagnostic"))
    import catboost
    import pandas as pd
    if catboost.__version__ != "1.2.10":
        raise ValueError("Install the archived CatBoost version into recovery/version_diagnostic")
    notebook = json.loads(LOCAL_NOTEBOOK.read_bytes())
    sources = {c["id"]: "".join(c["source"]) for c in notebook["cells"]}
    root = OUTPUT_ROOT.with_name("recovery_diagnostic")
    state = {"_recover_fit": FitCheckpoints(root / "fits", {
        "catboost": catboost.__version__, "inputs": notebook["metadata"]["recovery_inputs"]}).fit}
    for idx in (72, 73, 94):
        exec(compile(sources[f"stage-{idx}"], f"version_check:{idx}", "exec"), state)
    source = OUTPUT_ROOT / "thermosense_amse/short_history"
    hp = json.loads((source / "best_hyperparameters.json").read_bytes())
    train = state["train_shae"]
    target = train["target"].to_numpy()
    model = state["_recover_fit"](state["build_optimized_model"](hp), state["prepare_features"](train), target,
        cat_features=state["CATEGORICAL_SHAE"], sample_weight=state["make_training_weights"](target, hp["balance_power"]))
    model.save_model(str(root / "shae_optimized_catboost_1.2.10.cbm"))
    classified = pd.read_parquet(source / "organizer_inference/classified_detections.parquet").set_index("id")
    short_mask = classified["selected_expert"].eq("short_history")
    case = state["df"].set_index("id").loc[classified.index[short_mask]]
    updated = classified["fire_score"].copy()
    updated.loc[short_mask] = model.predict_proba(state["prepare_features"](case))[:,1]

    def summarize(scores, lo, hi):
        return dict(FIRE_CANDIDATE=int((scores >= hi).sum()), LOW_FIRE_SCORE=int((scores < lo).sum()),
                    UNCERTAIN=int(((scores >= lo) & (scores < hi)).sum()))

    lo, hi = .13006348866851256, .708510998924986
    report = {
        "controlled_change": "Refit only the selected short-history expert with the archived CatBoost version. "
                             "Training rows, hyperparameters, seed and fallback predictions are held fixed.",
        "archived_catboost_version": catboost.__version__,
        "colab_thresholds_for_both_scores": [lo, hi],
        "current_run_at_colab_thresholds": summarize(classified["fire_score"], lo, hi),
        "version_comparison_at_colab_thresholds": summarize(updated, lo, hi),
        "short_history_mean_scores": {"current": float(classified.loc[short_mask,"fire_score"].mean()),
                                      "version_comparison": float(updated.loc[short_mask].mean()),
                                      "colab_report": .6934869614392982},
    }
    pd.DataFrame({"recovery_score":classified.fire_score,
                  "catboost_1_2_10_score":updated}).reset_index().to_parquet(root/"scores.parquet",index=False)
    atomic_json(root / "comparison.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
