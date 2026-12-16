import math

import pytest

from conveyor_engineering.core.data_models import (
    CouplingSpec,
    GearStage,
    GearboxSpec,
    MotorSpec,
)
from conveyor_engineering.core.materials import get_material
from conveyor_engineering.drivetrain.coupling import check_coupling
from conveyor_engineering.drivetrain.gearbox import design_gearbox
from conveyor_engineering.drivetrain.gear import (
    gear_geometry,
    gear_pair,
    lewis_form_factor,
    minimum_teeth_no_undercut,
)
from conveyor_engineering.drivetrain.motor import select_motor
from conveyor_engineering.drivetrain.power_flow import build_power_flow


def test_gear_geometry_pitch_diameter():
    g = gear_geometry(20, 2.5, 20.0)
    assert g.pitch_diameter_m == pytest.approx(0.05)
    assert g.base_diameter_m == pytest.approx(0.05 * math.cos(math.radians(20)))
    assert g.outside_diameter_m == pytest.approx(0.05 + 0.005)
    assert g.root_diameter_m == pytest.approx(0.05 - 0.00625)


def test_minimum_teeth_avoid_undercut():
    assert minimum_teeth_no_undercut(20.0) == 18
    assert minimum_teeth_no_undercut(15.0) == 30


def test_lewis_form_factor_table_values():
    assert lewis_form_factor(20) == pytest.approx(0.289)
    assert lewis_form_factor(30) == pytest.approx(0.397)


def test_gear_pair_forces_and_torque():
    pinion = gear_geometry(20, 2.5, 20.0)
    gear = gear_geometry(80, 2.5, 20.0)
    result = gear_pair(pinion, gear, input_torque_nm=100.0, efficiency=0.98,
                       face_width_m=0.030,
                       pinion_material=get_material("S355J2"),
                       gear_material=get_material("S355J2"),
    )
    assert result.ratio == pytest.approx(4.0)
    assert result.output_torque_nm == pytest.approx(100.0 * 4.0 * 0.98)
    assert result.tangential_force_n == pytest.approx(2 * 100.0 / 0.05)
    assert result.radial_force_n == pytest.approx(
        result.tangential_force_n * math.tan(math.radians(20))
    )
    y = lewis_form_factor(20)
    expected_sigma = result.tangential_force_n / (0.0025 * 0.030 * y)
    assert result.bending_stress_pinion_pa == pytest.approx(expected_sigma, rel=1e-12)
    assert result.bending_safety_factor_pinion > 1.0


def test_gear_pair_undercut_warning():
    pinion = gear_geometry(15, 2.5, 20.0)
    gear = gear_geometry(60, 2.5, 20.0)
    material = get_material("S355J2")
    result = gear_pair(pinion, gear, 100.0, 0.98, 0.03, material, material)
    assert result.status == "warning"
    assert any("undercut" in w.lower() for w in result.warnings)


def test_two_stage_gearbox_power_balance():
    stages = [
        GearStage(teeth_pinion=20, teeth_gear=84, module_mm=2.5),
        GearStage(teeth_pinion=25, teeth_gear=90, module_mm=3.0),
    ]
    result = design_gearbox(stages, input_torque_nm=10.0, input_speed_rpm=1450,
                            target_ratio=15.12)
    assert result.total_ratio == pytest.approx(15.12)
    assert result.output_speed_rpm == pytest.approx(1450 / 15.12)
    expected_output_torque = 10.0 * 15.12 * (0.98 * 0.98)
    assert result.output_torque_nm == pytest.approx(expected_output_torque, rel=1e-12)
    assert result.input_power_w == pytest.approx(
        10.0 * 2 * math.pi * 1450 / 60, rel=1e-12
    )
    assert result.output_power_w == pytest.approx(
        result.input_power_w * 0.98 * 0.98, rel=1e-12
    )
    assert result.loss_w == pytest.approx(
        result.input_power_w - result.output_power_w, rel=1e-12
    )


def test_gearbox_ratio_target_warning():
    stages = [GearStage(teeth_pinion=20, teeth_gear=80)]
    result = design_gearbox(stages, 10.0, 1450, target_ratio=15.0)
    assert result.status == "warning"
    assert any("differs from the target" in w for w in result.warnings)


def test_motor_selection_meets_service_factor():
    motor = select_motor(1000.0, MotorSpec())
    assert motor.selected is not None
    assert motor.selected.power_kw * 1000.0 >= 1000.0 * 1.25
    assert motor.required_rated_power_kw == pytest.approx(1.25)
    assert motor.starting_margin_nm > 0


def test_motor_user_supplied_too_small_is_flagged():
    motor = select_motor(10000.0, MotorSpec(power_kw=0.75))
    assert motor.status == "error"


def test_coupling_check_ok_and_error():
    ok = check_coupling(100.0, CouplingSpec(rated_torque_nm=200.0, safety_factor=1.5))
    assert ok.status == "ok"
    assert ok.safety_factor == pytest.approx(2.0)
    bad = check_coupling(200.0, CouplingSpec(rated_torque_nm=200.0, safety_factor=1.5))
    assert bad.status == "error"


def test_power_flow_pulley_equilibrium():
    stages = [GearStage(teeth_pinion=20, teeth_gear=84, module_mm=2.5),
              GearStage(teeth_pinion=25, teeth_gear=90, module_mm=3.0)]
    omega = 2 * math.pi * 1450 / 60
    p_motor = 750.0 / (0.98 * 0.98)
    gearbox = design_gearbox(stages, p_motor / omega, 1450, target_ratio=15.12)
    flow = build_power_flow(
        MotorSpec(), gearbox, belt_force_n=500.0, belt_speed_m_s=1.5,
        pulley_radius_m=0.15, coupling_efficiency=1.0,
    )
    assert flow.pulley_power_kw == pytest.approx(500.0 * 1.5 / 1000.0, rel=1e-12)
    assert flow.gearbox_output_power_kw == pytest.approx(
        flow.pulley_power_kw, rel=1e-12
    )
    assert flow.motor_shaft_power_kw == pytest.approx(
        flow.pulley_power_kw + flow.total_loss_kw, rel=1e-12
    )
    assert abs(flow.torque_imbalance_nm) < 1.0