"""Matplotlib charts for the GUI, PDF and Excel reports.

Charts are generated from the same :class:`SystemAnalysis` objects as the
tables, so they cannot drift from the reported numbers.  Non-finite values
are omitted from plots rather than drawn as infinity.
"""

from __future__ import annotations

import math
from typing import Dict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from ..core.results import SystemAnalysis

__all__ = ["make_charts"]


def _finite(value: float) -> float | None:
    return value if math.isfinite(value) else None


def _safe(analysis: SystemAnalysis, section: str, quantity: str,
          default: float = 0.0) -> float:
    value = analysis.value(section, quantity, default)
    return _finite(value) if _finite(value) is not None else 0.0


def make_charts(analysis: SystemAnalysis) -> Dict[str, Figure]:
    """Return resistance/tension, power-flow and safety-factor figures."""
    charts: Dict[str, Figure] = {}

    # 1. Resistance components and belt tensions.
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.0, 3.4))
    labels = ["F_H main", "F_N incline", "F_A start", "F_S secondary"]
    values = [
        _safe(analysis, "conveyor_resistance", "Main friction force"),
        _safe(analysis, "conveyor_resistance", "Incline force"),
        _safe(analysis, "conveyor_resistance", "Starting acceleration force"),
        _safe(analysis, "conveyor_resistance", "Secondary resistance"),
    ]
    ax1.bar(labels, values, color=["#2E75B6", "#548235", "#BF8F00", "#7030A0"])
    ax1.set_ylabel("Force (N)")
    ax1.set_title("Resistance components")
    ax1.tick_params(axis="x", rotation=20)
    ax1.grid(axis="y", alpha=0.3)

    ax2.bar(["T1 min", "T2 min"], [
        _safe(analysis, "conveyor_tension", "Minimum tight-side tension"),
        _safe(analysis, "conveyor_tension", "Minimum slack-side tension"),
    ], color=["#C55A11", "#1F4E78"])
    ax2.set_ylabel("Tension (N)")
    ax2.set_title("Drive-pulley tensions")
    ax2.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    charts["resistance_tension"] = fig

    # 2. Power flow.
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    labels = ["Motor shaft", "Gearbox output", "Pulley", "Losses"]
    values = [
        _safe(analysis, "power_flow", "Motor shaft power") * 1000.0,
        _safe(analysis, "power_flow", "Gearbox output power") * 1000.0,
        _safe(analysis, "power_flow", "Pulley power") * 1000.0,
        _safe(analysis, "power_flow", "Total losses") * 1000.0,
    ]
    ax.bar(labels, values, color=["#1F4E78", "#548235", "#BF8F00", "#C00000"])
    ax.set_ylabel("Power (W)")
    ax.set_title("Power flow")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    charts["power_flow"] = fig

    # 3. Safety factors against targets.
    checks = [
        ("Shaft static", _safe(analysis, "shaft_design", "Static safety factor"), 1.0),
        ("Shaft fatigue", _safe(analysis, "shaft_design", "Fatigue safety factor"), 1.0),
        ("Frame", _safe(analysis, "frame_design", "Safety factor"), 2.0),
        ("Bearing 1", _safe(analysis, "bearing_design", "Bearing 1 static safety factor"), 2.0),
        ("Bearing 2", _safe(analysis, "bearing_design", "Bearing 2 static safety factor"), 2.0),
        ("Gear 1 bending", _safe(analysis, "gear_design",
                                 "Stage 1 bending safety factor (pinion)"), 1.5),
        ("Gear 1 contact", _safe(analysis, "gear_design",
                                 "Stage 1 contact safety factor"), 1.2),
        ("Coupling", _safe(analysis, "coupling", "Coupling safety factor"), 1.5),
    ]
    checks = [(name, value, target) for name, value, target in checks
              if value > 0]
    if checks:
        names = [c[0] for c in checks]
        values = [c[1] for c in checks]
        targets = [c[2] for c in checks]
        colors = ["#C00000" if v < t else "#548235" for v, t in zip(values, targets)]
        fig, ax = plt.subplots(figsize=(8.0, 3.8))
        ax.barh(names, values, color=colors)
        ax.axvline(1.0, color="black", linestyle="--", linewidth=1)
        ax.set_xlabel("Safety factor")
        ax.set_title("Design safety factors (green >= target, red < target)")
        ax.grid(axis="x", alpha=0.3)
        fig.tight_layout()
        charts["safety_factors"] = fig
    else:
        fig, ax = plt.subplots(figsize=(8.0, 3.0))
        ax.text(0.5, 0.5, "No finite safety factors available",
                ha="center", va="center")
        ax.set_axis_off()
        charts["safety_factors"] = fig

    return charts