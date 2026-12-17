import math

import pytest

from conveyor_engineering import SystemInput, analyze_system
from conveyor_engineering.conveyor.belt_tension import belt_tensions
from conveyor_engineering.core.data_models import (
    CouplingSpec,
    GearStage,
    MotorSpec,
)
from conveyor_engineering.drivetrain.gearbox import design_gearbox
from conveyor_engineering.drivetrain.motor import select_motor
from conveyor_engineering.drivetrain.power_flow import build_power_flow
from conveyor_engineering.mechanical.pulley import (
    drive_pulley,
    pulley_mass_components,
)
from conveyor_engineering.core.materials import get_material
from conveyor_engineering.conveyor.startup import calculate_startup


def test_motor_current_does_not_reapply_efficiency():
    """I = P_input/(sqrt(3)*U*PF); P_input = P_shaft/eta_motor."""
    spec = MotorSpec(
        power_kw=0.60, efficiency=0.80, service_factor=1.01,
        power_factor=0.85, speed_rpm=1450,
    )
    result = select_motor(1000.0, spec, acceleration_torque_nm=0.0)
    expected_input_kw = 1.25
    expected_current = 1250.0 / (math.sqrt(3.0) * 400.0 * 0.85)
    assert result.input_power_kw == pytest.approx(expected_input_kw)
    assert result.current_a == pytest.approx(expected_current, rel=1e-12)
    # Old buggy formula would give 1250/(sqrt(3)*400*0.85*0.80).
    assert result.current_a < 1250.0 / (math.sqrt(3.0) * 400.0 * 0.85 * 0.80)


def test_single_phase_current_uses_single_phase_formula():
    spec = MotorSpec(
        power_kw=1.20, efficiency=0.80, service_factor=1.01,
        power_factor=0.85, supply_phases="single_phase", speed_rpm=1450,
    )
    result = select_motor(
        1000.0, spec, acceleration_torque_nm=0.0,
        voltage_v=230.0, supply_phases="single_phase",
    )
    expected = 1250.0 / (230.0 * 0.85)
    assert result.current_a == pytest.approx(expected, rel=1e-12)
    assert result.supply_phases == "single_phase"


def test_startup_known_mass_and_inertia():
    conveyor = SystemInput().conveyor.model_copy(
        update={"length_m": 10.0, "speed_m_s": 1.0, "start_time_s": 1.0}
    )
    result = calculate_startup(
        conveyor,
        belt_mass_per_m_kg=10.0,
        material_mass_per_m_kg=20.0,
        pulley_radius_m=0.5,
        pulley_inertia_kgm2=0.5,
        idler_mass_kg=0.0,
        idler_diameter_m=0.1,
        idler_count=0,
        gearbox_ratio=10.0,
        motor_speed_rpm=1450.0,
        start_time_s=1.0,
    )
    # m_eq = 300 kg; J_mass = 75 kg.m2; J_drive = 0.5 kg.m2.
    assert result.equivalent_mass_kg == pytest.approx(300.0)
    assert result.mass_inertia_kgm2 == pytest.approx(75.0)
    assert result.drive_inertia_kgm2 == pytest.approx(0.5)
    assert result.force_acceleration_n == pytest.approx(75.5 / 0.25)
    assert result.total_inertia_reflected_kgm2 == pytest.approx(75.5 / 100.0)
    omega_motor = 2.0 * math.pi * 1450.0 / 60.0
    assert result.torque_acceleration_motor_nm == pytest.approx(
        0.755 * omega_motor
    )


def test_startup_rejects_zero_time():
    conveyor = SystemInput().conveyor
    with pytest.raises(ValueError):
        calculate_startup(
            conveyor, 10.0, 20.0, 0.5, 0.5, 0.0, 0.1, 0, 10.0, 1450.0, 0.0
        )


def test_power_flow_coupling_output_balance():
    """With a matched ratio, coupling output torque must equal pulley torque."""
    ratio = 15.12
    pulley_rpm = 95.0
    motor_rpm = pulley_rpm * ratio
    radius = 0.20
    speed = 2.0 * math.pi * radius * pulley_rpm / 60.0
    force = 500.0
    power = force * speed
    eta_stage = 0.98
    eta_gearbox = eta_stage ** 2
    eta_coupling = 0.98
    omega_motor = 2.0 * math.pi * motor_rpm / 60.0
    input_torque = power / (omega_motor * eta_gearbox * eta_coupling)
    stages = [
        GearStage(teeth_pinion=20, teeth_gear=84, efficiency=eta_stage),
        GearStage(teeth_pinion=25, teeth_gear=90, module_mm=3.0,
                  efficiency=eta_stage),
    ]
    gearbox = design_gearbox(stages, input_torque, motor_rpm)
    motor = MotorSpec(speed_rpm=motor_rpm, power_kw=2.0, efficiency=0.9,
                      power_factor=0.85)
    flow = build_power_flow(motor, gearbox, force, speed, radius, eta_coupling)
    assert flow.coupling_output_torque_nm == pytest.approx(
        gearbox.output_torque_nm * eta_coupling
    )
    assert flow.torque_imbalance_nm == pytest.approx(0.0, abs=0.5)


def test_pulley_vector_load_and_mass_components():
    material = get_material("S355J2")
    tension = belt_tensions(1000.0, 120.0, 0.30)
    pulley = drive_pulley(
        0.30, 0.15, material, 5.0, tension, 1000.0, wrap_angle_deg=120.0
    )
    expected = math.sqrt(
        tension.t1_min_n ** 2 + tension.t2_min_n ** 2
        + 2.0 * tension.t1_min_n * tension.t2_min_n * math.cos(math.radians(60.0))
    )
    assert pulley.radial_load_n == pytest.approx(expected)
    assert pulley.radial_load_n < tension.t1_min_n + tension.t2_min_n

    components = pulley_mass_components(
        0.30, 0.15, material, 5.0, 6.0, 10.0, 0.08, 0.08
    )
    assert components.total_kg == pytest.approx(
        components.shell_kg + components.end_discs_kg
        + components.hub_kg + components.lagging_kg
    )
    assert components.inertia_kgm2 > 0
    solid_disc = math.pi / 4.0 * 0.30 ** 2 * 0.15 * material.density_kgm3
    assert components.total_kg < solid_disc


def test_engine_supply_phases_and_voltage_are_honoured():
    spec = SystemInput()
    spec.drive.supply_voltage_v = 230.0
    spec.drive.motor.supply_phases = "single_phase"
    result = analyze_system(spec)
    current = None
    for qty in result.sections["motor_selection"].quantities:
        if qty.name.startswith("Estimated line current"):
            current = qty.value
            break
    assert current is not None
    input_w = result.value("motor_selection", "Motor input power") * 1000.0
    # Default catalogue 0.55 kW motor has PF = 0.78.
    pf = 0.78
    assert current == pytest.approx(input_w / (230.0 * pf), rel=1e-9)


def test_engine_uses_startup_values_consistently():
    result = analyze_system(SystemInput())
    assert result.value(
        "conveyor_resistance", "Starting acceleration force"
    ) == pytest.approx(result.value("startup_dynamics", "Starting acceleration force"))
    assert result.value(
        "motor_selection", "Acceleration torque at motor"
    ) == pytest.approx(
        result.value("startup_dynamics", "Starting acceleration torque at motor")
    )
    assert result.value("startup_dynamics", "Equivalent belt/material mass") > 0
