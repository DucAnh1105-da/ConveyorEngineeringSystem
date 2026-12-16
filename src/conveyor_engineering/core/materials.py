"""Material catalogue for CES.

The values are typical handbook / standards-range properties for preliminary
design.  They are *not* a substitute for the actual mill certificate or the
project material specification.  Every entry records its source so that a
report can state where a property came from.

All mechanical properties are SI (Pa, kg/m^3, Pa).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

__all__ = ["Material", "MaterialLibrary", "get_material"]


@dataclass(frozen=True)
class Material:
    name: str
    density_kgm3: float
    elastic_modulus_pa: float
    poisson: float
    yield_strength_pa: float
    ultimate_strength_pa: float
    fatigue_limit_1e6_pa: Optional[float] = None
    source: str = "Typical handbook values (preliminary use)"

    @property
    def yield_strength_mpa(self) -> float:
        return self.yield_strength_pa / 1e6

    @property
    def ultimate_strength_mpa(self) -> float:
        return self.ultimate_strength_pa / 1e6

    def __str__(self) -> str:  # pragma: no cover - display helper
        return (f"{self.name}: Sy={self.yield_strength_mpa:.0f} MPa, "
                f"Su={self.ultimate_strength_mpa:.0f} MPa, "
                f"E={self.elastic_modulus_pa / 1e9:.1f} GPa")


def _m(name: str, rho: float, e: float, nu: float, sy: float, su: float,
       fatigue: float | None = None,
       source: str = "Typical handbook values (preliminary use)") -> Material:
    return Material(name, rho, e, nu, sy, su, fatigue, source)


_MATERIALS: Dict[str, Material] = {
    "S235JR": _m("S235JR", 7850, 210e9, 0.30, 235e6, 470e6,
                 180e6, "EN 10025-2 typical values"),
    "S355J2": _m("S355J2", 7850, 210e9, 0.30, 355e6, 550e6,
                 240e6, "EN 10025-2 typical values"),
    "SS400": _m("SS400", 7850, 200e9, 0.30, 245e6, 400e6,
                180e6, "JIS G3101 typical values"),
    "S460": _m("S460", 7850, 210e9, 0.30, 460e6, 620e6,
               300e6, "EN 10025-2 typical values"),
    "A36": _m("A36", 7850, 200e9, 0.30, 250e6, 400e6,
              180e6, "ASTM A36 typical values"),
    "42CrMo4-QT": _m("42CrMo4-QT", 7850, 210e9, 0.30, 600e6, 850e6,
                    420e6, "Quenched and tempered chromium-molybdenum steel, typical"),
    "6061-T6": _m("6061-T6", 2700, 69e9, 0.33, 276e6, 310e6,
                  125e6, "AA 6061-T6 typical values"),
    "6082-T6": _m("6082-T6", 2700, 73e9, 0.33, 260e6, 310e6,
                  120e6, "AA 6082-T6 typical values"),
    "GC200": _m("GC200", 7100, 120e9, 0.28, 160e6, 200e6,
                100e6, "Grey cast iron G20/GC200 typical values"),
}


class MaterialLibrary:
    """Lookup helper.  Unknown names raise ``KeyError``."""

    _catalog = _MATERIALS

    @classmethod
    def list_names(cls) -> list[str]:
        return list(cls._catalog)

    @classmethod
    def get(cls, name: str) -> Material:
        try:
            return cls._catalog[name]
        except KeyError as exc:
            raise KeyError(
                f"Material '{name}' is not in the CES catalogue. "
                f"Available: {', '.join(cls.list_names())}"
            ) from exc

    @classmethod
    def with_override(cls, name: str, density_kgm3: float | None = None,
                      yield_strength_pa: float | None = None,
                      ultimate_strength_pa: float | None = None) -> Material:
        """Return a copy with selected properties overridden."""
        base = cls.get(name)
        return Material(
            name=base.name,
            density_kgm3=(density_kgm3 if density_kgm3 is not None
                          else base.density_kgm3),
            elastic_modulus_pa=base.elastic_modulus_pa,
            poisson=base.poisson,
            yield_strength_pa=(yield_strength_pa if yield_strength_pa is not None
                               else base.yield_strength_pa),
            ultimate_strength_pa=(ultimate_strength_pa if ultimate_strength_pa is not None
                                  else base.ultimate_strength_pa),
            fatigue_limit_1e6_pa=base.fatigue_limit_1e6_pa,
            source=base.source + " (property overridden by user)",
        )


def get_material(name: str) -> Material:
    return MaterialLibrary.get(name)