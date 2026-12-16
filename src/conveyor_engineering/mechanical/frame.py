"""Frame/chassis beam design with a small standard-section catalogue.

The section data are approximate rolled-section properties for preliminary
screening.  For production design, use the manufacturer's section properties
and a proper beam/plate model.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Tuple

from ..core.constants import GRAVITY
from ..core.data_models import FrameSpec
from ..core.materials import Material, get_material
from ..core.results import STATUS_OK, STATUS_WARNING

__all__ = ["SectionProperties", "FRAME_SECTIONS", "section_properties",
           "FrameCheckResult", "design_frame"]


@dataclass(frozen=True)
class SectionProperties:
    name: str
    area_m2: float
    inertia_m4: float
    section_modulus_m3: float
    mass_kgm: float


# Approximate HEA I-beam properties (A, Iy, Wely, mass per metre).
FRAME_SECTIONS: dict[str, SectionProperties] = {
    "HEA-100": SectionProperties("HEA-100", 1.98e-3, 1.30e-6, 2.60e-5, 16.8),
    "HEA-120": SectionProperties("HEA-120", 2.47e-3, 2.35e-6, 3.90e-5, 20.9),
    "HEA-140": SectionProperties("HEA-140", 3.04e-3, 3.80e-6, 5.40e-5, 25.7),
    "HEA-160": SectionProperties("HEA-160", 3.68e-3, 5.80e-6, 7.20e-5, 30.9),
    "HEA-180": SectionProperties("HEA-180", 4.38e-3, 8.40e-6, 9.30e-5, 36.3),
    "HEA-200": SectionProperties("HEA-200", 5.18e-3, 1.18e-5, 1.18e-4, 41.7),
    "HEA-220": SectionProperties("HEA-220", 6.12e-3, 1.60e-5, 1.45e-4, 48.9),
}


def section_properties(name: str) -> SectionProperties:
    try:
        return FRAME_SECTIONS[name]
    except KeyError as exc:
        raise KeyError(
            f"Section '{name}' is not in the CES frame catalogue. "
            f"Available: {', '.join(FRAME_SECTIONS)}"
        ) from exc


@dataclass
class FrameCheckResult:
    section: str
    span_m: float
    udl_n_per_m: float
    reactions_n: Tuple[float, float]
    max_bending_moment_nm: float
    max_shear_n: float
    bending_stress_pa: float
    safety_factor: float
    deflection_m: float
    deflection_limit_m: float
    status: str
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "section": self.section,
            "span_m": self.span_m,
            "udl_n_per_m": self.udl_n_per_m,
            "reactions_n": list(self.reactions_n),
            "max_bending_moment_nm": self.max_bending_moment_nm,
            "max_shear_n": self.max_shear_n,
            "bending_stress_pa": self.bending_stress_pa,
            "safety_factor": self.safety_factor,
            "deflection_m": self.deflection_m,
            "deflection_limit_m": self.deflection_limit_m,
            "status": self.status,
            "warnings": self.warnings,
        }


def design_frame(spec: FrameSpec, load_per_metre_n: float,
                 material: Material | None = None) -> FrameCheckResult:
    section = section_properties(spec.section)
    material = material or get_material("S355J2")
    span = spec.span_m
    if span <= 0:
        raise ValueError("Frame span must be > 0")
    self_weight = section.mass_kgm * GRAVITY if spec.include_self_weight else 0.0
    udl = load_per_metre_n + self_weight
    ra = rb = udl * span / 2.0
    moment = udl * span ** 2 / 8.0
    shear = udl * span / 2.0
    sigma = moment / section.section_modulus_m3
    sf = material.yield_strength_pa / sigma if sigma > 0 else math.inf
    deflection = 5.0 * udl * span ** 4 / (384.0 * material.elastic_modulus_pa * section.inertia_m4)
    limit = span / 250.0
    warnings: List[str] = []
    status = STATUS_OK
    if sf < 1.0:
        status = STATUS_ERROR
        warnings.append(f"Frame safety factor {sf:.2f} < 1.0.")
    elif sf < spec.safety_factor:
        status = STATUS_WARNING
        warnings.append(
            f"Frame safety factor {sf:.2f} < target {spec.safety_factor:.2f}."
        )
    if deflection > limit:
        status = STATUS_WARNING
        warnings.append(
            f"Frame deflection {deflection * 1000:.1f} mm exceeds L/250 "
            f"({limit * 1000:.1f} mm)."
        )
    return FrameCheckResult(
        section=spec.section,
        span_m=span,
        udl_n_per_m=udl,
        reactions_n=(ra, rb),
        max_bending_moment_nm=moment,
        max_shear_n=shear,
        bending_stress_pa=sigma,
        safety_factor=sf,
        deflection_m=deflection,
        deflection_limit_m=limit,
        status=status,
        warnings=warnings,
    )