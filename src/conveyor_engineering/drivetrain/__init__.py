"""Motor, gearbox, gear, coupling and power-flow calculations."""

from .coupling import check_coupling
from .gearbox import design_gearbox
from .gear import gear_pair, gear_geometry
from .motor import select_motor
from .power_flow import build_power_flow

__all__ = [
    "check_coupling", "design_gearbox", "gear_pair", "gear_geometry",
    "select_motor", "build_power_flow",
]