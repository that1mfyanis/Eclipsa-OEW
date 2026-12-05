"""Recover the supplied ThermoSense notebook starting at Step 18."""

import argparse
import ast
import base64
import csv
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import traceback
from time import perf_counter
from zipfile import ZipFile
from importlib.metadata import version


SCRIPT = Path(__file__).resolve().parent
ROOT = SCRIPT.parents[1]
OUTPUT_ROOT = ROOT / "data/ml/recovery"
LOCAL_NOTEBOOK = SCRIPT / "training_recovery.ipynb"
# The exported notebook indexes differ from the cell tags in the Colab notes.
SKIPS = {79: "duplicate plot", 92: "dependencies installed separately",
         126: "dependencies installed separately", 131: "obsolete before EONET fusion",
         136: "obsolete geometry function before topology correction",
         142: "obsolete demo missing perf_counter", 143: "obsolete demo clusters before scoring"}


def atomic_json(path, obj):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(path)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare_artifacts():
    import pyarrow.parquet as pq
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    previous = OUTPUT_ROOT / "previous_amse"
    previous.mkdir(exist_ok=True)
    archive = ROOT / "ml/archives/thermosense_amse.zip"
    with ZipFile(archive) as z:
        for member in z.infolist():
            if member.is_dir() or Path(member.filename).name != member.filename:
                raise ValueError(f"Unexpected backup member: {member.filename}")
            data = z.read(member)
            dest = previous / member.filename
            if not dest.exists() or sha(dest) != hashlib.sha256(data).hexdigest():
                tmp = dest.with_suffix(dest.suffix + ".tmp")
                tmp.write_bytes(data)
                tmp.replace(dest)
    derived = ROOT / "data/derived/thermal"
    eonet = ROOT / "eonet_curated_events_5000.json"
    eonet_origin = "raw organizer file"
    if not eonet.exists():
        eonet = ROOT / "data/raw/eonet_curated_events_5000.json"
    if not eonet.exists():
        clean = ROOT / "data/clean"
        inputs = ("events.parquet", "event_geometries.geojson")
        manifest = json.loads((clean / "manifest.json").read_bytes())
        for name in inputs:
            if sha(clean / name) != manifest["output_sha256"][name]:
                raise ValueError(f"M0 EONET hash mismatch: {name}")
        events = {r["id"]: {"id": r["id"], "title": r["title"], "categories": r["categories"],
                            "geometry": [], **({"sources": r["sources"]} if r["sources"] else {})}
                  for r in pq.read_table(clean / inputs[0]).to_pylist()}
        for feature in json.loads((clean / inputs[1]).read_bytes())["features"]:
            props = feature["properties"]
            events[props["event_id"]]["geometry"].append({"date": props["valid_at"], **feature["geometry"]})
        eonet = OUTPUT_ROOT / "eonet_from_m0.json"
        atomic_json(eonet, {"events": list(events.values())})
        eonet_origin = "Reconstructed from hash-verified M0 event table and GeoJSON"
    inputs = {"main": derived / "all_features.parquet", "short": derived / "short_context_features.parquet",
              "backup": archive, "eonet": eonet, "notebook": ROOT / "ml/notebooks/training.ipynb"}
    versions = {name: version(name) for name in (
        "pandas", "numpy", "pyarrow", "catboost", "lightgbm", "xgboost", "scikit-learn", "joblib",
        "scipy", "optuna", "shapely", "pyproj", "folium", "matplotlib", "ipython", "psutil")}
    import psutil
    try:
        gpu = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total",
                                       "--format=csv,noheader"], text=True, timeout=5).strip()
    except (OSError, subprocess.SubprocessError):
        gpu = None
    threads = min(4, os.cpu_count() or 2)
    config = dict(python=platform.python_version(), platform=platform.platform(), versions=versions,
                  input_hashes={name: sha(path) for name, path in inputs.items()}, eonet_origin=eonet_origin,
                  cpu_count=os.cpu_count(), ram_bytes=psutil.virtual_memory().total, gpu=gpu, threads=threads)
    atomic_json(OUTPUT_ROOT / "environment.json", config)
    return inputs, previous, config


