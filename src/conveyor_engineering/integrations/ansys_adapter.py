"""Ansys Mechanical extension point.

The calculation engine can export input data, but CES 1.0 does not drive
Ansys Mechanical.  This adapter reports availability and raises a clear
error if a solver export is requested, preventing silent fake results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

__all__ = ["AnsysExportRequest", "AnsysAdapter"]


@dataclass
class AnsysExportRequest:
    name: str
    geometry: Dict[str, Any]
    loads: List[Dict[str, Any]]
    material: Dict[str, Any]
    output_path: str | Path
    settings: Dict[str, Any] = field(default_factory=dict)


class AnsysAdapter:
    """Adapter placeholder for Ansys Mechanical APDL/PyAnsys."""

    def is_available(self) -> bool:
        try:
            import ansys  # noqa: F401
            return True
        except Exception:
            return False

    def export_project(self, request: AnsysExportRequest) -> Path:
        raise NotImplementedError(
            "Ansys Mechanical export is not implemented in CES 1.0. "
            "Install PyAnsys/Ansys and implement the solver bridge; the input "
            "contract is defined by AnsysExportRequest."
        )