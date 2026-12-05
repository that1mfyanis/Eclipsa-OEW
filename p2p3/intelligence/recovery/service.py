from __future__ import annotations

import json
from typing import Any

from ...schemas import utc_now
from ...spatial import geometry_from_geojson
from ..contracts import envelope, iso, parse_datetime
from .burn_severity import build_burn_severity, severity_feature_collection
from .cause import investigate_cause, prevention_recommendations, recurrence_map
from .contracts import (
    CoverageRequest,
    RecoveryAssessmentRequest,
    ResourceOptimizationRequest,
    VegetationRecoveryRequest,
)
from .coverage import analyze_coverage
from .optimizer import optimize_distribution
from .rehabilitation import build_rehabilitation_plan
from .vegetation import assess_vegetation_recovery


class RecoveryService:
    def __init__(self, service):
        self.service = service
        self.store = service.artifacts

    # -- assessment -----------------------------------------------------
    def assess(self, incident_id: str, request: RecoveryAssessmentRequest) -> dict[str, Any]:
        row = self.service.database.one("SELECT * FROM incidents WHERE id=?", (incident_id,))
        if not row:
            raise KeyError(f"Incident not found: {incident_id}")
        incident_geometry = geometry_from_geojson(json.loads(row["observed_geometry_json"]))
        burn = build_burn_severity(
            service=self.service,
            incident_geometry=incident_geometry,
            request=request,
        )
        rehabilitation = build_rehabilitation_plan(
            service=self.service,
            burn_payload=burn,
            request=request,
        )
        latest_vegetation = self._latest_vegetation_payload(incident_id)
        assessment_id = self.store.new_id("RECOVERY")
        generated = utc_now()
        observation_time = parse_datetime(row["observed_at"])
        flags = list(
            dict.fromkeys(
                burn["quality_flags"]
                + rehabilitation["quality_flags"]
                + ([] if request.data_mode == "IMPORTED_DNBR" else ["synthetic_demonstration_mode"])
            )
        )
        data_sources = [
            "incidents table",
            "protected_zones table",
            str(self.service.datasets.weather_path),
        ]
        if request.data_mode == "IMPORTED_DNBR":
            data_sources.append("operator-imported dNBR sectors")
        if latest_vegetation:
            data_sources.append(f"vegetation-recovery artifact {latest_vegetation['assessment_id']}")
        payload = {
            **envelope(
                module="recovery_intelligence",
                generated_at=generated,
                incident_id=incident_id,
                scenario_scope="POST_FIRE_RECOVERY_ASSESSMENT",
                observation_time=observation_time,
                data_sources=data_sources,
                quality_flags=flags,
                assumptions=[
                    "Burn severity is derived from explicit imported dNBR sectors or a clearly labelled synthetic demonstration raster.",
                    "Neither forecast footprints nor synthetic severity values are verified burned area.",
                    "Rehabilitation Priority Index weights are configurable policy weights, not validated ecological coefficients.",
                    "All rehabilitation recommendations require forestry-specialist validation.",
                    "Vegetation recovery is only computed from imported multi-date observations.",
                ],
                uncertainty={
                    "kind": "post-fire-severity-policy-index",
                    "calibrated_probability": False,
                    "synthetic_severity": request.data_mode == "SYNTHETIC_DEMONSTRATION",
                    "verified_burned_area": False,
                    "statement": "Post-fire decision support based on unverified or synthetic inputs; not a damage compensation assessment.",
                },
                provenance={
                    "engine": "earthwatch-recovery-intelligence",
                    "data_mode": request.data_mode,
                    "sector_size_m": request.sector_size_m,
                    "seed": request.seed,
                    "sector_count": len(burn["sectors"]),
                },
            ),
            "assessment_id": assessment_id,
            "data_mode": request.data_mode,
            "burn_severity": {
                "summary": burn["summary"],
                "sector_count": len(burn["sectors"]),
                "map_url": f"/api/v1/recovery/incidents/{incident_id}/burn-severity?assessment_id={assessment_id}",
            },
            "rehabilitation": {
                "summary": rehabilitation["summary"],
                "sector_count": len(rehabilitation["sectors"]),
                "map_url": f"/api/v1/recovery/incidents/{incident_id}/rehabilitation-plan?assessment_id={assessment_id}",
            },
            "vegetation_recovery": (
                {
                    "available": True,
                    "assessment_id": latest_vegetation["assessment_id"],
                    **latest_vegetation["summary"],
                }
                if latest_vegetation
                else {
                    "available": False,
                    "status": "INSUFFICIENT_OBSERVATIONS",
                    "message": "No imported vegetation observations exist for this incident.",
                }
            ),
            "sectors": {
                "burn_severity": burn["sectors"],
                "rehabilitation": rehabilitation["sectors"],
            },
            "quality_flags": flags,
        }
        self.store.save(
            artifact_type="RECOVERY_ASSESSMENT",
            module="recovery_intelligence",
            artifact_id=assessment_id,
            incident_id=incident_id,
            assessment_id=assessment_id,
            payload=payload,
            observation_time=observation_time,
        )
        return {
            key: value
            for key, value in payload.items()
            if key != "sectors"
        }

    def get_assessment(self, incident_id: str, assessment_id: str | None = None) -> dict[str, Any]:
        if assessment_id:
            artifact = self.store.get(assessment_id, artifact_type="RECOVERY_ASSESSMENT")
            if not artifact:
                raise KeyError(f"Recovery assessment not found: {assessment_id}")
            payload = artifact["payload"]
            if payload.get("incident_id") != incident_id:
                raise KeyError(
                    f"Recovery assessment {assessment_id} does not belong to incident {incident_id}"
                )
            return payload
        artifact = self.store.latest("RECOVERY_ASSESSMENT", incident_id=incident_id)
        if not artifact:
            raise KeyError(
                f"No recovery assessment available for incident {incident_id}; "
                "run POST /api/v1/recovery/incidents/{id}/assess first"
            )
        return artifact["payload"]

    def burn_severity(self, incident_id: str, assessment_id: str | None = None) -> dict[str, Any]:
        payload = self.get_assessment(incident_id, assessment_id)
        burn = payload["burn_severity"]
        sectors = payload["sectors"]["burn_severity"]
        collection = severity_feature_collection({"summary": burn["summary"], "sectors": sectors})
        collection["metadata"] = {
            **collection["metadata"],
            "assessment_id": payload["assessment_id"],
            "incident_id": incident_id,
            "data_mode": payload["data_mode"],
            "generated_at": payload["generated_at"],
            "quality_flags": payload["quality_flags"],
            "note": burn["summary"].get("statement"),
        }
        return collection

    def rehabilitation_plan(self, incident_id: str, assessment_id: str | None = None) -> dict[str, Any]:
        payload = self.get_assessment(incident_id, assessment_id)
        rehabilitation = payload["rehabilitation"]
        sectors = payload["sectors"]["rehabilitation"]
        features = []
        for sector in sectors:
            properties = {key: value for key, value in sector.items() if key != "geometry"}
            features.append(
                {
                    "type": "Feature",
                    "id": sector["sector_id"],
                    "geometry": sector["geometry"],
                    "properties": properties,
                }
            )
        return {
            "type": "FeatureCollection",
            "features": features,
            "metadata": {
                "assessment_id": payload["assessment_id"],
                "incident_id": incident_id,
                "generated_at": payload["generated_at"],
                "summary": rehabilitation["summary"],
                "quality_flags": payload["quality_flags"],
                "note": rehabilitation["summary"].get("statement"),
            },
        }

    # -- vegetation -----------------------------------------------------
    def save_vegetation(self, incident_id: str, request: VegetationRecoveryRequest) -> dict[str, Any]:
        row = self.service.database.one("SELECT id FROM incidents WHERE id=?", (incident_id,))
        if not row:
            raise KeyError(f"Incident not found: {incident_id}")
        result = assess_vegetation_recovery(request)
        assessment_id = self.store.new_id("VEG")
        generated = utc_now()
        payload = {
            **envelope(
                module="recovery_intelligence",
                generated_at=generated,
                incident_id=incident_id,
                scenario_scope="POST_FIRE_VEGETATION_RECOVERY",
                observation_time=request.post_fire.observed_at,
                data_sources=[
                    "operator-imported NDVI/NBR/NDMI observations",
                    *([request.reference_area_note] if request.reference_area_note else []),
                ],
                quality_flags=result["quality_flags"],
                assumptions=[
                    "Only imported observations are used; synthetic defaults are never generated.",
                    "NDVI recovery is a spectral indicator, not complete ecological recovery.",
                    "Comparable seasonal dates and unburned reference areas are required for operational interpretation.",
                ],
                uncertainty={
                    "kind": "spectral-recovery-trajectory",
                    "calibrated_probability": False,
                    "statement": "NDVI/NBR trajectory only; ecological recovery requires field validation.",
                },
            ),
            "assessment_id": assessment_id,
            "summary": result["summary"],
            "trajectory": result["trajectory"],
            "areas": result["areas"],
            "quality_flags": result["quality_flags"],
        }
        self.store.save(
            artifact_type="VEGETATION_RECOVERY",
            module="recovery_intelligence",
            artifact_id=assessment_id,
            incident_id=incident_id,
            assessment_id=assessment_id,
            payload=payload,
            observation_time=request.post_fire.observed_at,
        )
        return payload

    def vegetation_recovery(self, incident_id: str) -> dict[str, Any]:
        payload = self._latest_vegetation_payload(incident_id)
        if payload:
            return payload
        return {
            **envelope(
                module="recovery_intelligence",
                generated_at=utc_now(),
                incident_id=incident_id,
                scenario_scope="POST_FIRE_VEGETATION_RECOVERY",
                data_sources=[],
                quality_flags=[
                    "insufficient_observations",
                    "no_synthetic_vegetation_recovery_generated",
                ],
                assumptions=[
                    "Vegetation recovery is not estimated without imported multi-date observations.",
                ],
            ),
            "status": "INSUFFICIENT_OBSERVATIONS",
            "summary": {
                "status": "INSUFFICIENT_OBSERVATIONS",
                "message": (
                    "No imported pre-fire, post-fire and follow-up NDVI/NBR observations exist. "
                    "POST observations to /api/v1/recovery/incidents/{id}/vegetation-recovery."
                ),
            },
            "trajectory": [],
            "areas": {
                "recovering_normally": [],
                "recovering_slowly": [],
                "potential_rehabilitation_failures": [],
                "requiring_renewed_field_inspection": [],
            },
        }

    def _latest_vegetation_payload(self, incident_id: str) -> dict[str, Any] | None:
        artifact = self.store.latest("VEGETATION_RECOVERY", incident_id=incident_id)
        return artifact["payload"] if artifact else None

    # -- resource coverage / optimization -------------------------------
    def coverage(self, request: CoverageRequest) -> dict[str, Any]:
        return analyze_coverage(self.service, request)

    def optimize(self, request: ResourceOptimizationRequest) -> dict[str, Any]:
        payload = optimize_distribution(self.service, request)
        plan_id = self.store.new_id("RECPLAN")
        payload["plan_id"] = plan_id
        self.store.save(
            artifact_type="RECOVERY_RESOURCE_PLAN",
            module="recovery_intelligence",
            artifact_id=plan_id,
            assessment_id=plan_id,
            payload=payload,
        )
        return payload

    # -- cause / recurrence / prevention --------------------------------
    def cause_investigation(self, incident_id: str) -> dict[str, Any]:
        return investigate_cause(self.service, incident_id)

    def recurrence(
        self,
        *,
        bbox: list[float] | None = None,
        cell_size_m: float = 20_000,
        max_cells: int = 4_000,
    ) -> dict[str, Any]:
        return recurrence_map(
            self.service,
            bbox=bbox,
            cell_size_m=cell_size_m,
            max_cells=max_cells,
        )

    def prevention(
        self,
        *,
        bbox: list[float] | None = None,
        cell_size_m: float = 20_000,
        max_cells: int = 4_000,
        limit: int = 10,
    ) -> dict[str, Any]:
        return prevention_recommendations(
            self.service,
            bbox=bbox,
            cell_size_m=cell_size_m,
            max_cells=max_cells,
            limit=limit,
        )
