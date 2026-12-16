"""Combined stress and safety-factor checks."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Tuple

__all__ = [
    "von_mises",
    "tresca",
    "principal_stresses",
    "max_shear_stress",
    "bending_torsion_stresses",
    "yield_safety_factor",
    "ultimate_safety_factor",
]


def von_mises(sigma_b: float, tau: float) -> float:
    """Von Mises equivalent stress for bending (sigma_b) and torsion (tau)."""
    return math.sqrt(sigma_b ** 2 + 3.0 * tau ** 2)


def tresca(sigma_b: float, tau: float) -> float:
    """Tresca equivalent stress (largest shear stress * 2)."""
    s1, s2, s3 = principal_stresses(sigma_b, tau)
    return max(s1, s2, s3) - min(s1, s2, s3)


def principal_stresses(sigma_b: float, tau: float) -> Tuple[float, float, float]:
    """Principal stresses for a plane-stress state (sigma_x, tau_xy)."""
    s1 = 0.5 * sigma_b + math.sqrt(0.25 * sigma_b ** 2 + tau ** 2)
    s2 = 0.5 * sigma_b - math.sqrt(0.25 * sigma_b ** 2 + tau ** 2)
    return s1, s2, 0.0


def max_shear_stress(sigma_b: float, tau: float) -> float:
    s1, s2, s3 = principal_stresses(sigma_b, tau)
    return 0.5 * (max(s1, s2, s3) - min(s1, s2, s3))


def bending_torsion_stresses(diameter_m: float, bending_moment_nm: float,
                             torque_nm: float, kb: float = 1.0,
                             kt: float = 1.0) -> Tuple[float, float]:
    """Bending and shear stresses at the surface of a solid circular shaft."""
    if diameter_m <= 0:
        raise ValueError("Diameter must be > 0")
    sigma_b = kb * 32.0 * bending_moment_nm / (math.pi * diameter_m ** 3)
    tau = kt * 16.0 * torque_nm / (math.pi * diameter_m ** 3)
    return sigma_b, tau


def yield_safety_factor(yield_strength_pa: float, equivalent_stress_pa: float) -> float:
    if equivalent_stress_pa <= 0:
        return math.inf
    return yield_strength_pa / equivalent_stress_pa


def ultimate_safety_factor(ultimate_strength_pa: float,
                           equivalent_stress_pa: float) -> float:
    if equivalent_stress_pa <= 0:
        return math.inf
    return ultimate_strength_pa / equivalent_stress_pa