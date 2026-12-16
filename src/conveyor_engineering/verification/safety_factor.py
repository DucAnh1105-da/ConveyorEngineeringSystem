"""Small safety-factor aggregation helpers.

The engine computes individual safety factors in its modules.  These helpers
provide a consistent pass/fail classification for reports and the GUI summary,
including non-finite results (inf/nan) which are never treated as passing.
"""

from __future__ import annotations

import math
from typing import Iterable, Mapping, Any

__all__ = ["check_safety_factor", "summarise_checks"]


def check_safety_factor(name: str, actual: float | None,
                        required: float, unit: str = "-") -> dict[str, Any]:
    """Classify one safety factor.

    ``actual`` must be finite and greater than or equal to ``required`` to
    pass.  ``inf`` is treated as a numerical failure of the classification
    (it usually means a zero/undefined load), while ``nan``/None is unknown.
    """
    if actual is None:
        status = "unknown"
    elif isinstance(actual, float) and math.isnan(actual):
        status = "unknown"
    elif isinstance(actual, float) and math.isinf(actual):
        status = "fail"
    else:
        status = "pass" if float(actual) >= required else "fail"
    return {
        "name": name,
        "actual": actual,
        "required": required,
        "unit": unit,
        "status": status,
        "margin": (None if actual is None else float(actual) - required),
    }


def summarise_checks(checks: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarise check dicts produced by :func:`check_safety_factor`."""
    items = list(checks)
    statuses = [str(item.get("status", "unknown")) for item in items]
    return {
        "total": len(items),
        "pass": statuses.count("pass"),
        "fail": statuses.count("fail"),
        "unknown": statuses.count("unknown"),
        "ok": "fail" not in statuses and "unknown" not in statuses,
    }