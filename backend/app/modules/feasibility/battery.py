"""Battery-time proxy and optional SYNTHETIC Wh model.

Battery-time proxy (simplified time budget, NOT an energy model)::

    battery_fraction = current_battery_percentage / 100.0
    available_s      = max_battery_s * max(0, battery_fraction - reserve_fraction)

With the Atlas-Recon-X1 profile (55 min, 20 %) this is exactly
``55.0 * max(0.0, battery_fraction - 0.20)`` minutes, i.e. 44 min at 100 %.
No Wh value is derived from this proxy.
"""

from __future__ import annotations

from typing import Optional

from app.core.contracts import BatteryBudget, EnergyBreakdown

from .config import SyntheticEnergyModel


def available_simulation_s(battery_pct: float, max_battery_s: float, reserve_fraction: float) -> float:
    battery_fraction = battery_pct / 100.0
    return max_battery_s * max(0.0, battery_fraction - reserve_fraction)


def battery_budget(battery_pct: Optional[float], max_battery_s: float, reserve_fraction: float,
                   required_s: Optional[float]) -> BatteryBudget:
    if battery_pct is None:
        return BatteryBudget(initial_battery_pct=None, reserve_fraction=reserve_fraction, available_s=None,
                             required_s=required_s, margin_s=None, end_battery_pct=None, reserve_satisfied=None)
    avail = available_simulation_s(battery_pct, max_battery_s, reserve_fraction)
    if required_s is None:
        return BatteryBudget(initial_battery_pct=battery_pct, reserve_fraction=reserve_fraction, available_s=avail,
                             required_s=None, margin_s=None, end_battery_pct=None, reserve_satisfied=None)
    end_pct = battery_pct - 100.0 * required_s / max_battery_s
    return BatteryBudget(initial_battery_pct=battery_pct, reserve_fraction=reserve_fraction, available_s=avail,
                         required_s=required_s, margin_s=avail - required_s, end_battery_pct=end_pct,
                         reserve_satisfied=required_s <= avail)


def energy_breakdown(model: Optional[SyntheticEnergyModel], battery_pct: Optional[float],
                     durations_by_kind: Optional[dict[str, float]]) -> EnergyBreakdown:
    if model is None:
        return EnergyBreakdown(available=False, reason="ENERGY_MODEL_NOT_CONFIGURED")
    missing = model.missing()
    initial_pct = model.initial_pct if model.initial_pct is not None else battery_pct
    if initial_pct is None:
        missing.append("initial_pct")
    if missing:
        return EnergyBreakdown(available=False, reason="ENERGY_PARAMETERS_MISSING:" + ",".join(sorted(missing)))
    initial = model.capacity_wh * initial_pct / 100.0
    reserve = model.capacity_wh * model.reserve_pct / 100.0
    base = dict(available=True, capacity_wh=model.capacity_wh, initial_wh=initial, reserve_wh=reserve,
                model_version=model.model_version)
    if durations_by_kind is None:
        return EnergyBreakdown(**base, reason="ROUTE_DURATION_UNAVAILABLE")
    by_kind = {k: model.power_w[k] * d / 3600.0 for k, d in sorted(durations_by_kind.items())}
    total = sum(by_kind.values())
    remaining = initial - total
    return EnergyBreakdown(**base, by_kind_wh=by_kind, total_wh=total, remaining_wh=remaining,
                           margin_wh=remaining - reserve)
