"""Physical and design constants used by CES.

All values are SI.  ``g`` follows the conventional 9.80665 m/s^2 used by
most machine-design texts; local gravity (9.78-9.83) is within the accuracy
of the calculations and is not modelled separately.
"""

from __future__ import annotations

import math

__all__ = [
    "G", "PI", "GRAVITY", "STANDARD_ATMOSPHERE_PA", "RHO_AIR_KGM3",
    "RHO_WATER_KGM3", "BEARING_LIFE_P_BALL", "BEARING_LIFE_P_ROLLER",
    "ISO_281_P_BALL", "ISO_281_P_ROLLER",
]

GRAVITY = 9.80665          # m/s^2
PI = math.pi
G = GRAVITY

STANDARD_ATMOSPHERE_PA = 101325.0
RHO_AIR_KGM3 = 1.225
RHO_WATER_KGM3 = 1000.0

# ISO 281 basic life exponent: p = 3 for ball bearings, 10/3 for roller
# bearings (ISO 281:2007, basic rating).
ISO_281_P_BALL = 3.0
ISO_281_P_ROLLER = 10.0 / 3.0
BEARING_LIFE_P_BALL = ISO_281_P_BALL
BEARING_LIFE_P_ROLLER = ISO_281_P_ROLLER