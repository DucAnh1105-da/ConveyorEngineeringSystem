"""Beam reactions, bending moments and deflections.

Point loads on a simply supported beam are handled by superposition.  The
deflection is obtained by integrating the bending-moment diagram twice and
removing the rigid-body line needed to satisfy both support conditions.  This
is a general numerical check and is used by the shaft and frame calculations.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence, Tuple

import numpy as np

__all__ = [
    "PointLoad",
    "BeamDeflectionResult",
    "simply_supported_reactions",
    "bending_moment_diagram",
    "simply_supported_deflection",
    "cantilever_tip_deflection",
    "udl_max_deflection",
]


@dataclass(frozen=True)
class PointLoad:
    position_m: float
    force_n: float
    label: str = ""


@dataclass
class BeamDeflectionResult:
    reactions_n: Tuple[float, float]
    max_bending_moment_nm: float
    max_shear_n: float
    max_deflection_m: float
    deflection_position_m: float
    max_slope_rad: float

    def to_dict(self) -> dict:
        return {
            "reaction_left_n": self.reactions_n[0],
            "reaction_right_n": self.reactions_n[1],
            "max_bending_moment_nm": self.max_bending_moment_nm,
            "max_shear_n": self.max_shear_n,
            "max_deflection_m": self.max_deflection_m,
            "deflection_position_m": self.deflection_position_m,
            "max_slope_rad": self.max_slope_rad,
        }


def _cumtrapz(y: np.ndarray, x: np.ndarray) -> np.ndarray:
    if len(x) < 2:
        return np.zeros_like(y)
    return np.concatenate(([0.0], np.cumsum((y[1:] + y[:-1]) / 2.0 * np.diff(x))))


def simply_supported_reactions(length_m: float,
                              loads: Sequence[PointLoad]) -> Tuple[float, float]:
    if length_m <= 0:
        raise ValueError("Beam length must be > 0")
    ra = sum(p.force_n * (length_m - p.position_m) / length_m for p in loads)
    rb = sum(p.force_n * p.position_m / length_m for p in loads)
    return ra, rb


def bending_moment_diagram(length_m: float, loads: Sequence[PointLoad],
                          n_points: int = 2000) -> Tuple[np.ndarray, np.ndarray]:
    if length_m <= 0:
        raise ValueError("Beam length must be > 0")
    x = np.linspace(0.0, length_m, n_points)
    moment = np.zeros_like(x)
    for load in loads:
        if not (0.0 <= load.position_m <= length_m):
            raise ValueError("Load position outside beam")
        ra, _ = simply_supported_reactions(length_m, [load])
        moment += ra * x - load.force_n * np.maximum(x - load.position_m, 0.0)
    return x, moment


def simply_supported_deflection(length_m: float, loads: Sequence[PointLoad],
                               ei_nm2: float, n_points: int = 4000
                               ) -> BeamDeflectionResult:
    if length_m <= 0:
        raise ValueError("Beam length must be > 0")
    if ei_nm2 <= 0:
        raise ValueError("EI must be > 0")
    x, moment = bending_moment_diagram(length_m, loads, n_points)
    ra, rb = simply_supported_reactions(length_m, loads)
    curvature = moment / ei_nm2
    slope = _cumtrapz(curvature, x)
    deflection = _cumtrapz(slope, x)
    # Enforce zero deflection at the right support by removing the linear
    # term that the double integration produces.
    deflection = deflection - deflection[-1] * x / length_m
    idx = int(np.argmax(np.abs(deflection)))
    max_deflection = abs(float(deflection[idx]))
    return BeamDeflectionResult(
        reactions_n=(ra, rb),
        max_bending_moment_nm=float(np.max(np.abs(moment))),
        max_shear_n=max(abs(ra), abs(rb)),
        max_deflection_m=max_deflection,
        deflection_position_m=float(x[idx]),
        max_slope_rad=float(np.max(np.abs(slope))),
    )


def cantilever_tip_deflection(length_m: float, load_n: float,
                             position_m: float, ei_nm2: float) -> float:
    """Tip deflection of a cantilever with an end or intermediate point load."""
    if length_m <= 0 or ei_nm2 <= 0:
        raise ValueError("Length and EI must be > 0")
    if not (0 <= position_m <= length_m):
        raise ValueError("Load position outside cantilever")
    # Deflection at the free end due to a load at a (superposition of the
    # deflection at a and the cantilever rotation at a).
    return load_n * position_m ** 2 * (3.0 * length_m - position_m) / (3.0 * ei_nm2)


def udl_max_deflection(length_m: float, udl_n_per_m: float, ei_nm2: float) -> float:
    """Max midspan deflection of a simply supported beam under UDL."""
    if length_m <= 0 or ei_nm2 <= 0:
        raise ValueError("Length and EI must be > 0")
    return 5.0 * udl_n_per_m * length_m ** 4 / (384.0 * ei_nm2)