"""Bearing selection and ISO 281 basic rating-life calculations.

Catalogue values are representative standard bearing numbers, not a specific
manufacturer's current data.  C and C0 must be replaced with the supplier's
values for procurement; the calculation structure (equivalent load, L10,
static check) follows ISO 281 / bearing handbook practice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional, Sequence

from ..core.constants import ISO_281_P_BALL, ISO_281_P_ROLLER
from ..core.data_models import BearingSpec, RadialLoad
from ..core.results import STATUS_ERROR, STATUS_OK, STATUS_WARNING

__all__ = [
    "BearingCatalogEntry",
    "BearingResult",
    "BEARING_CATALOG",
    "equivalent_dynamic_load",
    "equivalent_static_load",
    "bearing_life_hours",
    "select_bearing",
    "design_bearings",
]


@dataclass(frozen=True)
class BearingCatalogEntry:
    designation: str
    bore_mm: float
    outer_mm: float
    width_mm: float
    dynamic_load_kn: float
    static_load_kn: float
    limit_speed_rpm: float
    mass_kg: float = 0.0
    type: str = "deep_groove_ball"


def _catalog() -> List[BearingCatalogEntry]:
    return [
        BearingCatalogEntry("6205", 25, 52, 15, 14.0, 13.5, 12000, 0.85),
        BearingCatalogEntry("6206", 30, 62, 16, 20.3, 19.6, 11000, 1.10),
        BearingCatalogEntry("6208", 40, 80, 18, 26.7, 25.3, 10000, 1.60),
        BearingCatalogEntry("6209", 45, 85, 19, 23.2, 21.8, 10000, 1.80),
        BearingCatalogEntry("6305", 25, 62, 17, 16.4, 15.8, 9000, 1.10),
        BearingCatalogEntry("6310", 50, 90, 23, 34.5, 32.8, 8000, 3.60),
        BearingCatalogEntry("6311", 55, 100, 25, 40.5, 37.8, 7500, 4.60),
        BearingCatalogEntry("6312", 60, 110, 27, 48.5, 45.5, 7000, 5.50),
    ]


def _lookup(designation: str) -> Optional[BearingCatalogEntry]:
    for entry in _catalog():
        if entry.designation == designation:
            return entry
    return None


def _p_exponent(bearing_type: str) -> float:
    if bearing_type in {"cylindrical_roller", "tapered_roller"}:
        return ISO_281_P_ROLLER
    return ISO_281_P_BALL


def equivalent_dynamic_load(radial_n: float, axial_n: float,
                           bearing_type: str = "deep_groove_ball") -> tuple[float, float, float, float]:
    """Return (P, X, Y, Fa/Fr) per the basic bearing-load relations."""
    fr = max(0.0, radial_n)
    fa = max(0.0, axial_n)
    ratio = fa / fr if fr > 0 else math.inf
    if bearing_type in {"cylindrical_roller", "tapered_roller"}:
        if ratio <= 0.10:
            x, y = 1.0, 0.0
        elif ratio <= 0.60:
            x, y = 0.60, 0.9
        else:
            x, y = 0.70, 1.4
    else:
        if ratio <= 0.26:
            x, y = 1.0, 0.0
        elif ratio <= 0.63:
            x, y = 0.56, 1.6
        elif ratio <= 1.60:
            x, y = 0.67, 1.8
        else:
            x, y = 0.85, 1.5
    return x * fr + y * fa, x, y, ratio


def equivalent_static_load(radial_n: float, axial_n: float,
                          bearing_type: str = "deep_groove_ball") -> float:
    """Static equivalent load (a simplified Y0 = 0.5 for deep-groove types)."""
    fr = max(0.0, radial_n)
    fa = max(0.0, axial_n)
    if bearing_type in {"cylindrical_roller", "tapered_roller"}:
        return fr + 0.6 * fa
    return fr + 0.5 * fa


def bearing_life_hours(capacity_n: float, load_n: float, speed_rpm: float,
                       exponent: float) -> tuple[float, float]:
    """Return (L10 in revolutions, L10 in hours) for basic rating life."""
    if speed_rpm <= 0:
        raise ValueError("Bearing speed must be > 0")
    if load_n <= 0:
        return math.inf, math.inf
    if capacity_n <= 0:
        raise ValueError("Bearing capacity must be > 0")
    l10_rev = (capacity_n / load_n) ** exponent * 1e6
    return l10_rev, l10_rev / (60.0 * speed_rpm)


@dataclass
class BearingResult:
    designation: str
    bore_mm: float
    outer_mm: float
    width_mm: float
    radial_load_n: float
    axial_load_n: float
    equivalent_dynamic_load_n: float
    equivalent_static_load_n: float
    dynamic_capacity_n: float
    static_capacity_n: float
    l10_revolutions: float
    l10_hours: float
    static_safety_factor: float
    mass_kg: float
    speed_rpm: float
    status: str
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "designation": self.designation,
            "bore_mm": self.bore_mm,
            "outer_mm": self.outer_mm,
            "width_mm": self.width_mm,
            "radial_load_n": self.radial_load_n,
            "axial_load_n": self.axial_load_n,
            "equivalent_dynamic_load_n": self.equivalent_dynamic_load_n,
            "equivalent_static_load_n": self.equivalent_static_load_n,
            "dynamic_capacity_n": self.dynamic_capacity_n,
            "static_capacity_n": self.static_capacity_n,
            "l10_revolutions": self.l10_revolutions,
            "l10_hours": self.l10_hours,
            "static_safety_factor": self.static_safety_factor,
            "mass_kg": self.mass_kg,
            "speed_rpm": self.speed_rpm,
            "status": self.status,
            "warnings": self.warnings,
        }


def select_bearing(radial_n: float, axial_n: float, speed_rpm: float,
                   bearing_type: str = "deep_groove_ball",
                   designation: Optional[str] = None) -> BearingResult:
    if radial_n < 0 or axial_n < 0:
        raise ValueError("Bearing loads cannot be negative")
    if speed_rpm <= 0:
        raise ValueError("Bearing speed must be > 0")
    p, _x, _y, _ratio = equivalent_dynamic_load(radial_n, axial_n, bearing_type)
    p0 = equivalent_static_load(radial_n, axial_n, bearing_type)
    exponent = _p_exponent(bearing_type)
    warnings: List[str] = []

    entry = _lookup(designation) if designation else None
    if designation is not None and entry is None:
        raise ValueError(f"Bearing {designation} is not in the CES catalogue")

    if entry is None:
        candidates = [
            b for b in _catalog()
            if b.dynamic_load_kn * 1000.0 >= p * 1.2
            and b.limit_speed_rpm >= speed_rpm * 1.2
        ]
        if not candidates:
            return BearingResult(
                "NONE", 0, 0, 0, radial_n, axial_n, p, p0, 0, 0,
                0.0, 0.0, 0.0, 0.0, speed_rpm, STATUS_ERROR,
                [f"No catalogue bearing has sufficient capacity ({p:,.0f} N) "
                 f"and speed rating ({speed_rpm:,.0f} rpm)."],
            )
        entry = min(candidates, key=lambda b: b.dynamic_load_kn)

    c_n = entry.dynamic_load_kn * 1000.0
    c0_n = entry.static_load_kn * 1000.0
    l10_rev, l10_hours = bearing_life_hours(c_n, p, speed_rpm, exponent)
    static_sf = c0_n / p0 if p0 > 0 else math.inf

    status = STATUS_OK
    if static_sf < 1.0:
        status = STATUS_ERROR
        warnings.append(f"Static safety factor {static_sf:.2f} < 1.0.")
    elif static_sf < 2.0:
        status = STATUS_WARNING
        warnings.append(f"Static safety factor {static_sf:.2f} < 2.0.")
    if speed_rpm > entry.limit_speed_rpm:
        status = STATUS_ERROR
        warnings.append(
            f"Speed {speed_rpm:,.0f} rpm exceeds the catalogue limit "
            f"{entry.limit_speed_rpm:,.0f} rpm."
        )
    elif speed_rpm > 0.7 * entry.limit_speed_rpm:
        warnings.append(
            f"Speed is above 70% of the catalogue limit; check oil/grease and "
            f"thermal limits."
        )
    if entry.type != bearing_type:
        warnings.append(
            f"Catalogue entry is a {entry.type}; requested {bearing_type}. "
            f"Check the actual bearing type."
        )

    return BearingResult(
        designation=entry.designation,
        bore_mm=entry.bore_mm,
        outer_mm=entry.outer_mm,
        width_mm=entry.width_mm,
        radial_load_n=radial_n,
        axial_load_n=axial_n,
        equivalent_dynamic_load_n=p,
        equivalent_static_load_n=p0,
        dynamic_capacity_n=c_n,
        static_capacity_n=c0_n,
        l10_revolutions=l10_rev,
        l10_hours=l10_hours,
        static_safety_factor=static_sf,
        mass_kg=entry.mass_kg,
        speed_rpm=speed_rpm,
        status=status,
        warnings=warnings,
    )


def design_bearings(loads: Sequence[tuple[float, float, float, str | None]],
                    bearing_type: str = "deep_groove_ball",
                    speed_rpm: float = 0.0) -> List[BearingResult]:
    """Loads: (position_m, radial_n, axial_n, designation_or_None)."""
    results: List[BearingResult] = []
    for position, radial, axial, designation in loads:
        results.append(select_bearing(radial, axial, speed_rpm,
                                      bearing_type, designation))
    return results