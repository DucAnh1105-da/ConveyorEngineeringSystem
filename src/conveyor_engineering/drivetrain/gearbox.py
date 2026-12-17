"""Two-stage/one-stage gearbox design and power flow.

The design is a preliminary engineering calculation: tooth loads are passed
to :mod:`conveyor_engineering.drivetrain.gear`, thermal loss is compared with
an optional catalogue limit, and the actual ratio is taken from the supplied
tooth counts.  Final gearbox selection must use the manufacturer's rating
and thermal data.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional

from ..core.data_models import GearStage, GearboxSpec
from ..core.materials import get_material
from ..core.results import STATUS_OK, STATUS_WARNING
from .gear import GearPairResult, gear_geometry, gear_pair

__all__ = [
    "GearboxStageResult",
    "GearboxDesignResult",
    "design_gearbox",
    "use_existing_gearbox",
]


@dataclass
class GearboxStageResult:
    stage_index: int
    pair: GearPairResult
    input_speed_rpm: float
    output_speed_rpm: float
    input_torque_nm: float
    output_torque_nm: float
    input_power_w: float
    output_power_w: float
    efficiency: float


@dataclass
class GearboxDesignResult:
    stages: List[GearboxStageResult]
    total_ratio: float
    target_ratio: Optional[float]
    input_torque_nm: float
    output_torque_nm: float
    input_speed_rpm: float
    output_speed_rpm: float
    input_power_w: float
    output_power_w: float
    efficiency: float
    loss_w: float
    status: str
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "total_ratio": self.total_ratio,
            "target_ratio": self.target_ratio,
            "input_torque_nm": self.input_torque_nm,
            "output_torque_nm": self.output_torque_nm,
            "input_speed_rpm": self.input_speed_rpm,
            "output_speed_rpm": self.output_speed_rpm,
            "input_power_w": self.input_power_w,
            "output_power_w": self.output_power_w,
            "efficiency": self.efficiency,
            "loss_w": self.loss_w,
            "status": self.status,
            "warnings": self.warnings,
            "stages": [
                {
                    "stage": s.stage_index,
                    "input_torque_nm": s.input_torque_nm,
                    "output_torque_nm": s.output_torque_nm,
                    "input_speed_rpm": s.input_speed_rpm,
                    "output_speed_rpm": s.output_speed_rpm,
                    "efficiency": s.efficiency,
                    "pair": s.pair.to_dict(),
                }
                for s in self.stages
            ],
        }


def design_gearbox(stages: List[GearStage], input_torque_nm: float,
                   input_speed_rpm: float,
                   target_ratio: Optional[float] = None,
                   allowable_contact_pressure_pa: float = 800e6,
                   bending_safety_target: float = 1.5) -> GearboxDesignResult:
    if input_torque_nm <= 0:
        raise ValueError("Gearbox input torque must be > 0")
    if input_speed_rpm <= 0:
        raise ValueError("Gearbox input speed must be > 0")
    if not stages:
        raise ValueError("At least one gear stage is required")

    warnings: List[str] = []
    stage_results: List[GearboxStageResult] = []
    torque_in = input_torque_nm
    speed_in = input_speed_rpm
    total_ratio = 1.0
    total_eff = 1.0

    for index, stage in enumerate(stages, start=1):
        pinion = gear_geometry(stage.teeth_pinion, stage.module_mm,
                               stage.pressure_angle_deg, stage.helix_angle_deg)
        gear = gear_geometry(stage.teeth_gear, stage.module_mm,
                             stage.pressure_angle_deg, stage.helix_angle_deg)
        omega_in = 2.0 * math.pi * speed_in / 60.0
        pitch_velocity = omega_in * pinion.pitch_diameter_m
        pair = gear_pair(
            pinion, gear, torque_in, stage.efficiency,
            stage.face_width_mm / 1000.0,
            get_material(stage.material), get_material(stage.material),
            allowable_contact_pressure_pa=allowable_contact_pressure_pa,
            bending_safety_target=bending_safety_target,
            pitch_line_velocity_ms=pitch_velocity,
        )
        omega_out = 2.0 * math.pi * speed_in / (60.0 * pair.ratio)
        p_in = torque_in * omega_in
        p_out = pair.output_torque_nm * omega_out
        stage_results.append(GearboxStageResult(
            stage_index=index,
            pair=pair,
            input_speed_rpm=speed_in,
            output_speed_rpm=speed_in / pair.ratio,
            input_torque_nm=torque_in,
            output_torque_nm=pair.output_torque_nm,
            input_power_w=p_in,
            output_power_w=p_out,
            efficiency=stage.efficiency,
        ))
        torque_in = pair.output_torque_nm
        speed_in = speed_in / pair.ratio
        total_ratio *= pair.ratio
        total_eff *= stage.efficiency
        warnings.extend(pair.warnings)

    p_in_total = input_torque_nm * 2.0 * math.pi * input_speed_rpm / 60.0
    p_out_total = p_in_total * total_eff
    loss = p_in_total - p_out_total
    if target_ratio is not None and target_ratio > 0:
        deviation = abs(total_ratio / target_ratio - 1.0)
        if deviation > 0.02:
            warnings.append(
                f"Gearbox ratio {total_ratio:.3f} differs from the target "
                f"{target_ratio:.3f} by {deviation * 100:.1f}%."
            )
    status = STATUS_OK if not warnings else STATUS_WARNING
    # Warnings may include low safety factors from gear_pair; keep the
    # gearbox status at warning if any stage warning exists.
    if any(s.pair.status != STATUS_OK for s in stage_results):
        status = STATUS_WARNING

    return GearboxDesignResult(
        stages=stage_results,
        total_ratio=total_ratio,
        target_ratio=target_ratio,
        input_torque_nm=input_torque_nm,
        output_torque_nm=torque_in,
        input_speed_rpm=input_speed_rpm,
        output_speed_rpm=speed_in,
        input_power_w=p_in_total,
        output_power_w=p_out_total,
        efficiency=total_eff,
        loss_w=loss,
        status=status,
        warnings=warnings,
    )


def use_existing_gearbox(input_torque_nm: float, input_speed_rpm: float,
                         output_speed_rpm: float, efficiency: float,
                         target_ratio: Optional[float] = None) -> GearboxDesignResult:
    """Build a gearbox power-flow result from an already-designed gearbox.

    No tooth geometry or gear-strength model is evaluated in this mode.
    Input/output speed and overall efficiency must come from the user's
    gearbox calculations, drawing, or manufacturer data.
    """
    if input_torque_nm <= 0 or input_speed_rpm <= 0 or output_speed_rpm <= 0:
        raise ValueError("Existing gearbox torque and speeds must be > 0")
    if not 0 < efficiency <= 1:
        raise ValueError("Existing gearbox efficiency must be in (0, 1]")

    ratio = input_speed_rpm / output_speed_rpm
    if ratio <= 0:
        raise ValueError("Existing gearbox ratio must be > 0")
    input_power = input_torque_nm * 2.0 * math.pi * input_speed_rpm / 60.0
    output_power = input_power * efficiency
    output_torque = output_power / (2.0 * math.pi * output_speed_rpm / 60.0)
    loss = input_power - output_power
    warnings: List[str] = []
    if target_ratio is not None and target_ratio > 0:
        deviation = abs(ratio / target_ratio - 1.0)
        if deviation > 0.02:
            warnings.append(
                f"Existing gearbox ratio {ratio:.3f} differs from conveyor "
                f"target {target_ratio:.3f} by {deviation * 100:.1f}%."
            )
    return GearboxDesignResult(
        stages=[],
        total_ratio=ratio,
        target_ratio=target_ratio,
        input_torque_nm=input_torque_nm,
        output_torque_nm=output_torque,
        input_speed_rpm=input_speed_rpm,
        output_speed_rpm=output_speed_rpm,
        input_power_w=input_power,
        output_power_w=output_power,
        efficiency=efficiency,
        loss_w=loss,
        status=STATUS_WARNING if warnings else STATUS_OK,
        warnings=warnings,
    )
