"""Simple fatigue checks using a modified Goodman relation.

The calculation treats the mean and alternating components of the bending
and torsional stresses, applies a notch/fatigue factor, and compares them
with the adjusted endurance limit and ultimate strength.  It is a screening
check: a real fatigue design needs a load spectrum, surface finish,
notch and environmental factors, and usually a certified S-N curve.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from ..core.materials import Material

__all__ = ["goodman_safety_factor", "endurance_limit_pa"]


def endurance_limit_pa(material: Material, size_factor: float = 1.0,
                       surface_factor: float = 1.0, load_factor: float = 1.0,
                       temperature_factor: float = 1.0,
                       reliability_factor: float = 1.0) -> float:
    """Fully adjusted endurance limit at 1e6 cycles."""
    base = material.fatigue_limit_1e6_pa
    if base is None:
        base = 0.5 * material.ultimate_strength_pa
    return base * size_factor * surface_factor * load_factor * temperature_factor \
        * reliability_factor


def goodman_safety_factor(sigma_alt: float, sigma_mean: float,
                          tau_alt: float, tau_mean: float,
                          endurance_limit_pa: float,
                          ultimate_strength_pa: float,
                          fatigue_factor: float = 1.0) -> float:
    """Modified Goodman safety factor for combined bending and torsion.

    Stresses are the alternating/mean values at the critical location; the
    fatigue factor is applied to both.  A zero alternating stress gives an
    infinite factor (no fatigue damage).
    """
    if endurance_limit_pa <= 0 or ultimate_strength_pa <= 0:
        raise ValueError("Endurance limit and ultimate strength must be > 0")
    alt_eq = math.sqrt((fatigue_factor * sigma_alt) ** 2
                       + 3.0 * (fatigue_factor * tau_alt) ** 2)
    mean_eq = math.sqrt((fatigue_factor * sigma_mean) ** 2
                        + 3.0 * (fatigue_factor * tau_mean) ** 2)
    if alt_eq == 0:
        return math.inf
    denominator = alt_eq / endurance_limit_pa + mean_eq / ultimate_strength_pa
    if denominator <= 0:
        return math.inf
    return 1.0 / denominator