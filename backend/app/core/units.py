"""Explicit unit conversions. Internal units: m, m/s, s, m², radians."""

import math

KMH_PER_MS = 3.6


def kmh_to_ms(v_kmh: float) -> float:
    return v_kmh / KMH_PER_MS


def ms_to_kmh(v_ms: float) -> float:
    return v_ms * KMH_PER_MS


def min_to_s(v_min: float) -> float:
    return v_min * 60.0


def deg_to_rad(v_deg: float) -> float:
    return math.radians(v_deg)


def rad_to_deg(v_rad: float) -> float:
    return math.degrees(v_rad)


def normalize_rad(a: float) -> float:
    """Wrap an angle to [0, 2π)."""
    a = math.fmod(a, 2 * math.pi)
    return a + 2 * math.pi if a < 0 else a
