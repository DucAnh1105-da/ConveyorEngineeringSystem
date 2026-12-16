import math

import pytest

pytest.importorskip(
    "hypothesis",
    reason="Hypothesis native extension is blocked by Windows Application Control policy in this environment",
)
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from conveyor_engineering.conveyor.capacity import (
    capacity_t_per_h,
    required_cross_section,
    required_width,
)
from conveyor_engineering.conveyor.geometry import trough_cross_section


@settings(max_examples=100, deadline=None)
@given(
    throughput=st.floats(min_value=1, max_value=20000),
    speed=st.floats(min_value=0.1, max_value=8),
    density=st.floats(min_value=100, max_value=3000),
    fill=st.floats(min_value=0.1, max_value=1.0),
)
def test_required_cross_section_positive(throughput, speed, density, fill):
    area = required_cross_section(throughput, speed, density, fill)
    assert area > 0
    assert math.isfinite(area)


@settings(max_examples=100, deadline=None)
@given(
    troughing=st.floats(min_value=5, max_value=40),
    surcharge=st.floats(min_value=0, max_value=25),
    width=st.floats(min_value=0.3, max_value=3.0),
)
def test_width_inversion_round_trip(troughing, surcharge, width):
    assume(troughing > surcharge)
    area = trough_cross_section(width, troughing, surcharge)
    recovered = required_width(area, troughing, surcharge)
    assert trough_cross_section(recovered, troughing, surcharge) == pytest.approx(area, rel=1e-8, abs=1e-12)


@settings(max_examples=50, deadline=None)
@given(
    area=st.floats(min_value=1e-5, max_value=5.0),
    speed=st.floats(min_value=0.1, max_value=10),
)
def test_capacity_linear_in_speed(area, speed):
    base = capacity_t_per_h(area, 1.0, 1200.0, 0.9)
    scaled = capacity_t_per_h(area, speed, 1200.0, 0.9)
    assert scaled == pytest.approx(base * speed, rel=1e-12)


@settings(max_examples=50, deadline=None)
@given(
    troughing=st.floats(min_value=1, max_value=44),
    surcharge=st.floats(min_value=0, max_value=29),
)
def test_capacity_never_negative(troughing, surcharge):
    assume(troughing > surcharge)
    area = trough_cross_section(1.0, troughing, surcharge)
    assert area >= 0
    assert capacity_t_per_h(area, 1.0, 1000.0, 1.0) >= 0