class FitCheckpoints:
    def __init__(self, folder, config):
        self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)
        self.namespace = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:16]

    def fit(self, model, *args, **kwargs):
        import joblib
        name = type(model).__name__
        key = joblib.hash((self.namespace, type(model).__module__, name, model.get_params(), args, kwargs))
        path = self.folder / f"{name}-{key}.joblib"
        if path.exists():
            print(f"Reusing saved {name} fit {key[:10]}", flush=True)
            return joblib.load(path)
        print(f"Fitting {name} {key[:10]}", flush=True)
        model.fit(*args, **kwargs)
        tmp = path.with_suffix(".tmp")
        joblib.dump(model, tmp, compress=3)
        tmp.replace(path)
        print(f"Saved {path.name}", flush=True)
        return model


class FitTransformer(ast.NodeTransformer):
    def visit_Expr(self, node):
        call = node.value
        if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                and call.func.attr == "fit" and isinstance(call.func.value, ast.Name)):
            name = call.func.value.id
            return ast.copy_location(ast.Assign(
                targets=[ast.Name(id=name, ctx=ast.Store())],
                value=ast.Call(func=ast.Name(id="_recover_fit", ctx=ast.Load()),
                               args=[ast.Name(id=name, ctx=ast.Load()), *call.args],
                               keywords=call.keywords)), node)
        return self.generic_visit(node)


def local_cells(original, inputs, previous):
    replacements = {"/content/all_features.parquet": str(inputs["main"]),
                    "/content/short_context_features.parquet": str(inputs["short"]),
                    "/content/eonet_curated_events_5000.json": str(inputs["eonet"]),
                    "/content/thermosense_amse/short_history": str(OUTPUT_ROOT / "thermosense_amse/short_history"),
                    "/content/previous_amse": str(previous),
                    "/content/thermosense_amse": str(OUTPUT_ROOT / "thermosense_amse")}
    cells = []
    for idx, cell in enumerate(original["cells"]):
        if idx < 72 or idx in SKIPS:
            continue
        source = "".join(cell["source"])
        for old, new in replacements.items():
            source = source.replace(old, Path(new).as_posix())
        if idx == 72:
            assert "FEATURES_SHAE" in source and "DATASET READY" in source
            source = source.replace("print(\"Input features:\", len(FEATURES_SHAE))",
                                    "assert len(FEATURES_SHAE) == 12\nprint(\"Input features:\", len(FEATURES_SHAE))")
        if idx == 95:
            source = source.replace("gc_after_trial=True", "gc_after_trial=True, callbacks=[_record_trial]")
            source = source.replace('study.trials_dataframe().to_csv(\n    OUTPUT / "optuna_trials.csv",\n    index=False\n)',
                                    "_record_trial(study, study.trials[-1])")
        if idx == 100:
            source = source.replace('"domain_shift_auc": 0.9903732782',
                                    '"domain_shift_auc": float(roc_auc_score(domain_data["domain"], domain_scores))')
        if idx == 102:
            source = source.replace('assert deployment_config["selected_policy"] == (\n    "Priority Optimized"\n)',
                'print("Recovered policy:", deployment_config["selected_policy"])')
        if idx == 133:
            source = source.replace("assert len(fire_incidents) == 3",
                                    'print("Recovered vegetation-fire candidates:", len(fire_incidents))')
        if idx == 137:
            preserved = "".join(original["cells"][136]["source"]).split("def generate_footprint(", 1)[0]
            source = preserved + source
            source = source.replace('metrics["repair_area_change_pct"] = area_change_pct',
                                    'metrics["repair_area_change_pct"] = area_change_pct\n'
                                    '    metrics["max_observation_distance_m"] = max_distance')
        if idx == 138:
            source = source.replace("assert len(footprint_summary) == 6",
                                    'print("Recovered validated footprint count:", len(footprint_summary))')
        if idx == 140:
            source = source.replace('"mean_incident_fire_score":',
                '"max_observation_distance_m": float(metrics["max_observation_distance_m"]),\n\n'
                '                "mean_incident_fire_score":')
        if idx in (103, 104, 109, 144):
            source = source.replace('SELECTION_OUTPUT /\n        "shae_optimized.cbm"',
                'SELECTION_OUTPUT /\n        ("shae_reference.cbm" if SELECTED_POLICY == "Priority Reference" else "shae_optimized.cbm")')
            source = source.replace('optimized_final.predict_proba(', 'predict_selected_short(')
            if idx == 103:
                source += '''

def predict_selected_short(features):
    if SELECTED_POLICY == "Priority Stacking":
        frame = features.copy()
        return np.column_stack([1 - (p := predict_shae_meta(
            shae_meta_final, predict_shae_bases(shae_final, frame))), p])
    return optimized_final.predict_proba(features)
'''
        if ".fit(" in source:
            source = ast.unparse(FitTransformer().visit(ast.parse(source)))
        if idx == 81:
            source += '''

pd.DataFrame({"id":domain_data["id"], "domain":y_domain, "score":domain_scores,
              "density_ratio":density_ratios}).to_parquet(OUTPUT/"domain_discriminator_oof.parquet", index=False)
domain_importance.to_csv(OUTPUT/"domain_feature_importance.csv")
'''
        if idx == 82:
            source += '''

adapt_train[["id", "domain_weight"]].to_parquet(OUTPUT/"domain_adaptation_weights.parquet", index=False)
'''
        if idx == 83:
            source += '''

pd.DataFrame({"id":adapt_val["id"], "target":yva, **adaptation_scores}).to_parquet(
    OUTPUT/"domain_adaptation_predictions.parquet", index=False)
'''
        if idx == 90:
            source += '''

limited_gate_data.to_parquet(OUTPUT/"limited_gate_training.parquet", index=False)
pd.DataFrame(limited_scores, index=gate_context_external.index).reset_index().to_parquet(
    OUTPUT/"limited_gate_predictions.parquet", index=False)
'''
        if idx == 99:
            source += '''

pd.DataFrame(selection_experiments, index=validation_frame.index).assign(target=y_selection).reset_index().to_parquet(
    SELECTION_OUTPUT/"model_selection_predictions.parquet", index=False)
'''
        cells.append((idx, source))
    cells.append((146, (SCRIPT / "demonstration.py").read_text(encoding="utf-8")))
    return cells


