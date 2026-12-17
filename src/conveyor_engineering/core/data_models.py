"""Typed input models for CES.

All dimensions are SI inside the models (m, N, Pa, W, rad/s).  Units are
explicit in the field names and in the GUI labels; :mod:`core.units` still
provides conversions for users who enter mm/kN/etc. through the reporting or
import paths.  Pydantic rejects negative, non-finite and physically
impossible values before any calculation runs.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .materials import MaterialLibrary

__all__ = [
    "ProjectMeta",
    "GearStage",
    "GearboxSpec",
    "MotorSpec",
    "CouplingSpec",
    "RadialLoad",
    "ShaftSpec",
    "BearingSpec",
    "PulleySpec",
    "FrameSpec",
    "AnalysisOptions",
    "ConveyorSpec",
    "DriveSpec",
    "SystemInput",
]


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProjectMeta(_Base):
    name: str = "Hệ thống băng tải ngang"
    client: str = ""
    project_number: str = ""
    design_code: str = "ISO 5048 / DIN 22101 / ISO 281 / ISO 6336 (preliminary)"
    author: str = ""
    notes: str = ""
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class GearStage(_Base):
    teeth_pinion: int = Field(default=20, ge=12, le=2000)
    teeth_gear: int = Field(default=80, ge=12, le=2000)
    module_mm: float = Field(default=2.5, gt=0)
    face_width_mm: float = Field(default=30, gt=0)
    pressure_angle_deg: float = Field(default=20, ge=15, le=25)
    helix_angle_deg: float = Field(default=0.0, ge=0, le=45)
    quality_grade: int = Field(default=7, ge=5, le=12)
    material: str = "S355J2"
    efficiency: float = Field(default=0.98, gt=0, le=1)

    @property
    def ratio(self) -> float:
        return self.teeth_gear / self.teeth_pinion

    @field_validator("material")
    @classmethod
    def _check_material(cls, value: str) -> str:
        MaterialLibrary.get(value)
        return value


class GearboxSpec(_Base):
    # "design" calculates supported spur/helical stages; "existing" imports
    # the rated kinematic/efficiency data of an already-designed gearbox.
    calculation_mode: Literal["design", "existing"] = "design"
    type: Literal["spur", "helical"] = "helical"
    existing_output_speed_rpm: float | None = Field(default=None, gt=0)
    existing_efficiency: float = Field(default=0.90, gt=0, le=1)
    stages: List[GearStage] = Field(default_factory=lambda: [
        GearStage(teeth_pinion=20, teeth_gear=84),
        GearStage(teeth_pinion=25, teeth_gear=90, module_mm=3.0),
    ])
    input_speed_rpm: float = Field(default=1450, gt=0)
    mesh_efficiency: float = Field(default=0.98, gt=0, le=1)
    inertia_kgm2: float | None = Field(default=None, ge=0)
    oil_temperature_c: float = Field(default=60, ge=-40, le=150)
    thermal_limit_kw: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _check_stages(self):
        if self.calculation_mode == "design":
            if not self.stages:
                raise ValueError("A gearbox must have at least one stage")
            if len(self.stages) > 2:
                raise ValueError("This CES version supports 1 or 2 gear stages")
        elif self.existing_output_speed_rpm is None:
            raise ValueError(
                "existing_output_speed_rpm is required in existing gearbox mode"
            )
        return self

    @property
    def ratio(self) -> float:
        if self.calculation_mode == "existing":
            return self.input_speed_rpm / self.existing_output_speed_rpm
        value = 1.0
        for stage in self.stages:
            value *= stage.ratio
        return value


class MotorSpec(_Base):
    power_kw: float | None = Field(default=None, gt=0)
    speed_rpm: float = Field(default=1450, gt=0)
    efficiency: float = Field(default=0.90, gt=0, le=1)
    service_factor: float = Field(default=1.25, gt=1)
    starting_torque_ratio: float = Field(default=1.8, gt=0)
    power_factor: float = Field(default=0.85, gt=0, le=1)
    supply_phases: Literal["three_phase", "single_phase"] = "three_phase"
    inertia_kgm2: float | None = Field(default=None, ge=0)
    catalog: str = "generic_standard_industrial"

    @field_validator("catalog")
    @classmethod
    def _check_catalog(cls, value: str) -> str:
        if value not in {"generic_standard_industrial", "user_supplied"}:
            raise ValueError("Unknown motor catalog")
        return value


class CouplingSpec(_Base):
    type: Literal["rigid", "flexible"] = "rigid"
    rated_torque_nm: float | None = Field(default=100.0, gt=0)
    safety_factor: float = Field(default=1.5, gt=1)
    efficiency: float = Field(default=1.0, gt=0, le=1)
    inertia_kgm2: float | None = Field(default=None, ge=0)


class RadialLoad(_Base):
    position_m: float = Field(ge=0)
    force_n: float = Field(gt=0)
    label: str = ""


class ShaftSpec(_Base):
    material: str = "42CrMo4-QT"
    keyway_depth_mm: float = Field(default=3.0, ge=0, le=30)
    keyway_width_mm: float = Field(default=8.0, gt=0, le=40)
    include_keyway: bool = True
    fatigue_enabled: bool = True
    fatigue_factor: float = Field(default=1.5, ge=1.0, le=5.0)
    fatigue_alternating_fraction: float = Field(default=0.5, ge=0.0, le=1.0)
    safety_factor_target: float = Field(default=2.0, gt=1)
    max_deflection_allow_mm: float | None = Field(default=None, ge=0)
    # Position of the drive pulley radial load along the shaft; if no radial
    # loads are supplied, CES uses this position (or 70% of the span).
    pulley_position_m: float | None = Field(default=None, ge=0)
    # The shaft is modelled between the first and last bearing positions.
    bearing_positions_m: List[float] = Field(default_factory=lambda: [0.0, 1.0])
    radial_loads: List[RadialLoad] = Field(default_factory=list)
    axial_loads: List[RadialLoad] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_positions(self):
        positions = sorted(self.bearing_positions_m)
        if len(positions) < 2:
            raise ValueError("Shaft needs at least two bearing positions")
        if positions[0] < 0:
            raise ValueError("Bearing positions must be >= 0")
        if any(b <= a for a, b in zip(positions, positions[1:])):
            raise ValueError("Bearing positions must be strictly increasing")
        self.bearing_positions_m = positions
        return self


class BearingSpec(_Base):
    # One entry per bearing position; if designation is empty the engine
    # selects a catalogue bearing from the computed load.
    positions_m: List[float] = Field(default_factory=lambda: [0.0, 1.0])
    designations: List[str] = Field(default_factory=list)
    bearing_type: Literal["deep_groove_ball", "angular_contact_ball",
                          "cylindrical_roller", "tapered_roller"] = "deep_groove_ball"
    axial_loads_n: List[float] = Field(default_factory=list)


class PulleySpec(_Base):
    drive_diameter_m: float = Field(default=0.30, gt=0)
    drive_face_m: float = Field(default=0.15, gt=0)
    drive_material: str = "S355J2"
    drive_lagging_mm: float = Field(default=5.0, ge=0, le=30)
    idler_diameter_m: float = Field(default=0.12, gt=0)
    idler_face_m: float = Field(default=0.02, gt=0)
    idler_spacing_m: float = Field(default=1.2, gt=0)
    idler_material: str = "S235JR"
    # Preliminary pulley mass components.  Defaults are explicit assumptions,
    # not supplier geometry; set them from the selected pulley drawing.
    shell_thickness_mm: float = Field(default=6.0, ge=0, le=50)
    end_disc_thickness_mm: float = Field(default=10.0, ge=0, le=50)
    hub_diameter_m: float = Field(default=0.08, gt=0, le=2)
    hub_length_m: float = Field(default=0.08, gt=0, le=2)


class FrameSpec(_Base):
    span_m: float = Field(default=6.0, gt=0)
    support_spacing_m: float = Field(default=3.0, gt=0)
    section: str = "HEA-200"
    safety_factor: float = Field(default=2.0, gt=1)
    include_self_weight: bool = True


class AnalysisOptions(_Base):
    include_mecheng_cross_check: bool = True
    include_optimization: bool = False
    target_deflection_mm: float | None = Field(default=None, ge=0)
    belt_fill_check: bool = True


class ConveyorSpec(_Base):
    name: str = "Băng tải ngang"
    length_m: float = Field(default=12.0, gt=0)
    belt_width_m: float = Field(default=1.0, gt=0)
    speed_m_s: float = Field(default=1.5, gt=0, le=10)
    throughput_t_h: float = Field(default=200.0, gt=0)
    bulk_density_kgm3: float = Field(default=1600.0, gt=0)
    fill_factor: float = Field(default=0.90, gt=0, le=1)
    troughing_angle_deg: float = Field(default=20.0, ge=0, le=45)
    surcharge_angle_deg: float = Field(default=0.0, ge=0, le=30)
    belt_mass_per_m_kg: float | None = Field(default=None, gt=0)
    material_mass_per_m_kg: float | None = Field(default=None, gt=0)
    friction_factor: float = Field(default=0.03, gt=0, le=0.5)
    secondary_friction_factor: float = Field(default=0.02, ge=0, le=0.5)
    incline_height_m: float = Field(default=0.0, ge=0)
    belt_thickness_mm: float = Field(default=8.0, gt=0)
    belt_density_kgm3: float = Field(default=1100.0, gt=0)
    belt_breaking_strength_n_mm2: float | None = Field(default=None, gt=0)
    belt_allowable_tension_n_mm2: float | None = Field(default=None, gt=0)
    idler_diameter_m: float = Field(default=0.12, gt=0)
    idler_spacing_m: float = Field(default=1.2, gt=0)
    ambient_temp_c: float = Field(default=25.0, ge=-40, le=80)
    design_hours: float = Field(default=20000.0, gt=0)
    load_case: Literal["continuous", "intermittent"] = "continuous"
    # Starting time from rest to belt speed; used by the equivalent-mass/
    # inertia start-up model.  A longer start reduces acceleration torque.
    start_time_s: float = Field(default=10.0, gt=0)


class DriveSpec(_Base):
    supply_voltage_v: float = Field(default=400.0, gt=0)
    motor: MotorSpec = Field(default_factory=MotorSpec)
    gearbox: GearboxSpec = Field(default_factory=GearboxSpec)
    coupling: CouplingSpec = Field(default_factory=CouplingSpec)

    @model_validator(mode="after")
    def _check_existing_gearbox_speed(self):
        if self.gearbox.calculation_mode == "existing":
            if abs(self.motor.speed_rpm - self.gearbox.input_speed_rpm) > max(
                1.0, 0.01 * self.motor.speed_rpm
            ):
                raise ValueError(
                    "In existing gearbox mode, gearbox.input_speed_rpm must "
                    "match motor.speed_rpm within 1%; enter the actual motor "
                    "and gearbox input speed consistently."
                )
        return self


class SystemInput(_Base):
    project: ProjectMeta = Field(default_factory=ProjectMeta)
    conveyor: ConveyorSpec = Field(default_factory=ConveyorSpec)
    drive: DriveSpec = Field(default_factory=DriveSpec)
    shaft: ShaftSpec = Field(default_factory=ShaftSpec)
    bearings: BearingSpec = Field(default_factory=BearingSpec)
    pulley: PulleySpec = Field(default_factory=PulleySpec)
    frame: FrameSpec = Field(default_factory=FrameSpec)
    options: AnalysisOptions = Field(default_factory=AnalysisOptions)