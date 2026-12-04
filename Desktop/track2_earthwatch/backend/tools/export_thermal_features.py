"""Write inspectable CSVs from a verified full feature bundle."""

import argparse
import csv
import json
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq

from backend.app.modules.ingestion.export import csv_cell


FIRMS_LABELS = {"static_land": "Stationary thermal source",
                "presumed_vegetation": "Presumed vegetation fire",
                None: "Unlabeled"}


def verified_path(bundle, report, name):
    path = bundle/name
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != report["output_sha256"][name]:
            raise ValueError(f"Hash mismatch: {path}")
    return path


def verified_table(bundle, report, name):
    return pq.ParquetFile(verified_path(bundle, report, name))


def export(bundle):
    report = json.loads((bundle/"report.json").read_bytes())
    if report["inputs"]["stride"] != 1:
        raise ValueError("Select a full feature bundle (archive stride 1)")
    if "viirs-snpp_2021_Algeria.csv" in report["inputs"].get("external", {}):
        raise ValueError("Select the 2023–2024 feature bundle for the FIRMS labels")
    weak = verified_table(bundle, report, "weak_labels.parquet").read(columns=["id", "weak_target"])
    weak_by_id = {r["id"]:r["weak_target"] for r in weak.to_pylist()}
    with TemporaryDirectory(dir=bundle.parent) as tmp:
        staging = Path(tmp)
        base_schema = verified_table(bundle, report, "archive_features.parquet").schema_arrow
        schema = pa.schema([pa.field("dataset", pa.string()), pa.field("label", pa.string()), *base_schema])
        with (staging/"all_features.csv").open("w", newline="", encoding="utf-8") as combined, \
                pq.ParquetWriter(staging/"all_features.parquet", schema, compression="zstd") as parquet:
            writer = csv.writer(combined)
            writer.writerow(schema.names)
            for domain in ("archive", "organizer"):
                table = verified_table(bundle, report, f"{domain}_features.parquet")
                if table.schema_arrow != base_schema:
                    raise ValueError("Feature table schemas differ")
                with (staging/f"{domain}_features.csv").open("w", newline="", encoding="utf-8") as single:
                    single_writer = csv.writer(single)
                    single_writer.writerow(schema.names[1:])
                    for batch in table.iter_batches(batch_size=2048):
                        targets = []
                        for row in batch.to_pylist():
                            weak_target = weak_by_id.get(row["id"]) if domain == "archive" else None
                            label = FIRMS_LABELS[weak_target]
                            targets.append(label)
                            cells = [label, *(csv_cell(row[k]) for k in base_schema.names)]
                            single_writer.writerow(cells)
                            writer.writerow([domain, *cells])
                        parquet.write_table(pa.Table.from_arrays(
                            [pa.array([domain]*batch.num_rows), pa.array(targets), *batch.columns], schema=schema))
        for path in staging.iterdir():
            path.replace(bundle.parent/path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    export(parser.parse_args().bundle)
