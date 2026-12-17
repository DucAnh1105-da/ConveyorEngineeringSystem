"""Start-up dynamics: equivalent mass and reflected inertia.

The model accelerates the belt/material mass and the rotating drive train from
rest to belt speed in a specified time.  Inertias are referred to the motor
shaft through the gearbox ratio:

    J_motor_eq = J_motor + J_coupling + J_gearbox/i^2
               + (J_mass + J_pulley + J_idlers)/i^2

where J_mass = m_eq*R^2.  The belt force is the part needed to translate and
rotate the belt/pulley/rollers; the motor torque additionally accelerates the
motor/gearbox/coupling themselves.

This is a quasi-static start-up model (constant acceleration).  It does not
model elastic wind-up, belt slip, soft-starter current curves or torque
ripples.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List

from ..core.data_models import ConveyorSpec
from ..core.results import STATUS_OK, STATUS_WARNING

__all__ = ["StartupResult", "calculate_startup", "idler_mass_and_inertia"]


@dataclass
class StartupResult:
    equivalent_mass_kg: float
    mass_inertia_kgm2: float
    drive_inertia_kgm2: float
    idler_inertia_kgm2: float
    motor_inertia_reflected_kgm2: float
    total_inertia_reflected_kgm2: float
    acceleration_m_s2: float
    pulley_angular_acceleration_rad_s2: float
    force_acceleration_n: float
    torque_acceleration_motor_nm: float
    warnings: List[str] = field(default_factory=list)
    status: str = STATUS_OK

    def to_dict(self) -> dict:
        return {
            "equivalent_mass_kg": self.equivalent_mass_kg,
            "mass_inertia_kgm2": self.mass_inertia_kgm2,
            "drive_inertia_kgm2": self.drive_inertia_kgm2,
            "idler_inertia_kgm2": self.idler_inertia_kgm2,
            "motor_inertia_reflected_kgm2": self.motor_inertia_reflected_kgm2,
            "total_inertia_reflected_kgm2": self.total_inertia_reflected_kgm2,
            "acceleration_m_s2": self.acceleration_m_s2,
            "pulley_angular_acceleration_rad_s2":
                self.pulley_angular_acceleration_rad_s2,
            "force_acceleration_n": self.force_acceleration_n,
            "torque_acceleration_motor_nm":
                self.torque_acceleration_motor_nm,
            "warnings": self.warnings,
            "status": self.status,
        }


def idler_mass_and_inertia(diameter_m: float, face_m: float, density_kgm3: float,
                           count: int) -> tuple[float, float]:
    """Mass and total inertia of solid cylindrical idler rollers."""
    if diameter_m <= 0 or face_m <= 0 or count < 0:
        raise ValueError("Invalid idler geometry or count")
    mass = math.pi / 4.0 * diameter_m ** 2 * face_m * density_kgm3
    radius = diameter_m / 2.0
    inertia = count * 0.5 * mass * radius ** 2
    return mass, inertia


def calculate_startup(
    conveyor: ConveyorSpec,
    belt_mass_per_m_kg: float,
    material_mass_per_m_kg: float,
    pulley_radius_m: float,
    pulley_inertia_kgm2: float,
    idler_mass_kg: float,
    idler_diameter_m: float,
    idler_count: int,
    gearbox_ratio: float,
    motor_speed_rpm: float,
    start_time_s: float,
    motor_inertia_kgm2: float = 0.0,
    gearbox_inertia_kgm2: float = 0.0,
    coupling_inertia_kgm2: float = 0.0,
) -> StartupResult:
    """Calculate equivalent mass/inertia and start-up force/torque."""
    if conveyor.length_m <= 0:
        raise ValueError("Conveyor length must be > 0")
    if conveyor.speed_m_s <= 0:
        raise ValueError("Belt speed must be > 0")
    if pulley_radius_m <= 0:
        raise ValueError("Pulley radius must be > 0")
    if gearbox_ratio <= 0:
        raise ValueError("Gearbox ratio must be > 0")
    if motor_speed_rpm <= 0:
        raise ValueError("Motor speed must be > 0")
    if start_time_s <= 0:
        raise ValueError("Start time must be > 0")
    if idler_count < 0:
        raise ValueError("Idler count cannot be negative")

    mass_per_m = max(0.0, belt_mass_per_m_kg) + max(0.0, material_mass_per_m_kg)
    equivalent_mass = mass_per_m * conveyor.length_m
    acceleration = conveyor.speed_m_s / start_time_s
    pulley_alpha = conveyor.speed_m_s / (pulley_radius_m * start_time_s)

    mass_inertia = equivalent_mass * pulley_radius_m ** 2
    if idler_mass_kg > 0:
        idler_inertia = idler_count * 0.5 * idler_mass_kg * (
            idler_diameter_m / 2.0
        ) ** 2
    elif idler_count > 0:
        # Idler mass was not supplied; use a steel geometry estimate only for
        # the inertia term, and report that assumption.
        _, idler_inertia = idler_mass_and_inertia(
            idler_diameter_m, 0.02, 7850.0, idler_count
        )
    else:
        idler_inertia = 0.0
    drive_inertia = max(0.0, pulley_inertia_kgm2) + idler_inertia

    ratio_sq = gearbox_ratio ** 2
    reflected_drive = (mass_inertia + drive_inertia) / ratio_sq
    motor_reflected = (
        max(0.0, motor_inertia_kgm2)
        + max(0.0, coupling_inertia_kgm2)
        + max(0.0, gearbox_inertia_kgm2) / ratio_sq
    )
    total_inertia = motor_reflected + reflected_drive

    omega_motor = 2.0 * math.pi * motor_speed_rpm / 60.0
    torque_acceleration = total_inertia * omega_motor / start_time_s
    # Belt force from translating/rotating mass and drive inertia only.
    force_acceleration = (mass_inertia + drive_inertia) * conveyor.speed_m_s / (
        pulley_radius_m ** 2 * start_time_s
    )

    warnings: List[str] = []
    status = STATUS_OK
    if motor_inertia_kgm2 <= 0 and gearbox_inertia_kgm2 <= 0 and coupling_inertia_kgm2 <= 0:
        warnings.append(
            "Motor/gearbox/coupling inertia not supplied; start-up torque uses "
            "mass and pulley/roller inertia only. Provide inertia_kgm2 for a "
            "complete start-up assessment."
        )
        status = STATUS_WARNING
    if idler_mass_kg <= 0 and idler_count > 0:
        warnings.append(
            "Idler mass not supplied; inertia estimated from steel geometry."
        )
    if equivalent_mass <= 0:
        warnings.append("Equivalent mass is zero; check belt/material mass inputs.")
        status = STATUS_WARNING

    return StartupResult(
        equivalent_mass_kg=equivalent_mass,
        mass_inertia_kgm2=mass_inertia,
        drive_inertia_kgm2=drive_inertia,
        idler_inertia_kgm2=idler_inertia,
        motor_inertia_reflected_kgm2=motor_reflected,
        total_inertia_reflected_kgm2=total_inertia,
        acceleration_m_s2=acceleration,
        pulley_angular_acceleration_rad_s2=pulley_alpha,
        force_acceleration_n=force_acceleration,
        torque_acceleration_motor_nm=torque_acceleration,
        warnings=warnings,
        status=status,
    )