"""SQLite-backed artifact store shared by all intelligence modules.

The existing `Database` abstraction is reused.  Artifacts are immutable
assessment snapshots addressed by an explicit deterministic or random ID, so
operators can replay and compare previous runs.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from ..database import Database
from .contracts import parse_datetime, utc_now


class ArtifactStore:
    def __init__(self, database: Database):
        self.database = database

    @staticmethod
    def new_id(prefix: str) -> str:
        return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"

    def save(
        self,
        *,
        artifact_type: str,
        module: str,
        payload: dict[str, Any],
        artifact_id: str | None = None,
        incident_id: str | None = None,
        assessment_id: str | None = None,
        track_id: str | None = None,
        generated_at: datetime | None = None,
        observation_time: datetime | None = None,
    ) -> str:
        identifier = artifact_id or self.new_id(artifact_type.replace("_", "-"))
        generated = generated_at or utc_now()
        with self.database.transaction() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO intelligence_artifacts
                   (id,artifact_type,module,incident_id,assessment_id,track_id,generated_at,observation_time,payload_json)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    identifier,
                    artifact_type,
                    module,
                    incident_id,
                    assessment_id,
                    track_id,
                    generated.isoformat(),
                    observation_time.isoformat() if observation_time else None,
                    json.dumps(payload, sort_keys=True, default=str),
                ),
            )
        return identifier

    def get(self, artifact_id: str, *, artifact_type: str | None = None) -> dict[str, Any] | None:
        if artifact_type:
            row = self.database.one(
                "SELECT * FROM intelligence_artifacts WHERE id=? AND artifact_type=?",
                (artifact_id, artifact_type),
            )
        else:
            row = self.database.one("SELECT * FROM intelligence_artifacts WHERE id=?", (artifact_id,))
        return self._decode(row) if row else None

    def require(self, artifact_id: str, *, artifact_type: str | None = None) -> dict[str, Any]:
        value = self.get(artifact_id, artifact_type=artifact_type)
        if value is None:
            raise KeyError(f"Intelligence artifact not found: {artifact_id}")
        return value

    def latest(
        self,
        artifact_type: str,
        *,
        incident_id: str | None = None,
        assessment_id: str | None = None,
        module: str | None = None,
    ) -> dict[str, Any] | None:
        sql = "SELECT * FROM intelligence_artifacts WHERE artifact_type=?"
        params: list[Any] = [artifact_type]
        if incident_id is not None:
            sql += " AND incident_id=?"
            params.append(incident_id)
        if assessment_id is not None:
            sql += " AND assessment_id=?"
            params.append(assessment_id)
        if module is not None:
            sql += " AND module=?"
            params.append(module)
        sql += " ORDER BY generated_at DESC, id DESC LIMIT 1"
        row = self.database.one(sql, tuple(params))
        return self._decode(row) if row else None

    def list(
        self,
        artifact_type: str,
        *,
        incident_id: str | None = None,
        assessment_id: str | None = None,
        module: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM intelligence_artifacts WHERE artifact_type=?"
        params: list[Any] = [artifact_type]
        if incident_id is not None:
            sql += " AND incident_id=?"
            params.append(incident_id)
        if assessment_id is not None:
            sql += " AND assessment_id=?"
            params.append(assessment_id)
        if module is not None:
            sql += " AND module=?"
            params.append(module)
        sql += " ORDER BY generated_at DESC, id DESC LIMIT ?"
        params.append(max(1, min(limit, 2000)))
        return [self._decode(row) for row in self.database.all(sql, tuple(params))]

    def delete(self, artifact_id: str) -> None:
        self.database.execute("DELETE FROM intelligence_artifacts WHERE id=?", (artifact_id,))

    def delete_many(self, artifact_type: str, *, incident_id: str | None = None) -> int:
        if incident_id is None:
            return self.database.execute("DELETE FROM intelligence_artifacts WHERE artifact_type=?", (artifact_type,))
        return self.database.execute(
            "DELETE FROM intelligence_artifacts WHERE artifact_type=? AND incident_id=?",
            (artifact_type, incident_id),
        )

    @staticmethod
    def _decode(row: Any) -> dict[str, Any]:
        result = {key: row[key] for key in row.keys()}
        result["payload"] = json.loads(result.pop("payload_json"))
        result["generated_at"] = parse_datetime(result["generated_at"])
        if result.get("observation_time"):
            result["observation_time"] = parse_datetime(result["observation_time"])
        return result
