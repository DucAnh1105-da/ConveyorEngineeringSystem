"""Tests for importing operating data from an already-designed gearbox."""

import math

import pytest
from pydantic import ValidationError

from conveyor_engineering.core.data_models import DriveSpec, GearboxSpec, MotorSpec
from conveyor_engineering.drivetrain.gearbox import use_existing_gearbox


def test_existing_gearbox_uses_speed_ratio_and_overall_efficiency():
    result = use_existing_gearbox(
        input_torque_nm=20.0,
        input_speed_rpm=1450.0,
        output_speed_rpm=48.3333333333,
        efficiency=0.90,
        target_ratio=30.0,
    )
    assert result.total_ratio == pytest.approx(30.0, rel=1e-8)
    assert result.output_speed_rpm == pytest.approx(48.3333333333)
    assert result.output_power_w == pytest.approx(result.input_power_w * 0.90)
    assert result.output_torque_nm == pytest.approx(
        20.0 * 30.0 * 0.90, rel=1e-8
    )
    assert result.stages == []


def test_existing_gearbox_rejects_nonphysical_efficiency():
    with pytest.raises(ValueError):
        use_existing_gearbox(20.0, 1450.0, 50.0, 1.1)


def test_existing_mode_requires_output_speed():
    with pytest.raises(ValidationError):
        GearboxSpec(calculation_mode="existing")


def test_existing_mode_requires_motor_and_gearbox_input_speed_match():
    with pytest.raises(ValidationError):
        DriveSpec(
            motor=MotorSpec(speed_rpm=1450.0),
            gearbox=GearboxSpec(
                calculation_mode="existing",
                input_speed_rpm=1400.0,
                existing_output_speed_rpm=50.0,
            ),
        )
    drive = DriveSpec(
        motor=MotorSpec(speed_rpm=1450.0),
        gearbox=GearboxSpec(
            calculation_mode="existing",
            input_speed_rpm=1450.0,
            existing_output_speed_rpm=50.0,
        ),
    )
    assert drive.gearbox.ratio == pytest.approx(29.0)
