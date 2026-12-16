"""Result containers and the calculation dependency graph.

Every number shown to the user is wrapped in :class:`QuantityResult`, which
carries the formula, the inputs used, assumptions, the reference and a
status.  This is what allows the report and the GUI to show not just "the
answer" but why it is the answer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .data_models import SystemInput

__all__ = [
    "STATUS_OK",
    "STATUS_WARNING",
    "STATUS_ERROR",
    "STATUS_INFO",
    "QuantityResult",
    "SectionResult",
    "SystemAnalysis",
    "build_graph",
]

STATUS_OK = "ok"
STATUS_WARNING = "warning"
STATUS_ERROR = "error"
STATUS_INFO = "info"


@dataclass
class QuantityResult:
    name: str
    value: float
    unit: str
    formula: str = ""
    inputs: Dict[str, Any] = field(default_factory=dict)
    assumptions: List[str] = field(default_factory=list)
    reference: str = ""
    status: str = STATUS_OK

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "formula": self.formula,
            "inputs": self.inputs,
            "assumptions": self.assumptions,
            "reference": self.reference,
            "status": self.status,
        }


@dataclass
class SectionResult:
    key: str
    title: str
    quantities: List[QuantityResult] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    status: str = STATUS_OK
    inputs: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def quantity(self, name: str) -> Optional[QuantityResult]:
        for item in self.quantities:
            if item.name == name:
                return item
        return None

    def value(self, name: str, default: float = 0.0) -> float:
        item = self.quantity(name)
        return default if item is None else item.value

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "title": self.title,
            "status": self.status,
            "quantities": [q.to_dict() for q in self.quantities],
            "warnings": self.warnings,
            "inputs": self.inputs,
            "metadata": self.metadata,
        }


def build_graph(sections: Dict[str, SectionResult]) -> Dict[str, List[str]]:
    """Return the declared dependency edges of the calculation flow."""
    return {
        "specification": [],
        "conveyor_capacity": ["specification"],
        "conveyor_resistance": ["specification", "conveyor_capacity"],
        "conveyor_tension": ["conveyor_resistance"],
        "belt_selection": ["conveyor_capacity", "conveyor_tension"],
        "power_requirement": ["conveyor_resistance", "belt_selection"],
        "motor_selection": ["power_requirement"],
        "gearbox_design": ["motor_selection", "specification"],
        "gear_design": ["gearbox_design"],
        "power_flow": ["gearbox_design", "conveyor_tension"],
        "coupling": ["power_flow"],
        "shaft_design": ["power_flow", "gearbox_design"],
        "bearing_design": ["shaft_design"],
        "pulley_design": ["power_flow", "shaft_design"],
        "roller_design": ["pulley_design", "conveyor_capacity"],
        "frame_design": ["pulley_design", "conveyor_resistance"],
        "verification": ["shaft_design", "bearing_design", "frame_design"],
    }


@dataclass
class SystemAnalysis:
    input: SystemInput
    sections: Dict[str, SectionResult] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    engine_version: str = "1.0.0"

    def section(self, key: str) -> Optional[SectionResult]:
        return self.sections.get(key)

    def value(self, section: str, quantity: str, default: float = 0.0) -> float:
        sec = self.sections.get(section)
        return sec.value(quantity, default) if sec else default

    def ok(self) -> bool:
        return not self.errors and all(
            sec.status != STATUS_ERROR for sec in self.sections.values()
        )

    def summary(self) -> str:
        lines = ["Conveyor Engineering System - summary", "=" * 44]
        for key in self.order():
            sec = self.sections.get(key)
            if not sec:
                continue
            lines.append(f"[{sec.status.upper():7}] {sec.title}")
            for q in sec.quantities[:8]:
                lines.append(f"  - {q.name}: {q.value:.6g} {q.unit}".rstrip())
            if len(sec.quantities) > 8:
                lines.append(f"  ... (+{len(sec.quantities) - 8} more)")
        if self.warnings:
            lines.append("\nWarnings:")
            lines.extend(f"  ! {w}" for w in self.warnings)
        if self.errors:
            lines.append("\nErrors:")
            lines.extend(f"  x {e}" for e in self.errors)
        return "\n".join(lines)

    def order(self) -> List[str]:
        return list(self.sections.keys())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "engine_version": self.engine_version,
            "input": self.input.model_dump(mode="json"),
            "sections": {k: v.to_dict() for k, v in self.sections.items()},
            "warnings": self.warnings,
            "errors": self.errors,
            "ok": self.ok(),
            "dependency_graph": build_graph(self.sections),
        }

    def save_json(self, path: str) -> None:
        import json

        with open(path, "w", encoding="utf-8") as handle:
            json.dump(self.to_dict(), handle, ensure_ascii=False, indent=2, default=str)