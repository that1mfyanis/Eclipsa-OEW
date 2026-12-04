"""Assessment store: immutable revisions, atomic compare-and-set publication, failure log.

A revision is computed first (no shared state touched), then published under the assessment lock only if
the revision it was computed from is still current; otherwise it is rejected as stale and the caller may
recompute. A failed recalculation publishes nothing: the previous valid revision stays current and the
failure is recorded. Optionally every published revision is appended to a JSON-lines journal
(``$OEW_M22_ASSESSMENT_DIR``); there is no database and no migration.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from .assessment import explain_changes, fingerprint
from .contracts import MedicalAssessment


class AssessmentError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Any = None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


@dataclass
class AssessmentRecord:
    assessment_id: str
    spec: dict[str, Any]                       # what to assess (incident, scenario, pickups, config ...)
    revisions: list[MedicalAssessment] = field(default_factory=list)
    failures: list[dict[str, Any]] = field(default_factory=list)
    lock: threading.RLock = field(default_factory=threading.RLock)

    @property
    def current(self) -> MedicalAssessment:
        return self.revisions[-1]


class AssessmentStore:
    def __init__(self, journal_dir: Optional[str | Path] = None):
        self._records: dict[str, AssessmentRecord] = {}
        self._lock = threading.RLock()
        self._seq = 0
        jd = journal_dir if journal_dir is not None else os.environ.get("OEW_M22_ASSESSMENT_DIR")
        self.journal_dir = Path(jd) if jd else None

    def new_id(self) -> str:
        with self._lock:
            self._seq += 1
            return f"MRA-{self._seq:04d}"

    def get(self, assessment_id: str) -> AssessmentRecord:
        rec = self._records.get(assessment_id)
        if rec is None:
            raise AssessmentError(404, "ASSESSMENT_NOT_FOUND", f"unknown assessment {assessment_id}")
        return rec

    def all(self) -> list[AssessmentRecord]:
        with self._lock:
            return [self._records[k] for k in sorted(self._records)]

    def revision(self, assessment_id: str, n: Optional[int] = None) -> MedicalAssessment:
        rec = self.get(assessment_id)
        with rec.lock:
            if n is None:
                return rec.current
            if not 1 <= n <= len(rec.revisions):
                raise AssessmentError(404, "REVISION_NOT_FOUND", f"assessment {assessment_id} has no revision {n}",
                                      {"revisions": len(rec.revisions)})
            return rec.revisions[n - 1]

    # ------------------------------------------------------------------ publication
    def _build(self, assessment_id: str, n: int, body: dict[str, Any],
               previous: Optional[MedicalAssessment]) -> MedicalAssessment:
        doc = dict(body, assessment_id=assessment_id, revision=n, revision_id=f"{assessment_id}:{n}",
                   previous_revision_id=previous.revision_id if previous else None)
        a = MedicalAssessment.model_validate(doc)
        if previous is not None:
            changes = explain_changes(previous.model_dump(mode="json"), a.model_dump(mode="json"))
            a = a.model_copy(update={"changes": changes})
        return a

    def create(self, spec: dict[str, Any], body: dict[str, Any], assessment_id: Optional[str] = None
               ) -> MedicalAssessment:
        aid = assessment_id or self.new_id()
        a = self._build(aid, 1, body, None)
        rec = AssessmentRecord(aid, dict(spec), [a])
        with self._lock:
            if aid in self._records:
                raise AssessmentError(409, "ASSESSMENT_EXISTS", f"assessment {aid} already exists")
            self._records[aid] = rec
        self._journal(a)
        return a

    def publish(self, assessment_id: str, expected_revision: int, body: dict[str, Any]) -> MedicalAssessment:
        """Compare-and-set: publish revision ``expected_revision + 1`` only if ``expected_revision`` is current."""
        rec = self.get(assessment_id)
        with rec.lock:
            cur = rec.current
            if cur.revision != expected_revision:
                raise AssessmentError(409, "STALE_REVISION", "a newer revision was published after this computation",
                                      {"computed_on": expected_revision, "current": cur.revision})
            a = self._build(assessment_id, cur.revision + 1, body, cur)
            rec.revisions.append(a)
        self._journal(a)
        return a

    def record_failure(self, assessment_id: str, info: dict[str, Any]) -> None:
        rec = self.get(assessment_id)
        with rec.lock:
            rec.failures.append({**info, "current_revision_id": rec.current.revision_id})

    def _journal(self, a: MedicalAssessment) -> None:
        if self.journal_dir is None:
            return
        self.journal_dir.mkdir(parents=True, exist_ok=True)
        path = self.journal_dir / f"{a.assessment_id}.jsonl"
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"revision_id": a.revision_id, "sha256": fingerprint(a.model_dump(mode="json")),
                                 "assessment": a.model_dump(mode="json")}, sort_keys=True) + "\n")

    # ------------------------------------------------------------------ summaries
    @staticmethod
    def summary(a: MedicalAssessment) -> dict[str, Any]:
        return {"assessment_id": a.assessment_id, "revision": a.revision, "revision_id": a.revision_id,
                "incident_id": a.incident_id, "scenario_id": a.scenario_id,
                "scenario_revision_id": a.scenario_revision_id,
                "triggering_event_id": (a.triggering_event or {}).get("event_id"), "as_of": a.as_of,
                "status": a.status, "direction_status": a.direction_status,
                "human_assessment_required": a.human_assessment_required,
                "forecast_revision_id": a.forecast.get("revision_id"), "forecast_status": a.forecast.get("status"),
                "change_summary": (a.changes or {}).get("summary"),
                "sha256": fingerprint(a.model_dump(mode="json"))}
