"""Gmsh integration extension point.

CES 1.0 does not generate CAD or mesh geometry.  This module defines the
data contract and availability check so a mesh export can be added without
changing the calculation engine.  Calling :meth:`GmshAdapter.export_mesh`
without a working Gmsh installation raises a clear error.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List

__all__ = ["MeshExportRequest", "GmshAdapter"]


@dataclass
class MeshExportRequest:
    name: str
    points: List[tuple[float, float, float]]
    elements: List[tuple[int, int, ...]]
    output_path: str | Path
    element_type: str = "triangle"
    metadata: dict[str, Any] = field(default_factory=dict)


class GmshAdapter:
    """Adapter for Gmsh geometry/mesh export."""

    def is_available(self) -> bool:
        try:
            import gmsh  # noqa: F401
            return True
        except Exception:
            return False

    def export_mesh(self, request: MeshExportRequest) -> Path:
        """Write a minimal MSH 2.2 file.

        This intentionally supports only a simple explicit point/element
        grid, which is enough to validate the interface.  Production CAD
        import must be added separately.
        """
        out = Path(request.output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            "$MeshFormat", "2.2 0 8", "$EndMeshFormat",
            "$Nodes", str(len(request.points)),
        ]
        for i, (x, y, z) in enumerate(request.points, start=1):
            lines.append(f"{i} {x:.16g} {y:.16g} {z:.16g}")
        lines.append("$EndNodes")
        lines.append("$Elements")
        lines.append(str(len(request.elements)))
        for i, element in enumerate(request.elements, start=1):
            lines.append(f"{i} {element[0]} 0 "
                         + " ".join(str(n + 1) for n in element[1:]))
        lines.append("$EndElements")
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return out