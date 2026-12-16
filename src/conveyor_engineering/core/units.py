"""Unit handling for the Conveyor Engineering System (CES).

CES performs all calculations in SI units.  This module provides:

* explicit conversion tables for the quantities used by CES;
* :class:`Quantity`, a tiny value+unit type that refuses dimensionally
  inconsistent operations;
* :func:`to_si` / :func:`require`, the helpers used by the Pydantic input
  models so that a user may type ``mm`` or ``kN`` and get a validated SI
  internal value.

The module intentionally does not try to be a general unit analysis
framework: it covers the dimensions that appear in a conveyor calculation
and fails loudly for anything else.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

__all__ = [
    "UnitError",
    "Quantity",
    "convert",
    "to_si",
    "require",
    "format_value",
    "DIMENSIONS",
]


class UnitError(ValueError):
    """Raised when a unit is unknown or belongs to another dimension."""


# quantity name -> (SI unit, {unit: factor to SI})
_DIMENSIONS: Dict[str, Tuple[str, Dict[str, float]]] = {
    "length": ("m", {"m": 1.0, "mm": 1e-3, "cm": 1e-2, "km": 1e3,
                    "in": 0.0254, "ft": 0.3048, "yd": 0.9144}),
    "mass": ("kg", {"kg": 1.0, "g": 1e-3, "mg": 1e-6, "t": 1e3,
                   "lb": 0.45359237, "oz": 0.028349527}),
    "force": ("N", {"N": 1.0, "kN": 1e3, "MN": 1e6, "lbf": 4.4482216153,
                   "kgf": 9.80665}),
    "pressure": ("Pa", {"Pa": 1.0, "kPa": 1e3, "MPa": 1e6, "GPa": 1e9,
                       "bar": 1e5, "psi": 6894.757293, "ksi": 6.894757293e6}),
    "stress": ("Pa", {"Pa": 1.0, "kPa": 1e3, "MPa": 1e6, "GPa": 1e9,
                     "psi": 6894.757293, "ksi": 6.894757293e6}),
    "torque": ("N*m", {"N*m": 1.0, "Nmm": 1e-3, "kN*m": 1e3,
                      "lbf*ft": 1.3558179483}),
    "power": ("W", {"W": 1.0, "kW": 1e3, "MW": 1e6, "hp": 745.6998716}),
    "speed": ("m/s", {"m/s": 1.0, "km/h": 1 / 3.6, "mm/s": 1e-3,
                     "ft/s": 0.3048}),
    "angular_speed": ("rad/s", {"rad/s": 1.0, "rpm": 2 * math.pi / 60,
                               "rev/min": 2 * math.pi / 60,
                               "rps": 2 * math.pi}),
    "frequency": ("Hz", {"Hz": 1.0, "rpm": 1 / 60, "rps": 1.0}),
    "density": ("kg/m^3", {"kg/m^3": 1.0, "kg/m3": 1.0, "g/cm^3": 1000.0,
                          "g/cm3": 1000.0, "lb/ft^3": 16.0184634}),
    "area": ("m^2", {"m^2": 1.0, "m2": 1.0, "cm^2": 1e-4, "mm^2": 1e-6,
                    "in^2": 0.00064516}),
    "volume": ("m^3", {"m^3": 1.0, "m3": 1.0, "cm^3": 1e-6, "L": 1e-3,
                      "liter": 1e-3}),
    "angle": ("rad", {"rad": 1.0, "deg": math.pi / 180, "degree": math.pi / 180,
                     "arcmin": math.pi / 10800, "degree_min": math.pi / 10800}),
    "temperature": ("K", {"K": 1.0, "C": 1.0, "degC": 1.0, "F": 1.0,
                         "degF": 1.0}),
}

def _temperature_to_kelvin(value: float, unit: str) -> float:
    """Convert a temperature to absolute temperature (K)."""
    if unit in ("C", "degC"):
        return value + 273.15
    if unit in ("F", "degF"):
        return (value - 32.0) * 5.0 / 9.0 + 273.15
    if unit == "K":
        return value
    raise UnitError(f"Unknown temperature unit: '{unit}'")


def _kelvin_to_temperature(kelvin: float, unit: str) -> float:
    """Convert absolute temperature (K) to *unit*."""
    if unit in ("C", "degC"):
        return kelvin - 273.15
    if unit in ("F", "degF"):
        return (kelvin - 273.15) * 9.0 / 5.0 + 32.0
    if unit == "K":
        return kelvin
    raise UnitError(f"Unknown temperature unit: '{unit}'")


def _table(quantity: str) -> Dict[str, float]:
    try:
        return _DIMENSIONS[quantity][1]
    except KeyError as exc:  # pragma: no cover - programmer error
        raise UnitError(f"Unknown quantity '{quantity}'") from exc


def convert(value: float, from_unit: str, to_unit: str,
            quantity: Optional[str] = None) -> float:
    """Convert *value* between two units.

    If *quantity* is ``None`` it is inferred from the unit strings.  A
    :class:`UnitError` is raised for unknown units or incompatible
    dimensions.
    """
    if from_unit == to_unit:
        return float(value)

    if quantity is None:
        for name, (_si, table) in _DIMENSIONS.items():
            if name == "temperature":
                continue
            if from_unit in table and to_unit in table:
                quantity = name
                break
        else:
            if {from_unit, to_unit} <= {"K", "C", "degC", "F", "degF"}:
                quantity = "temperature"
            else:
                raise UnitError(
                    f"Cannot infer quantity for '{from_unit}' -> '{to_unit}'"
                )

    if quantity == "temperature":
        return _kelvin_to_temperature(
            _temperature_to_kelvin(float(value), from_unit), to_unit
        )

    table = _table(quantity)
    if from_unit not in table:
        raise UnitError(f"Unknown '{quantity}' unit: '{from_unit}'")
    if to_unit not in table:
        raise UnitError(f"Unknown '{quantity}' unit: '{to_unit}'")
    return float(value) * table[from_unit] / table[to_unit]


def to_si(value: float, unit: str, quantity: str) -> float:
    """Return *value* expressed in the SI unit of *quantity*."""
    return convert(value, unit, _DIMENSIONS[quantity][0], quantity)


def require(value: float, unit: str, quantity: str, name: str = "value") -> float:
    """Validate and convert an input to SI.

    Raises ``UnitError`` for an unknown/incompatible unit and ``ValueError``
    for a non-finite or non-positive value when *positive* is implied by the
    caller (this helper itself only checks finiteness).
    """
    if not math.isfinite(float(value)):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return to_si(value, unit, quantity)


def format_value(value: float, unit: str = "", sig: int = 5) -> str:
    """Format a number compactly, appending *unit* when given."""
    if value == 0:
        text = "0"
    elif abs(value) >= 1e5 or abs(value) < 1e-4:
        text = f"{value:.{sig - 1}e}"
    else:
        text = f"{value:.{sig}g}"
    return f"{text} {unit}" if unit else text


@dataclass(frozen=True)
class Quantity:
    """A value with a unit and a dimension.

    Supports conversion, comparison and basic arithmetic with other
    :class:`Quantity` objects of the same dimension.  Multiplication and
    division are deliberately not implemented: CES does not need them at the
    input boundary and a partial implementation is worse than none.
    """

    value: float
    unit: str

    dimension: str = ""

    def __post_init__(self) -> None:
        if not math.isfinite(self.value):
            raise ValueError("Quantity value must be finite")
        # Resolve the dimension now so bad units fail early.
        object.__setattr__(self, "dimension", self._dimension())

    def _dimension(self) -> str:
        for name, (_si, table) in _DIMENSIONS.items():
            if self.unit in table:
                return name
        if self.unit in ("K", "C", "degC", "F", "degF"):
            return "temperature"
        raise UnitError(f"Unknown unit: '{self.unit}'")

    def to(self, unit: str) -> "Quantity":
        """Return a copy expressed in *unit* (same dimension only)."""
        if self.unit == unit:
            return Quantity(self.value, unit)
        if self.dimension == "temperature":
            if unit not in ("K", "C", "degC", "F", "degF"):
                raise UnitError(f"Unknown temperature unit: '{unit}'")
            return Quantity(convert(self.value, self.unit, unit, "temperature"), unit)
        if unit not in _table(self.dimension):
            raise UnitError(f"Incompatible units: '{self.unit}' -> '{unit}'")
        return Quantity(convert(self.value, self.unit, unit, self.dimension), unit)

    def si(self) -> float:
        """Value in the SI unit of its dimension."""
        return convert(self.value, self.unit, _DIMENSIONS[self.dimension][0],
                       self.dimension)

    def to_si(self) -> float:
        return self.si()

    def __add__(self, other: "Quantity") -> "Quantity":
        self._require_same(other)
        si_unit = _DIMENSIONS[self.dimension][0]
        return Quantity(self.si() + other.si(), si_unit)

    def __sub__(self, other: "Quantity") -> "Quantity":
        self._require_same(other)
        si_unit = _DIMENSIONS[self.dimension][0]
        return Quantity(self.si() - other.si(), si_unit)

    def _require_same(self, other: "Quantity") -> None:
        if self.dimension != other.dimension:
            raise UnitError(
                f"Cannot add {self.dimension} and {other.dimension}"
            )

    def __float__(self) -> float:
        return self.si()

    def __str__(self) -> str:
        return format_value(self.value, self.unit)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Quantity({self.value!r}, {self.unit!r})"


def quantity(value: float, unit: str) -> Quantity:
    """Constructor shorthand (validates the unit immediately)."""
    return Quantity(float(value), unit)