import math

import pytest

from conveyor_engineering.core.units import (
    Quantity,
    UnitError,
    convert,
    format_value,
    require,
    to_si,
)


@pytest.mark.parametrize(
    "value, src, dst, expected",
    [
        (1000.0, "mm", "m", 1.0),
        (1.0, "km", "m", 1000.0),
        (1.0, "in", "m", 0.0254),
        (1.0, "kN", "N", 1000.0),
        (1.0, "MPa", "Pa", 1e6),
        (60.0, "rpm", "rad/s", 2 * math.pi),
        (1.0, "rpm", "Hz", 1 / 60),
        (1.0, "hp", "W", 745.6998716),
    ],
)
def test_convert_common_units(value, src, dst, expected):
    assert convert(value, src, dst) == pytest.approx(expected, rel=1e-12)


def test_temperature_conversion_is_affine():
    assert convert(0.0, "C", "F") == pytest.approx(32.0)
    assert convert(100.0, "C", "K") == pytest.approx(373.15)
    assert convert(32.0, "F", "C") == pytest.approx(0.0)


def test_incompatible_units_raise():
    with pytest.raises(UnitError):
        convert(1.0, "m", "N")


def test_unknown_unit_raises():
    with pytest.raises(UnitError):
        convert(1.0, "furlong", "m")


def test_to_si_and_require():
    assert to_si(25.0, "mm", "length") == 0.025
    assert require(25.0, "mm", "length", "width") == pytest.approx(0.025)
    with pytest.raises(ValueError):
        require(float("nan"), "m", "length", "width")


def test_quantity_conversion_and_arithmetic():
    q = Quantity(1000.0, "mm")
    assert q.to("m").value == pytest.approx(1.0)
    assert q.si() == pytest.approx(1.0)
    assert (q + Quantity(500.0, "mm")).si() == pytest.approx(1.5)
    with pytest.raises(UnitError):
        q + Quantity(1.0, "N")


def test_format_value():
    assert "m" in format_value(1.5, "m")
    assert format_value(0.0) == "0"