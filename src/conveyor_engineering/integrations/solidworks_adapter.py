"""SolidWorks API extension point.

CES 1.0 is calculation-first.  This adapter does not open SolidWorks or
export STEP; it exposes availability and an explicit not-implemented guard
so future CAD integration can be added without changing the engine.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

__all__ = ["SolidWorksExportRequest", "SolidWorksAdapter"]


@dataclass
class SolidWorksExportRequest:
    name: str
    features: list[dict[str, Any]]
    output_path: str | Path
    export_format: str = "STEP"


class SolidWorksAdapter:
    """Adapter placeholder for the SolidWorks COM API."""

    def is_available(self) -> bool:
        try:
            import win32com.client  # noqa: F401
        except Exception:
            return False
        try:
            win32com.client.Dispatch("SldWorks.SldWorks")
            return True
        except Exception:
            return False

    def export_model(self, request: SolidWorksExportRequest) -> Path:
        raise NotImplementedError(
            "SolidWorks model creation/STEP export is not implemented in CES 1.0. "
            "Use the documented SolidWorksExportRequest contract when the COM "
            "bridge is implemented."
        )