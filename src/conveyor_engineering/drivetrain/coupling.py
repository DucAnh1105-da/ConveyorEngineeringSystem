"""Coupling torque check."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from ..core.data_models import CouplingSpec
from ..core.results import STATUS_ERROR, STATUS_OK, STATUS_WARNING

__all__ = ["CouplingCheck", "check_coupling"]


@dataclass
class CouplingCheck:
    required_torque_nm: float
    rated_torque_nm: float | None
    safety_factor: float | None
    status: str
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "required_torque_nm": self.required_torque_nm,
            "rated_torque_nm": self.rated_torque_nm,
            "safety_factor": self.safety_factor,
            "status": self.status,
            "warnings": self.warnings,
        }


def check_coupling(required_torque_nm: float, coupling: CouplingSpec) -> CouplingCheck:
    if required_torque_nm <= 0:
        raise ValueError("Required coupling torque must be > 0")
    if coupling.rated_torque_nm is None:
        return CouplingCheck(
            required_torque_nm, None, None, STATUS_WARNING,
            ["Coupling rated torque is not specified; provide a catalogue value "
             "or select a coupling rated for at least the required torque."],
        )
    sf = coupling.rated_torque_nm / required_torque_nm
    status = STATUS_OK
    warnings: List[str] = []
    if sf < coupling.safety_factor:
        status = STATUS_ERROR
        warnings.append(
            f"Coupling safety factor {sf:.2f} is below the required "
            f"{coupling.safety_factor:.2f}."
        )
    return CouplingCheck(required_torque_nm, coupling.rated_torque_nm, sf,
                        status, warnings)