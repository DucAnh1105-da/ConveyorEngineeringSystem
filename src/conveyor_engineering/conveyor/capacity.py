"""Conveyor capacity (throughput) calculations."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Tuple

from ..core.data_models import ConveyorSpec
from ..core.results import STATUS_OK, STATUS_WARNING
from .geometry import BeltGeometry, build_geometry

__all__ = [
    "CapacityResult",
    "capacity_t_per_h",
    "required_cross_section",
    "required_width",
    "calculate_capacity",
]


@dataclass
class CapacityResult:
    cross_section_m2: float
    capacity_t_h: float
    required_cross_section_m2: float
    required_width_m: float
    utilisation: float
    status: str
    warnings: Tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "cross_section_m2": self.cross_section_m2,
            "capacity_t_h": self.capacity_t_h,
            "required_cross_section_m2": self.required_cross_section_m2,
            "required_width_m": self.required_width_m,
            "utilisation": self.utilisation,
            "status": self.status,
            "warnings": list(self.warnings),
        }


def capacity_t_per_h(cross_section_m2: float, speed_m_s: float,
                    density_kgm3: float, fill_factor: float) -> float:
    """Throughput (t/h) = 3600 * A * v * rho * fill."""
    return 3600.0 * cross_section_m2 * speed_m_s * density_kgm3 * fill_factor / 1000.0


def required_cross_section(throughput_t_h: float, speed_m_s: float,
                           density_kgm3: float,
                           fill_factor: float) -> float:
    """Cross-section (m^2) needed for a throughput."""
    if speed_m_s <= 0 or density_kgm3 <= 0 or fill_factor <= 0:
        raise ValueError("speed, density and fill factor must be > 0")
    return throughput_t_h * 1000.0 / (3600.0 * speed_m_s * density_kgm3 * fill_factor)


def required_width(required_area_m2: float, troughing_deg: float,
                   surcharge_deg: float = 0.0) -> float:
    """Invert the approximate trough geometry for a required area."""
    from .geometry import effective_trough_angle, trough_cross_section

    angle = math.radians(effective_trough_angle(troughing_deg, surcharge_deg))
    if angle <= 0:
        raise ValueError("Surcharge angle leaves no effective troughing angle")
    tan_a = math.tan(angle)
    factor = tan_a * (1.0 - tan_a ** 3 / 3.0)
    if factor <= 0:
        raise ValueError("Invalid trough geometry")
    return math.sqrt(2.0 * required_area_m2 / factor)


def calculate_capacity(conveyor: ConveyorSpec,
                       geometry: BeltGeometry | None = None) -> CapacityResult:
    geometry = geometry or build_geometry(conveyor)
    capacity = capacity_t_per_h(
        geometry.cross_section_m2,
        conveyor.speed_m_s,
        conveyor.bulk_density_kgm3,
        conveyor.fill_factor,
    )
    required_a = required_cross_section(
        conveyor.throughput_t_h, conveyor.speed_m_s,
        conveyor.bulk_density_kgm3, conveyor.fill_factor,
    )
    required_w = required_width(required_a, conveyor.troughing_angle_deg,
                                conveyor.surcharge_angle_deg)
    utilisation = conveyor.throughput_t_h / capacity if capacity > 0 else math.inf
    warnings: list[str] = []
    status = STATUS_OK
    if capacity < conveyor.throughput_t_h * 1.02:
        status = STATUS_WARNING
        warnings.append(
            f"Installed belt capacity ({capacity:.1f} t/h) is below the required "
            f"{conveyor.throughput_t_h:.1f} t/h."
        )
    if geometry.warnings:
        warnings.extend(geometry.warnings)
    return CapacityResult(
        cross_section_m2=geometry.cross_section_m2,
        capacity_t_h=capacity,
        required_cross_section_m2=required_a,
        required_width_m=required_w,
        utilisation=utilisation,
        status=status,
        warnings=tuple(warnings),
    )