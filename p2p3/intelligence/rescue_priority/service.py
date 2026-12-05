from __future__ import annotations

import json
from typing import Any

from ...schemas import utc_now
from ..contracts import envelope, iso
from .contracts import (
    OperatorReviewRequest,
    PriorityEvaluateRequest,
    ResourceOptimizeRequest,
    ResourceSimulateRequest,
)
from .criteria import assess_incident
from .optimizer import TIER_ORDER, allocate_resources, compare_plans
from .ranking import rank_incident, rank_sectors
from .resource_inventory import build_default_inventory, inventory_summary, normalise_inventory
from .sectors import deduplicate_population, generate_sectors


class RescuePriorityService:
    def __init__(self, service):
        self.service = service
        self.store = service.artifacts
        self.datasets = service.datasets

    # -- priority evaluation --------------------------------------------
    def evaluate(self, request: PriorityEvaluateRequest) -> dict[str, Any]:
        at = request.at or utc_now()
        rows = self._incident_rows(request)
        observations = {
            observation.incident_id: observation for observation in request.operator_observations
        }
        generated = utc_now()
        flags = [
            "priority_weights_are_policy_not_validated_coefficients",
            "human_operator_decision_required",
            "no_lives_saved_estimate_available",
            "population_estimates_are_not_individual_level_counts",
        ]
        incident_contexts = []
        all_sectors: list[dict[str, Any]] = []
        sector_flags: list[str] = []
        for row in rows:
            incident_id = row["id"]
            sector_payload = generate_sectors(
                self.service,
                incident_id,
                search_radius_km=float(request.model_parameters.get("sector_search_radius_km", 10.0)),
            )
            sector_flags.extend(sector_payload["quality_flags"])
            centre = sector_payload["centre"]
            incident_contexts.append(
                {
                    "incident_id": incident_id,
                    "centre": centre,
                    "forecast_run_id": sector_payload["forecast_run_id"],
                    "forecast_footprints_available": sector_payload["forecast_footprints_available"],
                }
            )
            for sector in sector_payload["sectors"]:
                sector["forecast_run_id"] = sector_payload["forecast_run_id"]
                all_sectors.append(sector)
        flags.extend(sector_flags)
        flags.extend(deduplicate_population(all_sectors))
        ranked_sectors = rank_sectors(all_sectors)
        sectors_by_incident: dict[str, list[dict[str, Any]]] = {}
        for sector in ranked_sectors:
            sectors_by_incident.setdefault(sector["incident_id"], []).append(sector)

        default_inventory, inventory_flags = build_default_inventory(
            self.service,
            incident_contexts,
        )
        flags.extend(inventory_flags)
        ranked_incidents = []
        for context in incident_contexts:
            incident_id = context["incident_id"]
            sectors = sectors_by_incident.get(incident_id, [])
            assessment = assess_incident(
                self.service,
                incident_id=incident_id,
                centre=context["centre"],
                sectors=sectors,
                inventory=default_inventory,
                request=request,
                observation=observations.get(incident_id),
            )
            ranked = rank_incident(assessment, sectors, request.weights)
            flags.extend(ranked["quality_flags"])
            ranked_incidents.append(
                {
                    **context,
                    **{
                        key: value
                        for key, value in ranked.items()
                        if key not in {"quality_flags"}
                    },
                    "sectors": sectors,
                    "quality_flags": ranked["quality_flags"],
                }
            )
        ranked_incidents.sort(
            key=lambda item: (
                TIER_ORDER.get(item["priority_tier"], 3),
                -(item.get("priority_score") or 0),
                item["incident_id"],
            )
        )
        for index, incident in enumerate(ranked_incidents, start=1):
            incident["incident_rank"] = index
        for index, sector in enumerate(ranked_sectors, start=1):
            sector["sector_rank"] = index

        tier_counts = {tier: 0 for tier in TIER_ORDER}
        for incident in ranked_incidents:
            tier_counts[incident["priority_tier"]] += 1
        known_population = sum(
            (incident["population"].get("known_total_estimate") or 0)
            for incident in ranked_incidents
        ) if any(
            incident["population"].get("known_total_estimate") is not None
            for incident in ranked_incidents
        ) else None
        imminent_population = sum(
            (incident["population"].get("imminent_estimate") or 0)
            for incident in ranked_incidents
        ) if any(
            incident["population"].get("imminent_estimate") is not None
            for incident in ranked_incidents
        ) else None
        slacks = [
            incident["time"]["response_slack_minutes"]
            for incident in ranked_incidents
            if incident["time"].get("response_slack_minutes") is not None
        ]
        etis = [
            incident["time"]["eti_minutes"]
            for incident in ranked_incidents
            if incident["time"].get("eti_minutes") is not None
        ]
        summary = {
            "incident_count": len(ranked_incidents),
            "sector_count": len(ranked_sectors),
            "tier_counts": tier_counts,
            "p0_incident_count": tier_counts.get("P0", 0),
            "known_population_at_risk_estimate": known_population,
            "imminent_population_estimate": imminent_population,
            "minimum_eti_minutes": min(etis) if etis else None,
            "minimum_response_slack_minutes": min(slacks) if slacks else None,
            "inventory": inventory_summary(default_inventory),
            "deduplicated_zone_count": sum(
                1 for sector in ranked_sectors if sector.get("deduplicated_against_sector_id")
            ),
            "human_operator_decision_required": True,
            "statement": (
                "Relative priority ranking for human review. Tiers override numerical scores. "
                "Unknown population is not treated as zero exposure."
            ),
        }
        evaluate_id = self.store.new_id("CMD")
        payload = {
            **envelope(
                module="rescue_priority_intelligence",
                generated_at=generated,
                scenario_scope="MULTI_INCIDENT_COMMAND",
                observation_time=at,
                data_sources=[
                    "incidents table",
                    "protected_zones table",
                    "P2 projections",
                    "threat_assessments table",
                    "temporal intelligence artifacts",
                    "smoke-sense intelligence artifacts",
                    str(self.datasets.weather_path),
                    str(self.datasets.depots_path),
                ],
                quality_flags=flags
                + [
                    "synthetic_resource_inventory_used_for_response_estimates"
                    if default_inventory
                    else "no_resource_inventory_available",
                ],
                assumptions=[
                    "Incident priority tiers are a configurable life-safety policy and must be validated by emergency authorities.",
                    "Population exposure uses mapped zone population estimates; unknown values are retained as unknown.",
                    "The same mapped zone population is counted once across simultaneous incidents.",
                    "Response time uses a synthetic demonstration inventory and straight-line travel.",
                    "Smoke exposure is a relative index, not AQI or measured concentration.",
                    "Economic material values are unavailable and are not treated as zero exposure.",
                ],
                uncertainty={
                    "kind": "multi-criteria-life-safety-ranking",
                    "calibrated_probability": False,
                    "lives_saved_estimate": None,
                    "statement": "Decision support ranking only; human commanders retain all dispatch authority.",
                },
                provenance={
                    "engine": "earthwatch-rescue-priority-intelligence",
                    "sector_search_radius_km": request.model_parameters.get(
                        "sector_search_radius_km", 10.0
                    ),
                    "preparation_minutes": request.model_parameters.get("preparation_minutes", 15.0),
                    "weights": request.weights.model_dump(),
                },
            ),
            "evaluate_id": evaluate_id,
            "at": iso(at),
            "weights": request.weights.model_dump(),
            "weights_note": "Configurable initial policy weights; not validated rescue coefficients.",
            "incidents": ranked_incidents,
            "sectors": ranked_sectors,
            "summary": summary,
            "quality_flags": list(dict.fromkeys(flags)),
            "map": self._command_map(ranked_incidents, ranked_sectors),
        }
        self.store.save(
            artifact_type="COMMAND_PRIORITY",
            module="rescue_priority_intelligence",
            artifact_id=evaluate_id,
            assessment_id=evaluate_id,
            payload=payload,
            observation_time=at,
        )
        return payload

    def _incident_rows(self, request: PriorityEvaluateRequest):
        if request.incident_ids:
            rows = []
            for incident_id in request.incident_ids:
                row = self.service.database.one(
                    "SELECT * FROM incidents WHERE id=?", (incident_id,)
                )
                if not row:
                    raise KeyError(f"Incident not found: {incident_id}")
                rows.append(row)
            return rows
        max_incidents = int(request.model_parameters.get("max_incidents", 25))
        return self.service.database.all(
            "SELECT * FROM incidents ORDER BY created_at DESC LIMIT ?",
            (max(1, min(max_incidents, 100)),),
        )

    @staticmethod
    def _command_map(incidents: list[dict[str, Any]], sectors: list[dict[str, Any]]) -> dict[str, Any]:
        features = []
        for incident in incidents:
            features.append(
                {
                    "type": "Feature",
                    "id": f"INCIDENT-{incident['incident_id']}",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [
                            incident["centre"]["lon"],
                            incident["centre"]["lat"],
                        ],
                    },
                    "properties": {
                        "kind": "RANKED_INCIDENT",
                        "incident_id": incident["incident_id"],
                        "incident_rank": incident["incident_rank"],
                        "priority_tier": incident["priority_tier"],
                        "priority_score": incident["priority_score"],
                        "tier_label": incident["tier_label"],
                        "human_decision_required": True,
                    },
                }
            )
        for sector in sectors:
            features.append(
                {
                    "type": "Feature",
                    "id": sector["sector_id"],
                    "geometry": sector["geometry"],
                    "properties": {
                        "kind": "RESCUE_SECTOR",
                        "sector_id": sector["sector_id"],
                        "incident_id": sector["incident_id"],
                        "sector_rank": sector["sector_rank"],
                        "sector_priority_tier": sector["sector_priority_tier"],
                        "sector_priority_score": sector["sector_priority_score"],
                        "population_estimate": sector.get("population_estimate"),
                        "population_counted": sector.get("population_counted"),
                        "eti_minutes": sector.get("eti_minutes"),
                        "human_decision_required": True,
                    },
                }
            )
        return {
            "type": "FeatureCollection",
            "features": features,
            "metadata": {
                "kind": "MULTI_INCIDENT_COMMAND_MAP",
                "advisory_only": True,
                "note": "Ranked incidents and rescue sectors; not an evacuation or dispatch order.",
            },
        }

    # -- retrieval -------------------------------------------------------
    def get(self, evaluate_id: str) -> dict[str, Any]:
        artifact = self.store.get(evaluate_id, artifact_type="COMMAND_PRIORITY")
        if not artifact:
            raise KeyError(f"Command priority evaluation not found: {evaluate_id}")
        return artifact["payload"]

    def latest(self) -> dict[str, Any]:
        artifact = self.store.latest("COMMAND_PRIORITY")
        if not artifact:
            raise KeyError(
                "No command priority evaluation available; run POST /api/v1/command/priorities/evaluate first"
            )
        return artifact["payload"]

    def _resolve_evaluation(self, evaluate_id: str | None, auto_create: bool = True) -> dict[str, Any]:
        if evaluate_id:
            return self.get(evaluate_id)
        try:
            return self.latest()
        except KeyError:
            if auto_create:
                return self.evaluate(PriorityEvaluateRequest())
            raise

    def incidents(self, evaluate_id: str | None = None) -> dict[str, Any]:
        payload = self._resolve_evaluation(evaluate_id, auto_create=True)
        return {
            "evaluate_id": payload["evaluate_id"],
            "generated_at": payload["generated_at"],
            "weights": payload["weights"],
            "weights_note": payload["weights_note"],
            "incidents": [
                {
                    key: value
                    for key, value in incident.items()
                    if key != "sectors"
                }
                for incident in payload["incidents"]
            ],
            "summary": payload["summary"],
            "quality_flags": payload["quality_flags"],
        }

    def sectors(self, evaluate_id: str | None = None) -> dict[str, Any]:
        payload = self._resolve_evaluation(evaluate_id, auto_create=True)
        return {
            "evaluate_id": payload["evaluate_id"],
            "generated_at": payload["generated_at"],
            "sectors": payload["sectors"],
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "id": sector["sector_id"],
                    "geometry": sector["geometry"],
                    "properties": {
                        key: value
                        for key, value in sector.items()
                        if key != "geometry"
                    },
                }
                for sector in payload["sectors"]
            ],
            "metadata": {
                "note": "Rescue-sector ranking for human review; not an evacuation order.",
                "sector_count": len(payload["sectors"]),
            },
        }

    # -- resources -------------------------------------------------------
    def _inventory_for(
        self,
        payload: dict[str, Any],
        supplied: list[Any] | None,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        if supplied:
            return normalise_inventory(supplied), [
                "operator_supplied_resource_inventory",
                "operator_supplied_inventory_availability_not_independently_verified",
            ]
        contexts = [
            {"incident_id": incident["incident_id"], "centre": incident["centre"]}
            for incident in payload.get("incidents", [])
        ]
        return build_default_inventory(self.service, contexts)

    def optimize(self, request: ResourceOptimizeRequest) -> dict[str, Any]:
        payload = self._resolve_evaluation(request.evaluate_id, auto_create=request.auto_evaluate)
        inventory, inventory_flags = self._inventory_for(payload, request.inventory)
        plan = allocate_resources(
            evaluation_id=payload["evaluate_id"],
            incidents=payload["incidents"],
            sectors=payload["sectors"],
            inventory=inventory,
            reserve_fraction=request.reserve_fraction,
            target_minutes=request.target_minutes,
            inventory_flags=inventory_flags,
        )
        plan["plan_id"] = self.store.new_id("CMDPLAN")
        plan["evaluate_id"] = payload["evaluate_id"]
        plan["inventory_source"] = (
            "OPERATOR_SUPPLIED" if request.inventory else "SYNTHETIC_DEMONSTRATION"
        )
        plan["quality_flags"] = list(
            dict.fromkeys(
                plan["quality_flags"]
                + payload["quality_flags"]
                + ["human_operator_decision_required"]
            )
        )
        self.store.save(
            artifact_type="RESOURCE_PLAN",
            module="rescue_priority_intelligence",
            artifact_id=plan["plan_id"],
            assessment_id=payload["evaluate_id"],
            payload=plan,
        )
        return plan

    def _latest_plan(self, evaluate_id: str | None = None) -> dict[str, Any] | None:
        artifacts = self.store.list("RESOURCE_PLAN", limit=200)
        for artifact in artifacts:
            if evaluate_id is None or artifact["payload"].get("evaluate_id") == evaluate_id:
                return artifact["payload"]
        return None

    def assignments(self, evaluate_id: str | None = None) -> dict[str, Any]:
        plan = self._latest_plan(evaluate_id)
        if plan is None:
            raise KeyError(
                "No resource plan available; run POST /api/v1/command/resources/optimize first"
            )
        return {
            "plan_id": plan["plan_id"],
            "evaluate_id": plan["evaluate_id"],
            "generated_at": plan["generated_at"],
            "assignments": plan["assignments"],
            "summary": plan["summary"],
            "quality_flags": plan["quality_flags"],
            "advisory_note": plan["summary"]["statement"],
        }

    def unmet_needs(self, evaluate_id: str | None = None) -> dict[str, Any]:
        plan = self._latest_plan(evaluate_id)
        if plan is None:
            raise KeyError(
                "No resource plan available; run POST /api/v1/command/resources/optimize first"
            )
        by_type: dict[str, int] = {}
        for item in plan["unmet_needs"]:
            by_type[item["resource_type"]] = by_type.get(item["resource_type"], 0) + item["missing_count"]
        return {
            "plan_id": plan["plan_id"],
            "evaluate_id": plan["evaluate_id"],
            "unmet_needs": plan["unmet_needs"],
            "unmet_by_resource_type": by_type,
            "total_unmet_count": sum(by_type.values()),
            "summary": plan["summary"],
            "quality_flags": plan["quality_flags"],
        }

    def simulate(self, request: ResourceSimulateRequest) -> dict[str, Any]:
        payload = self._resolve_evaluation(request.evaluate_id, auto_create=request.auto_evaluate)
        base_inventory, inventory_flags = self._inventory_for(payload, request.inventory)
        unavailable = set(request.unavailable_resource_ids)
        scenario_inventory = [
            {**resource, "available": False}
            if resource.get("resource_id") in unavailable
            else dict(resource)
            for resource in base_inventory
        ]
        scenario_inventory.extend(normalise_inventory(request.additional_resources))
        baseline = allocate_resources(
            evaluation_id=payload["evaluate_id"],
            incidents=payload["incidents"],
            sectors=payload["sectors"],
            inventory=base_inventory,
            reserve_fraction=request.reserve_fraction,
            target_minutes=request.target_minutes,
            inventory_flags=inventory_flags,
        )
        scenario = allocate_resources(
            evaluation_id=payload["evaluate_id"],
            incidents=payload["incidents"],
            sectors=payload["sectors"],
            inventory=scenario_inventory,
            reserve_fraction=request.reserve_fraction,
            target_minutes=request.target_minutes,
            inventory_flags=inventory_flags
            + ["what_if_simulation_not_an_operational_plan"],
        )
        baseline["plan_id"] = self.store.new_id("CMDBASE")
        scenario["plan_id"] = self.store.new_id("CMDWHATIF")
        comparison = compare_plans(baseline, scenario)
        simulation_id = self.store.new_id("CMDSIM")
        result = {
            **envelope(
                module="rescue_priority_intelligence",
                generated_at=utc_now(),
                scenario_scope="WHAT_IF_RESOURCE_SIMULATION",
                observation_time=payload.get("observation_time"),
                data_sources=["command priority evaluation", "resource inventory"],
                quality_flags=list(
                    dict.fromkeys(
                        inventory_flags
                        + [
                            "what_if_simulation_not_an_operational_plan",
                            "human_operator_decision_required",
                        ]
                    )
                ),
                assumptions=[
                    "The simulation compares greedy allocations under a modified inventory.",
                    "Resource availability and travel times remain approximate.",
                    "No claim is made that the scenario improves safety outcomes.",
                ],
                uncertainty={
                    "kind": "what-if-allocation-comparison",
                    "calibrated_probability": False,
                    "statement": "Scenario comparison only; not an intervention-effect estimate.",
                },
            ),
            "simulation_id": simulation_id,
            "evaluate_id": payload["evaluate_id"],
            "unavailable_resource_ids": sorted(unavailable),
            "additional_resource_ids": [
                resource.get("resource_id") for resource in normalise_inventory(request.additional_resources)
            ],
            "baseline": baseline,
            "scenario": scenario,
            "comparison": comparison,
        }
        self.store.save(
            artifact_type="RESOURCE_SIMULATION",
            module="rescue_priority_intelligence",
            artifact_id=simulation_id,
            assessment_id=payload["evaluate_id"],
            payload=result,
        )
        return result

    # -- operator review -------------------------------------------------
    def operator_review(self, request: OperatorReviewRequest) -> dict[str, Any]:
        self.get(request.evaluate_id)
        if request.decision == "MODIFY" and not request.overrides:
            raise ValueError("A MODIFY review requires at least one explicit override")
        now = utc_now().isoformat()
        details = {
            "overrides": request.overrides,
            "notes": request.notes,
            "advisory_only": True,
        }
        with self.service.database.transaction() as conn:
            cursor = conn.execute(
                """INSERT INTO mitigation_reviews
                   (run_id,resource_id,sector_id,decision,operator,justification,details_json,created_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (
                    request.evaluate_id,
                    None,
                    None,
                    request.decision,
                    request.operator,
                    request.justification,
                    json.dumps(details, sort_keys=True, default=str),
                    now,
                ),
            )
            review_id = cursor.lastrowid
        return {
            "review_id": review_id,
            "evaluate_id": request.evaluate_id,
            "decision": request.decision,
            "operator": request.operator,
            "justification": request.justification,
            "overrides": request.overrides,
            "notes": request.notes,
            "created_at": now,
            "advisory_note": (
                "Operator review recorded. Dispatch remains a human responsibility; "
                "the system does not authorize or execute resource movements."
            ),
        }

    def history(self, limit: int = 50) -> dict[str, Any]:
        evaluations = self.store.list("COMMAND_PRIORITY", limit=limit)
        reviews = self.service.database.all(
            "SELECT * FROM mitigation_reviews ORDER BY created_at DESC LIMIT ?",
            (max(1, min(limit, 500)),),
        )
        return {
            "evaluations": [
                {
                    "evaluate_id": artifact["payload"]["evaluate_id"],
                    "generated_at": artifact["generated_at"],
                    "observation_time": artifact["observation_time"],
                    "summary": artifact["payload"]["summary"],
                    "tier_counts": artifact["payload"]["summary"]["tier_counts"],
                }
                for artifact in evaluations
            ],
            "operator_reviews": [
                {
                    "review_id": row["id"],
                    "evaluate_id": row["run_id"],
                    "decision": row["decision"],
                    "operator": row["operator"],
                    "justification": row["justification"],
                    "details": json.loads(row["details_json"]),
                    "created_at": row["created_at"],
                }
                for row in reviews
            ],
            "limit": limit,
        }