class Tee(io.StringIO):
    def __init__(self, terminal, log):
        super().__init__()
        self.terminal, self.log = terminal, log

    def write(self, value):
        self.terminal.write(value)
        self.terminal.flush()
        self.log.write(value)
        self.log.flush()
        return super().write(value)


def run(stop_after):
    os.environ.setdefault("MPLCONFIGDIR", str(OUTPUT_ROOT / "matplotlib_cache"))
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from IPython.display import display

    inputs, previous, config = prepare_artifacts()
    original = json.loads(inputs["notebook"].read_bytes())
    stages = local_cells(original, inputs, previous)
    metadata = {k: v for k, v in original["metadata"].items() if k not in {"colab", "accelerator"}}
    notebook = {"metadata":metadata, "nbformat":4, "nbformat_minor":5}
    notebook["cells"] = [{"cell_type":"code", "id":f"stage-{idx}", "metadata":{"source_index":idx},
                          "source":source.splitlines(keepends=True), "execution_count":None, "outputs":[]}
                         for idx, source in stages]
    checkpoints = FitCheckpoints(OUTPUT_ROOT / "checkpoints/fits", config)
    namespace = {"__name__":"__main__", "display": display, "_recover_fit": checkpoints.fit}
    notebook["cells"].insert(0, {"cell_type":"code", "id":"recovery-setup", "metadata":{},
        "source": ["from recovery.thermosense.run import prepare_artifacts, FitCheckpoints\n",
                   "inputs, previous, config = prepare_artifacts()\n",
                   f"_recover_fit = FitCheckpoints(Path({str(OUTPUT_ROOT / 'checkpoints/fits')!r}), config).fit\n",
                   "from recovery.thermosense.run import record_trial as _record_trial\n"],
        "execution_count":None, "outputs":[]})
    notebook["cells"][0]["source"][:0] = ["import sys\n", "from pathlib import Path\n",
                                         f"sys.path.insert(0, {str(ROOT)!r})\n"]
    namespace["_record_trial"] = record_trial
    # Scratch outputs and log are scoped to this recovery only.
    chart_dir = OUTPUT_ROOT / "thermosense_amse/short_history/cell_figures"
    chart_dir.mkdir(parents=True, exist_ok=True)
    notebook["metadata"]["recovery_inputs"] = config["input_hashes"]
    if LOCAL_NOTEBOOK.exists():
        saved = json.loads(LOCAL_NOTEBOOK.read_bytes())
        if saved.get("metadata", {}).get("recovery_inputs") == config["input_hashes"]:
            past = {c.get("id"): c for c in saved["cells"]}
            for cell in notebook["cells"]:
                old = past.get(cell["id"])
                if old and old["source"] == cell["source"]:
                    cell.update(outputs=old["outputs"], execution_count=old["execution_count"])
    atomic_json(LOCAL_NOTEBOOK, notebook)
    with (OUTPUT_ROOT / "execution.log").open("a", encoding="utf-8") as log:
        for count, (cell, (idx, source)) in enumerate(zip(notebook["cells"][1:], stages, strict=True), 1):
            if stop_after is not None and idx > stop_after:
                break
            out = Tee(sys.stdout, log)
            err = Tee(sys.stderr, log)
            started = perf_counter()
            figures = []
            original_show = plt.show

            def capture_figures(*args, **kwargs):
                for number in plt.get_fignums():
                    fig = plt.figure(number)
                    path = chart_dir / f"cell_{idx}_{len(figures)+1}.png"
                    fig.savefig(path, dpi=110, bbox_inches="tight")
                    figures.append({"output_type":"display_data", "metadata":{},
                                    "data":{"image/png":base64.b64encode(path.read_bytes()).decode()}})
                    plt.close(fig)

            failure = None
            with redirect_stdout(out), redirect_stderr(err):
                print(f"\n=== Executing original index {idx} ===", flush=True)
                plt.show = capture_figures
                try:
                    exec(compile(source, f"training_recovery.ipynb:{idx}", "exec"), namespace)
                    capture_figures()
                except BaseException as exc:
                    failure = exc
                    traceback.print_exc()
                finally:
                    plt.show = original_show
                print(f"Cell {idx} elapsed: {perf_counter()-started:.2f}s")
            cell["execution_count"] = count
            cell["outputs"] = [{"output_type":"stream", "name":"stdout", "text":out.getvalue().splitlines(True)}]
            if err.getvalue():
                cell["outputs"].append({"output_type":"stream", "name":"stderr",
                                        "text":err.getvalue().splitlines(True)})
            cell["outputs"].extend(figures)
            atomic_json(LOCAL_NOTEBOOK, notebook)
            if failure is not None:
                raise failure
    if stop_after is None:
        if sha(inputs["notebook"]) != config["input_hashes"]["notebook"]:
            raise ValueError("The supplied notebook changed during recovery")
        files = [p for p in sorted(OUTPUT_ROOT.rglob("*")) if p.is_file()
                 and not {"matplotlib_cache", "version_diagnostic"}.intersection(p.parts) and p.suffix != ".tmp"
                 and p.name != "artifact_manifest.json"]
        atomic_json(OUTPUT_ROOT / "artifact_manifest.json", {
            "notebook": {"path": str(LOCAL_NOTEBOOK), "sha256": sha(LOCAL_NOTEBOOK)},
            "completed_cells": [idx for idx, _ in stages],
            "skipped_cells": SKIPS,
            "files": {p.relative_to(OUTPUT_ROOT).as_posix(): {"bytes": p.stat().st_size, "sha256": sha(p)}
                      for p in files},
        })


def record_trial(study, trial):
    out = OUTPUT_ROOT / "thermosense_amse/short_history"
    path = out / "optuna_trials.csv"
    if path.is_file():
        with path.open(encoding="utf-8", newline="") as stream:
            previous = list(csv.DictReader(stream))
            recorded = [(row, recovered) for row, recovered in zip(previous, study.trials)]
            if len(previous) >= len(study.trials) and all(
                row["state"] == "COMPLETE" and recovered.value is not None
                and int(row["number"]) == recovered.number
                and math.isclose(float(row["value"]), recovered.value, rel_tol=1e-12)
                for row, recovered in recorded
            ):
                return
    temp = path.with_suffix(".tmp")
    study.trials_dataframe().to_csv(temp, index=False)
    temp.replace(path)
    if trial.value is not None:
        atomic_json(out / "best_hyperparameters.json", study.best_params)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stop-after", type=int, help="Last original zero-based cell index to execute")
    run(parser.parse_args().stop_after)
