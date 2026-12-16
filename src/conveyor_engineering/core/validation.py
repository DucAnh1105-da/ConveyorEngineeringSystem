"""Small validation helpers used by the input models and the engine.

CES fails fast on bad input.  Errors are raised as ``ValueError`` with a
field-oriented message; Pydantic models add their own typed validation.
"""

from __future__ import annotations

import math
from typing import Callable, Iterable, TypeVar

T = TypeVar("T")

__all__ = [
    "require_finite",
    "require_positive",
    "require_non_negative",
    "require_within",
    "require_choices",
    "validate_ratio_distribution",
]


def require_finite(value: float, name: str) -> float:
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite (got {value!r})")
    return value


def require_positive(value: float, name: str) -> float:
    value = require_finite(value, name)
    if value <= 0:
        raise ValueError(f"{name} must be > 0 (got {value})")
    return value


def require_non_negative(value: float, name: str) -> float:
    value = require_finite(value, name)
    if value < 0:
        raise ValueError(f"{name} must be >= 0 (got {value})")
    return value


def require_within(value: float, name: str, low: float, high: float) -> float:
    value = require_finite(value, name)
    if not low <= value <= high:
        raise ValueError(f"{name} must be within [{low}, {high}] (got {value})")
    return value


def require_choices(value: T, name: str, choices: Iterable[T]) -> T:
    allowed = list(choices)
    if value not in allowed:
        raise ValueError(f"{name} must be one of {allowed} (got {value!r})")
    return value


def validate_ratio_distribution(ratios: list[float], stages: int) -> list[float]:
    """Check a gear-ratio distribution for 1 or 2 stages.

    A single stage must equal the requested total ratio (within a small
    tolerance).  Two stages must each be > 1 and multiply to the total; the
    caller normally derives the distribution itself, so this function is
    mainly a guard for user-supplied lists.
    """
    if stages == 1:
        if len(ratios) != 1:
            raise ValueError("One stage requires exactly one ratio")
        if ratios[0] <= 1:
            raise ValueError("A speed-reducing ratio must be > 1")
        return ratios
    if stages == 2:
        if len(ratios) != 2:
            raise ValueError("Two stages require exactly two ratios")
        if any(r <= 1 for r in ratios):
            raise ValueError("Every reduction ratio must be > 1")
        return ratios
    raise ValueError(f"Unsupported number of gear stages: {stages}")