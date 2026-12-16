import pytest
from pydantic import ValidationError

from conveyor_engineering import SystemInput, analyze_system
from conveyor_engineering.core.data_models import (
    ConveyorSpec,
    FrameSpec,
    GearStage,
    GearboxSpec,
    RadialLoad,
    ShaftSpec,
)


def test_default_analysis_is_consistent():
    result = analyze_system(SystemInput())
    assert result.ok()
    required_sections = {
        "specification", "conveyor_capacity", "conveyor_resistance",
        "conveyor_tension", "belt_selection", "power_requirement",
        "motor_selection", "gearbox_design", "gear_design", "power_flow",
        "coupling", "shaft_design", "bearing_design", "pulley_design",
        "roller_design", "frame_design", "verification",
    }
    assert required_sections <= set(result.sections)

    p_out = result.value("power_flow", "Gearbox output power")
    p_pulley = result.value("power_flow", "Pulley power")
    assert p_out == pytest.approx(p_pulley, rel=0.02)

    ratio = result.value("gearbox_design", "Total ratio")
    target = result.value("gearbox_design", "Target ratio")
    assert abs(ratio / target - 1.0) < 0.02

    imbalance = abs(result.value("power_flow", "Torque imbalance"))
    required = result.value("power_flow", "Pulley required torque")
    assert imbalance < 0.01 * required

    motor_power = result.value("motor_selection", "Selected motor power") * 1000.0
    required_rated = (result.value(
        "motor_selection", "Required rated power (with service factor)"
    )) * 1000.0
    assert motor_power >= required_rated

    assert result.value("shaft_design", "Static safety factor") >= 1.0
    assert result.value("shaft_design", "Fatigue safety factor") >= 1.0
    assert result.value("conveyor_capacity", "Capacity utilisation") <= 1.0


def test_throughput_change_updates_dependent_results():
    base = analyze_system(SystemInput())
    heavy = analyze_system(SystemInput(conveyor=ConveyorSpec(throughput_t_h=400.0)))
    assert heavy.value("conveyor_capacity", "Capacity utilisation") > (
        base.value("conveyor_capacity", "Capacity utilisation")
    )
    assert heavy.value("power_requirement", "Motor shaft power") > (
        base.value("power_requirement", "Motor shaft power")
    )
    assert heavy.value("conveyor_resistance", "Running resistance") > (
        base.value("conveyor_resistance", "Running resistance")
    )


def test_custom_shaft_loads_and_frame_span():
    spec = SystemInput(
        conveyor=ConveyorSpec(length_m=20.0, throughput_t_h=300.0),
        shaft=ShaftSpec(
            bearing_positions_m=[0.0, 1.5],
            radial_loads=[RadialLoad(position_m=1.2, force_n=900.0,
                                     label="pulley")],
        ),
        frame=FrameSpec(span_m=8.0, section="HEA-200"),
    )
    result = analyze_system(spec)
    assert "shaft_design" in result.sections
    assert result.value("shaft_design", "Maximum bending moment") > 0
    assert result.value("frame_design", "Span") == 8.0


def test_invalid_inputs_are_rejected():
    with pytest.raises(ValidationError):
        SystemInput(conveyor=ConveyorSpec(length_m=-1.0))
    with pytest.raises(ValidationError):
        SystemInput(conveyor=ConveyorSpec(speed_m_s=0.0))
    with pytest.raises(ValidationError):
        SystemInput(conveyor=ConveyorSpec(fill_factor=1.5))
    with pytest.raises(ValidationError):
        SystemInput(drive={"gearbox": {"stages": [
            {"teeth_pinion": 20, "teeth_gear": 80},
            {"teeth_pinion": 20, "teeth_gear": 80},
            {"teeth_pinion": 20, "teeth_gear": 80},
        ]}})


def test_empty_shaft_loads_are_synthesized_at_pulley_position():
    spec = SystemInput(
        shaft=ShaftSpec(
            bearing_positions_m=[0.0, 2.0],
            pulley_position_m=1.5,
        )
    )
    result = analyze_system(spec)
    assert "shaft_design" in result.sections
    assert result.value("shaft_design", "Shaft diameter") > 0