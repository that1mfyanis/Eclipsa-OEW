from __future__ import annotations

from typing import Any

from .contracts import SmokeAssessmentRequest


def assess_air_quality(request: SmokeAssessmentRequest, emissions: dict[str, Any]) -> dict[str, Any]:
    background = None
    if request.background_pm2_5_ugm3 is not None or request.background_pm10_ugm3 is not None:
        background = {
            "pm2_5_ugm3": request.background_pm2_5_ugm3,
            "pm10_ugm3": request.background_pm10_ugm3,
            "source": request.background_air_quality_source or "operator-supplied",
            "averaging_period": "UNKNOWN",
            "kind": "EXTERNAL_BACKGROUND_VALUE",
        }
    return {
        "aqi": None,
        "aqi_status": "NOT_COMPUTED",
        "aqi_reason": (
            "The MVP produces a relative smoke exposure index from simplified dispersion. "
            "AQI requires documented pollutant concentrations and averaging periods."
        ),
        "external_background": background,
        "wildfire_contribution": {
            "kind": "RELATIVE_INDEX_ONLY",
            "value": None,
            "note": "No wildfire-specific pollutant concentration is added to any background forecast.",
        },
        "double_counting_guard": (
            "If an external air-quality product already assimilates the same fire emissions, adding the "
            "MVP plume mass again would double-count. No addition is performed."
        ),
        "emission_quality": emissions.get("quality"),
        "measured_vs_modelled": {
            "measured": False,
            "external_model": background is not None,
            "wildfire_specific_estimate": False,
            "relative_index": True,
        },
    }
