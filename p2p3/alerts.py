from __future__ import annotations

import json
import math
import uuid
from datetime import datetime
from typing import Any

from .config import AlertThresholds, ScoreWeights
from .database import Database
from .notifications import NotificationAdapter, SimulatedLogNotificationAdapter
from .schemas import (
    AlertLifecycle,
    AlertRecord,
    AlertType,
    IncidentSnapshot,
    IncidentState,
    Severity,
    ThreatAssessment,
    utc_now,
)


SEVERITY_RANK = {Severity.INFO: 0, Severity.WARNING: 1, Severity.HIGH: 2, Severity.CRITICAL: 3}
# Each alert with how many unchanged repetitions were suppressed for it, and the last one.
_ALERT_SELECT = (
    "SELECT a.*, (SELECT COUNT(*) FROM suppressions s WHERE s.alert_id=a.id) AS suppressed_repetitions, "
    "(SELECT MAX(s.suppressed_at) FROM suppressions s WHERE s.alert_id=a.id) AS last_suppressed_at FROM alerts a"
)


class AlertEngine:
    def __init__(
        self,
        database: Database,
        thresholds: AlertThresholds,
        weights: ScoreWeights,
        notifier: NotificationAdapter | None = None,
    ):
        self.database = database
        self.thresholds = thresholds
        self.weights = weights
        self.notifier = notifier or SimulatedLogNotificationAdapter(database)

    def evaluate(
        self, incident_id: str, snapshot: IncidentSnapshot, threats: list[ThreatAssessment] | None = None
    ) -> dict[str, Any]:
        threats = threats or []
        incident = self.database.one("SELECT id FROM incidents WHERE id=?", (incident_id,))
        if not incident:
            raise KeyError(f"Incident not found: {incident_id}")
        previous_row = self.database.one(
            "SELECT * FROM incident_snapshots WHERE scenario_id=? AND incident_id=? "
            "ORDER BY timestamp DESC,id DESC LIMIT 1", (snapshot.scenario_id, incident_id)
        )
        previous = self._snapshot_from_row(previous_row) if previous_row else None
        candidates = self._candidates(incident_id, previous, snapshot, threats)
        repeating_only = not candidates
        if repeating_only:
            candidates = self._repeat_candidates(incident_id, snapshot)
        notifications: list[tuple[str, str]] = []
        results: list[dict[str, Any]] = []
        now = utc_now()
        with self.database.transaction(immediate=True) as conn:
            conn.execute(
                """INSERT INTO incident_snapshots
                   (incident_id,scenario_id,timestamp,frp_mw,footprint_area_m2,spread_rate_m_min,dangerous_wind_kmh,
                    minimum_eti_minutes,threatened_zone_ids_json,source,measurements_json)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (incident_id, snapshot.scenario_id, snapshot.timestamp.isoformat(), snapshot.frp_mw, snapshot.footprint_area_m2,
                 snapshot.spread_rate_m_min, snapshot.dangerous_wind_kmh, snapshot.minimum_eti_minutes,
                 json.dumps(sorted(set(snapshot.threatened_zone_ids))), snapshot.source, json.dumps(snapshot.measurements)),
            )
            final_state = IncidentState.STABLE
            for candidate in candidates:
                result, notify = self._apply_candidate(conn, candidate, now)
                results.append(result)
                if notify:
                    notifications.append((result["alert_id"], candidate["explanation"]))
                if candidate.get("repeat"):
                    continue
                if candidate["state"] == IncidentState.ZONE_THREATENED:
                    final_state = IncidentState.ZONE_THREATENED
                elif candidate["state"] == IncidentState.ESCALATED and final_state != IncidentState.ZONE_THREATENED:
                    final_state = IncidentState.ESCALATED
                elif candidate["state"] == IncidentState.NEW and final_state == IncidentState.STABLE:
                    final_state = IncidentState.NEW
            # A synthetic/alternate scenario has its own alert state. It must not overwrite the
            # incident's baseline operational state.
            if snapshot.scenario_id == "baseline":
                conn.execute(
                    "UPDATE incidents SET current_state=?,updated_at=? WHERE id=?",
                    (final_state, now.isoformat(), incident_id),
                )
        for alert_id, message in notifications:
            self.notifier.send(alert_id, message)
        return {"scenario_id": snapshot.scenario_id, "incident_id": incident_id,
                "state": final_state, "alerts": results}

    def _repeat_candidates(self, incident_id: str, snapshot: IncidentSnapshot) -> list[dict[str, Any]]:
        rows = self.database.all(
            "SELECT * FROM alerts WHERE scenario_id=? AND incident_id=? AND lifecycle='ACTIVE' ORDER BY created_at",
            (snapshot.scenario_id, incident_id),
        )
        return [{
            "scenario_id": snapshot.scenario_id,
            "incident_id": incident_id,
            "alert_type": AlertType(row["alert_type"]),
            "zone_id": row["protected_zone_id"],
            "severity": Severity(row["severity"]),
            "score": row["score"],
            "factors": json.loads(row["factors_json"]),
            "state": IncidentState(row["state"]),
            "explanation": row["explanation"],
            "measurements": {
                **snapshot.model_dump(mode="json"),
                "missing_score_inputs": json.loads(row["triggering_measurements_json"]).get("missing_score_inputs"),
            },
            "force": False,
            "repeat": True,
            "condition_key": row["condition_key"],
            "dedup_key": row["dedup_key"],
        } for row in rows]

    def _candidates(
        self,
        incident_id: str,
        previous: IncidentSnapshot | None,
        current: IncidentSnapshot,
        threats: list[ThreatAssessment],
    ) -> list[dict[str, Any]]:
        factors, flags = self._score(previous, current, threats)
        score = factors.pop("_score")
        severity = self._severity(score)
        candidates: list[dict[str, Any]] = []
        if previous is None:
            candidates.append(self._candidate(current.scenario_id, incident_id, AlertType.NEW, None, severity, score, factors, current,
                                               "A genuinely new incident received its first persisted assessment.", False))
        elif any(flags.values()):
            reasons = [name.replace("_", " ") for name, value in flags.items() if value]
            candidates.append(self._candidate(current.scenario_id, incident_id, AlertType.ESCALATED, None, severity, score, factors, current,
                                               "Meaningful escalation: " + ", ".join(reasons) + ".", True))

        previous_zones = set(previous.threatened_zone_ids if previous else [])
        current_zones = set(current.threatened_zone_ids)
        threat_by_zone: dict[str, ThreatAssessment] = {}
        for threat in threats:
            existing = threat_by_zone.get(threat.protected_zone_id)
            if threat.eti_status == "IMPACT" and (existing is None or (
                threat.eti_minutes is not None and
                (existing.eti_minutes is None or threat.eti_minutes < existing.eti_minutes)
            )):
                threat_by_zone[threat.protected_zone_id] = threat
        for zone_id in sorted(current_zones - previous_zones):
            threat = threat_by_zone.get(zone_id)
            zone_factors = dict(factors)
            if threat:
                zone_factors["eti"] = self._eti_factor(threat.eti_minutes)
                zone_factors["population_exposure"] = self._population_factor(threat.exposed_population)
                zone_factors["zone_criticality"] = self._criticality_factor(threat.criticality)
            zone_score = self._total(zone_factors)
            zone_severity = self._severity(zone_score)
            candidates.append(self._candidate(
                current.scenario_id, incident_id, AlertType.ZONE_THREATENED, zone_id, zone_severity, zone_score, zone_factors, current,
                f"Protected zone {zone_id} became newly threatened" +
                (f"; earliest assessed ETI is {threat.eti_minutes} minutes." if threat and threat.eti_minutes is not None else "."),
                True,
            ))
        for candidate in candidates:
            zone = candidate["zone_id"]
            zones = [zone] if zone else sorted(current_zones | set(threat_by_zone))
            missing = []
            for field in ("frp_mw", "footprint_area_m2", "spread_rate_m_min"):
                if previous is None or getattr(previous, field) is None or getattr(current, field) is None:
                    missing.append(field)
            if current.dangerous_wind_kmh is None:
                missing.append("dangerous_wind_kmh")
            if current.minimum_eti_minutes is None and not any(
                threat_by_zone[z].eti_minutes is not None for z in zones if z in threat_by_zone
            ):
                missing.append("eti_minutes")
            for z in zones:
                threat = threat_by_zone.get(z)
                if threat is None or threat.exposed_population is None:
                    missing.append(f"exposed_population/{z}")
                if threat is None:
                    missing.append(f"zone_criticality/{z}")
            candidate["measurements"]["missing_score_inputs"] = missing
        return candidates

    def _score(
        self, previous: IncidentSnapshot | None, current: IncidentSnapshot, threats: list[ThreatAssessment]
    ) -> tuple[dict[str, float], dict[str, bool]]:
        frp_ratio = _positive_ratio(previous.frp_mw if previous else None, current.frp_mw)
        footprint_ratio = _positive_ratio(previous.footprint_area_m2 if previous else None, current.footprint_area_m2)
        spread_ratio = _positive_ratio(previous.spread_rate_m_min if previous else None, current.spread_rate_m_min)
        eti_drop = None
        if previous and previous.minimum_eti_minutes is not None and current.minimum_eti_minutes is not None:
            eti_drop = previous.minimum_eti_minutes - current.minimum_eti_minutes
        flags = {
            "frp_increase": frp_ratio >= self.thresholds.frp_increase_ratio,
            "footprint_expansion": footprint_ratio >= self.thresholds.footprint_increase_ratio,
            "spread_rate_increase": spread_ratio >= self.thresholds.spread_rate_increase_ratio,
            "eti_reduction": eti_drop is not None and eti_drop >= self.thresholds.eti_drop_minutes,
            "dangerous_weather": bool(
                current.dangerous_wind_kmh is not None and current.dangerous_wind_kmh >= self.thresholds.dangerous_wind_kmh
                and (not previous or previous.dangerous_wind_kmh is None or previous.dangerous_wind_kmh < self.thresholds.dangerous_wind_kmh)
            ),
        }
        impact_threats = [threat for threat in threats if threat.eti_status == "IMPACT"]
        minimum_eti = min((threat.eti_minutes for threat in impact_threats if threat.eti_minutes is not None), default=current.minimum_eti_minutes)
        population = sum({threat.protected_zone_id: threat.exposed_population or 0 for threat in impact_threats}.values())
        max_criticality = max((threat.criticality for threat in impact_threats), key=lambda value: SEVERITY_RANK[value], default=Severity.INFO)
        factors = {
            "frp_increase": self.weights.frp_increase * min(1.0, frp_ratio / max(self.thresholds.frp_increase_ratio, 1e-9)),
            "footprint_expansion": self.weights.footprint_expansion * min(1.0, footprint_ratio / max(self.thresholds.footprint_increase_ratio, 1e-9)),
            "spread_rate": self.weights.spread_rate * min(1.0, spread_ratio / max(self.thresholds.spread_rate_increase_ratio, 1e-9)),
            "eti": self._eti_factor(minimum_eti),
            "population_exposure": self._population_factor(population or None),
            "zone_criticality": self._criticality_factor(max_criticality),
            "dangerous_weather": self.weights.dangerous_weather if current.dangerous_wind_kmh is not None and current.dangerous_wind_kmh >= self.thresholds.dangerous_wind_kmh else 0.0,
        }
        factors["_score"] = self._total(factors)
        return factors, flags

    def _total(self, factors: dict[str, float]) -> float:
        # Footprint and spread rate are correlated; only the larger contribution counts.
        total = (
            factors.get("frp_increase", 0)
            + max(factors.get("footprint_expansion", 0), factors.get("spread_rate", 0))
            + factors.get("eti", 0)
            + factors.get("population_exposure", 0)
            + factors.get("zone_criticality", 0)
            + factors.get("dangerous_weather", 0)
        )
        return round(min(100.0, total), 2)

    def _eti_factor(self, eti: int | None) -> float:
        return 0.0 if eti is None else self.weights.eti * max(0.0, 1 - min(eti, 360) / 360)

    def _population_factor(self, population: int | None) -> float:
        if not population:
            return 0.0
        return self.weights.population_exposure * min(1.0, math.log10(population + 1) / 5)

    def _criticality_factor(self, criticality: Severity) -> float:
        return self.weights.zone_criticality * (SEVERITY_RANK[criticality] / 3)

    def _severity(self, score: float) -> Severity:
        if score >= self.thresholds.critical_score:
            return Severity.CRITICAL
        if score >= self.thresholds.high_score:
            return Severity.HIGH
        if score >= self.thresholds.warning_score:
            return Severity.WARNING
        return Severity.INFO

    @staticmethod
    def _candidate(
        scenario_id: str, incident_id: str, alert_type: AlertType, zone_id: str | None, severity: Severity, score: float,
        factors: dict[str, float], snapshot: IncidentSnapshot, explanation: str, force: bool,
    ) -> dict[str, Any]:
        condition_key = f"{scenario_id}|{incident_id}|{alert_type}|{zone_id or '-'}"
        return {
            "scenario_id": scenario_id, "incident_id": incident_id, "alert_type": alert_type,
            "zone_id": zone_id, "severity": severity,
            "score": score, "factors": {key: round(value, 2) for key, value in factors.items()},
            "state": IncidentState(alert_type.value), "explanation": explanation,
            "measurements": snapshot.model_dump(mode="json"), "force": force,
            "condition_key": condition_key, "dedup_key": f"{condition_key}|{severity}",
        }

    def _apply_candidate(self, conn: Any, candidate: dict[str, Any], now: datetime) -> tuple[dict[str, Any], bool]:
        existing = conn.execute("SELECT * FROM alerts WHERE dedup_key=?", (candidate["dedup_key"],)).fetchone()
        if existing:
            last = datetime.fromisoformat(existing["last_notification_at"]) if existing["last_notification_at"] else None
            within_cooldown = last is not None and (now - last).total_seconds() < self.thresholds.cooldown_seconds
            if within_cooldown and not candidate["force"]:
                conn.execute(
                    "INSERT INTO suppressions(alert_id,dedup_key,reason,evaluation_json,suppressed_at) VALUES (?,?,?,?,?)",
                    (existing["id"], candidate["dedup_key"], "UNCHANGED_WITHIN_COOLDOWN", json.dumps(candidate, default=str), now.isoformat()),
                )
                conn.execute("UPDATE alerts SET updated_at=?,version=version+1 WHERE id=?", (now.isoformat(), existing["id"]))
                return {"action": "SUPPRESSED", "alert_id": existing["id"], "dedup_key": candidate["dedup_key"]}, False
            event = "ESCALATION_BYPASS" if within_cooldown and candidate["force"] else "RENOTIFIED"
            conn.execute(
                """UPDATE alerts SET score=?,factors_json=?,explanation=?,triggering_measurements_json=?,updated_at=?,
                   last_notification_at=?,lifecycle='ACTIVE',resolved_at=NULL,version=version+1 WHERE id=?""",
                (candidate["score"], json.dumps(candidate["factors"]), candidate["explanation"], json.dumps(candidate["measurements"]),
                 now.isoformat(), now.isoformat(), existing["id"]),
            )
            self._event(conn, existing["id"], event, existing["severity"], candidate["severity"], candidate, now)
            return {"action": event, "alert_id": existing["id"], "dedup_key": candidate["dedup_key"]}, True

        lower = conn.execute(
            "SELECT * FROM alerts WHERE condition_key=? AND lifecycle='ACTIVE' ORDER BY created_at DESC LIMIT 1",
            (candidate["condition_key"],),
        ).fetchone()
        bypass = bool(lower and SEVERITY_RANK[Severity(candidate["severity"])] > SEVERITY_RANK[Severity(lower["severity"])])
        if lower:
            conn.execute("UPDATE alerts SET lifecycle='RESOLVED',resolved_at=?,updated_at=? WHERE id=?", (now.isoformat(), now.isoformat(), lower["id"]))
            self._event(conn, lower["id"], "INHIBITED_BY_HIGHER_PRIORITY", lower["severity"], candidate["severity"], candidate, now)
        alert_id = str(uuid.uuid4())
        conn.execute(
            """INSERT INTO alerts
               (id,dedup_key,condition_key,scenario_id,incident_id,alert_type,protected_zone_id,severity,state,lifecycle,score,
                factors_json,explanation,triggering_measurements_json,created_at,updated_at,last_notification_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (alert_id, candidate["dedup_key"], candidate["condition_key"], candidate["scenario_id"],
             candidate["incident_id"], candidate["alert_type"],
             candidate["zone_id"], candidate["severity"], candidate["state"], AlertLifecycle.ACTIVE, candidate["score"],
             json.dumps(candidate["factors"]), candidate["explanation"], json.dumps(candidate["measurements"]),
             now.isoformat(), now.isoformat(), now.isoformat()),
        )
        self._event(conn, alert_id, "ESCALATION_BYPASS" if bypass else "CREATED", None, candidate["severity"], candidate, now)
        return {"action": "ESCALATION_BYPASS" if bypass else "CREATED", "alert_id": alert_id, "dedup_key": candidate["dedup_key"]}, True

    @staticmethod
    def _event(conn: Any, alert_id: str, event: str, before: Any, after: Any, details: Any, now: datetime) -> None:
        conn.execute(
            "INSERT INTO alert_events(alert_id,event_type,from_value,to_value,details_json,created_at) VALUES (?,?,?,?,?,?)",
            (alert_id, event, before, after, json.dumps(details, default=str), now.isoformat()),
        )

    @staticmethod
    def _snapshot_from_row(row: Any) -> IncidentSnapshot:
        return IncidentSnapshot(
            scenario_id=row["scenario_id"], timestamp=datetime.fromisoformat(row["timestamp"]),
            frp_mw=row["frp_mw"], footprint_area_m2=row["footprint_area_m2"],
            spread_rate_m_min=row["spread_rate_m_min"], dangerous_wind_kmh=row["dangerous_wind_kmh"],
            minimum_eti_minutes=row["minimum_eti_minutes"], threatened_zone_ids=json.loads(row["threatened_zone_ids_json"]),
            source=row["source"], measurements=json.loads(row["measurements_json"]),
        )

    def acknowledge(self, alert_id: str, operator: str) -> dict[str, Any]:
        now = utc_now().isoformat()
        with self.database.transaction(immediate=True) as conn:
            row = conn.execute("SELECT * FROM alerts WHERE id=?", (alert_id,)).fetchone()
            if not row:
                raise KeyError(f"Alert not found: {alert_id}")
            conn.execute(
                "UPDATE alerts SET acknowledged=1,acknowledged_by=?,acknowledged_at=?,updated_at=?,version=version+1 WHERE id=?",
                (operator, now, now, alert_id),
            )
            self._event(conn, alert_id, "ACKNOWLEDGED", "false", "true", {"operator": operator}, datetime.fromisoformat(now))
        return self.get(alert_id)

    def resolve(self, alert_id: str) -> dict[str, Any]:
        return self._lifecycle(alert_id, AlertLifecycle.RESOLVED)

    def reopen(self, alert_id: str) -> dict[str, Any]:
        return self._lifecycle(alert_id, AlertLifecycle.ACTIVE)

    def _lifecycle(self, alert_id: str, lifecycle: AlertLifecycle) -> dict[str, Any]:
        now = utc_now()
        with self.database.transaction(immediate=True) as conn:
            row = conn.execute("SELECT * FROM alerts WHERE id=?", (alert_id,)).fetchone()
            if not row:
                raise KeyError(f"Alert not found: {alert_id}")
            resolved_at = now.isoformat() if lifecycle == AlertLifecycle.RESOLVED else None
            conn.execute("UPDATE alerts SET lifecycle=?,resolved_at=?,updated_at=?,version=version+1 WHERE id=?", (lifecycle, resolved_at, now.isoformat(), alert_id))
            self._event(conn, alert_id, lifecycle.value, row["lifecycle"], lifecycle, {}, now)
        return self.get(alert_id)

    def get(self, alert_id: str) -> dict[str, Any]:
        row = self.database.one(_ALERT_SELECT + " WHERE a.id=?", (alert_id,))
        if not row:
            raise KeyError(f"Alert not found: {alert_id}")
        return _alert_dict(row)

    def list(self, incident_id: str | None = None, scenario_id: str | None = None) -> list[dict[str, Any]]:
        clauses, params = [], []
        if incident_id is not None:
            clauses.append("a.incident_id=?")
            params.append(incident_id)
        if scenario_id is not None:
            clauses.append("a.scenario_id=?")
            params.append(scenario_id)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        rows = self.database.all(_ALERT_SELECT + where + " ORDER BY a.created_at DESC", tuple(params))
        return [_alert_dict(row) for row in rows]

    def history(self, alert_id: str) -> list[dict[str, Any]]:
        return [{key: row[key] for key in row.keys()} | {"details": json.loads(row["details_json"])} for row in self.database.all("SELECT * FROM alert_events WHERE alert_id=? ORDER BY id", (alert_id,))]

    def metrics(self) -> dict[str, Any]:
        row = self.database.one(
            """SELECT
                 (SELECT COUNT(*) FROM alerts) generated,
                 (SELECT COUNT(*) FROM suppressions) suppressed,
                 (SELECT COUNT(*) FROM alert_events WHERE event_type='ESCALATION_BYPASS') bypasses,
                 (SELECT COUNT(*) FROM alerts WHERE acknowledged=1) acknowledged,
                 (SELECT COUNT(*) FROM alerts WHERE severity='CRITICAL' AND lifecycle='ACTIVE') unresolved_critical,
                 (SELECT AVG((julianday(acknowledged_at)-julianday(created_at))*86400) FROM alerts WHERE acknowledged=1) avg_ack_seconds"""
        )
        return {
            "total_generated_alerts": row["generated"], "total_suppressed_repetitions": row["suppressed"],
            "total_escalation_bypasses": row["bypasses"], "total_acknowledged_alerts": row["acknowledged"],
            "total_unresolved_critical_alerts": row["unresolved_critical"], "average_time_to_acknowledgement_seconds": row["avg_ack_seconds"],
        }


def _positive_ratio(old: float | None, new: float | None) -> float:
    if old is None or new is None or old <= 0 or new <= old:
        return 0.0
    return (new - old) / old


def _alert_dict(row: Any) -> dict[str, Any]:
    result = {key: row[key] for key in row.keys()}
    result["factors"] = json.loads(result.pop("factors_json"))
    result["triggering_measurements"] = json.loads(result.pop("triggering_measurements_json"))
    result["acknowledged"] = bool(result["acknowledged"])
    return result

