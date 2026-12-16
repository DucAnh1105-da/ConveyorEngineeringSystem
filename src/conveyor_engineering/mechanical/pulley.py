"""Drive pulley geometry, belt tension loads and mass."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List

from ..core.materials import Material, get_material
from ..core.results import STATUS_OK, STATUS_WARNING
from ..conveyor.belt_tension import BeltTensionResult

__all__ = ["PulleyResult", "drive_pulley"]


@dataclass
class PulleyResult:
    diameter_m: float
    face_m: float
    radius_m: float
    material: str
    lagging_mm: float
    wrap_angle_deg: float
    t1_n: float
    t2_n: float
    radial_load_n: float
    torque_n_m: float
    mass_kg: float
    status: str
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "diameter_m": self.diameter_m,
            "face_m": self.face_m,
            "radius_m": self.radius_m,
            "material": self.material,
            "lagging_mm": self.lagging_mm,
            "wrap_angle_deg": self.wrap_angle_deg,
            "t1_n": self.t1_n,
            "t2_n": self.t2_n,
            "radial_load_n": self.radial_load_n,
            "torque_n_m": self.torque_n_m,
            "mass_kg": self.mass_kg,
            "status": self.status,
            "warnings": self.warnings,
        }


def drive_pulley(diameter_m: float, face_m: float, material: Material,
                 lagging_mm: float, tension: BeltTensionResult,
                 belt_force_n: float, wrap_angle_deg: float = 180.0,
                 density_kgm3: float = 7850.0) -> PulleyResult:
    if diameter_m <= 0 or face_m <= 0:
        raise ValueError("Pulley diameter and face must be > 0")
    radius = diameter_m / 2.0
    radial_load = tension.t1_min_n + tension.t2_min_n
    torque = belt_force_n * radius
    # Approximate solid-disc mass plus lagging; real pulleys have hubs/rings.
    volume = math.pi / 4.0 * diameter_m ** 2 * face_m
    mass = volume * density_kgm3
    if lagging_mm > 0:
        lagging_radius = diameter_m / 2.0 + lagging_mm / 2000.0
        lagging_volume = math.pi / 4.0 * (lagging_radius ** 2 - radius ** 2) * face_m
        mass += lagging_volume * 1100.0
    warnings: List[str] = []
    status = STATUS_OK
    if tension.status != STATUS_OK:
        status = STATUS_WARNING
        warnings.extend(tension.warnings)
    if wrap_angle_deg < 120:
        status = STATUS_WARNING
        warnings.append("Drive-pulley wrap angle is below 120 deg.")
    return PulleyResult(
        diameter_m=diameter_m,
        face_m=face_m,
        radius_m=radius,
        material=material.name,
        lagging_mm=lagging_mm,
        wrap_angle_deg=wrap_angle_deg,
        t1_n=tension.t1_min_n,
        t2_n=tension.t2_min_n,
        radial_load_n=radial_load,
        torque_n_m=torque,
        mass_kg=mass,
        status=status,
        warnings=warnings,
    )