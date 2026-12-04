"""Adverse-wind / gust robustness comparison (SYNTHETIC perturbation of the sampled weather)."""

from __future__ import annotations

from typing import Callable

from app.core.contracts import AdverseComparison, DataClassification, FeasibilityResult, Provenance
from app.core.units import normalize_rad

from .config import MODEL_VERSION, AdverseWeatherConfig
from .sampler_adapter import perturbed_provider


def adverse_provider(base_provider, cfg: AdverseWeatherConfig):
    return perturbed_provider(base_provider, speed_multiplier=cfg.wind_speed_multiplier,
                              speed_add_ms=cfg.wind_speed_add_ms, bearing_shift_rad=cfg.wind_bearing_shift_rad,
                              gust_ms=cfg.gust_ms, label=cfg.label)


def compare_adverse(evaluate: Callable[[object], FeasibilityResult], base_provider,
                    cfg: AdverseWeatherConfig | None = None) -> AdverseComparison:
    """``evaluate(provider)`` must run the same evaluation with the given weather provider."""
    cfg = cfg or AdverseWeatherConfig()
    base = evaluate(base_provider)
    adv = evaluate(adverse_provider(base_provider, cfg))
    delta = (adv.battery.margin_s - base.battery.margin_s
             if adv.battery.margin_s is not None and base.battery.margin_s is not None else None)
    return AdverseComparison(
        scenario_id=base.scenario_id, revision_id=base.revision_id, generated_at=base.generated_at,
        provenance=Provenance(source="app.modules.feasibility.adverse", detail=cfg.model_dump()),
        data_classification=DataClassification.SIMULATED,
        quality_flags=["SIMULATION_ONLY", "ADVERSE_WEATHER_IS_SYNTHETIC"],
        model_version=MODEL_VERSION, config_version=base.config_version,
        depot_id=base.depot_id, incident_id=base.incident_id, adverse_parameters=cfg.model_dump(),
        baseline=base, adverse=adv, status_changed=base.status != adv.status, margin_delta_s=delta,
        added_reason_codes=[c for c in adv.reason_codes if c not in base.reason_codes],
        removed_reason_codes=[c for c in base.reason_codes if c not in adv.reason_codes])


__all__ = ["adverse_provider", "compare_adverse", "normalize_rad"]
