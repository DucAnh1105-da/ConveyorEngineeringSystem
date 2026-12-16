"""Shaft sizing and checks for a simply supported shaft with point loads.

The shaft is modelled as a solid circular bar between two bearings.  Bending
is obtained from the reactions and the bending-moment diagram; torsion is
assumed constant (the usual idealisation for a drive shaft between gears).
Diameter is increased until both the static/fatigue strength and the deflection
limit are satisfied.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Sequence, Tuple

from ..core.constants import GRAVITY  # noqa: F401  (kept for API symmetry)
from ..core.data_models import RadialLoad, ShaftSpec
from ..core.materials import MaterialLibrary
from ..core.results import STATUS_OK, STATUS_WARNING
from ..verification.deflection import (
    PointLoad,
    bending_moment_diagram,
    simply_supported_deflection,
    simply_supported_reactions,
)
from ..verification.fatigue import endurance_limit_pa, goodman_safety_factor
from ..verification.strength import bending_torsion_stresses, von_mises

__all__ = ["ShaftCheckResult", "design_shaft"]


@dataclass
class ShaftCheckResult:
    diameter_m: float
    length_m: float
    bearing_positions_m: List[float]
    reactions_n: Tuple[float, float]
    loads_n: List[dict]
    max_bending_moment_nm: float
    torque_nm: float
    bending_stress_pa: float
    shear_stress_pa: float
    equivalent_stress_pa: float
    safety_factor_static: float
    safety_factor_fatigue: float
    deflection_m: float
    deflection_position_m: float
    twist_rad: float
    twist_deg: float
    mass_kg: float
    status: str
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "diameter_m": self.diameter_m,
            "length_m": self.length_m,
            "bearing_positions_m": self.bearing_positions_m,
            "reactions_n": list(self.reactions_n),
            "loads_n": self.loads_n,
            "max_bending_moment_nm": self.max_bending_moment_nm,
            "torque_nm": self.torque_nm,
            "bending_stress_pa": self.bending_stress_pa,
            "shear_stress_pa": self.shear_stress_pa,
            "equivalent_stress_pa": self.equivalent_stress_pa,
            "safety_factor_static": self.safety_factor_static,
            "safety_factor_fatigue": self.safety_factor_fatigue,
            "deflection_m": self.deflection_m,
            "deflection_position_m": self.deflection_position_m,
            "twist_rad": self.twist_rad,
            "twist_deg": self.twist_deg,
            "mass_kg": self.mass_kg,
            "status": self.status,
            "warnings": self.warnings,
        }


def design_shaft(spec: ShaftSpec, torque_nm: float,
                 loads: Sequence[RadialLoad]) -> ShaftCheckResult:
    if torque_nm <= 0:
        raise ValueError("Shaft torque must be > 0")
    if not spec.bearing_positions_m:
        raise ValueError("Shaft needs bearing positions")
    positions = list(spec.bearing_positions_m)
    length = positions[-1] - positions[0]
    if length <= 0:
        raise ValueError("Shaft length must be > 0")
    material = MaterialLibrary.get(spec.material)
    sf_target = spec.safety_factor_target
    include_keyway = spec.include_keyway
    kt = 1.5 if include_keyway else 1.0
    kb = 1.0

    point_loads = [
        PointLoad(l.position_m - positions[0], l.force_n, l.label or f"Load {i}")
        for i, l in enumerate(loads)
    ]
    for load in point_loads:
        if not (0.0 <= load.position_m <= length):
            raise ValueError("Shaft load outside bearing span")
    if not point_loads:
        raise ValueError("At least one radial load is required")

    ra, rb = simply_supported_reactions(length, point_loads)
    max_moment = _max_moment(length, point_loads)

    sigma_allow = material.yield_strength_pa / sf_target
    tau_allow = material.yield_strength_pa / (sf_target * 1.5)
    d_torsion = (16.0 * torque_nm / (math.pi * tau_allow)) ** (1.0 / 3.0)
    d_bending = (32.0 * max_moment / (math.pi * sigma_allow)) ** (1.0 / 3.0)
    d = max(d_torsion, d_bending)
    d0 = d

    deflection = float("inf")
    deflection_position_m = 0.0
    sigma_b = tau = seq = sf_static = sf_fatigue = 0.0
    for _ in range(60):
        sigma_b, tau = bending_torsion_stresses(
            d, max_moment, torque_nm, kb=kb, kt=kt
        )
        seq = von_mises(sigma_b, tau)
        sf_static = material.yield_strength_pa / seq if seq > 0 else math.inf
        if spec.fatigue_enabled:
            fraction = spec.fatigue_alternating_fraction
            se = endurance_limit_pa(material)
            sf_fatigue = goodman_safety_factor(
                fraction * sigma_b, (1.0 - fraction) * sigma_b,
                fraction * tau, (1.0 - fraction) * tau,
                se, material.ultimate_strength_pa,
                fatigue_factor=spec.fatigue_factor,
            )
        else:
            sf_fatigue = math.inf
        j_section = math.pi * d ** 4 / 32.0
        g_mod = material.elastic_modulus_pa / (2.0 * (1.0 + material.poisson))
        twist = torque_nm * length / (g_mod * j_section)
        ei = material.elastic_modulus_pa * math.pi * d ** 4 / 64.0
        deflection_result = simply_supported_deflection(
            length, point_loads, ei, 1200
        )
        deflection = abs(deflection_result.max_deflection_m)
        deflection_position_m = deflection_result.deflection_position_m
        deflection_ok = (
            spec.max_deflection_allow_mm is None
            or deflection * 1000.0 <= spec.max_deflection_allow_mm
        )
        if (sf_static >= sf_target
                and (not spec.fatigue_enabled or sf_fatigue >= min(1.5, sf_target))
                and deflection_ok):
            break
        d *= 1.05
        if d > 20.0 * d0:
            break

    warnings: List[str] = []
    status = STATUS_OK
    if sf_static < 1.0:
        status = STATUS_ERROR
        warnings.append(f"Static safety factor {sf_static:.2f} < 1.0.")
    elif sf_static < sf_target:
        status = STATUS_WARNING
        warnings.append(
            f"Static safety factor {sf_static:.2f} is below target {sf_target:.2f}."
        )
    if spec.fatigue_enabled and sf_fatigue < 1.0:
        status = STATUS_ERROR
        warnings.append(f"Fatigue safety factor {sf_fatigue:.2f} < 1.0.")
    elif spec.fatigue_enabled and sf_fatigue < min(1.5, sf_target):
        status = STATUS_WARNING
        warnings.append(
            f"Fatigue safety factor {sf_fatigue:.2f} is below target "
            f"{min(1.5, sf_target):.2f}."
        )
    if spec.max_deflection_allow_mm is not None:
        if deflection * 1000.0 > spec.max_deflection_allow_mm:
            status = STATUS_ERROR
            warnings.append(
                f"Deflection {deflection * 1000:.2f} mm exceeds the allowable "
                f"{spec.max_deflection_allow_mm:.2f} mm."
            )
    if include_keyway:
        warnings.append(
            "Keyway fatigue factor is applied to torsion; bending is treated as "
            "nominal. A detailed keyway/shoulder check is required for final design."
        )
    if axial_loads_present(spec):
        warnings.append("Axial loads are carried by bearings and are not added "
                        "to shaft bending in this preliminary model.")

    return ShaftCheckResult(
        diameter_m=d,
        length_m=length,
        bearing_positions_m=positions,
        reactions_n=(ra, rb),
        loads_n=[{"label": l.label, "position_m": l.position_m,
                  "force_n": l.force_n} for l in loads],
        max_bending_moment_nm=max_moment,
        torque_nm=torque_nm,
        bending_stress_pa=sigma_b,
        shear_stress_pa=tau,
        equivalent_stress_pa=seq,
        safety_factor_static=sf_static,
        safety_factor_fatigue=sf_fatigue,
        deflection_m=deflection,
        deflection_position_m=deflection_position_m,
        twist_rad=twist,
        twist_deg=math.degrees(twist),
        mass_kg=math.pi / 4.0 * d ** 2 * length * material.density_kgm3,
        status=status,
        warnings=warnings,
    )


def _max_moment(length_m: float, loads: Sequence[PointLoad]) -> float:
    _, moment = bending_moment_diagram(length_m, loads, 2000)
    return float(max(abs(moment.min()), abs(moment.max())))


def axial_loads_present(spec: ShaftSpec) -> bool:
    return bool(spec.axial_loads)