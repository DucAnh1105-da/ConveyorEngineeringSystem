from conveyor_engineering import SystemInput
from conveyor_engineering.optimization.design_search import search_design
from conveyor_engineering.optimization.sizing import optimize_belt_width


def test_optimize_belt_width_finds_feasible_candidate():
    best, candidates = optimize_belt_width(SystemInput())
    assert len(candidates) >= 5
    assert best is not None
    assert best.feasible
    assert best.capacity_utilisation <= 1.0


def test_design_search_grid():
    result = search_design(
        SystemInput(),
        widths_m=(0.50, 0.80, 1.00),
        speeds_m_s=(1.5, 2.0),
    )
    assert len(result.candidates) == 6
    if result.best is not None:
        assert result.best.feasible
        assert result.best.capacity_utilisation <= 1.0