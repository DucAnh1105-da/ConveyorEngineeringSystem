"""Conveyor input construction and validation helpers.

The engine accepts :class:`SystemInput`; these helpers make it easy to build
a conveyor section from keyword arguments or a dictionary and to report which
required fields are still missing.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping

from ..core.data_models import ConveyorSpec, SystemInput

__all__ = ["build_conveyor_input", "conveyor_from_dict", "system_from_dict",
           "missing_fields"]


def build_conveyor_input(**overrides: Any) -> ConveyorSpec:
    """Build a ConveyorSpec, rejecting unknown keys instead of silently dropping them."""
    fields = set(ConveyorSpec.model_fields)
    unknown = set(overrides) - fields
    if unknown:
        raise ValueError(f"Unknown conveyor fields: {sorted(unknown)}")
    return ConveyorSpec(**overrides)


def conveyor_from_dict(data: Mapping[str, Any]) -> ConveyorSpec:
    """Validate a dictionary as a ConveyorSpec (useful for JSON input)."""
    return ConveyorSpec.model_validate(dict(data))


def system_from_dict(data: Mapping[str, Any]) -> SystemInput:
    """Validate a dictionary as a full SystemInput."""
    return SystemInput.model_validate(dict(data))


def missing_fields(data: Mapping[str, Any],
                   template: type[ConveyorSpec] = ConveyorSpec) -> list[str]:
    """Return required model fields that are absent or None.

    This is a screening helper, not a substitute for the engine's validation:
    a value can be present but physically invalid (negative length, for example).
    """
    missing: list[str] = []
    for name, field in template.model_fields.items():
        if field.is_required() and (name not in data or data[name] is None):
            missing.append(name)
    return missing