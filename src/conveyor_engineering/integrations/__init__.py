"""Optional integrations with external libraries and CAD/CAE tools."""

from . import mecheng_adapter
from . import ansys_adapter, gmsh_adapter, solidworks_adapter

__all__ = ["mecheng_adapter", "ansys_adapter", "gmsh_adapter", "solidworks_adapter"]