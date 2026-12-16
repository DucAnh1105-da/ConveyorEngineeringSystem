import math

import pytest

from conveyor_engineering.conveyor.belt_tension import belt_tensions
from conveyor_engineering.core.materials import get_material
from conveyor_engineering.drivetrain.gear import gear_geometry, gear_pair
from conveyor_engineering.mechanical.bearing import select_bearing
from conveyor_engineering.core.data_models import FrameSpec
from conveyor_engineering.mechanical.frame import design_frame
from conveyor_engineering.verification.deflection import (
    PointLoad,
    simply_supported_deflection,
)
from conveyor_engineering.verification.strength import von_mises


def test_belt_tension_closed_form():
    force = 1234.5
    tension = belt_tensions(force, 175.0, 0.35)
    ratio = math.exp(0.35 * math.radians(175.0))
    assert tension.t1_min_n == pytest.approx(force * ratio / (ratio - 1.0))
    assert tension.t2_min_n == pytest.approx(force / (ratio - 1.0))
    assert tension.t1_min_n - tension.t2_min_n == pytest.approx(force)


def test_bearing_l10_closed_form():
    result = select_bearing(2500.0, 500.0, 1200.0, designation="6310")
    # P = Fr + 1.5*Fa for Fa/Fr = 0.2 (deep groove, Y=1.5? use reported P)
    p = result.equivalent_dynamic_load_n
    expected_rev = (result.dynamic_capacity_n / p) ** 3 * 1e6
    assert result.l10_revolutions == pytest.approx(expected_rev, rel=1e-12)
    assert result.l10_hours == pytest.approx(
        expected_rev / (60 * 1200.0), rel=1e-12
    )


def test_frame_closed_form():
    result = design_frame(
        FrameSpec(span_m=4.0, section="HEA-160",
                  safety_factor=2.0, include_self_weight=False),
        800.0,
        get_material("S355J2"),
    )
    assert result.max_bending_moment_nm == pytest.approx(800.0 * 16.0 / 8.0)
    expected = 5.0 * 800.0 * 4.0 ** 4 / (
        384.0 * 210e9 * 5.80e-6
    )
    assert result.deflection_m == pytest.approx(expected, rel=1e-12)


def test_gear_force_closed_form():
    pinion = gear_geometry(25, 3.0, 20.0)
    gear = gear_geometry(75, 3.0, 20.0)
    result = gear_pair(
        pinion, gear, 200.0, 0.98, 0.040,
        get_material("S355J2"), get_material("S355J2"),
    )
    assert result.tangential_force_n == pytest.approx(2 * 200.0 / 0.075)
    assert result.output_torque_nm == pytest.approx(200.0 * 3.0 * 0.98)


def test_von_mises_closed_form():
    sigma_b, tau = 150e6, 60e6
    assert von_mises(sigma_b, tau) == pytest.approx(
        math.sqrt(sigma_b ** 2 + 3 * tau ** 2)
    )


def test_numeric_beam_matches_center_load_closed_form():
    result = simply_supported_deflection(
        2.5, [PointLoad(position_m=1.25, force_n=800.0)],
        ei_nm2=3.0e5,
    )
    expected = 800.0 * 2.5 ** 3 / (48.0 * 3.0e5)
    assert result.max_deflection_m == pytest.approx(expected, rel=1e-6)


def test_mecheng_independent_von_mises_cross_check():
    pytest.importorskip("mecheng")
    from conveyor_engineering.integrations.mecheng_adapter import (
        von_mises_cross_check,
    )

    sigma_b, tau = 180e6, 70e6
    independent = von_mises_cross_check(sigma_b, tau)
    assert independent == pytest.approx(von_mises(sigma_b, tau), rel=1e-9)