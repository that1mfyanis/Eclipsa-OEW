from __future__ import annotations

import contextlib
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 2

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS incidents (
    id TEXT PRIMARY KEY,
    observed_geometry_json TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    source TEXT NOT NULL,
    provenance TEXT NOT NULL CHECK(provenance IN ('OBSERVED','SYNTHETIC')),
    current_state TEXT NOT NULL DEFAULT 'NEW',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS incident_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_id TEXT NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    scenario_id TEXT NOT NULL DEFAULT 'baseline',
    timestamp TEXT NOT NULL,
    frp_mw REAL,
    footprint_area_m2 REAL,
    spread_rate_m_min REAL,
    dangerous_wind_kmh REAL,
    minimum_eti_minutes INTEGER,
    threatened_zone_ids_json TEXT NOT NULL DEFAULT '[]',
    source TEXT NOT NULL,
    measurements_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE(scenario_id, incident_id, timestamp)
);
CREATE TABLE IF NOT EXISTS weather_cache (
    cache_key TEXT PRIMARY KEY,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    requested_at TEXT NOT NULL,
    classification TEXT NOT NULL,
    record_json TEXT NOT NULL,
    cached_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS terrain_cache (
    cache_key TEXT PRIMARY KEY,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    record_json TEXT NOT NULL,
    cached_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS simulation_runs (
    id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    status TEXT NOT NULL,
    request_json TEXT NOT NULL,
    uncertainty_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS projections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES simulation_runs(id) ON DELETE CASCADE,
    incident_id TEXT NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    scenario TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    horizon_minutes INTEGER NOT NULL,
    geometry_json TEXT NOT NULL,
    weather_inputs_json TEXT NOT NULL,
    fuel_assumptions_json TEXT NOT NULL,
    simulation_parameters_json TEXT NOT NULL,
    uncertainty_json TEXT NOT NULL,
    provenance TEXT NOT NULL DEFAULT 'SIMULATED',
    UNIQUE(run_id, scenario, horizon_minutes)
);
CREATE INDEX IF NOT EXISTS idx_projection_incident ON projections(incident_id, run_id, scenario, horizon_minutes);

CREATE TABLE IF NOT EXISTS protected_zones (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    geometry_json TEXT NOT NULL,
    criticality TEXT NOT NULL,
    population_estimate INTEGER,
    source TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS threat_assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT,
    incident_id TEXT NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    protected_zone_id TEXT NOT NULL REFERENCES protected_zones(id) ON DELETE CASCADE,
    scenario TEXT NOT NULL,
    intersects_observed INTEGER NOT NULL,
    eti_minutes INTEGER,
    eti_status TEXT NOT NULL,
    threat_level TEXT NOT NULL,
    exposed_population INTEGER,
    criticality TEXT NOT NULL,
    explanation TEXT NOT NULL,
    assessed_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_threat_incident ON threat_assessments(incident_id, assessed_at DESC);

CREATE TABLE IF NOT EXISTS alerts (
    id TEXT PRIMARY KEY,
    dedup_key TEXT NOT NULL UNIQUE,
    condition_key TEXT NOT NULL,
    scenario_id TEXT NOT NULL DEFAULT 'baseline',
    incident_id TEXT NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    alert_type TEXT NOT NULL,
    protected_zone_id TEXT REFERENCES protected_zones(id) ON DELETE SET NULL,
    severity TEXT NOT NULL,
    state TEXT NOT NULL,
    lifecycle TEXT NOT NULL DEFAULT 'ACTIVE',
    score REAL NOT NULL,
    factors_json TEXT NOT NULL,
    explanation TEXT NOT NULL,
    triggering_measurements_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    last_notification_at TEXT,
    acknowledged INTEGER NOT NULL DEFAULT 0,
    acknowledged_by TEXT,
    acknowledged_at TEXT,
    resolved_at TEXT,
    version INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_alert_incident ON alerts(incident_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_alert_condition ON alerts(condition_key, lifecycle, severity);

CREATE TABLE IF NOT EXISTS alert_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id TEXT NOT NULL REFERENCES alerts(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    from_value TEXT,
    to_value TEXT,
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_alert_event_alert ON alert_events(alert_id, created_at);

CREATE TABLE IF NOT EXISTS suppressions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id TEXT NOT NULL REFERENCES alerts(id) ON DELETE CASCADE,
    dedup_key TEXT NOT NULL,
    reason TEXT NOT NULL,
    evaluation_json TEXT NOT NULL,
    suppressed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notification_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id TEXT NOT NULL REFERENCES alerts(id) ON DELETE CASCADE,
    channel TEXT NOT NULL,
    status TEXT NOT NULL,
    detail TEXT NOT NULL,
    attempted_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS configuration (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS import_rejections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    source_key TEXT,
    reason TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Keep index creation that depends on migrated columns out of SCHEMA_SQL: CREATE TABLE
        # IF NOT EXISTS does not add columns to a v1 table.
        with contextlib.closing(self.connect()) as conn:
            conn.executescript(SCHEMA_SQL)
        # The rename/copy/drop migration must either finish as a unit or leave the v1 database
        # untouched. Connections run in autocommit mode outside this explicit transaction.
        with self.transaction(immediate=True) as conn:
            self._migrate_scenario_isolation(conn)
            conn.execute(
                "INSERT OR IGNORE INTO schema_version(version, applied_at) VALUES (?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))",
                (SCHEMA_VERSION,),
            )

    @staticmethod
    def _migrate_scenario_isolation(conn: sqlite3.Connection) -> None:
        """Add scenario identity to v1 alert state without dropping local acknowledgements/history."""
        snapshot_columns = {row["name"] for row in conn.execute("PRAGMA table_info('incident_snapshots')")}
        if "scenario_id" not in snapshot_columns:
            # The v1 UNIQUE(incident_id,timestamp) cannot be altered in place. Rebuild only this
            # leaf table so two isolated scenarios may assess the same incident at the same time.
            conn.execute("ALTER TABLE incident_snapshots RENAME TO incident_snapshots_v1")
            conn.execute(
                """CREATE TABLE incident_snapshots (
                     id INTEGER PRIMARY KEY AUTOINCREMENT,
                     incident_id TEXT NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
                     scenario_id TEXT NOT NULL DEFAULT 'baseline',
                     timestamp TEXT NOT NULL,
                     frp_mw REAL,
                     footprint_area_m2 REAL,
                     spread_rate_m_min REAL,
                     dangerous_wind_kmh REAL,
                     minimum_eti_minutes INTEGER,
                     threatened_zone_ids_json TEXT NOT NULL DEFAULT '[]',
                     source TEXT NOT NULL,
                     measurements_json TEXT NOT NULL DEFAULT '{}',
                     UNIQUE(scenario_id, incident_id, timestamp)
                   )"""
            )
            conn.execute(
                """INSERT INTO incident_snapshots
                     (id,incident_id,scenario_id,timestamp,frp_mw,footprint_area_m2,spread_rate_m_min,
                      dangerous_wind_kmh,minimum_eti_minutes,threatened_zone_ids_json,source,measurements_json)
                   SELECT id,incident_id,'baseline',timestamp,frp_mw,footprint_area_m2,spread_rate_m_min,
                          dangerous_wind_kmh,minimum_eti_minutes,threatened_zone_ids_json,source,measurements_json
                   FROM incident_snapshots_v1"""
            )
            conn.execute("DROP TABLE incident_snapshots_v1")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_snapshot_incident_time ON "
            "incident_snapshots(scenario_id, incident_id, timestamp DESC)"
        )

        alert_columns = {row["name"] for row in conn.execute("PRAGMA table_info('alerts')")}
        if "scenario_id" not in alert_columns:
            conn.execute("ALTER TABLE alerts ADD COLUMN scenario_id TEXT NOT NULL DEFAULT 'baseline'")
            conn.execute("UPDATE alerts SET condition_key='baseline|' || condition_key, "
                         "dedup_key='baseline|' || dedup_key")
            conn.execute(
                "UPDATE suppressions SET dedup_key=(SELECT dedup_key FROM alerts WHERE alerts.id=suppressions.alert_id)"
            )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_alert_scenario ON alerts(scenario_id, incident_id, created_at DESC)")

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 30000")
        return conn

    @contextlib.contextmanager
    def transaction(self, *, immediate: bool = False) -> Iterator[sqlite3.Connection]:
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def execute(self, sql: str, parameters: tuple[Any, ...] = ()) -> int:
        with self.transaction() as conn:
            cursor = conn.execute(sql, parameters)
            return cursor.rowcount

    def one(self, sql: str, parameters: tuple[Any, ...] = ()) -> sqlite3.Row | None:
        with contextlib.closing(self.connect()) as conn:
            return conn.execute(sql, parameters).fetchone()

    def all(self, sql: str, parameters: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
        with contextlib.closing(self.connect()) as conn:
            return list(conn.execute(sql, parameters).fetchall())

    def health(self) -> dict[str, Any]:
        row = self.one("SELECT version FROM schema_version ORDER BY version DESC LIMIT 1")
        return {"database": "ok", "schema_version": row["version"] if row else None, "path": str(self.path)}

