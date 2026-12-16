"""Bill of materials assembled from a completed analysis.

Masses are included where CES carries them (belt, shaft, pulley, frame);
catalogue items without mass data (motor, gearbox, coupling, bearings,
rollers) are listed with an explicit "mass not in catalogue" note rather
than an invented number.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from ..core.data_models import SystemInput
from ..core.results import SystemAnalysis
from ..mechanical.frame import FRAME_SECTIONS

__all__ = ["BomItem", "build_bom", "bom_total_mass"]


@dataclass
class BomItem:
    tag: str
    description: str
    quantity: float
    unit: str
    mass_kg: float = 0.0
    note: str = ""


def _q(analysis: SystemAnalysis, section: str, name: str, default: float = 0.0) -> float:
    return analysis.value(section, name, default)


def build_bom(analysis: SystemAnalysis, spec: SystemInput) -> List[BomItem]:
    conveyor = spec.conveyor
    geometry = analysis.section("conveyor_capacity")
    belt_mass_per_m = 0.0
    if geometry is not None:
        belt_mass_per_m = geometry.inputs.get("geometry", {}).get(
            "belt_mass_per_m_kg", 0.0
        )
    belt_mass = belt_mass_per_m * conveyor.length_m

    shaft = analysis.section("shaft_design")
    shaft_mass = 0.0
    if shaft is not None:
        shaft_mass = shaft.inputs.get("shaft", {}).get("mass_kg", 0.0)

    pulley = analysis.section("pulley_design")
    pulley_mass = _q(analysis, "pulley_design", "Pulley mass")

    frame = analysis.section("frame_design")
    frame_mass = 0.0
    if frame is not None:
        section_name = frame.inputs.get("section", "")
        try:
            frame_mass = FRAME_SECTIONS[section_name].mass_kgm * frame.inputs["calculation"]["span_m"]
        except (KeyError, TypeError):
            frame_mass = 0.0

    motor_kw = _q(analysis, "motor_selection", "Selected motor power")
    gearbox_ratio = _q(analysis, "gearbox_design", "Total ratio")
    coupling_rated = _q(analysis, "coupling", "Rated coupling torque")
    belt_width = _q(analysis, "belt_selection", "Selected belt width",
                    conveyor.belt_width_m)
    shaft_d = _q(analysis, "shaft_design", "Shaft diameter")
    bearing1 = analysis.value("bearing_design", "Bearing 1 designation", "")
    bearing2 = analysis.value("bearing_design", "Bearing 2 designation", "")
    roller_count = int(_q(analysis, "roller_design", "Number of rollers"))

    items = [
        BomItem("M-001", f"Electric motor, {motor_kw:.2f} kW",
                1, "unit", 0.0, "Mass not in CES motor catalogue"),
        BomItem("G-001", f"Gearbox, ratio {gearbox_ratio:.3f}",
                1, "unit", 0.0, "Mass not in CES gearbox catalogue"),
        BomItem("C-001", f"Coupling, rated {coupling_rated:.1f} N.m",
                1, "unit", 0.0, "Mass not in CES catalogue"),
        BomItem("B-001", f"Belt, {belt_width:.2f} m wide x {conveyor.length_m:.1f} m",
                1, "unit", belt_mass, "Mass from belt thickness x width x density"),
        BomItem("P-001", f"Drive pulley, d={_q(analysis, 'pulley_design', 'Drive pulley diameter'):.3f} m",
                1, "unit", pulley_mass, "Approximate solid disc + lagging"),
        BomItem("S-001", f"Shaft, d={shaft_d:.3f} m",
                1, "unit", shaft_mass, "Solid circular shaft"),
        BomItem("BR-001", f"Bearing {bearing1} / {bearing2}",
                2, "unit", 0.0, "Mass not in CES bearing catalogue"),
        BomItem("R-001", "Idler roller",
                roller_count, "unit", 0.0, "Mass not in CES roller catalogue"),
        BomItem("F-001", f"Frame {frame.inputs.get('section', 'n/a')}",
                1, "unit", frame_mass, "Section mass x span"),
        BomItem("X-001", "Fasteners, lubricants, misc.",
                1, "lot", 0.0, "Estimate by designer"),
    ]
    return items


def bom_total_mass(items: List[BomItem]) -> float:
    return sum(item.quantity * item.mass_kg for item in items)