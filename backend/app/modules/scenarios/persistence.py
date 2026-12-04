"""Saved scenario files (JSON), one per scenario: ``<dir>/<scenario_id>.json``.

The directory is ``$OEW_SCENARIO_DIR`` or, by default, ``<repo>/data/scenarios``
(gitignored). Files are written atomically (temporary file, then rename) and an
existing file is only replaced when the caller asks for it. Scenario ids are
restricted to ``[A-Za-z0-9_.-]`` so a file name can never leave the directory.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

ID_PATTERN = re.compile(r"^[A-Za-z0-9_.\-]{1,64}$")
DEFAULT_DIR = Path(__file__).resolve().parents[4] / "data" / "scenarios"


class PersistenceError(Exception):
    def __init__(self, status: int, code: str, message: str, details=None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


def scenario_dir() -> Path:
    return Path(os.environ.get("OEW_SCENARIO_DIR") or DEFAULT_DIR)


def _path(scenario_id: str) -> Path:
    if not ID_PATTERN.match(scenario_id) or scenario_id in (".", ".."):
        raise PersistenceError(422, "INVALID_SCENARIO_ID", "scenario id must match [A-Za-z0-9_.-]{1,64}")
    return scenario_dir() / f"{scenario_id}.json"


def encode(doc: dict) -> bytes:
    return (json.dumps(doc, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def save(doc: dict, overwrite: bool = False) -> dict:
    path = _path(doc["scenario_id"])
    if path.exists() and not overwrite:
        raise PersistenceError(409, "SCENARIO_FILE_EXISTS", f"{path.name} already exists; pass overwrite=true",
                               {"file": path.name})
    path.parent.mkdir(parents=True, exist_ok=True)
    data = encode(doc)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    return {"file": path.name, "directory": str(path.parent), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def read(scenario_id: str) -> tuple[dict, str]:
    path = _path(scenario_id)
    if not path.exists():
        raise PersistenceError(404, "SCENARIO_FILE_NOT_FOUND", f"no saved file {path.name}", {"file": path.name})
    data = path.read_bytes()
    try:
        doc = json.loads(data)
    except ValueError as exc:
        raise PersistenceError(422, "SCENARIO_FILE_INVALID", f"{path.name} is not valid JSON: {exc}")
    return doc, hashlib.sha256(data).hexdigest()


def list_saved() -> list[dict]:
    d = scenario_dir()
    if not d.is_dir():
        return []
    return [{"scenario_id": p.stem, "file": p.name, "bytes": p.stat().st_size}
            for p in sorted(d.glob("*.json")) if ID_PATTERN.match(p.stem)]
