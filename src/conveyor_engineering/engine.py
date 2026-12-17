"""Top-level calculation engine for the Conveyor Engineering System.

The engine executes the calculation flow in dependency order and attaches a
formula, input snapshot, assumptions, reference and status to every reported
quantity.  It deliberately keeps the GUI and reporting layers away from the
formulas.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional

from .core.constants import GRAVITY
from .core.data_models import RadialLoad, SystemInput
from .core.results import (
    STATUS_ERROR,
        STATUS_INFO,
        STATUS_OK,
        STATUS_WARNING,
    QuantityResult,
    SectionResult,
    SystemAnalysis,
)
from .conveyor.belt_selection import select_belt
from .conveyor.belt_tension import belt_tensions
from .conveyor.capacity import calculate_capacity
from .conveyor.geometry import build_geometry
from .conveyor.resistance import calculate_resistance
from .conveyor.startup import calculate_startup, idler_mass_and_inertia
from .drivetrain.coupling import check_coupling
from .drivetrain.gearbox import design_gearbox, use_existing_gearbox
from .drivetrain.motor import select_motor
from .drivetrain.power_flow import build_power_flow
from .integrations import mecheng_adapter
from .mechanical.bearing import select_bearing
from .mechanical.frame import design_frame
from .mechanical.pulley import drive_pulley, pulley_mass_components
from .mechanical.roller import idler_roller
from .mechanical.shaft import design_shaft

__all__ = ["ConveyorEngine", "analyze_system"]

REF_BELT = "ISO 5048 / DIN 22101 (simplified engineering model)"
REF_SHAFT = "Shigley's Mechanical Engineering Design (preliminary shaft check)"
REF_GEAR = "ISO 6336-1/-2 concepts; preliminary Lewis/Hertz checks"
REF_BEARING = "ISO 281 basic rating life; catalogue values"
REF_FRAME = "Standard rolled-section properties; preliminary beam check"


def _q(name: str, value: float, unit: str, formula: str = "",
       inputs: Optional[dict] = None, assumptions: Optional[List[str]] = None,
       reference: str = "", status: str = STATUS_OK) -> QuantityResult:
    return QuantityResult(
        name=name,
        value=float(value),
        unit=unit,
        formula=formula,
        inputs=inputs or {},
        assumptions=assumptions or [],
        reference=reference,
        status=status,
    )


class ConveyorEngine:
    """Calculate a conveyor system from a :class:`SystemInput`."""

    def analyze(self, spec: SystemInput) -> SystemAnalysis:
        analysis = SystemAnalysis(input=spec)
        conveyor = spec.conveyor
        drive = spec.drive
        gearbox_spec = drive.gearbox
        motor_spec = drive.motor

        # ---------- specification ----------
        analysis.sections["specification"] = SectionResult(
            key="specification",
            title="Design specification",
            quantities=[
                _q("Conveyor length", conveyor.length_m, "m", "User input"),
                _q("Belt width", conveyor.belt_width_m, "m", "User input"),
                _q("Belt speed", conveyor.speed_m_s, "m/s", "User input"),
                _q("Throughput", conveyor.throughput_t_h, "t/h", "User input"),
                _q("Bulk density", conveyor.bulk_density_kgm3, "kg/m^3",
                   "User input"),
                _q("Fill factor", conveyor.fill_factor, "-", "User input"),
                _q("Troughing angle", conveyor.troughing_angle_deg, "deg",
                   "User input"),
                _q("Incline height", conveyor.incline_height_m, "m",
                   "User input"),
            ],
            inputs={"project": spec.project.model_dump()},
            status=STATUS_OK,
        )

        # ---------- conveyor capacity ----------
        geometry = build_geometry(conveyor)
        capacity = calculate_capacity(conveyor, geometry)
        analysis.sections["conveyor_capacity"] = SectionResult(
            key="conveyor_capacity",
            title="Conveyor capacity",
            quantities=[
                _q("Material cross-section", geometry.cross_section_m2, "m^2",
                   "A = (B^2/2)*tan(a)*(1 - tan(a)^3/3), a = troughing - surcharge",
                   {"belt_width_m": conveyor.belt_width_m,
                    "troughing_deg": conveyor.troughing_angle_deg,
                    "surcharge_deg": conveyor.surcharge_angle_deg},
                   ["Approximate three-roll troughed belt geometry"],
                   REF_BELT, capacity.status),
                _q("Belt mass per metre", geometry.belt_mass_per_m_kg, "kg/m",
                   "m' = B*t*rho (or user supplied)",
                   {"width_m": conveyor.belt_width_m,
                    "thickness_m": geometry.belt_thickness_m,
                    "density_kgm3": conveyor.belt_density_kgm3},
                   ["Belt mass excludes structure/idler mass"], REF_BELT),
                _q("Material mass per metre", geometry.material_mass_per_m_kg,
                   "kg/m", "m_G = Q/(3.6*v)",
                   {"throughput_t_h": conveyor.throughput_t_h,
                    "speed_m_s": conveyor.speed_m_s},
                   ["Derived from throughput and speed"], REF_BELT),
                _q("Capacity", capacity.capacity_t_h, "t/h",
                   "Q = 3600*A*v*rho*fill/1000",
                   {"area_m2": geometry.cross_section_m2,
                    "speed_m_s": conveyor.speed_m_s,
                    "density_kgm3": conveyor.bulk_density_kgm3,
                    "fill_factor": conveyor.fill_factor},
                   ["Fill factor applied to the belt cross-section"],
                   REF_BELT, capacity.status),
                _q("Required cross-section", capacity.required_cross_section_m2,
                   "m^2", "A_req = Q*1000/(3600*v*rho*fill)",
                   {"throughput_t_h": conveyor.throughput_t_h},
                   "", REF_BELT),
                _q("Required belt width", capacity.required_width_m, "m",
                   "Inversion of the trough geometry",
                   {"required_area_m2": capacity.required_cross_section_m2},
                   "", REF_BELT),
                _q("Capacity utilisation", capacity.utilisation, "-",
                   "Q_required / Q_capacity",
                   {"required_t_h": conveyor.throughput_t_h,
                    "capacity_t_h": capacity.capacity_t_h},
                   "", REF_BELT, capacity.status),
            ],
            warnings=list(capacity.warnings),
            status=capacity.status,
            inputs={"geometry": geometry.to_dict()},
        )

        # ---------- start-up dynamics ----------
        idler_count = max(
            1, math.ceil(conveyor.length_m / spec.pulley.idler_spacing_m)
        )
        idler_mass, _ = idler_mass_and_inertia(
            spec.pulley.idler_diameter_m,
            spec.pulley.idler_face_m,
            _material(spec.pulley.idler_material).density_kgm3,
            idler_count,
        )
        pulley_components = pulley_mass_components(
            spec.pulley.drive_diameter_m,
            spec.pulley.drive_face_m,
            _material(spec.pulley.drive_material),
            spec.pulley.drive_lagging_mm,
            spec.pulley.shell_thickness_mm,
            spec.pulley.end_disc_thickness_mm,
            spec.pulley.hub_diameter_m,
            spec.pulley.hub_length_m,
        )
        startup = calculate_startup(
            conveyor,
            geometry.belt_mass_per_m_kg,
            geometry.material_mass_per_m_kg,
            spec.pulley.drive_diameter_m / 2.0,
            pulley_components.inertia_kgm2,
            idler_mass,
            spec.pulley.idler_diameter_m,
            idler_count,
            gearbox_spec.ratio,
            motor_spec.speed_rpm,
            conveyor.start_time_s,
            motor_inertia_kgm2=(motor_spec.inertia_kgm2 or 0.0),
            gearbox_inertia_kgm2=(gearbox_spec.inertia_kgm2 or 0.0),
            coupling_inertia_kgm2=(drive.coupling.inertia_kgm2 or 0.0),
        )
        analysis.sections["startup_dynamics"] = SectionResult(
            key="startup_dynamics",
            title="Start-up dynamics",
            quantities=[
                _q("Equivalent belt/material mass", startup.equivalent_mass_kg, "kg",
                   "m_eq=(m_belt+m_G)*L",
                   {"length_m": conveyor.length_m,
                    "belt_mass_per_m": geometry.belt_mass_per_m_kg,
                    "material_mass_per_m": geometry.material_mass_per_m_kg},
                   ["Entire loaded belt is accelerated; structure excluded"]),
                _q("Mass inertia at pulley", startup.mass_inertia_kgm2, "kg.m2",
                   "J_mass=m_eq*R^2",
                   {"equivalent_mass_kg": startup.equivalent_mass_kg,
                    "pulley_radius_m": spec.pulley.drive_diameter_m / 2.0}),
                _q("Drive inertia (pulley+idlers)", startup.drive_inertia_kgm2,
                   "kg.m2", "J_drive=J_pulley+n*J_idler",
                   {"pulley_inertia_kgm2": pulley_components.inertia_kgm2,
                    "idler_count": idler_count},
                   ["Idler inertia uses supplied mass/steel estimate"]),
                _q("Motor reflected inertia", startup.motor_inertia_reflected_kgm2,
                   "kg.m2",
                   "J_motor_eq=J_m+J_c+J_gb/i^2",
                   {"motor_inertia_kgm2": motor_spec.inertia_kgm2 or 0.0,
                    "gearbox_inertia_kgm2": gearbox_spec.inertia_kgm2 or 0.0,
                    "coupling_inertia_kgm2": drive.coupling.inertia_kgm2 or 0.0,
                    "ratio": gearbox_spec.ratio}),
                _q("Total reflected inertia",
                   startup.total_inertia_reflected_kgm2, "kg.m2",
                   "J_total=J_motor_eq+(J_mass+J_drive)/i^2"),
                _q("Linear acceleration", startup.acceleration_m_s2, "m/s^2",
                   "a=v/t_start",
                   {"speed_m_s": conveyor.speed_m_s,
                    "start_time_s": conveyor.start_time_s}),
                _q("Pulley angular acceleration",
                   startup.pulley_angular_acceleration_rad_s2, "rad/s^2",
                   "alpha=v/(R*t_start)",
                   {"pulley_radius_m": spec.pulley.drive_diameter_m / 2.0,
                    "start_time_s": conveyor.start_time_s}),
                _q("Starting acceleration force", startup.force_acceleration_n, "N",
                   "F_A=(J_mass+J_drive)*v/(R^2*t_start)",
                   {"mass_inertia_kgm2": startup.mass_inertia_kgm2,
                    "drive_inertia_kgm2": startup.drive_inertia_kgm2,
                    "speed_m_s": conveyor.speed_m_s,
                    "start_time_s": conveyor.start_time_s},
                   ["Quasi-static constant acceleration"]),
                _q("Starting acceleration torque at motor",
                   startup.torque_acceleration_motor_nm, "N.m",
                   "T=J_total*omega_motor/t_start",
                   {"total_inertia_kgm2": startup.total_inertia_reflected_kgm2,
                    "motor_rpm": motor_spec.speed_rpm,
                    "start_time_s": conveyor.start_time_s}),
            ],
            warnings=list(startup.warnings),
            status=startup.status,
            inputs={"startup": startup.to_dict()},
        )

        # ---------- resistance ----------
        resistance = calculate_resistance(conveyor, geometry)
        resistance.f_acceleration_start_n = startup.force_acceleration_n
        resistance.f_start_n = (resistance.f_running_n
                               + startup.force_acceleration_n)
        analysis.sections["conveyor_resistance"] = SectionResult(
            key="conveyor_resistance",
            title="Conveyor resistance forces",
            quantities=[
                _q("Main friction force", resistance.f_main_n, "N",
                   "F_H = f*(m_belt+m_G)*g*cos(theta)*L",
                   {"friction_factor": conveyor.friction_factor,
                    "belt_mass_per_m": geometry.belt_mass_per_m_kg,
                    "material_mass_per_m": geometry.material_mass_per_m_kg,
                    "length_m": conveyor.length_m,
                    "incline_m": conveyor.incline_height_m},
                   ["Sin/cos from incline angle"], REF_BELT),
                _q("Incline force", resistance.f_incline_n, "N",
                   "F_N = m_G*g*H",
                   {"material_mass_per_m": geometry.material_mass_per_m_kg,
                    "incline_m": conveyor.incline_height_m},
                   ["Lifting force only; horizontal friction separate"],
                   REF_BELT),
                _q("Starting acceleration force", startup.force_acceleration_n,
                   "N",
                   "F_A=(J_mass+J_drive)*v/(R^2*t_start)",
                   {"equivalent_mass_kg": startup.equivalent_mass_kg,
                    "drive_inertia_kgm2": startup.drive_inertia_kgm2,
                    "speed_m_s": conveyor.speed_m_s,
                    "start_time_s": conveyor.start_time_s},
                   ["Quasi-static start; not included in running power"],
                   REF_BELT),
                _q("Secondary resistance", resistance.f_secondary_n, "N",
                   "F_S = f_S*(m_belt+m_G)*g*cos(theta)*L",
                   {"secondary_friction_factor": conveyor.secondary_friction_factor},
                   ["Skirt rubber, seals, return idlers"], REF_BELT),
                _q("Special resistance", resistance.f_special_n, "N",
                   "F_SG = 0 (no special-load input)",
                   {}, ["Add a special-resistance term if needed"], REF_BELT),
                _q("Running resistance", resistance.f_running_n, "N",
                   "F = F_H + F_N + F_S + F_SG",
                   {}, ["Acceleration term excluded"], REF_BELT),
                _q("Starting force", resistance.f_start_n, "N",
                   "F_start = F_running + F_A",
                   {}, ["Includes acceleration from rest"], REF_BELT),
                _q("Mass flow", resistance.mass_flow_kgs, "kg/s",
                   "m_dot = m_G*v",
                   {"material_mass_per_m": geometry.material_mass_per_m_kg,
                    "speed_m_s": conveyor.speed_m_s}, "", REF_BELT),
            ],
            warnings=list(resistance.warnings),
            status=resistance.status,
            inputs={"resistance": resistance.to_dict()},
        )

        # ---------- belt tension ----------
        tension = belt_tensions(resistance.f_running_n, 180.0, 0.30)
        analysis.sections["conveyor_tension"] = SectionResult(
            key="conveyor_tension",
            title="Belt tension at the drive pulley",
            quantities=[
                _q("Wrap angle", 180.0, "deg", "Assumed 180 deg for a simple drive",
                   {}, ["Replace with layout geometry if different"]),
                _q("Friction coefficient", 0.30, "-", "User/engineering assumption",
                   {}, ["Belt/pulley lag assumption"]),
                _q("Tension ratio", tension.tension_ratio, "-",
                   "R = exp(mu*theta)",
                   {"friction_coefficient": 0.30, "wrap_deg": 180.0},
                   ["Euler belt friction at slip limit"], REF_BELT),
                _q("Minimum tight-side tension", tension.t1_min_n, "N",
                   "T1 = F*R/(R-1)",
                   {"force_n": resistance.f_running_n,
                    "ratio": tension.tension_ratio}, "", REF_BELT),
                _q("Minimum slack-side tension", tension.t2_min_n, "N",
                   "T2 = T1 - F",
                   {"force_n": resistance.f_running_n,
                    "t1_n": tension.t1_min_n}, "", REF_BELT),
            ],
            warnings=list(tension.warnings),
            status=tension.status,
        )

        # ---------- belt selection ----------
        belt = select_belt(conveyor, geometry, tension)
        analysis.sections["belt_selection"] = SectionResult(
            key="belt_selection",
            title="Belt selection",
            quantities=[
                _q("Required width", belt.required_width_m, "m",
                   "From required cross-section and trough geometry",
                   {}, "", REF_BELT, belt.status),
                _q("Installed width", belt.installed_width_m, "m", "User input"),
                _q("Selected belt width",
                   belt.selected.width_m if belt.selected else 0.0, "m",
                   "Smallest catalogue width >= required width",
                   {}, ["Representative catalogue; verify with supplier"]),
                _q("Tension capacity",
                   belt.tension_capacity_n, "N",
                   "N_allow = allowable tension (N/mm) * width (mm)",
                   {}, ["Allowable working tension from catalogue"]),
                _q("Tension safety factor",
                   belt.tension_safety_factor if math.isfinite(belt.tension_safety_factor)
                   else 0.0, "-",
                   "SF = tension capacity / T1_min",
                   {"capacity_n": belt.tension_capacity_n,
                    "t1_min_n": tension.t1_min_n}, "", REF_BELT),
                _q("Capacity at selected width", belt.capacity_t_h, "t/h",
                   "Same capacity equation at selected width",
                   {"width_m": belt.selected.width_m if belt.selected else 0.0},
                   "", REF_BELT, belt.status),
            ],
            warnings=list(belt.warnings),
            status=belt.status,
        )

        # ---------- power requirement ----------
        if gearbox_spec.calculation_mode == "existing":
            eta_gearbox = gearbox_spec.existing_efficiency
        else:
            eta_gearbox = 1.0
            for stage in gearbox_spec.stages:
                eta_gearbox *= stage.efficiency
        eta_coupling = drive.coupling.efficiency
        p_belt = resistance.f_running_n * conveyor.speed_m_s
        p_motor_shaft = p_belt / (eta_gearbox * eta_coupling)
        analysis.sections["power_requirement"] = SectionResult(
            key="power_requirement",
            title="Power requirement",
            quantities=[
                _q("Belt power", p_belt, "W", "P_belt = F_running*v",
                   {"force_n": resistance.f_running_n,
                    "speed_m_s": conveyor.speed_m_s}, "", ""),
                _q("Gearbox efficiency", eta_gearbox, "-",
                   "Product of stage efficiencies",
                   {"stages": [s.efficiency for s in gearbox_spec.stages]},
                   ["Coupling efficiency assumed 1.0"], ""),
                _q("Motor shaft power", p_motor_shaft, "W",
                   "P_motor = P_belt/(eta_gearbox*eta_coupling)",
                   {"belt_power_w": p_belt,
                    "gearbox_efficiency": eta_gearbox}, "", ""),
            ],
        )

        # ---------- motor selection ----------
        omega_motor = 2.0 * math.pi * motor_spec.speed_rpm / 60.0
        acceleration_torque = startup.torque_acceleration_motor_nm
        motor = select_motor(
            p_motor_shaft, motor_spec, acceleration_torque,
            voltage_v=spec.drive.supply_voltage_v,
            supply_phases=motor_spec.supply_phases,
        )
        analysis.sections["motor_selection"] = SectionResult(
            key="motor_selection",
            title="Motor selection",
            quantities=[
                _q("Required shaft power", motor.required_shaft_power_kw, "kW",
                   "From power requirement",
                   {"shaft_power_w": p_motor_shaft}, "", ""),
                _q("Required rated power (with service factor)",
                   motor.required_rated_power_kw, "kW",
                   "P_rated >= P_shaft * service factor",
                   {"service_factor": motor_spec.service_factor}, "", ""),
                _q("Selected motor power",
                   motor.selected.power_kw if motor.selected else 0.0, "kW",
                   "Smallest catalogue size meeting the requirement",
                   {}, ["Generic catalogue; verify with manufacturer"]),
                _q("Motor rated torque", motor.rated_torque_nm, "N.m",
                   "T = P*60/(2*pi*n)",
                   {"power_kw": motor.selected.power_kw if motor.selected else 0.0,
                    "speed_rpm": motor_spec.speed_rpm}, "", ""),
                _q("Starting torque", motor.starting_torque_nm, "N.m",
                   "T_start = T_rated * starting torque ratio",
                   {}, ""),
                _q("Acceleration torque at motor", motor.acceleration_torque_nm,
                   "N.m", "T_acc=J_total*omega_motor/t_start",
                   {"total_inertia_kgm2": startup.total_inertia_reflected_kgm2,
                    "motor_rpm": motor_spec.speed_rpm,
                    "start_time_s": conveyor.start_time_s}, "", ""),
                _q("Starting margin", motor.starting_margin_nm, "N.m",
                   "T_start - (T_load + T_acc)",
                   {}, "", ""),
                _q("Supply voltage", spec.drive.supply_voltage_v, "V",
                   "User/input", {"supply_voltage_v": spec.drive.supply_voltage_v},
                   ["Three-phase default; single-phase also supported"]),
                _q("Motor input power", motor.input_power_kw, "kW",
                   "P_in = P_shaft/eta_motor",
                   {"shaft_power_kw": motor.required_shaft_power_kw,
                    "efficiency": motor.motor_efficiency}, "", ""),
                _q(f"Estimated line current ({'3-phase' if motor.supply_phases == 'three_phase' else 'single-phase'}, "
                   f"{spec.drive.supply_voltage_v:.0f} V)",
                   motor.current_a, "A",
                   ("I = P_in*1000/(sqrt(3)*V*PF)"
                    if motor.supply_phases == "three_phase"
                    else "I = P_in*1000/(V*PF)"),
                   {"voltage_v": spec.drive.supply_voltage_v,
                    "power_factor": (motor.selected.power_factor
                                    if motor.selected else None)},
                   ["Estimate only; use nameplate data"]),
            ],
            warnings=list(motor.warnings),
            status=motor.status,
        )

        # ---------- gearbox / gear design ----------
        pulley_radius = spec.pulley.drive_diameter_m / 2.0
        pulley_speed = (60.0 * conveyor.speed_m_s
                        / (math.pi * spec.pulley.drive_diameter_m))
        target_ratio = motor_spec.speed_rpm / pulley_speed
        input_torque = p_motor_shaft / omega_motor
        if gearbox_spec.calculation_mode == "existing":
            gearbox = use_existing_gearbox(
                input_torque_nm=input_torque,
                input_speed_rpm=motor_spec.speed_rpm,
                output_speed_rpm=gearbox_spec.existing_output_speed_rpm,
                efficiency=gearbox_spec.existing_efficiency,
                target_ratio=target_ratio,
            )
        else:
            gearbox = design_gearbox(
                gearbox_spec.stages, input_torque, motor_spec.speed_rpm,
                target_ratio=target_ratio,
            )
        analysis.sections["gearbox_design"] = SectionResult(
            key="gearbox_design",
            title=("Existing gearbox operating data" if gearbox_spec.calculation_mode == "existing"
                   else "Gearbox and gear design"),
            quantities=[
                _q("Total ratio", gearbox.total_ratio, "-",
                   ("n_in/n_out from existing gearbox data" if gearbox_spec.calculation_mode == "existing"
                    else "Product of stage tooth ratios"),
                   {"input_rpm": gearbox.input_speed_rpm,
                    "output_rpm": gearbox.output_speed_rpm}, "", ""),
                _q("Target ratio", target_ratio, "-",
                   "n_motor / n_pulley",
                   {"motor_rpm": motor_spec.speed_rpm,
                    "pulley_rpm": pulley_speed}, "", ""),
                _q("Input torque", gearbox.input_torque_nm, "N.m",
                   "T_in = P_motor/omega_motor",
                   {"power_w": p_motor_shaft, "motor_rpm": motor_spec.speed_rpm},
                   "", ""),
                _q("Output torque", gearbox.output_torque_nm, "N.m",
                   "T_out = T_in * ratio * efficiency",
                   {}, "", ""),
                _q("Output speed", gearbox.output_speed_rpm, "rpm",
                   "n_out = n_in / ratio",
                   {"input_rpm": gearbox_spec.input_speed_rpm,
                    "ratio": gearbox.total_ratio}, "", ""),
                _q("Efficiency", gearbox.efficiency, "-",
                   ("User-supplied overall gearbox efficiency" if gearbox_spec.calculation_mode == "existing"
                    else "Product of stage efficiencies"), {}, "", ""),
                _q("Power loss", gearbox.loss_w, "W",
                   "P_loss = P_in - P_out", {}, "", ""),
            ],
            warnings=list(gearbox.warnings),
            status=gearbox.status,
        )

        gear_quantities: List[QuantityResult] = []
        for stage in gearbox.stages:
            pair = stage.pair
            gear_quantities.extend([
                _q(f"Stage {stage.stage_index} tangential force",
                   pair.tangential_force_n, "N", "F_t = 2*T/d1",
                   {"torque_nm": stage.input_torque_nm,
                    "pinion_d_m": pair.pinion.pitch_diameter_m}, "", REF_GEAR),
                _q(f"Stage {stage.stage_index} pinion pitch diameter",
                   pair.pinion.pitch_diameter_m, "m",
                   "d1 = m*z1", {"module_m": pair.pinion.module_m,
                                 "teeth": pair.pinion.teeth}, "", REF_GEAR),
                _q(f"Stage {stage.stage_index} gear pitch diameter",
                   pair.gear.pitch_diameter_m, "m",
                   "d2 = m*z2", {"module_m": pair.gear.module_m,
                                 "teeth": pair.gear.teeth}, "", REF_GEAR),
                _q(f"Stage {stage.stage_index} radial force",
                   pair.radial_force_n, "N", "F_r = F_t/tan(psi)",
                   {"tangential_n": pair.tangential_force_n,
                    "helix_deg": pair.pinion.helix_angle_rad * 180.0 / math.pi},
                   ["Zero for a spur pair"], REF_GEAR),
                _q(f"Stage {stage.stage_index} axial force",
                   pair.axial_force_n, "N", "F_a = F_t*tan(psi)",
                   {"tangential_n": pair.tangential_force_n,
                    "helix_deg": pair.pinion.helix_angle_rad * 180.0 / math.pi},
                   ["Zero for a spur pair"], REF_GEAR),
                _q(f"Stage {stage.stage_index} bending stress (pinion)",
                   pair.bending_stress_pinion_pa, "Pa",
                   "sigma = F_t/(m*b*Y) [Lewis]",
                   {"module_m": pair.pinion.module_m,
                    "face_width_m": gearbox_spec.stages[stage.stage_index - 1].face_width_mm / 1000.0,
                    "form_factor": None},
                   ["Approximate Lewis form factor"], REF_GEAR, pair.status),
                _q(f"Stage {stage.stage_index} bending safety factor (pinion)",
                   pair.bending_safety_factor_pinion, "-",
                   "SF = Sy/sigma", {}, "", REF_GEAR, pair.status),
                _q(f"Stage {stage.stage_index} contact pressure",
                   pair.contact_pressure_pa, "Pa",
                   "Hertz line-contact pressure",
                   {"force_n": pair.tangential_force_n}, "",
                   REF_GEAR, pair.status),
                _q(f"Stage {stage.stage_index} contact safety factor",
                   pair.contact_safety_factor, "-",
                   "SF = allowable pressure/contact pressure",
                   {"allowable_pa": 800e6}, "", REF_GEAR, pair.status),
            ])
        analysis.sections["gear_design"] = SectionResult(
            key="gear_design",
            title=("Gear tooth calculations skipped (existing gearbox mode)"
                   if gearbox_spec.calculation_mode == "existing" else "Gear tooth checks"),
            quantities=gear_quantities,
            warnings=([ "Gear geometry and tooth checks are intentionally skipped: "
                        "the existing gearbox is represented by supplied input/output "
                        "speeds and overall efficiency." ]
                      if gearbox_spec.calculation_mode == "existing"
                      else [w for s in gearbox.stages for w in s.pair.warnings]),
            status=(STATUS_INFO if gearbox_spec.calculation_mode == "existing"
                    else STATUS_WARNING if any(s.pair.status != STATUS_OK
                                                for s in gearbox.stages) else STATUS_OK),
        )

        # ---------- power flow ----------
        flow = build_power_flow(
            motor_spec, gearbox, resistance.f_running_n, conveyor.speed_m_s,
            pulley_radius, eta_coupling,
        )
        analysis.sections["power_flow"] = SectionResult(
            key="power_flow",
            title="Power flow and torque balance",
            quantities=[
                _q("Motor shaft power", flow.motor_shaft_power_kw, "kW",
                   "P = P_belt/(eta_gb*eta_coupling)", {}, "", ""),
                _q("Gearbox output power", flow.gearbox_output_power_kw, "kW",
                   "P_out = P_in*eta_gb", {}, "", ""),
                _q("Pulley power", flow.pulley_power_kw, "kW",
                   "P = F*v", {}, "", ""),
                _q("Total losses", flow.total_loss_kw, "kW",
                   "P_in - P_pulley", {}, "", ""),
                _q("Gearbox output torque", flow.gearbox_output_torque_nm, "N.m",
                   "From stage torques", {}, "", ""),
                _q("Coupling output torque", flow.coupling_output_torque_nm,
                   "N.m", "T_coupling_out = T_gearbox_out*eta_coupling",
                   {"gearbox_output_torque_nm": flow.gearbox_output_torque_nm,
                    "coupling_efficiency": eta_coupling}, "", ""),
                _q("Pulley required torque", flow.pulley_required_torque_nm,
                   "N.m", "T = F*r",
                   {"force_n": resistance.f_running_n,
                    "pulley_radius_m": pulley_radius}, "", ""),
                _q("Torque imbalance", flow.torque_imbalance_nm, "N.m",
                   "T_coupling_out - T_pulley_req",
                   {"coupling_output_torque_nm": flow.coupling_output_torque_nm,
                    "pulley_required_torque_nm": flow.pulley_required_torque_nm},
                   "", "", flow.status),
            ],
            warnings=list(flow.warnings),
            status=flow.status,
        )

        # ---------- coupling ----------
        coupling = check_coupling(gearbox.output_torque_nm, drive.coupling)
        analysis.sections["coupling"] = SectionResult(
            key="coupling",
            title="Coupling check",
            quantities=[
                _q("Coupling efficiency", drive.coupling.efficiency, "-",
                   "User/input or rigid-coupling assumption",
                   {"coupling_type": drive.coupling.type}, ["Rigid=1.0"]),
                _q("Required coupling torque", coupling.required_torque_nm, "N.m",
                   "From gearbox output torque", {}, "", ""),
                _q("Rated coupling torque",
                   coupling.rated_torque_nm if coupling.rated_torque_nm is not None else 0.0,
                   "N.m", "User/catalogue input",
                   {}, ["Specify a rated torque"]),
                _q("Coupling safety factor",
                   coupling.safety_factor if coupling.safety_factor is not None else 0.0,
                   "-", "Rated/required", {}, "", "", coupling.status),
            ],
            warnings=list(coupling.warnings),
            status=coupling.status,
        )

        # ---------- shaft ----------
        positions = list(spec.shaft.bearing_positions_m)
        span = positions[-1] - positions[0]
        shaft_loads = list(spec.shaft.radial_loads)
        if not shaft_loads:
            position = spec.shaft.pulley_position_m
            if position is None:
                position = 0.70 * span
            position = min(max(position, positions[0]), positions[-1])
            shaft_loads = [RadialLoad(
                position_m=position,
                force_n=tension.t1_min_n + tension.t2_min_n,
                label="Drive pulley belt load",
            )]
        shaft = design_shaft(spec.shaft, gearbox.output_torque_nm, shaft_loads)
        analysis.sections["shaft_design"] = SectionResult(
            key="shaft_design",
            title="Shaft design and checks",
            quantities=[
                _q("Shaft diameter", shaft.diameter_m, "m",
                   "Iterative strength/deflection sizing",
                   {"torque_nm": gearbox.output_torque_nm,
                    "max_moment_nm": shaft.max_bending_moment_nm},
                   ["Solid circular shaft; keyway factor on torsion"],
                   REF_SHAFT, shaft.status),
                _q("Maximum bending moment", shaft.max_bending_moment_nm, "N.m",
                   "From simply supported beam reactions/loads",
                   {"loads": shaft.loads_n}, "", REF_SHAFT),
                _q("Bending stress", shaft.bending_stress_pa, "Pa",
                   "sigma_b = 32*M/(pi*d^3)", {"diameter_m": shaft.diameter_m},
                   "", REF_SHAFT),
                _q("Torsion shear stress", shaft.shear_stress_pa, "Pa",
                   "tau = 16*T/(pi*d^3)",
                   {"torque_nm": gearbox.output_torque_nm,
                    "diameter_m": shaft.diameter_m}, "", REF_SHAFT),
                _q("Equivalent stress", shaft.equivalent_stress_pa, "Pa",
                   "von Mises",
                   {"sigma_b": shaft.bending_stress_pa,
                    "tau": shaft.shear_stress_pa}, "", REF_SHAFT),
                _q("Static safety factor", shaft.safety_factor_static, "-",
                   "Sy/sigma_eq",
                   {"yield_pa": _material(spec.shaft.material).yield_strength_pa,
                    "equivalent_pa": shaft.equivalent_stress_pa},
                   "", REF_SHAFT, shaft.status),
                _q("Fatigue safety factor", shaft.safety_factor_fatigue, "-",
                   "Modified Goodman",
                   {"fatigue_enabled": spec.shaft.fatigue_enabled},
                   ["Alternating fraction is an assumption"],
                   REF_SHAFT, shaft.status),
                _q("Deflection", shaft.deflection_m * 1000.0, "mm",
                   "Numerical integration of M/EI",
                   {"diameter_m": shaft.diameter_m,
                    "span_m": shaft.length_m}, "", REF_SHAFT),
                _q("Twist", shaft.twist_deg, "deg",
                   "theta = T*L/(G*J)",
                   {"torque_nm": gearbox.output_torque_nm,
                    "diameter_m": shaft.diameter_m}, "", REF_SHAFT),
            ],
            warnings=list(shaft.warnings),
            status=shaft.status,
            inputs={"shaft": shaft.to_dict()},
        )

        # ---------- bearings ----------
        axial = list(spec.bearings.axial_loads_n)
        while len(axial) < 2:
            axial.append(0.0)
        designations = list(spec.bearings.designations)
        while len(designations) < 2:
            designations.append("")
        bearing_results = []
        for i, reaction in enumerate(shaft.reactions_n):
            bearing_results.append(select_bearing(
                radial_n=reaction,
                axial_n=axial[i] if i < len(axial) else 0.0,
                speed_rpm=gearbox.output_speed_rpm,
                bearing_type=spec.bearings.bearing_type,
                designation=designations[i] if i < len(designations) and designations[i] else None,
            ))
        analysis.sections["bearing_design"] = SectionResult(
            key="bearing_design",
            title="Bearing selection and life",
            quantities=[
                _q("Bearing 1 designation", bearing_results[0].designation, "-",
                   "Catalogue selection from load/speed",
                   {"radial_n": shaft.reactions_n[0],
                    "axial_n": axial[0]}, "", REF_BEARING,
                bearing_results[0].status),
                _q("Bearing 1 equivalent load",
                   bearing_results[0].equivalent_dynamic_load_n, "N",
                   "P = X*Fr + Y*Fa", {}, "", REF_BEARING),
                _q("Bearing 1 L10 life", bearing_results[0].l10_hours, "h",
                   "L10 = (C/P)^p*1e6; h = L10/(60*n)",
                   {"capacity_n": bearing_results[0].dynamic_capacity_n,
                    "load_n": bearing_results[0].equivalent_dynamic_load_n,
                    "speed_rpm": gearbox.output_speed_rpm}, "", REF_BEARING),
                _q("Bearing 1 static safety factor",
                   bearing_results[0].static_safety_factor, "-",
                   "SF = C0/P0", {}, "", REF_BEARING,
                bearing_results[0].status),
                _q("Bearing 2 designation", bearing_results[1].designation, "-",
                   "Catalogue selection from load/speed",
                   {"radial_n": shaft.reactions_n[1],
                    "axial_n": axial[1]}, "", REF_BEARING,
                bearing_results[1].status),
                _q("Bearing 2 equivalent load",
                   bearing_results[1].equivalent_dynamic_load_n, "N",
                   "P = X*Fr + Y*Fa", {}, "", REF_BEARING),
                _q("Bearing 2 L10 life", bearing_results[1].l10_hours, "h",
                   "L10 = (C/P)^p*1e6; h = L10/(60*n)",
                   {"capacity_n": bearing_results[1].dynamic_capacity_n,
                    "load_n": bearing_results[1].equivalent_dynamic_load_n,
                    "speed_rpm": gearbox.output_speed_rpm}, "", REF_BEARING),
                _q("Bearing 2 static safety factor",
                   bearing_results[1].static_safety_factor, "-",
                   "SF = C0/P0", {}, "", REF_BEARING,
                bearing_results[1].status),
            ],
            warnings=[* (w for b in bearing_results for w in b.warnings),
                      "Basic ISO 281 L10 life; variable load, reliability and "
                      "ISO 281 modification factors are not applied."],
            status=(STATUS_ERROR if any(b.status == STATUS_ERROR for b in bearing_results)
                    else STATUS_WARNING if any(b.status == STATUS_WARNING for b in bearing_results)
                    else STATUS_OK),
        )

        # ---------- pulley ----------
        pulley = drive_pulley(
            spec.pulley.drive_diameter_m, spec.pulley.drive_face_m,
            _material(spec.pulley.drive_material), spec.pulley.drive_lagging_mm,
            tension, resistance.f_running_n, 180.0,
            shell_thickness_mm=spec.pulley.shell_thickness_mm,
            end_disc_thickness_mm=spec.pulley.end_disc_thickness_mm,
            hub_diameter_m=spec.pulley.hub_diameter_m,
            hub_length_m=spec.pulley.hub_length_m,
        )
        analysis.sections["pulley_design"] = SectionResult(
            key="pulley_design",
            title="Drive pulley",
            quantities=[
                _q("Drive pulley diameter", pulley.diameter_m, "m", "User input"),
                _q("Tight-side tension", pulley.t1_n, "N", "From belt friction",
                   {}, "", REF_BELT),
                _q("Slack-side tension", pulley.t2_n, "N", "T2 = T1 - F",
                   {}, "", REF_BELT),
                _q("Pulley radial load", pulley.radial_load_n, "N",
                   "F_r=sqrt(T1^2+T2^2+2*T1*T2*cos(180-wrap))",
                   {"t1_n": pulley.t1_n, "t2_n": pulley.t2_n,
                    "wrap_deg": 180.0},
                   ["Vector sum of strand tensions; 180 deg gives T1+T2"],
                   REF_BELT),
                _q("Drive torque", pulley.torque_n_m, "N.m",
                   "T = F*r",
                   {"force_n": resistance.f_running_n,
                    "radius_m": pulley.radius_m}, "", ""),
                _q("Pulley shell mass", pulley.mass_components.get("shell_kg", 0.0),
                   "kg", "Ring volume*density",
                   {"diameter_m": pulley.diameter_m,
                    "face_m": pulley.face_m},
                   ["Preliminary shell geometry"]),
                _q("Pulley end-disc mass",
                   pulley.mass_components.get("end_discs_kg", 0.0), "kg",
                   "2 solid discs",
                   {"diameter_m": pulley.diameter_m,
                    "face_m": pulley.face_m}, ["Preliminary geometry"]),
                _q("Pulley hub mass", pulley.mass_components.get("hub_kg", 0.0),
                   "kg", "Hub cylinder", {"diameter_m": pulley.diameter_m},
                   ["Preliminary hub geometry"]),
                _q("Pulley lagging mass",
                   pulley.mass_components.get("lagging_kg", 0.0), "kg",
                   "Ring volume*density", {"lagging_mm": pulley.lagging_mm},
                   ["Lagging density assumption"]),
                _q("Pulley mass", pulley.mass_kg, "kg",
                   "Shell+discs+hub+lagging",
                   {"components": pulley.mass_components}, [""]),
                _q("Pulley mass inertia", pulley.inertia_kgm2, "kg.m2",
                   "Sum of component inertias",
                   {"mass_components": pulley.mass_components},
                   ["Solid-ring/solid-disc approximations"]),
            ],
            warnings=list(pulley.warnings),
            status=pulley.status,
        )

        # ---------- idler rollers ----------
        load_per_metre = (geometry.belt_mass_per_m_kg
                          + geometry.material_mass_per_m_kg) * GRAVITY
        roller = idler_roller(
            spec.pulley.idler_diameter_m, spec.pulley.idler_face_m,
            spec.pulley.idler_spacing_m, load_per_metre,
            _material(spec.pulley.idler_material), conveyor.length_m,
        )
        analysis.sections["roller_design"] = SectionResult(
            key="roller_design",
            title="Idler rollers",
            quantities=[
                _q("Roller diameter", roller.diameter_m, "m", "User input"),
                _q("Roller spacing", roller.spacing_m, "m", "User input"),
                _q("Load per roller", roller.load_per_roll_n, "N",
                   "P = w*spacing",
                   {"load_per_metre_n": load_per_metre,
                    "spacing_m": roller.spacing_m}, "", ""),
                _q("Number of rollers", roller.number_of_rollers, "-",
                   "ceil(L/spacing)", {"length_m": conveyor.length_m},
                   "", ""),
                _q("Roller bending stress", roller.bending_stress_pa, "Pa",
                   "M = P*face/4; sigma = 32M/(pi*d^3)",
                   {"load_n": roller.load_per_roll_n,
                    "face_m": roller.face_m}, "", ""),
                _q("Roller safety factor", roller.safety_factor, "-",
                   "Sy/sigma", {}, "", ""),
            ],
            warnings=list(roller.warnings),
            status=roller.status,
        )

        # ---------- frame ----------
        frame = design_frame(spec.frame, load_per_metre)
        analysis.sections["frame_design"] = SectionResult(
            key="frame_design",
            title="Frame/chassis beam",
            quantities=[
                _q("Span", frame.span_m, "m", "User input"),
                _q("Load per metre", frame.udl_n_per_m, "N/m",
                   "W = belt+material load + section self-weight",
                   {"load_per_metre_n": load_per_metre,
                    "include_self_weight": spec.frame.include_self_weight},
                   "", ""),
                _q("Maximum bending moment", frame.max_bending_moment_nm, "N.m",
                   "M = w*L^2/8", {}, "", ""),
                _q("Bending stress", frame.bending_stress_pa, "Pa",
                   "sigma = M/S", {}, "", ""),
                _q("Safety factor", frame.safety_factor, "-",
                   "Sy/sigma", {}, "", "", frame.status),
                _q("Deflection", frame.deflection_m * 1000.0, "mm",
                   "5*w*L^4/(384*E*I)",
                   {"span_m": frame.span_m}, "", ""),
                _q("Deflection limit", frame.deflection_limit_m * 1000.0, "mm",
                   "L/250", {"span_m": frame.span_m}, "", ""),
            ],
            warnings=[*frame.warnings,
                      "UDL beam only; point loads, drive loads and local "
                      "buckling are not modelled."],
            status=frame.status,
            inputs={"section": frame.section, "calculation": frame.to_dict()},
        )

        # ---------- verification / aggregate ----------
        checks = [
            ("Shaft static SF", shaft.safety_factor_static, 1.0),
            ("Shaft fatigue SF", shaft.safety_factor_fatigue, 1.0),
            ("Frame SF", frame.safety_factor, spec.frame.safety_factor),
            ("Bearing 1 static SF", bearing_results[0].static_safety_factor, 2.0),
            ("Bearing 2 static SF", bearing_results[1].static_safety_factor, 2.0),
            ("Motor starting margin (N.m)",
             motor.starting_margin_nm, 0.0),
        ]
        for stage in gearbox.stages:
            checks.append((
                f"Gear {stage.stage_index} bending SF",
                stage.pair.bending_safety_factor_pinion, 1.5,
            ))
            checks.append((
                f"Gear {stage.stage_index} contact SF",
                stage.pair.contact_safety_factor, 1.2,
            ))
        verification: List[QuantityResult] = []
        for name, value, target in checks:
            status = STATUS_OK
            if value < 1.0:
                status = STATUS_ERROR
            elif value < target:
                status = STATUS_WARNING
            verification.append(_q(name, value, "-",
                                  "Compared with the required minimum",
                                  {"target": target}, "", "", status))
        if belt.tension_safety_factor != math.inf:
            verification.append(_q(
                "Belt tension safety factor", belt.tension_safety_factor, "-",
                "Capacity/T1_min", {}, "", REF_BELT,
                STATUS_OK if belt.tension_safety_factor >= 1.5 else STATUS_WARNING,
            ))
        verification.append(_q(
            "Capacity utilisation", capacity.utilisation, "-",
            "Required/capacity", {}, "", "",
            STATUS_OK if capacity.utilisation <= 1.0 else STATUS_WARNING,
        ))
        if spec.options.include_mecheng_cross_check:
            try:
                mecheng_vm = mecheng_adapter.von_mises_cross_check(
                    shaft.bending_stress_pa, shaft.shear_stress_pa
                )
                diff = abs(mecheng_vm - shaft.equivalent_stress_pa)
                verification.append(_q(
                    "MechEng von Mises cross-check",
                    mecheng_vm, "Pa",
                    "MechEng StressAnalyzer on (sigma_b, tau)",
                    {"ces_equivalent_pa": shaft.equivalent_stress_pa},
                    ["Independent library cross-check"],
                    "MechEng (MIT)",
                    STATUS_OK if diff <= max(1.0, 1e-6 * shaft.equivalent_stress_pa)
                    else STATUS_WARNING,
                ))
                if diff > max(1.0, 1e-6 * shaft.equivalent_stress_pa):
                    analysis.warnings.append(
                        f"MechEng von Mises differs from CES by {diff:.3g} Pa."
                    )
            except mecheng_adapter.MechEngUnavailable as exc:
                verification.append(_q(
                    "MechEng cross-check", 0.0, "-",
                    "Not available", {}, [str(exc)],
                    "MechEng (MIT)", STATUS_INFO,
                ))
                analysis.warnings.append(
                    "MechEng cross-check skipped: MechEng is not available."
                )
        analysis.sections["verification"] = SectionResult(
            key="verification",
            title="Verification summary",
            quantities=verification,
            status=(STATUS_ERROR if any(q.status == STATUS_ERROR for q in verification)
                    else STATUS_WARNING if any(q.status == STATUS_WARNING for q in verification)
                    else STATUS_OK),
        )

        # ---------- aggregate warnings/errors ----------
        for section in analysis.sections.values():
            analysis.warnings.extend(section.warnings)
            if section.status == STATUS_ERROR:
                analysis.errors.extend(f"{section.title}: {w}" for w in section.warnings)
        # De-duplicate while preserving order.
        analysis.warnings = list(dict.fromkeys(analysis.warnings))
        analysis.errors = list(dict.fromkeys(analysis.errors))
        return analysis


def _material(name: str):
    from .core.materials import MaterialLibrary

    return MaterialLibrary.get(name)


def analyze_system(spec: SystemInput) -> SystemAnalysis:
    return ConveyorEngine().analyze(spec)