import math

import pytest

from conveyor_engineering.core.data_models import ConveyorSpec
from conveyor_engineering.conveyor.belt_tension import belt_tensions
from conveyor_engineering.conveyor.capacity import (
    calculate_capacity,
    required_cross_section,
    required_width,
)
from conveyor_engineering.conveyor.geometry import (
    build_geometry,
    effective_trough_angle,
    material_mass_per_metre,
    trough_cross_section,
)
from conveyor_engineering.conveyor.resistance import calculate_resistance


def spec(**kwargs):
    base = dict(
        length_m=12.0,
        belt_width_m=1.0,
        speed_m_s=1.5,
        throughput_t_h=200.0,
        bulk_density_kgm3=1600.0,
        fill_factor=0.90,
        troughing_angle_deg=20.0,
        surcharge_angle_deg=0.0,
        friction_factor=0.03,
        secondary_friction_factor=0.02,
    )
    base.update(kwargs)
    return ConveyorSpec(**base)


def test_trough_formula_is_matches_closed_form():
    area = trough_cross_section(1.0, 20.0, 0.0)
    tan_a = math.tan(math.radians(20.0))
    expected = 0.5 * 1.0 ** 2 * tan_a * (1 - tan_a ** 3 / 3)
    assert area == pytest.approx(expected, rel=1e-14)


def test_surcharge_reduces_effective_angle_and_area():
    assert effective_trough_angle(25.0, 10.0) == pytest.approx(15.0)
    assert trough_cross_section(1.0, 25.0, 10.0) < trough_cross_section(1.0, 25.0, 0.0)


def test_surcharge_equal_to_troughing_gives_zero_area():
    assert trough_cross_section(1.0, 20.0, 20.0) == 0.0


def test_mass_per_metre_formulas():
    assert material_mass_per_metre(200.0, 1.5) == pytest.approx(200 / 3.6 / 1.5)
    assert build_geometry(spec()).belt_mass_per_m_kg == pytest.approx(
        1.0 * 0.008 * 1100.0
    )


def test_capacity_matches_definition():
    geometry = build_geometry(spec())
    result = calculate_capacity(spec(), geometry)
    expected = (3600 * geometry.cross_section_m2 * 1.5 * 1600.0 * 0.90 / 1000.0)
    assert result.capacity_t_h == pytest.approx(expected, rel=1e-12)
    assert result.utilisation == pytest.approx(200.0 / expected, rel=1e-12)


def test_required_width_inverts_capacity():
    area = required_cross_section(200.0, 1.5, 1600.0, 0.90)
    width = required_width(area, 20.0, 0.0)
    recovered = trough_cross_section(width, 20.0, 0.0)
    assert recovered == pytest.approx(area, rel=1e-10)


def test_resistance_horizontal_hand_calculation():
    result = calculate_resistance(spec(length_m=12.0, incline_height_m=0.0))
    belt_mass = 8.8
    material_mass = 200 / 3.6 / 1.5
    expected_main = 0.03 * (belt_mass + material_mass) * 9.80665 * 12.0
    expected_secondary = 0.02 * (belt_mass + material_mass) * 9.80665 * 12.0
    assert result.f_main_n == pytest.approx(expected_main, rel=1e-12)
    assert result.f_secondary_n == pytest.approx(expected_secondary, rel=1e-12)
    assert result.f_incline_n == 0.0
    assert result.f_running_n == pytest.approx(
        expected_main + expected_secondary, rel=1e-12
    )


def test_resistance_incline_equals_material_weight_times_lift():
    result = calculate_resistance(spec(incline_height_m=1.5))
    material_mass = 200 / 3.6 / 1.5
    assert result.f_incline_n == pytest.approx(material_mass * 9.80665 * 1.5)
    assert result.incline_angle_deg == pytest.approx(
        math.degrees(math.atan2(1.5, 12.0))
    )


def test_belt_tension_difference_and_ratio():
    tension = belt_tensions(1000.0, 180.0, 0.30)
    assert tension.t1_min_n - tension.t2_min_n == pytest.approx(1000.0)
    assert tension.tension_ratio == pytest.approx(math.exp(0.30 * math.pi))
    assert tension.t1_min_n > tension.t2_min_n > 0


def test_belt_tension_zero_resistance():
    tension = belt_tensions(0.0, 180.0, 0.30)
    assert tension.t1_min_n == 0.0
    assert tension.t2_min_n == 0.0


def test_capacity_warning_below_required():
    result = calculate_capacity(spec(throughput_t_h=5000.0))
    assert result.status == "warning"
    assert result.capacity_t_h < 5000.0