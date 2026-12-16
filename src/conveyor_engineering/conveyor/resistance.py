"""Main and secondary resistance forces for an inclined belt conveyor.

The model follows the structure of ISO 5048 / DIN 22101:

    F = F_H + F_N + F_A + F_S + F_SG

where F_H is the main friction resistance, F_N the incline-lifting force,
F_A the acceleration force, F_S the secondary (skirt/seal/return-idler)
resistance and F_SG a special resistance.  The implementation keeps each
term separate so the report can show the contribution of every component.

This is a simplified engineering model, not a substitute for the full
standard calculation with all local factors (idler mass, load vibration,
transition zones, etc.).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List

from ..core.constants import GRAVITY
from ..core.data_models import ConveyorSpec
from ..core.results import STATUS_OK, STATUS_WARNING
from .geometry import BeltGeometry, build_geometry

__all__ = ["ResistanceResult", "calculate_resistance"]


@dataclass
class ResistanceResult:
    belt_mass_per_m_kg: float
    material_mass_per_m_kg: float
    mass_flow_kgs: float
    incline_angle_deg: float
    f_main_n: float
    f_incline_n: float
    f_acceleration_start_n: float
    f_secondary_n: float
    f_special_n: float
    f_running_n: float
    f_start_n: float
    warnings: List[str] = field(default_factory=list)
    status: str = STATUS_OK

    @property
    def f_total_n(self) -> float:
        """Running resistance (acceleration term excluded)."""
        return self.f_main_n + self.f_incline_n + self.f_secondary_n + self.f_special_n

    def to_dict(self) -> dict:
        return {
            "belt_mass_per_m_kg": self.belt_mass_per_m_kg,
            "material_mass_per_m_kg": self.material_mass_per_m_kg,
            "mass_flow_kgs": self.mass_flow_kgs,
            "incline_angle_deg": self.incline_angle_deg,
            "f_main_n": self.f_main_n,
            "f_incline_n": self.f_incline_n,
            "f_acceleration_start_n": self.f_acceleration_start_n,
            "f_secondary_n": self.f_secondary_n,
            "f_special_n": self.f_special_n,
            "f_running_n": self.f_running_n,
            "f_start_n": self.f_start_n,
            "warnings": self.warnings,
            "status": self.status,
        }


def calculate_resistance(conveyor: ConveyorSpec,
                        geometry: BeltGeometry | None = None
                        ) -> ResistanceResult:
    geometry = geometry or build_geometry(conveyor)
    length = conveyor.length_m
    lift = conveyor.incline_height_m
    angle = math.degrees(math.atan2(lift, length)) if length > 0 else 0.0
    cos_a = math.cos(math.radians(angle))
    sin_a = math.sin(math.radians(angle))

    g_r = geometry.belt_mass_per_m_kg
    g_g = geometry.material_mass_per_m_kg
    mass_flow = g_g * conveyor.speed_m_s

    # Main friction: f * (belt + material) * g * cos(theta) * L
    f_main = conveyor.friction_factor * (g_r + g_g) * GRAVITY * cos_a * length
    # Incline: force to lift the material = m_per_m * g * H
    f_incline = g_g * GRAVITY * lift
    # Starting from rest: accelerate the material mass on the belt to speed v
    f_accel = g_g * conveyor.speed_m_s ** 2
    # Secondary resistance: skirt rubber, seals, return idlers
    f_secondary = (conveyor.secondary_friction_factor * (g_r + g_g)
                   * GRAVITY * cos_a * length)
    f_special = 0.0

    running = f_main + f_incline + f_secondary + f_special
    start = running + f_accel
    warnings: List[str] = []
    status = STATUS_OK
    if lift > 0 and length > 0:
        # Sanity check: the incline force must not exceed the material weight
        if f_incline > g_g * GRAVITY * length * sin_a * 1.0001:
            warnings.append("Incline force exceeds the material weight component.")
    if running <= 0:
        status = STATUS_WARNING
        warnings.append("Total running resistance is zero; check the input data.")
    return ResistanceResult(
        belt_mass_per_m_kg=g_r,
        material_mass_per_m_kg=g_g,
        mass_flow_kgs=mass_flow,
        incline_angle_deg=angle,
        f_main_n=f_main,
        f_incline_n=f_incline,
        f_acceleration_start_n=f_accel,
        f_secondary_n=f_secondary,
        f_special_n=f_special,
        f_running_n=running,
        f_start_n=start,
        warnings=warnings,
        status=status,
    )