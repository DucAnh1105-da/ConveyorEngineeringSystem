import math

import pytest

from conveyor_engineering.core.data_models import (
    FrameSpec,
    RadialLoad,
    ShaftSpec,
)
from conveyor_engineering.core.materials import get_material
from conveyor_engineering.mechanical.bearing import select_bearing
from conveyor_engineering.mechanical.frame import design_frame
from conveyor_engineering.mechanical.pulley import drive_pulley
from conveyor_engineering.mechanical.roller import idler_roller
from conveyor_engineering.mechanical.shaft import design_shaft
from conveyor_engineering.verification.deflection import (
    cantilever_tip_deflection,
    simply_supported_deflection,
    udl_max_deflection,
)


def test_simply_supported_center_load_matches_analytic():
    result = simply_supported_deflection(
        2.0, [RadialLoad(position_m=1.0, force_n=1000.0)], ei_nm2=1.0e4
    )
    expected = 1000.0 * 2.0 ** 3 / (48.0 * 1.0e4)
    assert result.max_deflection_m == pytest.approx(expected, rel=1e-6)
    assert result.reactions_n == (500.0, 500.0)
    assert result.max_bending_moment_nm == pytest.approx(500.0, rel=1e-3)


def test_simply_supported_two_loads_moment():
    loads = [RadialLoad(position_m=0.5, force_n=200.0),
             RadialLoad(position_m=1.5, force_n=200.0)]
    result = simply_supported_deflection(2.0, loads, ei_nm2=5.0e4)
    # Symmetric loads: R_A = R_B = 200 N; maximum moment is 100 N.m.
    assert result.max_bending_moment_nm == pytest.approx(100.0, rel=1e-9)
    assert result.reactions_n == (200.0, 200.0)


def test_udl_deflection_matches_analytic():
    assert udl_max_deflection(3.0, 500.0, 2.0e5) == pytest.approx(
        5.0 * 500.0 * 3.0 ** 4 / (384.0 * 2.0e5), rel=1e-14
    )


def test_cantilever_tip_deflection_matches_analytic():
    # P at midspan of a 2 m cantilever: tip deflection = P a^2 (3L-a)/(3EI)
    assert cantilever_tip_deflection(2.0, 500.0, 1.0, 1.0e5) == pytest.approx(
        500.0 * 1.0 ** 2 * (3 * 2.0 - 1.0) / (3.0 * 1.0e5), rel=1e-14
    )


def test_shaft_max_moment_and_reactions():
    spec = ShaftSpec(
        bearing_positions_m=[0.0, 2.0],
        radial_loads=[RadialLoad(position_m=1.0, force_n=1000.0, label="mid")],
        material="S355J2",
    )
    result = design_shaft(spec, torque_nm=50.0,
                          loads=[RadialLoad(position_m=1.0, force_n=1000.0)])
    assert result.reactions_n == (500.0, 500.0)
    assert result.max_bending_moment_nm == pytest.approx(500.0, rel=1e-3)
    assert result.diameter_m > 0
    assert result.safety_factor_static > 1.0
    assert result.deflection_m > 0


def test_shaft_rejects_out_of_span_load():
    spec = ShaftSpec(bearing_positions_m=[0.0, 1.0])
    with pytest.raises(ValueError):
        design_shaft(spec, 10.0, [RadialLoad(position_m=2.0, force_n=100.0)])


def test_bearing_l10_matches_formula():
    result = select_bearing(1000.0, 0.0, 1000.0, designation="6205")
    expected_rev = (14000.0 / 1000.0) ** 3 * 1e6
    assert result.l10_revolutions == pytest.approx(expected_rev, rel=1e-12)
    assert result.l10_hours == pytest.approx(expected_rev / (60 * 1000), rel=1e-12)
    assert result.static_safety_factor == pytest.approx(13500.0 / 1000.0, rel=1e-12)
    assert result.designation == "6205"


def test_bearing_selection_scales_with_load():
    small = select_bearing(500.0, 0.0, 500.0, designation="6205")
    large = select_bearing(20000.0, 0.0, 500.0, designation="6205")
    assert large.static_safety_factor < small.static_safety_factor


def test_frame_udl_moment_and_deflection():
    spec = FrameSpec(span_m=6.0, section="HEA-200", include_self_weight=False)
    result = design_frame(spec, 1000.0, get_material("S355J2"))
    assert result.max_bending_moment_nm == pytest.approx(1000.0 * 36.0 / 8.0)
    expected_deflection = 5.0 * 1000.0 * 6.0 ** 4 / (
        384.0 * 210e9 * 1.18e-5
    )
    assert result.deflection_m == pytest.approx(expected_deflection, rel=1e-12)
    assert result.safety_factor > 1.0


def test_idler_roller_load_and_count():
    result = idler_roller(0.12, 0.02, 1.5, 1000.0, get_material("S235JR"), 12.0)
    assert result.load_per_roll_n == pytest.approx(1500.0)
    assert result.number_of_rollers == 8
    assert result.safety_factor > 1.0


def test_drive_pulley_radial_load_is_sum_of_tensions():
    from conveyor_engineering.conveyor.belt_tension import belt_tensions

    tension = belt_tensions(500.0, 180.0, 0.3)
    pulley = drive_pulley(0.3, 0.15, get_material("S355J2"), 5.0, tension, 500.0)
    assert pulley.radial_load_n == pytest.approx(tension.t1_min_n + tension.t2_min_n)
    assert pulley.torque_n_m == pytest.approx(500.0 * 0.15)
    assert pulley.mass_kg > 0