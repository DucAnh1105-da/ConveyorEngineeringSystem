"""Power flow through motor, gearbox, coupling and drive pulley.

The flow is built from the actual belt force and the gearbox stage results,
so the reported torques and speeds are consistent with the selected motor
and gear ratios rather than being independent assumptions.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List

from ..core.data_models import MotorSpec
from ..core.results import STATUS_OK, STATUS_WARNING
from .gearbox import GearboxDesignResult

__all__ = ["PowerFlowNode", "PowerFlowResult", "build_power_flow"]


@dataclass
class PowerFlowNode:
    name: str
    speed_rpm: float
    torque_nm: float
    power_kw: float
    efficiency: float
    loss_kw: float


@dataclass
class PowerFlowResult:
    nodes: List[PowerFlowNode]
    motor_shaft_power_kw: float
    gearbox_output_power_kw: float
    pulley_power_kw: float
    total_loss_kw: float
    gearbox_output_torque_nm: float
    coupling_output_torque_nm: float
    pulley_required_torque_nm: float
    torque_imbalance_nm: float
    status: str
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "nodes": [
                {
                    "name": n.name,
                    "speed_rpm": n.speed_rpm,
                    "torque_nm": n.torque_nm,
                    "power_kw": n.power_kw,
                    "efficiency": n.efficiency,
                    "loss_kw": n.loss_kw,
                }
                for n in self.nodes
            ],
            "motor_shaft_power_kw": self.motor_shaft_power_kw,
            "gearbox_output_power_kw": self.gearbox_output_power_kw,
            "pulley_power_kw": self.pulley_power_kw,
            "total_loss_kw": self.total_loss_kw,
            "gearbox_output_torque_nm": self.gearbox_output_torque_nm,
            "coupling_output_torque_nm": self.coupling_output_torque_nm,
            "pulley_required_torque_nm": self.pulley_required_torque_nm,
            "torque_imbalance_nm": self.torque_imbalance_nm,
            "status": self.status,
            "warnings": self.warnings,
        }


def build_power_flow(motor_spec: MotorSpec, gearbox: GearboxDesignResult,
                     belt_force_n: float, belt_speed_m_s: float,
                     pulley_radius_m: float,
                     coupling_efficiency: float = 1.0) -> PowerFlowResult:
    if belt_force_n < 0:
        raise ValueError("Belt force cannot be negative")
    if coupling_efficiency <= 0 or coupling_efficiency > 1:
        raise ValueError("Coupling efficiency must be in (0, 1]")

    omega_motor = 2.0 * math.pi * motor_spec.speed_rpm / 60.0
    p_belt = belt_force_n * belt_speed_m_s
    p_motor = p_belt / (gearbox.efficiency * coupling_efficiency)
    t_motor = p_motor / omega_motor

    nodes: List[PowerFlowNode] = [
        PowerFlowNode("Motor shaft", motor_spec.speed_rpm, t_motor,
                      p_motor / 1000.0, 1.0, 0.0),
        PowerFlowNode("Gearbox input", gearbox.input_speed_rpm,
                      gearbox.input_torque_nm, gearbox.input_power_w / 1000.0,
                      1.0, 0.0),
    ]
    for stage in gearbox.stages:
        nodes.append(PowerFlowNode(
            f"Gear stage {stage.stage_index}",
            stage.input_speed_rpm, stage.input_torque_nm,
            stage.input_power_w / 1000.0, stage.efficiency,
            (stage.input_power_w - stage.output_power_w) / 1000.0,
        ))
    nodes.append(PowerFlowNode(
        "Gearbox output", gearbox.output_speed_rpm, gearbox.output_torque_nm,
        gearbox.output_power_w / 1000.0, 1.0, 0.0,
    ))
    t_coupling_out = gearbox.output_torque_nm * coupling_efficiency
    p_coupling_out = gearbox.output_power_w * coupling_efficiency
    nodes.append(PowerFlowNode(
        "Coupling output", gearbox.output_speed_rpm, t_coupling_out,
        p_coupling_out / 1000.0, 1.0, 0.0,
    ))

    pulley_speed = 60.0 * belt_speed_m_s / (math.pi * 2.0 * pulley_radius_m)
    pulley_torque = belt_force_n * pulley_radius_m
    nodes.append(PowerFlowNode(
        "Drive pulley", pulley_speed, pulley_torque, p_belt / 1000.0, 1.0, 0.0,
    ))

    # Compare the torque at the coupling output with the torque required at
    # the pulley; the gearbox output is before the coupling.
    imbalance = t_coupling_out - pulley_torque
    loss_kw = p_motor / 1000.0 - p_belt / 1000.0
    warnings: List[str] = []
    status = STATUS_OK
    if abs(imbalance) > max(1.0, 0.01 * pulley_torque):
        status = STATUS_WARNING
        warnings.append(
            f"Coupling output torque ({t_coupling_out:,.1f} N.m) and "
            f"pulley required torque ({pulley_torque:,.1f} N.m) differ by "
            f"{imbalance:,.1f} N.m."
        )
    if loss_kw < -1e-6:
        status = STATUS_ERROR
        warnings.append("Negative power loss; check the efficiency inputs.")
    return PowerFlowResult(
        nodes=nodes,
        motor_shaft_power_kw=p_motor / 1000.0,
        gearbox_output_power_kw=gearbox.output_power_w / 1000.0,
        pulley_power_kw=p_belt / 1000.0,
        total_loss_kw=loss_kw,
        gearbox_output_torque_nm=gearbox.output_torque_nm,
        coupling_output_torque_nm=t_coupling_out,
        pulley_required_torque_nm=pulley_torque,
        torque_imbalance_nm=imbalance,
        status=status,
        warnings=warnings,
    )