"""Optional adapter for the MIT-licensed MechEng library.

MechEng is used only as an independent cross-check of the von Mises
equivalent stress, and (in tests) for an independent cantilever deflection
check.  The adapter never modifies MechEng and never replaces the CES
calculation path; if MechEng is unavailable or throws, CES records a warning
and continues with its own engine.

MechEng is Copyright (c) 2025 ryandday and is distributed under the MIT
License; see the MechEng repository for the full text.
"""

from __future__ import annotations

from typing import Optional

__all__ = ["MechEngUnavailable", "is_available", "von_mises_cross_check"]


class MechEngUnavailable(RuntimeError):
    """MechEng is not installed or could not be used for a cross-check."""


def _imports():
    try:
        from mecheng.stress import StressAnalyzer, StressState
    except Exception as exc:  # pragma: no cover - environment dependent
        raise MechEngUnavailable(f"MechEng could not be imported: {exc}") from exc
    return StressAnalyzer, StressState


def is_available() -> bool:
    try:
        _imports()
        return True
    except MechEngUnavailable:
        return False


def von_mises_cross_check(sigma_b: float, tau: float) -> float:
    """Recompute von Mises stress with MechEng's StressAnalyzer.

    The input stress state is plane stress: sigma_x = bending stress,
    tau_xy = shear stress, all other components zero.
    """
    StressAnalyzer, StressState = _imports()
    state = StressState(sigma_x=sigma_b, sigma_y=0.0, tau_xy=tau)
    return float(StressAnalyzer(state).von_mises_stress())