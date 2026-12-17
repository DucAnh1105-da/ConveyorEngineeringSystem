"""Motor selection.

The catalogue is a generic standard industrial size series (0.12-22 kW), not
a manufacturer's database.  The selected size is the smallest standard size
that satisfies the service-factor requirement; the efficiency and starting
torque ratio are typical values for that size class.  Replace the catalogue
with the actual motor data before procurement.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Literal, Optional

from ..core.data_models import MotorSpec
from ..core.results import STATUS_ERROR, STATUS_OK, STATUS_WARNING

__all__ = [
    "MotorCatalogEntry",
    "MotorSelectionResult",
    "MOTOR_CATALOG",
    "select_motor",
    "required_shaft_power",
]


@dataclass(frozen=True)
class MotorCatalogEntry:
    power_kw: float
    efficiency: float
    power_factor: float
    starting_torque_ratio: float
    speed_rpm: float = 1450

    @property
    def rated_torque_nm(self) -> float:
        return self.power_kw * 1000.0 * 60.0 / (2.0 * math.pi * self.speed_rpm)

    def to_dict(self) -> dict:
        return {
            "power_kw": self.power_kw,
            "efficiency": self.efficiency,
            "power_factor": self.power_factor,
            "starting_torque_ratio": self.starting_torque_ratio,
            "speed_rpm": self.speed_rpm,
            "rated_torque_nm": self.rated_torque_nm,
        }


def _catalog() -> List[MotorCatalogEntry]:
    return [
        MotorCatalogEntry(0.12, 0.70, 0.72, 1.80),
        MotorCatalogEntry(0.18, 0.72, 0.74, 1.80),
        MotorCatalogEntry(0.25, 0.75, 0.75, 1.85),
        MotorCatalogEntry(0.37, 0.78, 0.76, 1.90),
        MotorCatalogEntry(0.55, 0.80, 0.78, 1.90),
        MotorCatalogEntry(0.75, 0.82, 0.79, 1.95),
        MotorCatalogEntry(1.1, 0.84, 0.80, 2.00),
        MotorCatalogEntry(1.5, 0.86, 0.81, 2.00),
        MotorCatalogEntry(2.2, 0.87, 0.82, 2.05),
        MotorCatalogEntry(3.0, 0.88, 0.83, 2.10),
        MotorCatalogEntry(4.0, 0.89, 0.84, 2.10),
        MotorCatalogEntry(5.5, 0.90, 0.84, 2.15),
        MotorCatalogEntry(7.5, 0.91, 0.85, 2.15),
        MotorCatalogEntry(11.0, 0.92, 0.85, 2.20),
        MotorCatalogEntry(15.0, 0.93, 0.86, 2.20),
        MotorCatalogEntry(18.5, 0.93, 0.86, 2.25),
        MotorCatalogEntry(22.0, 0.94, 0.87, 2.25),
    ]


@dataclass
class MotorSelectionResult:
    selected: Optional[MotorCatalogEntry]
    required_shaft_power_kw: float
    required_rated_power_kw: float
    service_factor: float
    motor_efficiency: float
    input_power_kw: float
    current_a: float
    rated_torque_nm: float
    starting_torque_nm: float
    acceleration_torque_nm: float
    starting_margin_nm: float
    status: str
    supply_phases: str = "three_phase"
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "selected": None if self.selected is None else self.selected.to_dict(),
            "required_shaft_power_kw": self.required_shaft_power_kw,
            "required_rated_power_kw": self.required_rated_power_kw,
            "service_factor": self.service_factor,
            "motor_efficiency": self.motor_efficiency,
            "input_power_kw": self.input_power_kw,
            "current_a": self.current_a,
            "rated_torque_nm": self.rated_torque_nm,
            "starting_torque_nm": self.starting_torque_nm,
            "acceleration_torque_nm": self.acceleration_torque_nm,
            "starting_margin_nm": self.starting_margin_nm,
            "supply_phases": self.supply_phases,
            "status": self.status,
            "warnings": self.warnings,
        }


def required_shaft_power(transmission_force_n: float, belt_speed_m_s: float,
                        gearbox_efficiency: float,
                        coupling_efficiency: float = 1.0) -> float:
    """Shaft power at the motor (W) required to drive the belt resistance."""
    if transmission_force_n < 0:
        raise ValueError("Transmission force cannot be negative")
    if gearbox_efficiency <= 0 or coupling_efficiency <= 0:
        raise ValueError("Efficiencies must be > 0")
    return (transmission_force_n * belt_speed_m_s
            / (gearbox_efficiency * coupling_efficiency))


def select_motor(required_shaft_power_w: float, motor_spec: MotorSpec,
                 acceleration_torque_nm: float = 0.0,
                 voltage_v: float = 400.0,
                 supply_phases: Literal["three_phase", "single_phase"] | None = None,
                 ) -> MotorSelectionResult:
    if required_shaft_power_w < 0:
        raise ValueError("Required shaft power cannot be negative")
    sf = motor_spec.service_factor
    required_rated_w = required_shaft_power_w * sf
    warnings: List[str] = []

    if motor_spec.power_kw is not None:
        selected = next((m for m in _catalog()
                        if abs(m.power_kw - motor_spec.power_kw) < 1e-9), None)
        if selected is None:
            # Treat a user-supplied non-catalogue size as a custom entry with
            # the motor's declared efficiency/starting ratio.
            selected = MotorCatalogEntry(
                motor_spec.power_kw, motor_spec.efficiency,
                motor_spec.power_factor, motor_spec.starting_torque_ratio,
                motor_spec.speed_rpm,
            )
            warnings.append(
                "Motor size is user-supplied and not in the generic catalogue; "
                "efficiency and starting ratio come from MotorSpec."
            )
    else:
        candidates = [m for m in _catalog() if m.power_kw * 1000.0 >= required_rated_w]
        if not candidates:
            warnings.append(
                f"No generic catalogue motor covers {required_rated_w / 1000:.2f} kW; "
                f"specify a larger motor in MotorSpec.power_kw."
            )
            return MotorSelectionResult(
                None, required_shaft_power_w / 1000.0, required_rated_w / 1000.0,
                sf, motor_spec.efficiency, 0.0, 0.0, 0.0, 0.0,
                acceleration_torque_nm, -acceleration_torque_nm,
                STATUS_ERROR, warnings,
            )
        selected = min(candidates, key=lambda m: m.power_kw)

    rated_torque = selected.rated_torque_nm
    starting_torque = rated_torque * selected.starting_torque_ratio
    input_power_kw = (required_shaft_power_w / 1000.0 / selected.efficiency)
    phases = supply_phases or motor_spec.supply_phases
    if voltage_v > 0 and selected.power_factor > 0:
        # P_input is already the electrical input; efficiency must NOT be
        # applied again here.  Three-phase: I=P/(sqrt(3)*U*cos(phi));
        # single-phase: I=P/(U*cos(phi)).
        if phases == "single_phase":
            current = (input_power_kw * 1000.0
                       / (voltage_v * selected.power_factor))
        else:
            current = (input_power_kw * 1000.0
                       / (math.sqrt(3.0) * voltage_v * selected.power_factor))
    else:
        current = 0.0
    # The load torque at the motor is the required shaft power at speed.
    load_torque_nm = required_shaft_power_w * 60.0 / (2.0 * math.pi * motor_spec.speed_rpm)
    margin = starting_torque - (load_torque_nm + acceleration_torque_nm)

    status = STATUS_OK
    undersized = selected.power_kw * 1000.0 < required_rated_w
    if undersized:
        status = STATUS_ERROR
        warnings.append("Selected motor is below the service-factor requirement.")
    if margin < 0 and status != STATUS_ERROR:
        status = STATUS_WARNING
        warnings.append(
            f"Starting torque margin is negative ({margin:,.0f} N.m); check the "
            f"acceleration inertia or use a motor with higher starting torque."
        )
    if selected.power_kw >= 22.0:
        warnings.append("Motor is at the top of the generic catalogue; verify a "
                        "larger frame if more power is needed.")

    return MotorSelectionResult(
        selected=selected,
        required_shaft_power_kw=required_shaft_power_w / 1000.0,
        required_rated_power_kw=required_rated_w / 1000.0,
        service_factor=sf,
        motor_efficiency=selected.efficiency,
        input_power_kw=input_power_kw,
        current_a=current,
        rated_torque_nm=rated_torque,
        starting_torque_nm=starting_torque,
        acceleration_torque_nm=acceleration_torque_nm,
        starting_margin_nm=margin,
        supply_phases=phases,
        status=status,
        warnings=warnings,
    )