"""Conveyor Engineering System (CES).

A desktop-friendly engineering calculation package for conveyor systems:
belt capacity/resistance/tension, motor and gearbox selection,
shaft/bearing/pulley/roller/frame checks, verification, reporting and a
PySide6 interface.

All calculations use SI units internally. The engine is independent of the
UI; see :mod:`conveyor_engineering.engine`.
"""

__version__ = "1.1.0"

from .core.data_models import SystemInput
from .engine import ConveyorEngine, analyze_system

__all__ = ["ConveyorEngine", "analyze_system", "SystemInput", "__version__"]