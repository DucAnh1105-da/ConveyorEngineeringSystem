"""Spur/helical gear geometry, forces and preliminary tooth checks.

The checks implemented here are intended for preliminary sizing:

* geometry from module, teeth, pressure angle and helix angle;
* tangential, radial and (for helical gears) axial forces;
* bending stress with the Lewis form factor (approximate but standard);
* contact pressure with a Hertz line-contact estimate.

A final design must use ISO 6336-1/-2 with the actual load distribution,
reliability, size and factor-of-safety parameters, and the supplier's
calculations.  The results are labelled accordingly in reports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional

from ..core.materials import Material, get_material
from ..core.results import STATUS_OK, STATUS_WARNING

__all__ = [
    "GearGeometry",
    "GearPairResult",
    "gear_geometry",
    "gear_pair",
    "lewis_form_factor",
    "minimum_teeth_no_undercut",
]

# Lewis form factor Y for 20 degrees full-depth teeth, z = 17..30.
_LEWIS_20 = {
    17: 0.243, 18: 0.259, 19: 0.274, 20: 0.289, 21: 0.303, 22: 0.317,
    23: 0.330, 24: 0.342, 25: 0.353, 26: 0.363, 27: 0.372, 28: 0.381,
    29: 0.389, 30: 0.397,
}


def lewis_form_factor(teeth: int, pressure_angle_deg: float = 20.0) -> float:
    """Approximate Lewis form factor (dimensionless)."""
    if abs(pressure_angle_deg - 20.0) > 1.0:
        # The table is for 20 degrees; adjust the tooth-depth equivalent for
        # other angles rather than pretending to a full ISO table.
        scale = math.cos(math.radians(20.0)) / math.cos(math.radians(pressure_angle_deg))
        return min(0.45, max(0.10, _lewis_20.get(min(max(teeth, 17), 30), 0.40) * scale))
    if teeth in _LEWIS_20:
        return _LEWIS_20[teeth]
    if teeth < 17:
        # For small teeth the form factor falls rapidly; the undercut check
        # will normally reject the geometry anyway.
        return 0.10 + 0.008 * (teeth - 12)
    # Linear extrapolation above 30 teeth.
    return _LEWIS_20[30] + 0.006 * (teeth - 30)


def minimum_teeth_no_undercut(pressure_angle_deg: float = 20.0) -> int:
    """Minimum pinion teeth to avoid undercut for full-depth teeth."""
    return int(math.ceil(2.0 / math.sin(math.radians(pressure_angle_deg)) ** 2))


@dataclass
class GearGeometry:
    teeth: int
    module_m: float
    pressure_angle_rad: float
    helix_angle_rad: float
    pitch_diameter_m: float
    base_diameter_m: float
    addendum_m: float
    dedendum_m: float
    outside_diameter_m: float
    root_diameter_m: float
    circular_pitch_m: float
    tooth_thickness_m: float

    @property
    def normal_pitch_diameter_m(self) -> float:
        return self.pitch_diameter_m * math.cos(self.helix_angle_rad)


def gear_geometry(teeth: int, module_mm: float, pressure_angle_deg: float = 20.0,
                 helix_angle_deg: float = 0.0) -> GearGeometry:
    module = module_mm / 1000.0
    alpha = math.radians(pressure_angle_deg)
    beta = math.radians(helix_angle_deg)
    d = teeth * module
    return GearGeometry(
        teeth=teeth,
        module_m=module,
        pressure_angle_rad=alpha,
        helix_angle_rad=beta,
        pitch_diameter_m=d,
        base_diameter_m=d * math.cos(alpha),
        addendum_m=module,
        dedendum_m=1.25 * module,
        outside_diameter_m=d + 2.0 * module,
        root_diameter_m=d - 2.5 * module,
        circular_pitch_m=math.pi * module,
        tooth_thickness_m=math.pi * module / 2.0,
    )


@dataclass
class GearPairResult:
    pinion: GearGeometry
    gear: GearGeometry
    ratio: float
    center_distance_m: float
    input_torque_nm: float
    output_torque_nm: float
    efficiency: float
    tangential_force_n: float
    radial_force_n: float
    axial_force_n: float
    bending_stress_pinion_pa: float
    bending_stress_gear_pa: float
    contact_pressure_pa: float
    bending_safety_factor_pinion: float
    bending_safety_factor_gear: float
    contact_safety_factor: float
    pitch_line_velocity_ms: float
    warnings: List[str] = field(default_factory=list)
    status: str = STATUS_OK

    def to_dict(self) -> dict:
        return {
            "pinion_teeth": self.pinion.teeth,
            "gear_teeth": self.gear.teeth,
            "module_mm": self.pinion.module_m * 1000.0,
            "pressure_angle_deg": math.degrees(self.pinion.pressure_angle_rad),
            "helix_angle_deg": math.degrees(self.pinion.helix_angle_rad),
            "ratio": self.ratio,
            "center_distance_m": self.center_distance_m,
            "input_torque_nm": self.input_torque_nm,
            "output_torque_nm": self.output_torque_nm,
            "efficiency": self.efficiency,
            "tangential_force_n": self.tangential_force_n,
            "radial_force_n": self.radial_force_n,
            "axial_force_n": self.axial_force_n,
            "bending_stress_pinion_pa": self.bending_stress_pinion_pa,
            "bending_stress_gear_pa": self.bending_stress_gear_pa,
            "contact_pressure_pa": self.contact_pressure_pa,
            "bending_safety_factor_pinion": self.bending_safety_factor_pinion,
            "bending_safety_factor_gear": self.bending_safety_factor_gear,
            "contact_safety_factor": self.contact_safety_factor,
            "pitch_line_velocity_ms": self.pitch_line_velocity_ms,
            "warnings": self.warnings,
            "status": self.status,
        }


def gear_pair(pinion: GearGeometry, gear: GearGeometry,
              input_torque_nm: float, efficiency: float,
              face_width_m: float, pinion_material: Material,
              gear_material: Material,
              allowable_contact_pressure_pa: float = 800e6,
              bending_safety_target: float = 1.5,
              pitch_line_velocity_ms: float = 0.0) -> GearPairResult:
    if input_torque_nm <= 0:
        raise ValueError("Input torque must be > 0")
    if not (0 < efficiency <= 1):
        raise ValueError("Gear mesh efficiency must be in (0, 1]")

    ratio = gear.teeth / pinion.teeth
    center_distance = 0.5 * (pinion.pitch_diameter_m + gear.pitch_diameter_m)
    output_torque = input_torque_nm * ratio * efficiency

    d1 = pinion.pitch_diameter_m
    d2 = gear.pitch_diameter_m
    ft = 2.0 * input_torque_nm / d1
    fr = ft * math.tan(pinion.pressure_angle_rad)
    fa = ft * math.tan(pinion.helix_angle_rad) if pinion.helix_angle_rad else 0.0

    # Lewis bending: sigma = F_t / (m * b * Y).  The pinion governs.
    y1 = lewis_form_factor(pinion.teeth, math.degrees(pinion.pressure_angle_rad))
    y2 = lewis_form_factor(gear.teeth, math.degrees(gear.pressure_angle_rad))
    sigma1 = ft / (pinion.module_m * face_width_m * y1) if y1 > 0 else math.inf
    sigma2 = ft / (gear.module_m * face_width_m * y2) if y2 > 0 else math.inf
    sf1 = pinion_material.yield_strength_pa / sigma1 if sigma1 > 0 else math.inf
    sf2 = gear_material.yield_strength_pa / sigma2 if sigma2 > 0 else math.inf

    # Hertz line contact: R from the two base radii at the pressure angle.
    alpha = pinion.pressure_angle_rad
    inv_r = 2 * math.cos(alpha) * (1.0 / d1 + 1.0 / d2)
    radius = 1.0 / inv_r if inv_r > 0 else math.inf
    e_prime = pinion_material.elastic_modulus_pa / (1.0 - pinion_material.poisson ** 2)
    if radius > 0 and face_width_m > 0:
        p_contact = math.sqrt(ft * e_prime / (math.pi * face_width_m * radius))
    else:
        p_contact = math.inf
    sf_contact = allowable_contact_pressure_pa / p_contact if p_contact > 0 else math.inf

    warnings: List[str] = []
    status = STATUS_OK
    z_min = minimum_teeth_no_undercut(math.degrees(pinion.pressure_angle_rad))
    if pinion.teeth < z_min:
        warnings.append(
            f"Pinion has {pinion.teeth} teeth < {z_min}; undercut is possible."
        )
        status = STATUS_WARNING
    if sf1 < bending_safety_target:
        warnings.append(
            f"Pinion bending safety factor {sf1:.2f} < target "
            f"{bending_safety_target:.2f}."
        )
        status = STATUS_WARNING
    if sf2 < bending_safety_target:
        warnings.append(
            f"Gear bending safety factor {sf2:.2f} < target "
            f"{bending_safety_target:.2f}."
        )
        status = STATUS_WARNING
    if sf_contact < 1.2:
        warnings.append(
            f"Contact safety factor {sf_contact:.2f} < 1.2; check surface durability."
        )
        status = STATUS_WARNING

    velocity = pitch_line_velocity_ms

    return GearPairResult(
        pinion=pinion,
        gear=gear,
        ratio=ratio,
        center_distance_m=center_distance,
        input_torque_nm=input_torque_nm,
        output_torque_nm=output_torque,
        efficiency=efficiency,
        tangential_force_n=ft,
        radial_force_n=fr,
        axial_force_n=fa,
        bending_stress_pinion_pa=sigma1,
        bending_stress_gear_pa=sigma2,
        contact_pressure_pa=p_contact,
        bending_safety_factor_pinion=sf1,
        bending_safety_factor_gear=sf2,
        contact_safety_factor=sf_contact,
        pitch_line_velocity_ms=velocity,
        warnings=warnings,
        status=status,
    )