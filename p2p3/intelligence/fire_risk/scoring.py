from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from ..contracts import envelope, iso, utc_now
from ..geo import generate_grid_cells, geometry_centroid
from .contracts import RiskAssessmentRequest
from .features import RiskFeatureBuilder, build_grid_context


class FireRiskService:
    def __init__(self, service):
        self.service = service
        self.store = service.artifacts
        self.datasets = service.datasets
        self.builder = RiskFeatureBuilder(service)

    def assess(self, request: RiskAssessmentRequest) -> dict[str, Any]:
        weather, weather_flags = self.datasets.weather()
        as_of = request.as_of or (weather[-1].valid_at if weather else utc_now())
        cells = generate_grid_cells(
            request.bbox,
            request.cell_size_m,
            max_cells=request.max_cells,
        )
        grid = build_grid_context(cells, request.bbox, request.cell_size_m)
        enriched, summary = self.builder.build(request, grid, as_of=as_of)
        assessment_id = self.store.new_id("RISK")
        payload = {
            **envelope(
                module="fire_risk_intelligence",
                generated_at=utc_now(),
                observation_time=as_of,
                scenario_scope="INDEPENDENT_PREVENTIVE_ASSESSMENT",
                data_sources=summary["data_sources"],
                quality_flags=summary["quality_flags"],
                assumptions=[
                    "Risk score is a relative fire-susceptibility index, not a calibrated ignition probability.",
                    "Missing components are explicitly recorded and excluded from the score; they are not treated as zero risk.",
                    "The grid is a regular projected grid, not an H3 mesh; cell resolution is constrained by weather inputs.",
                    "Human activity is approximated from available settlement/hospital zones; roads, industry and historical causes are not available in this dataset.",
                    "Historical FIRMS detections are a lower bound on fire occurrence and do not establish fire-free coverage elsewhere.",
                ],
                uncertainty={
                    "kind": "relative-susceptibility",
                    "calibrated_probability": False,
                    "probability_percentage_available": False,
                    "missing_components_policy": "renormalise available weights; never impute zero",
                },
            ),
            "assessment_id": assessment_id,
            "valid_from": iso(as_of),
            "valid_until": iso(as_of + timedelta(hours=request.horizon_hours)),
            "bbox": request.bbox,
            "cell_size_m": request.cell_size_m,
            "grid_type": "REGULAR_PROJECTED_GRID_WGS84_OUTPUT",
            "weights": request.weights.model_dump(),
            "weights_note": "Illustrative configurable policy weights; not scientifically calibrated coefficients.",
            "summary": summary,
            "cells": enriched,
            "quality_flags": summary["quality_flags"],
        }
        self.store.save(
            artifact_type="FIRE_RISK_MAP",
            module="fire_risk_intelligence",
            artifact_id=assessment_id,
            assessment_id=assessment_id,
            payload=payload,
            observation_time=as_of,
        )
        response = {key: value for key, value in payload.items() if key != "cells"}
        response["high_risk_cells"] = summary["high_risk_cells"]
        response["map_url"] = f"/api/v1/risk/map?assessment_id={assessment_id}"
        return response

    def latest(self) -> dict[str, Any]:
        value = self.store.latest("FIRE_RISK_MAP")
        if not value:
            raise KeyError("No fire-risk assessment available; run POST /api/v1/risk/assessments first")
        return value["payload"]

    def get_assessment(self, assessment_id: str | None = None) -> dict[str, Any]:
        if assessment_id is None:
            return self.latest()
        value = self.store.get(assessment_id, artifact_type="FIRE_RISK_MAP")
        if not value:
            raise KeyError(f"Fire-risk assessment not found: {assessment_id}")
        return value["payload"]

    def as_map(self, assessment_id: str | None = None) -> dict[str, Any]:
        payload = self.get_assessment(assessment_id)
        features = []
        for cell in payload["cells"]:
            features.append(
                {
                    "type": "Feature",
                    "id": cell["cell_id"],
                    "geometry": cell["geometry"],
                    "properties": {
                        key: value
                        for key, value in cell.items()
                        if key not in {"geometry"}
                    }
                    | {"assessment_id": payload["assessment_id"], "valid_until": payload["valid_until"]},
                }
            )
        return {
            "type": "FeatureCollection",
            "features": features,
            "metadata": {
                "assessment_id": payload["assessment_id"],
                "generated_at": payload["generated_at"],
                "valid_from": payload["valid_from"],
                "valid_until": payload["valid_until"],
                "cell_size_m": payload["cell_size_m"],
                "weights": payload["weights"],
                "summary": payload["summary"],
                "quality_flags": payload["quality_flags"],
                "note": "Relative fire-susceptibility index; not a calibrated ignition probability and not an active-fire detection.",
            },
        }

    def cell(self, cell_id: str, assessment_id: str | None = None) -> dict[str, Any]:
        payload = self.get_assessment(assessment_id)
        for cell in payload["cells"]:
            if cell["cell_id"] == cell_id:
                return {
                    **cell,
                    "assessment_id": payload["assessment_id"],
                    "valid_from": payload["valid_from"],
                    "valid_until": payload["valid_until"],
                    "weights": payload["weights"],
                    "risk_score_statement": "Relative susceptibility index in [0,1]; not an ignition probability.",
                }
        raise KeyError(f"Risk cell not found: {cell_id}")

    def list_assessments(self, limit: int = 20) -> list[dict[str, Any]]:
        values = self.store.list("FIRE_RISK_MAP", limit=limit)
        return [
            {
                "assessment_id": value["payload"]["assessment_id"],
                "generated_at": value["generated_at"],
                "valid_from": value["payload"]["valid_from"],
                "valid_until": value["payload"]["valid_until"],
                "summary": value["payload"]["summary"],
            }
            for value in values
        ]
