"""Belt geometry and mass-per-metre calculations.

The cross-section model is a transparent approximation for a three-roll
troughed belt: the material is treated as a symmetric layer whose effective
troughing angle is reduced by the surcharge angle.  It is suitable for
preliminary capacity checks and for sizing a belt width, but the final belt
selection must be confirmed against the idler/belt manufacturer's tables.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List

from ..core.data_models import ConveyorSpec
from ..core.results import STATUS_OK, STATUS_WARNING

__all__ = [
    "BeltGeometry",
    "trough_cross_section",
    "effective_trough_angle",
    "belt_mass_per_metre",
    "material_mass_per_metre",
    "build_geometry",
]


@dataclass
class BeltGeometry:
    width_m: float
    troughing_angle_deg: float
    surcharge_angle_deg: float
    effective_angle_rad: float
    cross_section_m2: float
    belt_mass_per_m_kg: float
    material_mass_per_m_kg: float
    belt_thickness_m: float
    warnings: List[str]

    def to_dict(self) -> Dict[str, float]:
        return {
            "width_m": self.width_m,
            "troughing_angle_deg": self.troughing_angle_deg,
            "surcharge_angle_deg": self.surcharge_angle_deg,
            "effective_angle_deg": math.degrees(self.effective_angle_rad),
            "cross_section_m2": self.cross_section_m2,
            "belt_mass_per_m_kg": self.belt_mass_per_m_kg,
            "material_mass_per_m_kg": self.material_mass_per_m_kg,
        }


def effective_trough_angle(troughing_deg: float, surcharge_deg: float) -> float:
    """Effective material angle (deg); surcharge reduces the trough."""
    return troughing_deg - surcharge_deg


def trough_cross_section(width_m: float, troughing_deg: float,
                         surcharge_deg: float = 0.0) -> float:
    """Approximate cross-sectional area (m^2) of material on a troughed belt.

    A = (B^2/2) * tan(a) * (1 - tan(a)^3 / 3), with a = theta - surcharge.
    """
    angle = math.radians(effective_trough_angle(troughing_deg, surcharge_deg))
    if angle <= 0:
        return 0.0
    tan_a = math.tan(angle)
    return 0.5 * width_m ** 2 * tan_a * (1.0 - tan_a ** 3 / 3.0)


def belt_mass_per_metre(width_m: float, thickness_m: float,
                        density_kgm3: float) -> float:
    """Belt mass per metre (kg/m) from thickness, width and density."""
    return width_m * thickness_m * density_kgm3


def material_mass_per_metre(throughput_t_h: float, speed_m_s: float) -> float:
    """Material mass on the belt per metre (kg/m) from throughput and speed."""
    return throughput_t_h / 3.6 / speed_m_s


def build_geometry(conveyor: ConveyorSpec) -> BeltGeometry:
    warnings: List[str] = []
    effective = effective_trough_angle(
        conveyor.troughing_angle_deg, conveyor.surcharge_angle_deg
    )
    if effective <= 0:
        warnings.append(
            "Surcharge angle is greater than or equal to the troughing angle; "
            "the geometric cross-section is zero."
        )
    cross_section = trough_cross_section(
        conveyor.belt_width_m,
        conveyor.troughing_angle_deg,
        conveyor.surcharge_angle_deg,
    )
    thickness_m = conveyor.belt_thickness_mm / 1000.0
    belt_mass = conveyor.belt_mass_per_m_kg
    if belt_mass is None:
        belt_mass = belt_mass_per_metre(
            conveyor.belt_width_m, thickness_m, conveyor.belt_density_kgm3
        )
    material_mass = conveyor.material_mass_per_m_kg
    if material_mass is None:
        material_mass = material_mass_per_metre(
            conveyor.throughput_t_h, conveyor.speed_m_s
        )
    else:
        expected = material_mass_per_metre(
            conveyor.throughput_t_h, conveyor.speed_m_s
        )
        if expected > 0 and abs(material_mass - expected) > 0.2 * expected:
            warnings.append(
                "Supplied material mass per metre differs by more than 20% "
                "from throughput/speed; the supplied value is used for loads."
            )
    return BeltGeometry(
        width_m=conveyor.belt_width_m,
        troughing_angle_deg=conveyor.troughing_angle_deg,
        surcharge_angle_deg=conveyor.surcharge_angle_deg,
        effective_angle_rad=math.radians(effective),
        cross_section_m2=cross_section,
        belt_mass_per_m_kg=belt_mass,
        material_mass_per_m_kg=material_mass,
        belt_thickness_m=thickness_m,
        warnings=warnings,
    )