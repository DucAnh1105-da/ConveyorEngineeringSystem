"""Belt tension around the drive pulley.

For a belt that just reaches the slip limit, the Euler belt friction
relation gives T1/T2 = exp(mu*theta).  With T1 - T2 = F this yields the
minimum tight-side and slack-side tensions required to transmit the total
resistance without slipping:

    T1 = F * R / (R - 1),  T2 = T1 - F,  R = exp(mu * theta)

The values are a lower bound: the actual tension depends on the take-up
system and the belt's initial tension.  A separate check against the belt
allowable tension is done in :mod:`conveyor_engineering.conveyor.belt_selection`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List

from ..core.results import STATUS_OK, STATUS_WARNING

__all__ = ["BeltTensionResult", "belt_tensions", "wrap_angle_from_geometry"]


@dataclass
class BeltTensionResult:
    total_resistance_n: float
    wrap_angle_deg: float
    friction_coefficient: float
    tension_ratio: float
    t1_min_n: float
    t2_min_n: float
    warnings: List[str] = field(default_factory=list)
    status: str = STATUS_OK

    def to_dict(self) -> dict:
        return {
            "total_resistance_n": self.total_resistance_n,
            "wrap_angle_deg": self.wrap_angle_deg,
            "friction_coefficient": self.friction_coefficient,
            "tension_ratio": self.tension_ratio,
            "t1_min_n": self.t1_min_n,
            "t2_min_n": self.t2_min_n,
            "warnings": self.warnings,
            "status": self.status,
        }


def wrap_angle_from_geometry(horizontal_radius_m: float, lift_m: float,
                            arc_length_m: float | None = None) -> float:
    """Approximate drive-pulley wrap angle (deg).

    For a simple horizontal installation the belt wraps about 180 deg on the
    drive pulley.  The formula returns 180 deg when the geometry is not
    supplied; callers may pass a measured/layout-derived arc length.
    """
    if arc_length_m is not None and horizontal_radius_m > 0:
        return math.degrees(arc_length_m / horizontal_radius_m)
    return 180.0


def belt_tensions(total_resistance_n: float, wrap_angle_deg: float = 180.0,
                 friction_coefficient: float = 0.30
                 ) -> BeltTensionResult:
    warnings: List[str] = []
    status = STATUS_OK
    if total_resistance_n < 0:
        raise ValueError("Total resistance cannot be negative")
    if wrap_angle_deg <= 0:
        raise ValueError("Wrap angle must be > 0")
    if friction_coefficient <= 0:
        raise ValueError("Friction coefficient must be > 0")
    theta = math.radians(wrap_angle_deg)
    ratio = math.exp(friction_coefficient * theta)
    if ratio <= 1.0:
        raise ValueError("Friction/wrap combination gives no tension ratio")
    if total_resistance_n == 0:
        t1 = t2 = 0.0
    else:
        t1 = total_resistance_n * ratio / (ratio - 1.0)
        t2 = t1 - total_resistance_n
    if wrap_angle_deg < 120:
        status = STATUS_WARNING
        warnings.append(
            "Wrap angle is below 120 deg; consider a tensioning device or "
            "a larger drive pulley."
        )
    return BeltTensionResult(
        total_resistance_n=total_resistance_n,
        wrap_angle_deg=wrap_angle_deg,
        friction_coefficient=friction_coefficient,
        tension_ratio=ratio,
        t1_min_n=t1,
        t2_min_n=t2,
        warnings=warnings,
        status=status,
    )