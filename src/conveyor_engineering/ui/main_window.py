"""PySide6 desktop interface for the Conveyor Engineering System.

The GUI contains a single input form and nine navigation pages.  Every
"calculate" action calls the same :func:`conveyor_engineering.engine.analyze_system`
used by the CLI/tests; no formula lives in the view.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QMainWindow,
    QWidget,
)

from ..core.data_models import (
    AnalysisOptions,
    BearingSpec,
    ConveyorSpec,
    CouplingSpec,
    DriveSpec,
    FrameSpec,
    GearStage,
    GearboxSpec,
    MotorSpec,
    ProjectMeta,
    PulleySpec,
    RadialLoad,
    ShaftSpec,
    SystemInput,
)
from ..core.materials import MaterialLibrary
from ..core.results import STATUS_ERROR, STATUS_OK, STATUS_WARNING
from ..engine import analyze_system
from ..mechanical.frame import FRAME_SECTIONS
from ..reporting import export_excel, export_pdf
from ..reporting.charts import make_charts
from ..specification.project import append_history, load_project, save_project


def _fmt(value: float, unit: str = "") -> str:
    if value is None:
        return "-"
    if value != value or value in (float("inf"), float("-inf")):
        return "inf"
    text = f"{value:.6g}"
    return f"{text} {unit}".strip()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Conveyor Engineering System (CES)")
        self.resize(1280, 820)
        self.spec = SystemInput()
        self.analysis: Optional[SystemAnalysis] = None
        self.fields: dict[str, QWidget] = {}
        self.results: dict[str, tuple[QTableWidget, QTextEdit]] = {}

        self._build_ui()
        self._set_fields_from_spec(self.spec)

    # ---------- UI construction ----------
    def _build_ui(self) -> None:
        central = QWidget()
        outer = QHBoxLayout(central)
        navigation = QListWidget()
        navigation.setFixedWidth(230)
        pages = [
            "Dashboard",
            "Conveyor Specification",
            "Conveyor Mechanics",
            "Motor Selection",
            "Gearbox Design",
            "Shaft & Bearing",
            "Pulley & Roller",
            "System Verification",
            "Engineering Reports",
        ]
        for page in pages:
            navigation.addItem(page)
        navigation.currentRowChanged.connect(self._navigate)

        self.stack = QStackedWidget()
        self.dashboard = self._build_dashboard()
        self.specimen = self._build_specification()
        self.mechanics = self._build_result_page(
            "Conveyor mechanics",
            ["conveyor_capacity", "conveyor_resistance",
             "conveyor_tension", "belt_selection"],
        )
        self.motor_page = self._build_result_page(
            "Motor and power flow",
            ["power_requirement", "motor_selection", "gearbox_design",
             "power_flow"],
        )
        self.gearbox_page = self._build_result_page(
            "Gearbox and gear design",
            ["gearbox_design", "gear_design", "coupling"],
        )
        self.shaft_page = self._build_result_page(
            "Shaft and bearing design",
            ["shaft_design", "bearing_design"],
        )
        self.pulley_page = self._build_result_page(
            "Pulley, roller and frame design",
            ["pulley_design", "roller_design", "frame_design"],
        )
        self.verification_page = self._build_result_page(
            "System verification",
            ["verification"],
        )
        self.reports = self._build_reports()

        for page in (
            self.dashboard, self.specimen, self.mechanics, self.motor_page,
            self.gearbox_page, self.shaft_page, self.pulley_page,
            self.verification_page, self.reports,
        ):
            self.stack.addWidget(page)

        outer.addWidget(navigation)
        outer.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage("Ready. Enter data or load the example, then press Calculate.")
        navigation.setCurrentRow(0)

    def _build_dashboard(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("Dashboard")
        title.setFont(QFont("Sans Serif", 18, QFont.Bold))
        layout.addWidget(title)

        self.project_label = QLabel("")
        self.status_label = QLabel("No calculation yet.")
        self.project_label.setWordWrap(True)
        self.status_label.setWordWrap(True)
        layout.addWidget(self.project_label)
        layout.addWidget(self.status_label)

        self.key_table = QTableWidget(0, 2)
        self.key_table.setHorizontalHeaderLabels(["Quantity", "Value"])
        self.key_table.setColumnWidth(0, 320)
        self.key_table.setColumnWidth(1, 320)
        layout.addWidget(self.key_table)

        buttons = QWidget()
        row = QHBoxLayout(buttons)
        self.calculate_button = QPushButton("Calculate all")
        self.save_button = QPushButton("Save project")
        self.open_button = QPushButton("Open project")
        self.pdf_button = QPushButton("Export PDF")
        self.excel_button = QPushButton("Export Excel")
        self.history_button = QPushButton("Save history")
        for button in (
            self.calculate_button, self.save_button, self.open_button,
            self.pdf_button, self.excel_button, self.history_button,
        ):
            row.addWidget(button)
        layout.addWidget(buttons)

        self.chart_canvas = FigureCanvasQTAgg(Figure(figsize=(6.0, 2.2)))
        self.chart_canvas.setMinimumHeight(220)
        layout.addWidget(QLabel("Safety-factor chart"))
        layout.addWidget(self.chart_canvas, 2)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(160)
        layout.addWidget(QLabel("Calculation log / warnings"))
        layout.addWidget(self.log, 1)

        self.calculate_button.clicked.connect(self._calculate)
        self.save_button.clicked.connect(self._save_project)
        self.open_button.clicked.connect(self._open_project)
        self.pdf_button.clicked.connect(self._export_pdf)
        self.excel_button.clicked.connect(self._export_excel)
        self.history_button.clicked.connect(self._save_history)
        return page

    def _build_specification(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("Conveyor and drivetrain specification")
        title.setFont(QFont("Sans Serif", 16, QFont.Bold))
        layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        form = QFormLayout(container)
        # Keep Python references alive: PySide6 deletes a layout wrapper when
        # its last Python reference disappears unless the widget owns it.
        self._spec_container = container
        self._spec_form = form
        self._spec_scroll = scroll

        conveyor_group = QGroupBox("Conveyor")
        conveyor_form = QFormLayout(conveyor_group)
        self._add_double(conveyor_form, "length_m", "Length (m)", 12.0, 0.1, 500.0, 0.1)
        self._add_double(conveyor_form, "belt_width_m", "Belt width (m)", 1.0, 0.2, 5.0, 0.05)
        self._add_double(conveyor_form, "speed_m_s", "Belt speed (m/s)", 1.5, 0.05, 10.0, 0.05)
        self._add_double(conveyor_form, "throughput_t_h", "Throughput (t/h)", 200.0, 1, 20000, 1)
        self._add_double(conveyor_form, "bulk_density_kgm3", "Bulk density (kg/m3)", 1600.0, 10, 3000, 10)
        self._add_double(conveyor_form, "fill_factor", "Fill factor", 0.90, 0.1, 1.0, 0.01)
        self._add_double(conveyor_form, "troughing_angle_deg", "Troughing angle (deg)", 20.0, 0, 45, 1)
        self._add_double(conveyor_form, "surcharge_angle_deg", "Surcharge angle (deg)", 0.0, 0, 30, 1)
        self._add_double(conveyor_form, "friction_factor", "Friction factor", 0.03, 0.001, 0.5, 0.001)
        self._add_double(conveyor_form, "secondary_friction_factor",
                         "Secondary friction factor", 0.02, 0, 0.5, 0.001)
        self._add_double(conveyor_form, "incline_height_m", "Incline height (m)", 0.0, 0, 200, 0.1)
        self._add_double(conveyor_form, "belt_thickness_mm", "Belt thickness (mm)", 8.0, 1, 50, 0.5)
        self._add_double(conveyor_form, "belt_density_kgm3", "Belt density (kg/m3)", 1100.0, 300, 2000, 10)
        self._add_double(conveyor_form, "idler_spacing_m", "Idler spacing (m)", 1.2, 0.2, 10, 0.1)
        conveyor_form.addRow(QLabel(
            "Belt mass per metre is calculated from thickness, width and density; "
            "material mass per metre is calculated from throughput and speed."
        ))
        form.addRow(conveyor_group)

        drive_group = QGroupBox("Drive")
        drive_form = QFormLayout(drive_group)
        self._add_double(drive_form, "motor_power_kw", "Motor power (kW, 0 = catalogue)",
                        0.0, 0, 100, 0.01)
        self._add_double(drive_form, "motor_speed_rpm", "Motor speed (rpm)", 1450, 1, 5000, 1)
        self._add_double(drive_form, "motor_efficiency", "Motor efficiency", 0.90, 0.1, 1.0, 0.005)
        self._add_double(drive_form, "service_factor", "Service factor", 1.25, 1.01, 3.0, 0.01)
        self._add_int(drive_form, "s1_pinion", "Stage 1 pinion teeth", 20, 12, 300)
        self._add_int(drive_form, "s1_gear", "Stage 1 gear teeth", 84, 12, 1000)
        self._add_double(drive_form, "s1_module", "Stage 1 module (mm)", 2.5, 0.2, 10, 0.1)
        self._add_double(drive_form, "s1_face", "Stage 1 face width (mm)", 30, 5, 200, 1)
        self._add_int(drive_form, "s2_pinion", "Stage 2 pinion teeth", 25, 12, 300)
        self._add_int(drive_form, "s2_gear", "Stage 2 gear teeth", 90, 12, 1000)
        self._add_double(drive_form, "s2_module", "Stage 2 module (mm)", 3.0, 0.2, 10, 0.1)
        self._add_double(drive_form, "s2_face", "Stage 2 face width (mm)", 40, 5, 200, 1)
        self._add_double(drive_form, "coupling_rated", "Coupling rated torque (N.m)", 100.0, 1, 100000, 1)
        drive_form.addRow(QLabel("Two gear stages are used; the actual ratio is the product of tooth counts."))
        form.addRow(drive_group)

        shaft_group = QGroupBox("Shaft, bearings and pulley/frame")
        shaft_form = QFormLayout(shaft_group)
        self._add_double(shaft_form, "shaft_pos1", "Bearing 1 position (m)", 0.0, 0, 100, 0.05)
        self._add_double(shaft_form, "shaft_pos2", "Bearing 2 position (m)", 1.2, 0.1, 200, 0.05)
        self._add_double(shaft_form, "load_pos", "Radial load position (m)", 0.9, 0, 200, 0.05)
        self._add_double(shaft_form, "load_force", "Radial load (N)", 614.0, 0, 1e7, 1)
        self._add_double(shaft_form, "keyway_depth", "Keyway depth (mm)", 3.0, 0, 30, 0.5)
        self._add_double(shaft_form, "keyway_width", "Keyway width (mm)", 8.0, 1, 40, 0.5)
        self._add_double(shaft_form, "shaft_sf", "Shaft safety factor target", 2.0, 1.01, 5, 0.1)
        self._add_double(shaft_form, "max_deflection_mm", "Max deflection allowance (mm, 0 = none)",
                        0.0, 0, 5000, 1)
        materials = MaterialLibrary.list_names()
        self.material_combo = self._add_combo(shaft_form, "shaft_material", "Shaft material", materials,
                                             "S355J2")
        frame_items = list(FRAME_SECTIONS)
        self.frame_combo = self._add_combo(shaft_form, "frame_section", "Frame section",
                                          frame_items, "HEA-200")
        self._add_double(shaft_form, "frame_span", "Frame span (m)", 6.0, 0.1, 100, 0.1)
        self._add_double(shaft_form, "frame_sf", "Frame safety factor", 2.0, 1.01, 5, 0.1)
        self._add_double(shaft_form, "drive_dia", "Drive pulley diameter (m)", 0.3, 0.05, 5, 0.01)
        self._add_double(shaft_form, "drive_face", "Drive pulley face (m)", 0.15, 0.02, 2, 0.01)
        self._add_double(shaft_form, "idler_dia", "Idler diameter (m)", 0.12, 0.02, 1, 0.005)
        self._add_double(shaft_form, "idler_face", "Idler face (m)", 0.02, 0.005, 0.2, 0.005)
        self._add_double(shaft_form, "idler_spacing", "Idler spacing (m)", 1.2, 0.2, 10, 0.1)
        shaft_form.addRow(QLabel("If the radial load is 0 N, CES synthesizes a pulley load at "
                                "the shaft span (70% by default)."))
        form.addRow(shaft_group)

        buttons = QWidget()
        row = QHBoxLayout(buttons)
        self.example_button = QPushButton("Load example")
        self.reset_button = QPushButton("Reset defaults")
        self.spec_calculate = QPushButton("Calculate all")
        row.addWidget(self.example_button)
        row.addWidget(self.reset_button)
        row.addWidget(self.spec_calculate)
        layout.addWidget(buttons)
        layout.addWidget(scroll, 1)

        self.example_button.clicked.connect(self._load_example)
        self.reset_button.clicked.connect(self._reset_defaults)
        self.spec_calculate.clicked.connect(self._calculate)
        return page

    def _build_result_page(self, title: str, section_keys: list[str]):
        page = QWidget()
        layout = QVBoxLayout(page)
        label = QLabel(title)
        label.setFont(QFont("Sans Serif", 16, QFont.Bold))
        layout.addWidget(label)
        table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(["Section", "Quantity", "Value", "Status"])
        table.setColumnWidth(0, 220)
        table.setColumnWidth(1, 320)
        table.setColumnWidth(2, 260)
        table.setColumnWidth(3, 120)
        layout.addWidget(table, 1)
        log = QTextEdit()
        log.setReadOnly(True)
        layout.addWidget(QLabel("Section warnings / notes"))
        layout.addWidget(log, 1)
        self.results[title] = (table, log)
        return page

    def _build_reports(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("Engineering reports")
        title.setFont(QFont("Sans Serif", 16, QFont.Bold))
        layout.addWidget(title)
        layout.addWidget(QLabel(
            "Reports are generated from the last completed calculation. "
            "PDF includes formulas, intermediate inputs, assumptions, verification "
            "and a bill of materials. Excel contains input/calculation/verification sheets."
        ))
        buttons = QWidget()
        row = QHBoxLayout(buttons)
        self.pdf_button2 = QPushButton("Export PDF...")
        self.excel_button2 = QPushButton("Export Excel...")
        self.history_button2 = QPushButton("Save calculation history")
        for button in (self.pdf_button2, self.excel_button2, self.history_button2):
            row.addWidget(button)
        layout.addWidget(buttons)
        self.report_path = QLabel("No report exported yet.")
        self.report_path.setWordWrap(True)
        layout.addWidget(self.report_path)
        self.pdf_button2.clicked.connect(self._export_pdf)
        self.excel_button2.clicked.connect(self._export_excel)
        self.history_button2.clicked.connect(self._save_history)
        return page

    def _add_double(self, form: QFormLayout, key: str, label: str, value: float,
                    minimum: float, maximum: float, step: float) -> None:
        spin = QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setSingleStep(step)
        spin.setValue(value)
        spin.setDecimals(6)
        form.addRow(label, spin)
        self.fields[key] = spin

    def _add_int(self, form: QFormLayout, key: str, label: str, value: int,
                minimum: int, maximum: int) -> None:
        spin = QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setSingleStep(1)
        spin.setValue(value)
        spin.setDecimals(0)
        form.addRow(label, spin)
        self.fields[key] = spin

    def _add_combo(self, form: QFormLayout, key: str, label: str,
                  items: list[str], current: str) -> QComboBox:
        combo = QComboBox()
        combo.addItems(items)
        if current in items:
            combo.setCurrentIndex(items.index(current))
        form.addRow(label, combo)
        self.fields[key] = combo
        return combo

    # ---------- data collection ----------
    def _collect_spec(self) -> SystemInput:
        f = self.fields
        stages = [
            GearStage(
                teeth_pinion=int(round(f["s1_pinion"].value())),
                teeth_gear=int(round(f["s1_gear"].value())),
                module_mm=float(f["s1_module"].value()),
                face_width_mm=float(f["s1_face"].value()),
            ),
            GearStage(
                teeth_pinion=int(round(f["s2_pinion"].value())),
                teeth_gear=int(round(f["s2_gear"].value())),
                module_mm=float(f["s2_module"].value()),
                face_width_mm=float(f["s2_face"].value()),
            ),
        ]
        motor_power = float(f["motor_power_kw"].value())
        positions = [float(f["shaft_pos1"].value()), float(f["shaft_pos2"].value())]
        load_force = float(f["load_force"].value())
        loads = []
        if load_force > 0:
            loads.append(RadialLoad(
                position_m=float(f["load_pos"].value()),
                force_n=load_force,
                label="Drive pulley",
            ))
        shaft = ShaftSpec(
            bearing_positions_m=positions,
            radial_loads=loads,
            material=str(f["shaft_material"].currentText()),
            keyway_depth_mm=float(f["keyway_depth"].value()),
            keyway_width_mm=float(f["keyway_width"].value()),
            safety_factor_target=float(f["shaft_sf"].value()),
            max_deflection_allow_mm=(
                float(f["max_deflection_mm"].value())
                if float(f["max_deflection_mm"].value()) > 0 else None
            ),
        )
        return SystemInput(
            project=ProjectMeta(name="Conveyor Engineering System"),
            conveyor=ConveyorSpec(
                length_m=float(f["length_m"].value()),
                belt_width_m=float(f["belt_width_m"].value()),
                speed_m_s=float(f["speed_m_s"].value()),
                throughput_t_h=float(f["throughput_t_h"].value()),
                bulk_density_kgm3=float(f["bulk_density_kgm3"].value()),
                fill_factor=float(f["fill_factor"].value()),
                troughing_angle_deg=float(f["troughing_angle_deg"].value()),
                surcharge_angle_deg=float(f["surcharge_angle_deg"].value()),
                friction_factor=float(f["friction_factor"].value()),
                secondary_friction_factor=float(f["secondary_friction_factor"].value()),
                incline_height_m=float(f["incline_height_m"].value()),
                belt_thickness_mm=float(f["belt_thickness_mm"].value()),
                belt_density_kgm3=float(f["belt_density_kgm3"].value()),
                idler_spacing_m=float(f["idler_spacing"].value()),
            ),
            drive=DriveSpec(
                motor=MotorSpec(
                    power_kw=(motor_power if motor_power > 0 else None),
                    speed_rpm=float(f["motor_speed_rpm"].value()),
                    efficiency=float(f["motor_efficiency"].value()),
                    service_factor=float(f["service_factor"].value()),
                ),
                gearbox=GearboxSpec(stages=stages),
                coupling=CouplingSpec(
                    rated_torque_nm=float(f["coupling_rated"].value())
                ),
            ),
            shaft=shaft,
            bearings=BearingSpec(positions_m=positions),
            pulley=PulleySpec(
                drive_diameter_m=float(f["drive_dia"].value()),
                drive_face_m=float(f["drive_face"].value()),
                idler_diameter_m=float(f["idler_dia"].value()),
                idler_face_m=float(f["idler_face"].value()),
                idler_spacing_m=float(f["idler_spacing"].value()),
            ),
            frame=FrameSpec(
                span_m=float(f["frame_span"].value()),
                section=str(f["frame_section"].currentText()),
                safety_factor=float(f["frame_sf"].value()),
            ),
            options=AnalysisOptions(include_mecheng_cross_check=True),
        )

    def _set_fields_from_spec(self, spec: SystemInput) -> None:
        c = spec.conveyor
        d = spec.drive
        s = spec.shaft
        p = spec.pulley
        values = {
            "length_m": c.length_m,
            "belt_width_m": c.belt_width_m,
            "speed_m_s": c.speed_m_s,
            "throughput_t_h": c.throughput_t_h,
            "bulk_density_kgm3": c.bulk_density_kgm3,
            "fill_factor": c.fill_factor,
            "troughing_angle_deg": c.troughing_angle_deg,
            "surcharge_angle_deg": c.surcharge_angle_deg,
            "friction_factor": c.friction_factor,
            "secondary_friction_factor": c.secondary_friction_factor,
            "incline_height_m": c.incline_height_m,
            "belt_thickness_mm": c.belt_thickness_mm,
            "belt_density_kgm3": c.belt_density_kgm3,
            "idler_spacing": c.idler_spacing_m,
            "motor_power_kw": d.motor.power_kw or 0.0,
            "motor_speed_rpm": d.motor.speed_rpm,
            "motor_efficiency": d.motor.efficiency,
            "service_factor": d.motor.service_factor,
            "s1_pinion": spec.drive.gearbox.stages[0].teeth_pinion,
            "s1_gear": spec.drive.gearbox.stages[0].teeth_gear,
            "s1_module": spec.drive.gearbox.stages[0].module_mm,
            "s1_face": spec.drive.gearbox.stages[0].face_width_mm,
            "s2_pinion": (spec.drive.gearbox.stages[1].teeth_pinion
                          if len(spec.drive.gearbox.stages) > 1 else 25),
            "s2_gear": (spec.drive.gearbox.stages[1].teeth_gear
                        if len(spec.drive.gearbox.stages) > 1 else 90),
            "s2_module": (spec.drive.gearbox.stages[1].module_mm
                          if len(spec.drive.gearbox.stages) > 1 else 3.0),
            "s2_face": (spec.drive.gearbox.stages[1].face_width_mm
                        if len(spec.drive.gearbox.stages) > 1 else 40.0),
            "coupling_rated": d.coupling.rated_torque_nm or 0.0,
            "shaft_pos1": s.bearing_positions_m[0],
            "shaft_pos2": s.bearing_positions_m[-1],
            "load_pos": s.radial_loads[0].position_m if s.radial_loads else 0.7 * (
                s.bearing_positions_m[-1] - s.bearing_positions_m[0]
            ),
            "load_force": s.radial_loads[0].force_n if s.radial_loads else 0.0,
            "keyway_depth": s.keyway_depth_mm,
            "keyway_width": s.keyway_width_mm,
            "shaft_sf": s.safety_factor_target,
            "max_deflection_mm": s.max_deflection_allow_mm or 0.0,
            "drive_dia": p.drive_diameter_m,
            "drive_face": p.drive_face_m,
            "idler_dia": p.idler_diameter_m,
            "idler_face": p.idler_face_m,
            "frame_span": spec.frame.span_m,
            "frame_sf": spec.frame.safety_factor,
        }
        for key, value in values.items():
            widget = self.fields.get(key)
            if isinstance(widget, QDoubleSpinBox):
                widget.setValue(float(value))
        if s.material in [self.fields["shaft_material"].itemText(i)
                          for i in range(self.fields["shaft_material"].count())]:
            self.fields["shaft_material"].setCurrentText(s.material)
        if spec.frame.section in [self.fields["frame_section"].itemText(i)
                                  for i in range(self.fields["frame_section"].count())]:
            self.fields["frame_section"].setCurrentText(spec.frame.section)

    # ---------- actions ----------
    def _calculate(self) -> None:
        try:
            self.spec = self._collect_spec()
            self.analysis = analyze_system(self.spec)
        except Exception as exc:
            QMessageBox.critical(self, "Calculation error", str(exc))
            self.statusBar().showMessage("Calculation failed.")
            return
        self._refresh_dashboard()
        self._refresh_results()
        charts = make_charts(self.analysis)
        if "safety_factors" in charts:
            self.chart_canvas.figure = charts["safety_factors"]
            self.chart_canvas.draw()
        self.statusBar().showMessage(
            f"Calculation {'OK' if self.analysis.ok() else 'with errors/warnings'} "
            f"({len(self.analysis.warnings)} warnings, {len(self.analysis.errors)} errors)."
        )
        self.log.setPlainText(self._log_text())

    def _log_text(self) -> str:
        if self.analysis is None:
            return "No calculation."
        lines = [f"Status: {'OK' if self.analysis.ok() else 'CHECK REQUIRED'}"]
        lines.extend(f"WARNING: {w}" for w in self.analysis.warnings)
        lines.extend(f"ERROR: {e}" for e in self.analysis.errors)
        for section in self.analysis.sections.values():
            if section.warnings:
                lines.append(f"[{section.title}]")
                lines.extend(f"  - {w}" for w in section.warnings)
        return "\n".join(lines) if lines else "Calculation completed without warnings."

    def _refresh_dashboard(self) -> None:
        if self.analysis is None:
            return
        a = self.analysis
        self.project_label.setText(
            f"{a.input.project.name}\n"
            f"{a.input.project.client or 'No client'} | "
            f"{a.input.project.project_number or 'no project number'}"
        )
        self.status_label.setText(
            f"Status: {'OK' if a.ok() else 'CHECK REQUIRED'}  |  "
            f"Warnings: {len(a.warnings)}  |  Errors: {len(a.errors)}"
        )
        rows = [
            ("Total ratio", _fmt(a.value("gearbox_design", "Total ratio"), "-")),
            ("Selected motor power (kW)",
             _fmt(a.value("motor_selection", "Selected motor power"), "kW")),
            ("Gearbox output torque (N.m)",
             _fmt(a.value("power_flow", "Gearbox output torque"), "N.m")),
            ("Shaft diameter (mm)",
             _fmt(a.value("shaft_design", "Shaft diameter") * 1000.0, "mm")),
            ("Shaft static SF",
             _fmt(a.value("shaft_design", "Static safety factor"), "-")),
            ("Shaft fatigue SF",
             _fmt(a.value("shaft_design", "Fatigue safety factor"), "-")),
            ("Bearing 1 L10 (h)",
             _fmt(a.value("bearing_design", "Bearing 1 L10 life"), "h")),
            ("Frame safety factor",
             _fmt(a.value("frame_design", "Safety factor"), "-")),
        ]
        self.key_table.setRowCount(len(rows))
        for row, (name, value) in enumerate(rows):
            self.key_table.setItem(row, 0, QTableWidgetItem(name))
            self.key_table.setItem(row, 1, QTableWidgetItem(value))

    def _refresh_results(self) -> None:
        if self.analysis is None:
            return
        mapping = {
            "Conveyor mechanics": ["conveyor_capacity", "conveyor_resistance",
                                   "conveyor_tension", "belt_selection"],
            "Motor and power flow": ["power_requirement", "motor_selection",
                                     "gearbox_design", "power_flow"],
            "Gearbox and gear design": ["gearbox_design", "gear_design", "coupling"],
            "Shaft and bearing design": ["shaft_design", "bearing_design"],
            "Pulley, roller and frame design": ["pulley_design", "roller_design",
                                                "frame_design"],
            "System verification": ["verification"],
        }
        for title, keys in mapping.items():
            table, log = self.results.get(title, (None, None))
            if table is None:
                continue
            table.setRowCount(0)
            for key in keys:
                section = self.analysis.sections.get(key)
                if section is None:
                    continue
                for qty in section.quantities:
                    row = table.rowCount()
                    table.insertRow(row)
                    table.setItem(row, 0, QTableWidgetItem(section.title))
                    table.setItem(row, 1, QTableWidgetItem(qty.name))
                    table.setItem(row, 2, QTableWidgetItem(_fmt(qty.value, qty.unit)))
                    table.setItem(row, 3, QTableWidgetItem(qty.status))
            lines = []
            for key in keys:
                section = self.analysis.sections.get(key)
                if section is None:
                    continue
                lines.append(f"[{section.status}] {section.title}")
                lines.extend(f"  - {w}" for w in section.warnings)
            log.setPlainText("\n".join(lines) if lines else "No warnings for this view.")

    # ---------- file actions ----------
    def _save_project(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save project", "conveyor_project.json",
            "CES project JSON (*.json);;All files (*)",
        )
        if not path:
            return
        try:
            save_project(path, self.spec)
        except Exception as exc:
            QMessageBox.critical(self, "Save failed", str(exc))
            return
        self.statusBar().showMessage(f"Project saved to {path}")

    def _open_project(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Open project", "",
            "CES project JSON (*.json);;All files (*)",
        )
        if not path:
            return
        try:
            self.spec = load_project(path)
            self._set_fields_from_spec(self.spec)
            self._calculate()
        except Exception as exc:
            QMessageBox.critical(self, "Open failed", str(exc))

    def _export_pdf(self) -> None:
        if self.analysis is None:
            self._calculate()
        if self.analysis is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export PDF", "conveyor_report.pdf",
            "PDF files (*.pdf);;All files (*)",
        )
        if not path:
            return
        try:
            export_pdf(self.analysis, path, self.spec)
        except Exception as exc:
            QMessageBox.critical(self, "PDF export failed", str(exc))
            return
        self.report_path.setText(f"PDF: {path}")
        self.statusBar().showMessage(f"PDF exported to {path}")

    def _export_excel(self) -> None:
        if self.analysis is None:
            self._calculate()
        if self.analysis is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Excel", "conveyor_report.xlsx",
            "Excel files (*.xlsx);;All files (*)",
        )
        if not path:
            return
        try:
            export_excel(self.analysis, path, self.spec)
        except Exception as exc:
            QMessageBox.critical(self, "Excel export failed", str(exc))
            return
        self.report_path.setText(f"Excel: {path}")
        self.statusBar().showMessage(f"Excel exported to {path}")

    def _save_history(self) -> None:
        if self.analysis is None:
            self._calculate()
        if self.analysis is None:
            return
        db = Path("data") / "ces_history.sqlite"
        try:
            append_history(db, self.analysis, self.spec)
        except Exception as exc:
            QMessageBox.critical(self, "History save failed", str(exc))
            return
        self.statusBar().showMessage(f"Calculation saved to {db}")

    def _load_example(self) -> None:
        self._set_fields_from_spec(SystemInput())
        self._calculate()

    def _reset_defaults(self) -> None:
        self._set_fields_from_spec(SystemInput())

    def _navigate(self, row: int) -> None:
        if 0 <= row < self.stack.count():
            self.stack.setCurrentIndex(row)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Conveyor Engineering System")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())