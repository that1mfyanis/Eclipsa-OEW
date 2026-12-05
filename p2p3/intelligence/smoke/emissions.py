from __future__ import annotations

from datetime import datetime
from typing import Any

from ..contracts import parse_datetime


# Coefficients are illustrative and documented.  They convert satellite FRP
# into an order-of-magnitude biomass-burning rate; they are not measurements.
BIOMASS_KG_PER_MJ = 0.368  # Wooster et al. (2005)-style combustion-rate conversion
DEFAULT_EMISSION_FACTORS_G_PER_KG = {
    "pm2_5": 8.0,
    "pm10": 12.0,
    "co": 80.0,
    "co2": 1600.0,
}


def estimate_fire_age(service, incident_id: str, at: datetime) -> tuple[dict[str, Any], list[str]]:
    temporal = service.temporal.latest(incident_id)
    flags: list[str] = []
    if temporal is None:
        from ..temporal_intelligence.contracts import TemporalRefreshRequest

        try:
            temporal = service.temporal.refresh_incident(
                incident_id,
                TemporalRefreshRequest(incident_id=incident_id, as_of=at),
            )
            flags.append("temporal_intelligence_refreshed_for_smoke")
        except Exception:
            temporal = None
    if temporal and temporal.get("last_detected_at"):
        last = parse_datetime(temporal["last_detected_at"])
        first = parse_datetime(temporal.get("first_detected_at"))
        age = (at - last).total_seconds() / 3600 if last else None
        observed_age = temporal.get("observed_age_hours")
        return (
            {
                "first_detected_at": temporal.get("first_detected_at"),
                "last_detected_at": temporal.get("last_detected_at"),
                "observed_age_hours_at_last_detection": observed_age,
                "time_since_last_detection_hours": round(age, 2) if age is not None else None,
                "estimated_ignition_interval": None,
                "estimated_ignition_interval_reason": "No reliable fire-free observation before the first detection is available.",
                "evolution_state": temporal.get("evolution_state"),
                "possible_reactivation": temporal.get("possible_reactivation"),
                "statement": "Fire observed for approximately "
                f"{observed_age or 0:.1f} hours; exact ignition time unknown.",
            },
            flags + ["fire_age_is_observed_lower_bound", "smoke_colour_not_used_for_fire_age"],
        )
    row = service.database.one("SELECT observed_at FROM incidents WHERE id=?", (incident_id,))
    if row:
        observed = parse_datetime(row["observed_at"])
        age = (at - observed).total_seconds() / 3600 if observed else None
        flags.append("fire_age_from_operator_observation_not_satellite_track")
        return (
            {
                "first_detected_at": observed.isoformat() if observed else None,
                "last_detected_at": observed.isoformat() if observed else None,
                "observed_age_hours_at_last_detection": round(age, 2) if age is not None else None,
                "time_since_last_detection_hours": round(age, 2) if age is not None else None,
                "estimated_ignition_interval": None,
                "evolution_state": "INSUFFICIENT_OBSERVATIONS",
                "possible_reactivation": None,
                "statement": "Fire age is unknown from satellite observations; operator observation time is used as a lower bound.",
            },
            flags,
        )
    return (
        {
            "first_detected_at": None,
            "last_detected_at": None,
            "observed_age_hours_at_last_detection": None,
            "time_since_last_detection_hours": None,
            "estimated_ignition_interval": None,
            "evolution_state": "INSUFFICIENT_OBSERVATIONS",
            "statement": "Fire age unknown; no detections or operator observation timestamp are available.",
        },
        flags + ["fire_age_unavailable"],
    )


def estimate_emissions(
    *,
    temporal: dict[str, Any] | None,
    fuel_class: str | None,
    emission_factor_pm25_g_per_kg: float | None = None,
    model_parameters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    parameters = model_parameters or {}
    factor = emission_factor_pm25_g_per_kg or float(parameters.get("emission_factor_pm25_g_per_kg", DEFAULT_EMISSION_FACTORS_G_PER_KG["pm2_5"]))
    factors = dict(DEFAULT_EMISSION_FACTORS_G_PER_KG)
    factors["pm2_5"] = factor
    frp = None
    if temporal:
        windows = temporal.get("windows") or {}
        for key in ("1h", "3h", "6h"):
            value = (windows.get(key) or {}).get("frp_mean")
            if value is not None:
                frp = float(value)
                break
        if frp is None:
            series = temporal.get("acquisition_series") or []
            if series:
                frp = series[-1].get("mean_frp")
    fuel = fuel_class or "UNKNOWN"
    if frp is not None and frp > 0:
        biomass_kg_s = frp * BIOMASS_KG_PER_MJ
        rates = {name: biomass_kg_s * value for name, value in factors.items()}
        quality = "ORDER_OF_MAGNITUDE_ESTIMATE"
        note = (
            "FRP-derived emission estimate using documented illustrative coefficients. "
            "Injection height, atmospheric stability and fuel moisture are unavailable, so pollutant "
            "concentrations are not claimed; transport is expressed as a relative exposure index."
        )
    else:
        biomass_kg_s = None
        rates = {name: None for name in factors}
        quality = "RELATIVE_INDEX_ONLY"
        note = "No positive FRP is available; relative smoke transport is computed without a mass estimate."
    return {
        "frp_mw_used": frp,
        "fuel_class": fuel,
        "biomass_combustion_kg_per_s": biomass_kg_s,
        "pollutant_emission_rates_g_per_s": rates,
        "emission_factors_g_per_kg": factors,
        "quality": quality,
        "note": note,
        "assumptions": [
            "FRP -> biomass conversion: 0.368 kg biomass per MJ (1 MW = 1 MJ/s).",
            "PM2.5 emission factor is an illustrative policy value, not a fuel-specific measurement.",
            "No quantitative pollutant concentration is produced without vertical mixing and dispersion inputs.",
        ],
        "smoke_particle_age": None,
    }
