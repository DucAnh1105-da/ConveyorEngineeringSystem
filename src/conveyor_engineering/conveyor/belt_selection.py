"""Belt selection from a representative catalogue.

The catalogue below is a generic engineering size series (width, thickness,
density, breaking strength and allowable working tension).  It is not a
manufacturer's current catalogue: before purchase, replace it with the data
of the actual belt supplier.  The selected belt is checked against the
minimum tight-side tension from the belt-friction calculation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional

from ..core.data_models import ConveyorSpec
from ..core.results import STATUS_OK, STATUS_WARNING
from .capacity import required_width
from .geometry import BeltGeometry, build_geometry, trough_cross_section
from .belt_tension import BeltTensionResult

__all__ = ["BeltCatalogEntry", "BeltSelectionResult", "BELT_CATALOG", "select_belt"]

# Generic size series: width, thickness (m), density (kg/m^3),
# breaking strength (N/mm^2), allowable working tension (N/mm width).
BELT_CATALOG: List[BeltCatalogEntry] = []


@dataclass(frozen=True)
class BeltCatalogEntry:
    width_m: float
    thickness_m: float
    density_kgm3: float
    breaking_strength_n_mm2: float
    allowable_tension_n_per_mm: float
    material: str = "EP rubber / fabric carcass"

    @property
    def mass_per_m_kg(self) -> float:
        return self.width_m * self.thickness_m * self.density_kgm3

    @property
    def tension_capacity_n(self) -> float:
        return self.allowable_tension_n_per_mm * self.width_m * 1000.0


def _catalog() -> List[BeltCatalogEntry]:
    global BELT_CATALOG
    if not BELT_CATALOG:
        BELT_CATALOG = [
            BeltCatalogEntry(0.50, 0.004, 1100, 8.0, 18.0),
            BeltCatalogEntry(0.60, 0.004, 1100, 8.0, 20.0),
            BeltCatalogEntry(0.80, 0.004, 1100, 10.0, 24.0),
            BeltCatalogEntry(1.00, 0.004, 1100, 10.0, 28.0),
            BeltCatalogEntry(1.20, 0.005, 1100, 12.0, 32.0),
            BeltCatalogEntry(1.60, 0.005, 1100, 12.0, 36.0),
            BeltCatalogEntry(2.00, 0.006, 1100, 15.0, 42.0),
        ]
    return BELT_CATALOG


@dataclass
class BeltSelectionResult:
    selected: Optional[BeltCatalogEntry]
    required_width_m: float
    installed_width_m: float
    tension_capacity_n: float
    tension_safety_factor: float
    capacity_t_h: float
    status: str
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "selected": None if self.selected is None else {
                "width_m": self.selected.width_m,
                "thickness_m": self.selected.thickness_m,
                "density_kgm3": self.selected.density_kgm3,
                "breaking_strength_n_mm2": self.selected.breaking_strength_n_mm2,
                "allowable_tension_n_per_mm": self.selected.allowable_tension_n_per_mm,
                "material": self.selected.material,
            },
            "required_width_m": self.required_width_m,
            "installed_width_m": self.installed_width_m,
            "tension_capacity_n": self.tension_capacity_n,
            "tension_safety_factor": self.tension_safety_factor,
            "capacity_t_h": self.capacity_t_h,
            "status": self.status,
            "warnings": self.warnings,
        }


def select_belt(conveyor: ConveyorSpec,
                geometry: BeltGeometry | None = None,
                tension: BeltTensionResult | None = None,
                safety_factor: float = 1.0) -> BeltSelectionResult:
    geometry = geometry or build_geometry(conveyor)
    tension = tension or belt_tensions_zero()
    required_w = required_width(
        conveyor.throughput_t_h * 1000.0
        / (3600.0 * conveyor.speed_m_s * conveyor.bulk_density_kgm3
           * conveyor.fill_factor),
        conveyor.troughing_angle_deg,
        conveyor.surcharge_angle_deg,
    )
    warnings: List[str] = []
    candidates = [b for b in _catalog() if b.width_m >= required_w * 0.999]
    if not candidates:
        warnings.append(
            f"No catalogue belt is wide enough for the required "
            f"{required_w:.2f} m; increase the belt width or reduce throughput."
        )
        return BeltSelectionResult(
            None, required_w, conveyor.belt_width_m, 0.0, 0.0, 0.0,
            STATUS_ERROR, warnings,
        )
    selected = min(candidates, key=lambda b: b.width_m)
    tension_capacity = selected.tension_capacity_n
    if tension.t1_min_n > 0:
        sf = tension_capacity / tension.t1_min_n
        if sf < 1.0:
            warnings.append(
                f"Selected belt tension capacity ({tension_capacity:,.0f} N) is "
                f"below the minimum required tension ({tension.t1_min_n:,.0f} N)."
            )
            status = STATUS_ERROR
        else:
            status = STATUS_OK
            if sf < 1.5:
                warnings.append(
                    f"Tension safety factor is low ({sf:.2f}); consider a stronger "
                    f"belt or a larger pulley wrap."
                )
    else:
        sf = math.inf
        status = STATUS_OK
    if selected.width_m > conveyor.belt_width_m + 1e-9:
        warnings.append(
            f"The catalogue recommends {selected.width_m:.2f} m; the installed "
            f"belt is {conveyor.belt_width_m:.2f} m."
        )
    # Capacity at the selected width, using the same fill and speed.
    area = trough_cross_section(selected.width_m, conveyor.troughing_angle_deg,
                               conveyor.surcharge_angle_deg)
    capacity = (3600.0 * area * conveyor.speed_m_s
                * conveyor.bulk_density_kgm3 * conveyor.fill_factor / 1000.0)
    return BeltSelectionResult(
        selected=selected,
        required_width_m=required_w,
        installed_width_m=conveyor.belt_width_m,
        tension_capacity_n=tension_capacity,
        tension_safety_factor=sf,
        capacity_t_h=capacity,
        status=status,
        warnings=warnings,
    )


def belt_tensions_zero() -> BeltTensionResult:
    """Placeholder used when the caller has no tension result yet."""
    from .belt_tension import belt_tensions

    return belt_tensions(0.0)