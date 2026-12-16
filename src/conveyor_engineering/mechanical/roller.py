"""Idler (conveyor roller) load and preliminary strength check."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List

from ..core.constants import GRAVITY
from ..core.materials import Material, get_material
from ..core.results import STATUS_OK, STATUS_WARNING

__all__ = ["RollerResult", "idler_roller"]


@dataclass
class RollerResult:
    diameter_m: float
    face_m: float
    spacing_m: float
    load_per_roll_n: float
    number_of_rollers: int
    bending_stress_pa: float
    safety_factor: float
    status: str
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "diameter_m": self.diameter_m,
            "face_m": self.face_m,
            "spacing_m": self.spacing_m,
            "load_per_roll_n": self.load_per_roll_n,
            "number_of_rollers": self.number_of_rollers,
            "bending_stress_pa": self.bending_stress_pa,
            "safety_factor": self.safety_factor,
            "status": self.status,
            "warnings": self.warnings,
        }


def idler_roller(diameter_m: float, face_m: float, spacing_m: float,
                 load_per_metre_n: float, material: Material,
                 conveyor_length_m: float, safety_factor: float = 2.0
                 ) -> RollerResult:
    if diameter_m <= 0 or face_m <= 0 or spacing_m <= 0:
        raise ValueError("Roller dimensions and spacing must be > 0")
    if conveyor_length_m <= 0:
        raise ValueError("Conveyor length must be > 0")
    load = load_per_metre_n * spacing_m
    count = max(1, int(math.ceil(conveyor_length_m / spacing_m)))
    # Simply supported solid roll, central load, span = face.
    moment = load * face_m / 4.0
    sigma = 32.0 * moment / (math.pi * diameter_m ** 3)
    sf = material.yield_strength_pa / sigma if sigma > 0 else math.inf
    warnings: List[str] = []
    status = STATUS_OK
    if sf < safety_factor:
        status = STATUS_WARNING
        warnings.append(
            f"Roller bending safety factor {sf:.2f} < target {safety_factor:.2f}; "
            f"increase diameter or reduce load per roll."
        )
    return RollerResult(
        diameter_m=diameter_m,
        face_m=face_m,
        spacing_m=spacing_m,
        load_per_roll_n=load,
        number_of_rollers=count,
        bending_stress_pa=sigma,
        safety_factor=sf,
        status=status,
        warnings=warnings,
    )