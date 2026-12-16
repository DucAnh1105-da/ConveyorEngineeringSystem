"""Simple deterministic design search (grid over belt width and speed).

This is a screening optimizer: it evaluates a small Cartesian product with
the full engine and returns the feasible candidate with the lowest belt mass.
It does not model gearbox/shaft mass or cost, so it is not a replacement for
a multi-objective optimization study.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence

from ..core.data_models import SystemInput
from ..engine import analyze_system
from .sizing import OptimizationCandidate, optimize_belt_width


@dataclass
class DesignSearchResult:
    best: Optional[OptimizationCandidate]
    candidates: List[OptimizationCandidate]


def search_design(
    spec: SystemInput,
    widths_m: Sequence[float] = (0.40, 0.50, 0.60, 0.80, 1.00, 1.20, 1.60),
    speeds_m_s: Sequence[float] = (1.0, 1.5, 2.0),
) -> DesignSearchResult:
    """Grid search over belt width and speed, keeping feasible candidates."""
    candidates: List[OptimizationCandidate] = []
    best = None
    for width in widths_m:
        for speed in speeds_m_s:
            conveyor = spec.conveyor.model_copy(
                update={"belt_width_m": float(width), "speed_m_s": float(speed)}
            )
            trial = spec.model_copy(update={"conveyor": conveyor})
            analysis = analyze_system(trial)
            utilisation = analysis.value("conveyor_capacity",
                                         "Capacity utilisation", 0.0)
            feasible = analysis.ok() and utilisation <= 1.0
            candidate = OptimizationCandidate(
                belt_width_m=float(width),
                analysis=analysis,
                capacity_utilisation=utilisation,
                belt_mass_kg=_mass(analysis, trial),
                feasible=feasible,
            )
            candidates.append(candidate)
            if feasible:
                if best is None or candidate.belt_mass_kg < best.belt_mass_kg:
                    best = candidate
    return DesignSearchResult(best=best, candidates=candidates)


def _mass(analysis, spec: SystemInput) -> float:
    geometry = analysis.section("conveyor_capacity")
    if geometry is None:
        return 0.0
    mass_per_m = geometry.inputs.get("geometry", {}).get("belt_mass_per_m_kg", 0.0)
    return mass_per_m * spec.conveyor.length_m


def search_design_with_speeds(
    spec: SystemInput,
    widths_m: Iterable[float] = (0.40, 0.50, 0.60, 0.80, 1.00, 1.20, 1.60),
    speeds_m_s: Iterable[float] = (1.0, 1.5, 2.0),
) -> DesignSearchResult:
    """Backward-compatible alias used by examples/UI."""
    return search_design(spec, widths_m, speeds_m_s)