"""Deterministic sizing helpers for belt width and idler spacing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from ..core.data_models import SystemInput
from ..core.results import SystemAnalysis
from ..engine import analyze_system

__all__ = ["OptimizationCandidate", "optimize_belt_width",
           "recommended_belt_width"]


@dataclass
class OptimizationCandidate:
    belt_width_m: float
    analysis: SystemAnalysis
    capacity_utilisation: float
    belt_mass_kg: float
    feasible: bool

    def to_dict(self) -> dict:
        return {
            "belt_width_m": self.belt_width_m,
            "capacity_utilisation": self.capacity_utilisation,
            "belt_mass_kg": self.belt_mass_kg,
            "feasible": self.feasible,
            "ok": self.analysis.ok(),
        }


def _belt_mass(analysis: SystemAnalysis, spec: SystemInput) -> float:
    geometry = analysis.section("conveyor_capacity")
    if geometry is None:
        return 0.0
    mass_per_m = geometry.inputs.get("geometry", {}).get("belt_mass_per_m_kg", 0.0)
    return mass_per_m * spec.conveyor.length_m


def optimize_belt_width(
    spec: SystemInput,
    widths_m: Optional[List[float]] = None,
) -> tuple[Optional[OptimizationCandidate], List[OptimizationCandidate]]:
    """Choose the narrowest belt that meets capacity with no errors.

    The objective is belt mass, not gearbox mass: a wider belt also increases
    load, so this is a screening search, not a full multi-objective optimum.
    """
    widths = widths_m or [0.40, 0.50, 0.60, 0.80, 1.00, 1.20, 1.60, 2.00]
    candidates: List[OptimizationCandidate] = []
    for width in widths:
        conveyor = spec.conveyor.model_copy(update={"belt_width_m": float(width)})
        trial = spec.model_copy(update={"conveyor": conveyor})
        analysis = analyze_system(trial)
        utilisation = analysis.value("conveyor_capacity", "Capacity utilisation", 0.0)
        feasible = analysis.ok() and utilisation <= 1.0
        candidates.append(OptimizationCandidate(
            belt_width_m=float(width),
            analysis=analysis,
            capacity_utilisation=utilisation,
            belt_mass_kg=_belt_mass(analysis, trial),
            feasible=feasible,
        ))
    feasible = [c for c in candidates if c.feasible]
    best = min(feasible, key=lambda c: c.belt_mass_kg) if feasible else None
    return best, candidates


def recommended_belt_width(spec: SystemInput,
                           widths_m: Optional[List[float]] = None) -> Optional[float]:
    best, _ = optimize_belt_width(spec, widths_m)
    return None if best is None else best.belt_width_m