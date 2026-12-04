"""Three-class detection targets. A missing target is distinct from all three classes."""

import csv

from enum import Enum


class MLClass(str, Enum):
    VEGETATION_FIRE = "VEGETATION_FIRE"
    STATIONARY_SOURCE = "STATIONARY_SOURCE"


class OperationalClass(str, Enum):
    WILDFIRE_CANDIDATE = "WILDFIRE_CANDIDATE"
    AGRICULTURAL_FIRE = "AGRICULTURAL_FIRE"
    STATIONARY_SOURCE = "STATIONARY_SOURCE"
    NOISE = "NOISE"
    UNKNOWN = "UNKNOWN"


# Existing annotations and the original geometry preview use these strings.
REAL_FIRE = "REAL FIRE"
AGRICULTURAL_FIRE = "AGRICULTURAL FIRE"
STATIC_HEAT_POINT = "STATIC HEAT POINT"
CLASSES = (REAL_FIRE, AGRICULTURAL_FIRE, STATIC_HEAT_POINT)
LABEL_COLUMNS = ("label", "label_grade", "label_source")


def read_reviews(path):
    reviews = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = ["dataset", "id", "label", "label_source"]
        if sorted(reader.fieldnames or []) != sorted(columns):
            raise ValueError(f"Expected annotation columns {columns}")
        for line, row in enumerate(reader, 2):
            if None in row or any(not (row[col] or "").strip() for col in columns):
                raise ValueError(f"Incomplete annotation on line {line}")
            domain, rid, label, source = (row[col].strip() for col in columns)
            key = domain, rid
            if domain not in {"archive", "organizer"} or label not in CLASSES or key in reviews:
                raise ValueError(f"Invalid or repeated annotation on line {line}: {key}, {label}")
            reviews[key] = label, "REVIEWED", source
    return reviews


def target_for(row, domain, reviews, inferred_static, wildfire_matches=None):
    key = domain, row["id"]
    if key in reviews:
        return reviews.pop(key)
    if wildfire_matches and key in wildfire_matches:
        return wildfire_matches[key]
    if domain == "archive" and row["id"] in inferred_static:
        return STATIC_HEAT_POINT, "FIRMS_INFERRED", f"{row['source']}#row={row['source_row']}"
    return None, None, None


def training_table(path, feature_names, *, include_inferred_static=True):
    """Select eligible training rows and reject a target missing any requested class."""
    import pyarrow.parquet as pq
    from .__main__ import CATEGORIES, NUMERIC
    names = list(feature_names)
    if not names or len(set(names)) != len(names) or set(names)-set(CATEGORIES+NUMERIC):
        raise ValueError("Choose only distinct feature columns from the predictor allowlist")
    grades = ["REVIEWED", "INCIDENT_MATCH"]
    if include_inferred_static:
        grades.append("FIRMS_INFERRED")
    table = pq.read_table(path, columns=[*names, "label"], filters=[
        ("split", "=", "train"), ("label_grade", "in", grades), ("label", "in", list(CLASSES))])
    missing = set(CLASSES)-set(table["label"].unique().to_pylist())
    if missing:
        raise ValueError(f"Missing training labels: {', '.join(sorted(missing))}")
    return table
