from __future__ import annotations

import json
from typing import Any

from .database import Database
from .schemas import Scenario, Severity, ThreatAssessment, utc_now
from .spatial import geometry_from_geojson


SEVERITY_ORDER = {Severity.INFO: 0, Severity.WARNING: 1, Severity.HIGH: 2, Severity.CRITICAL: 3}


class ThreatAssessmentService:
    def __init__(self, database: Database):
        self.database = database

    def assess(self, incident_id: str, run_id: str | None = None) -> list[ThreatAssessment]:
        incident = self.database.one("SELECT * FROM incidents WHERE id=?", (incident_id,))
        if not incident:
            raise KeyError(f"Incident not found: {incident_id}")
        if run_id is None:
            run = self.database.one(
                "SELECT id FROM simulation_runs WHERE incident_id=? AND status='COMPLETED' ORDER BY completed_at DESC LIMIT 1",
                (incident_id,),
            )
            if not run:
                raise KeyError(f"No completed simulation for incident: {incident_id}")
            run_id = run["id"]
        observed = geometry_from_geojson(json.loads(incident["observed_geometry_json"]))
        zones = self.database.all("SELECT * FROM protected_zones ORDER BY id")
        projections = self.database.all(
            "SELECT * FROM projections WHERE run_id=? ORDER BY scenario,horizon_minutes", (run_id,)
        )
        by_scenario: dict[str, list[Any]] = {scenario: [] for scenario in Scenario}
        for projection in projections:
            by_scenario[projection["scenario"]].append(projection)
        assessed_at = utc_now()
        results: list[ThreatAssessment] = []
        for zone in zones:
            zone_geometry = geometry_from_geojson(json.loads(zone["geometry_json"]))
            observed_hit = observed.intersects(zone_geometry)
            for scenario in Scenario:
                eti = 0 if observed_hit else self._first_intersection(by_scenario[scenario], zone_geometry)
                status = "IMPACT" if eti is not None else "OUTSIDE_HORIZON"
                threat_level = self._threat_level(eti, Severity(zone["criticality"]))
                explanation = self._explanation(observed_hit, eti, scenario, zone["name"])
                result = ThreatAssessment(
                    incident_id=incident_id,
                    protected_zone_id=zone["id"],
                    intersects_observed=observed_hit,
                    eti_minutes=eti,
                    eti_status=status,
                    threat_level=threat_level,
                    exposed_population=zone["population_estimate"],
                    criticality=Severity(zone["criticality"]),
                    scenario=scenario,
                    explanation=explanation,
                    assessed_at=assessed_at,
                )
                results.append(result)
        with self.database.transaction() as conn:
            for result in results:
                conn.execute(
                    """INSERT INTO threat_assessments
                       (run_id,incident_id,protected_zone_id,scenario,intersects_observed,eti_minutes,eti_status,
                        threat_level,exposed_population,criticality,explanation,assessed_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (run_id, incident_id, result.protected_zone_id, result.scenario, int(result.intersects_observed),
                     result.eti_minutes, result.eti_status, result.threat_level, result.exposed_population,
                     result.criticality, result.explanation, assessed_at.isoformat()),
                )
        return results

    @staticmethod
    def _first_intersection(projections: list[Any], zone_geometry: Any) -> int | None:
        for projection in projections:
            if geometry_from_geojson(json.loads(projection["geometry_json"])).intersects(zone_geometry):
                return int(projection["horizon_minutes"])
        return None

    @staticmethod
    def _threat_level(eti: int | None, criticality: Severity) -> Severity:
        if eti is None:
            return Severity.INFO
        if eti == 0 or eti <= 60:
            base = Severity.CRITICAL
        elif eti <= 180:
            base = Severity.HIGH
        else:
            base = Severity.WARNING
        return base if SEVERITY_ORDER[base] >= SEVERITY_ORDER[criticality] else criticality

    @staticmethod
    def _explanation(observed_hit: bool, eti: int | None, scenario: Scenario, zone_name: str) -> str:
        if observed_hit:
            return f"Observed footprint intersects {zone_name}; ETI is 0 minutes."
        if eti is None:
            return f"No simulated intersection with {zone_name} within 360 minutes in the {scenario} scenario."
        return f"First simulated intersection with {zone_name} occurs at internal step +{eti} minutes in the {scenario} scenario."

    def latest(self, incident_id: str) -> list[dict[str, Any]]:
        rows = self.database.all(
            """SELECT * FROM threat_assessments WHERE incident_id=? AND assessed_at=(
                 SELECT MAX(assessed_at) FROM threat_assessments WHERE incident_id=?) ORDER BY protected_zone_id,scenario""",
            (incident_id, incident_id),
        )
        return [{key: row[key] for key in row.keys()} for row in rows]

