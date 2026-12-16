from conveyor_engineering import SystemInput, analyze_system
from conveyor_engineering.optimization.sizing import optimize_belt_width
from conveyor_engineering.reporting import make_charts
from conveyor_engineering.specification.conveyor_input import (
    build_conveyor_input,
    conveyor_from_dict,
)
from conveyor_engineering.verification.safety_factor import (
    check_safety_factor,
    summarise_checks,
)


def test_build_and_validate_conveyor_input():
    spec = build_conveyor_input(length_m=15.0, throughput_t_h=120.0)
    assert spec.length_m == 15.0
    assert conveyor_from_dict(spec.model_dump()) == spec


def test_unknown_conveyor_field_is_rejected():
    try:
        build_conveyor_input(not_a_field=1.0)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_safety_factor_classification():
    assert check_safety_factor("x", 2.5, 2.0)["status"] == "pass"
    assert check_safety_factor("x", 1.5, 2.0)["status"] == "fail"
    assert check_safety_factor("x", float("inf"), 2.0)["status"] == "fail"
    assert check_safety_factor("x", None, 2.0)["status"] == "unknown"
    summary = summarise_checks([
        check_safety_factor("a", 3.0, 2.0),
        check_safety_factor("b", 1.0, 2.0),
    ])
    assert summary["pass"] == 1 and summary["fail"] == 1 and summary["ok"] is False


def test_charts_are_generated():
    charts = make_charts(analyze_system(SystemInput()))
    assert {"resistance_tension", "power_flow", "safety_factors"} <= set(charts)
    for figure in charts.values():
        figure.clf()
