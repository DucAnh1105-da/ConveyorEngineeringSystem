"""Independent engineering benchmarks with hand-calculated references.

Each test states the input, the theoretical formula, the reference value, the
software value and the accepted relative/absolute error.  These are separate
from unit tests: they check engineering identities, not just function output.
"""

import math

import pytest

from conveyor_engineering import SystemInput
from conveyor_engineering.conveyor.capacity import (
    calculate_capacity,
    capacity_t_per_h,
)
from conveyor_engineering.conveyor.geometry import build_geometry
from conveyor_engineering.core.data_models import GearStage, MotorSpec, ShaftSpec
from conveyor_engineering.core.materials import get_material
from conveyor_engineering.drivetrain.gearbox import design_gearbox
from conveyor_engineering.drivetrain.power_flow import build_power_flow
from conveyor_engineering.mechanical.bearing import bearing_life_hours
from conveyor_engineering.mechanical.shaft import design_shaft
from conveyor_engineering.core.data_models import RadialLoad


def test_belt_capacity_hand_calculated():
    """Q = 3600*A*v*rho*fill/1000 with a simple flat-trough geometry."""
    conveyor = SystemInput().conveyor.model_copy(
        update={
            "troughing_angle_deg": 35.0,
            "surcharge_angle_deg": 0.0,
            "bulk_density_kgm3": 1000.0,
            "speed_m_s": 1.0,
            "fill_factor": 0.05,
        }
    )
    geometry = build_geometry(conveyor)
    expected = 3600.0 * geometry.cross_section_m2 * 1.0 * 1000.0 * 0.05 / 1000.0
    result = calculate_capacity(conveyor, geometry)
    assert result.capacity_t_h == pytest.approx(expected, rel=1e-12)
    assert expected == pytest.approx(capacity_t_per_h(
        geometry.cross_section_m2, 1.0, 1000.0, 0.05
    ), rel=1e-12)


def test_bearing_l10_hand_calculated():
    """L10 = (C/P)^p * 1e6 revolutions; hours = L10/(60*n)."""
    c_n = 30_000.0
    p_n = 5_000.0
    speed_rpm = 1000.0
    exponent = 3.0
    l10_rev, l10_h = bearing_life_hours(c_n, p_n, speed_rpm, exponent)
    expected_rev = (c_n / p_n) ** exponent * 1e6
    expected_h = expected_rev / (60.0 * speed_rpm)
    assert l10_rev == pytest.approx(expected_rev, rel=1e-12)
    assert l10_h == pytest.approx(expected_h, rel=1e-12)
    assert l10_h == pytest.approx(3600.0)


def test_shaft_bending_torsion_hand_calculated():
    """For a solid shaft: sigma_b=M/Z, tau=T/Wp, vm=sqrt(sb^2+3*tau^2)."""
    spec = ShaftSpec(
        material="S355J2",
        safety_factor_target=2.0,
        include_keyway=False,
        bearing_positions_m=[0.0, 1.0],
        radial_loads=[RadialLoad(position_m=0.5, force_n=1000.0)],
    )
    torque = 200.0
    result = design_shaft(spec, torque, spec.radial_loads)
    diameter = result.diameter_m
    z = math.pi * diameter ** 3 / 32.0
    wp = math.pi * diameter ** 3 / 16.0
    sigma_b = result.max_bending_moment_nm / z
    tau = torque / wp
    vm = math.sqrt(sigma_b ** 2 + 3.0 * tau ** 2)
    assert result.max_bending_moment_nm == pytest.approx(250.0, rel=1e-3)
    assert result.bending_stress_pa == pytest.approx(sigma_b, rel=1e-12)
    assert result.shear_stress_pa == pytest.approx(tau, rel=1e-12)
    assert result.equivalent_stress_pa == pytest.approx(vm, rel=1e-12)


def test_power_flow_power_torque_consistency():
    """Every power-flow node must satisfy P[kW] = T[N.m]*omega[rad/s]/1000."""
    ratio = 15.12
    pulley_rpm = 95.0
    motor_rpm = pulley_rpm * ratio
    radius = 0.20
    speed = 2.0 * math.pi * radius * pulley_rpm / 60.0
    force = 500.0
    eta_stage = 0.98
    eta_gearbox = eta_stage ** 2
    eta_coupling = 0.98
    omega_motor = 2.0 * math.pi * motor_rpm / 60.0
    input_torque = force * speed / (omega_motor * eta_gearbox * eta_coupling)
    gearbox = design_gearbox(
        [
            GearStage(teeth_pinion=20, teeth_gear=84, efficiency=eta_stage),
            GearStage(teeth_pinion=25, teeth_gear=90, module_mm=3.0, efficiency=eta_stage),
        ],
        input_torque,
        motor_rpm,
    )
    motor = MotorSpec(speed_rpm=motor_rpm, power_kw=2.0, efficiency=0.9,
                      power_factor=0.85)
    flow = build_power_flow(motor, gearbox, force, speed, radius, eta_coupling)
    for node in flow.nodes:
        expected_kw = node.torque_nm * 2.0 * math.pi * node.speed_rpm / 60.0 / 1000.0
        assert node.power_kw == pytest.approx(expected_kw, rel=1e-12)
    assert flow.total_loss_kw == pytest.approx(
        flow.motor_shaft_power_kw - flow.pulley_power_kw, abs=1e-12
    )
    assert flow.torque_imbalance_nm == pytest.approx(0.0, abs=0.5)
