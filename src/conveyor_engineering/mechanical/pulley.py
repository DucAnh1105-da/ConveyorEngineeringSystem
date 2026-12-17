"""Drive pulley geometry, belt tension loads and mass."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List

from ..core.materials import Material, get_material
from ..core.results import STATUS_OK, STATUS_WARNING
from ..conveyor.belt_tension import BeltTensionResult

__all__ = ["PulleyResult", "PulleyMassComponents", "pulley_mass_components", "drive_pulley"]


@dataclass
class PulleyMassComponents:
    shell_kg: float
    end_discs_kg: float
    hub_kg: float
    lagging_kg: float
    total_kg: float
    inertia_kgm2: float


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
    inertia_kgm2: float
    mass_components: Dict[str, float]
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
            "inertia_kgm2": self.inertia_kgm2,
            "mass_components": self.mass_components,
            "status": self.status,
            "warnings": self.warnings,
        }


def pulley_mass_components(
    diameter_m: float,
    face_m: float,
    material: Material,
    lagging_mm: float,
    shell_thickness_mm: float = 6.0,
    end_disc_thickness_mm: float = 10.0,
    hub_diameter_m: float = 0.08,
    hub_length_m: float = 0.08,
    lagging_density_kgm3: float = 1100.0,
) -> PulleyMassComponents:
    """Mass/rotating inertia of shell, end discs, hub and lagging.

    This replaces the earlier solid-disc assumption.  All dimensions are SI;
    thickness inputs are millimetres for convenience.  A zero thickness/diameter
    simply omits that component.
    """
    if diameter_m <= 0 or face_m <= 0:
        raise ValueError("Pulley diameter and face must be > 0")
    radius = diameter_m / 2.0
    shell_t = max(0.0, shell_thickness_mm) / 1000.0
    disc_t = max(0.0, end_disc_thickness_mm) / 1000.0
    hub_r = max(0.0, hub_diameter_m) / 2.0
    hub_l = max(0.0, hub_length_m)
    lag_t = max(0.0, lagging_mm) / 1000.0

    shell_inner = max(0.0, radius - shell_t)
    shell_volume = math.pi * (radius ** 2 - shell_inner ** 2) * face_m
    disc_volume = math.pi * radius ** 2 * disc_t
    hub_volume = math.pi * hub_r ** 2 * hub_l
    lag_radius = radius + lag_t
    lagging_volume = math.pi * (lag_radius ** 2 - radius ** 2) * face_m

    density = material.density_kgm3
    shell_mass = shell_volume * density
    disc_mass = disc_volume * density
    hub_mass = hub_volume * density
    lagging_mass = lagging_volume * lagging_density_kgm3

    # Annular cylinders: 0.5*m*(Ro^2+Ri^2); solid discs/hub: 0.5*m*r^2.
    inertia = 0.0
    if shell_mass > 0:
        inertia += 0.5 * shell_mass * (radius ** 2 + shell_inner ** 2)
    if disc_mass > 0:
        inertia += 2.0 * 0.5 * disc_mass * radius ** 2
    if hub_mass > 0:
        inertia += 0.5 * hub_mass * hub_r ** 2
    if lagging_mass > 0:
        inertia += 0.5 * lagging_mass * (lag_radius ** 2 + radius ** 2)

    total = shell_mass + 2.0 * disc_mass + hub_mass + lagging_mass
    return PulleyMassComponents(
        shell_kg=shell_mass,
        end_discs_kg=2.0 * disc_mass,
        hub_kg=hub_mass,
        lagging_kg=lagging_mass,
        total_kg=total,
        inertia_kgm2=inertia,
    )


def drive_pulley(diameter_m: float, face_m: float, material: Material,
                 lagging_mm: float, tension: BeltTensionResult,
                 belt_force_n: float, wrap_angle_deg: float = 180.0,
                 density_kgm3: float = 7850.0,
                 shell_thickness_mm: float = 6.0,
                 end_disc_thickness_mm: float = 10.0,
                 hub_diameter_m: float = 0.08,
                 hub_length_m: float = 0.08) -> PulleyResult:
    if diameter_m <= 0 or face_m <= 0:
        raise ValueError("Pulley diameter and face must be > 0")
    radius = diameter_m / 2.0
    components = pulley_mass_components(
        diameter_m, face_m, material, lagging_mm,
        shell_thickness_mm, end_disc_thickness_mm,
        hub_diameter_m, hub_length_m,
    )
    mass = components.total_kg
    # Vector sum of the two strand tensions.  For a 180 deg wrap the angle
    # between the strand forces is zero and the result is T1+T2; for smaller
    # wraps it is the cosine law, not an algebraic sum.
    strand_angle_rad = math.radians(180.0 - wrap_angle_deg)
    radial_load = math.sqrt(
        tension.t1_min_n ** 2 + tension.t2_min_n ** 2
        + 2.0 * tension.t1_min_n * tension.t2_min_n
        * math.cos(strand_angle_rad)
    )
    torque = belt_force_n * radius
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
        inertia_kgm2=components.inertia_kgm2,
        mass_components={
            "shell_kg": components.shell_kg,
            "end_discs_kg": components.end_discs_kg,
            "hub_kg": components.hub_kg,
            "lagging_kg": components.lagging_kg,
            "total_kg": components.total_kg,
        },
        status=status,
        warnings=warnings,
    )