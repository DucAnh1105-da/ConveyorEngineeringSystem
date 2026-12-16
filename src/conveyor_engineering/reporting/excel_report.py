"""Excel (.xlsx) reporting with one sheet per calculation area.

The workbook follows the reporting contract:
Input, Conveyor Calculation, Motor Calculation, Gearbox Calculation,
Shaft Calculation, Bearing Calculation, Verification Summary, BOM, Charts,
Notes.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, List

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from ..core.data_models import SystemInput
from ..core.results import SystemAnalysis
from .bom import build_bom

__all__ = ["export_excel"]

_HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
_HEADER_FONT = Font(color="FFFFFF", bold=True)
_TITLE_FONT = Font(size=14, bold=True)
_THIN = Side(style="thin", color="B0B0B0")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _fmt(value: Any) -> str:
    if isinstance(value, float):
        if math.isinf(value):
            return "inf"
        if math.isnan(value):
            return "nan"
        return f"{value:.10g}"
    return str(value)


def _write_quantity_rows(ws, start_row: int, section) -> int:
    headers = ["Name", "Value", "Unit", "Formula", "Inputs", "Assumptions",
               "Reference", "Status"]
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(row=start_row, column=col, value=header)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.border = _BORDER
    row = start_row + 1
    for qty in section.quantities:
        values = [
            qty.name, _fmt(qty.value), qty.unit, qty.formula,
            _fmt(qty.inputs), " | ".join(qty.assumptions), qty.reference,
            qty.status,
        ]
        for col, value in enumerate(values, start=1):
            cell = ws.cell(row=row, column=col, value=value)
            cell.border = _BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=(col in (4, 5, 6)))
        row += 1
    return row + 1


def _write_sheet(wb, analysis: SystemAnalysis, title: str, subtitle: str,
                 keys: List[str]) -> None:
    ws = wb.create_sheet(title)
    ws["A1"] = subtitle
    ws["A1"].font = _TITLE_FONT
    row = 3
    for key in keys:
        section = analysis.sections.get(key)
        if section is None:
            continue
        ws.cell(row=row, column=1,
                value=f"{section.title} [{section.status}]").font = Font(bold=True)
        row += 1
        row = _write_quantity_rows(ws, row, section)
        if section.warnings:
            ws.cell(row=row, column=1, value="Warnings").font = Font(bold=True)
            row += 1
            for warning in section.warnings:
                ws.cell(row=row, column=1, value=warning)
                row += 1
            row += 1
    for col, width in zip("ABCDEFGH", [34, 20, 14, 46, 46, 40, 34, 14]):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "A4"


def _verification_sheet(wb, analysis: SystemAnalysis) -> None:
    ws = wb.create_sheet("Verification Summary")
    ws["A1"] = "Verification summary, warnings and references"
    ws["A1"].font = _TITLE_FONT
    row = 3
    ws.cell(row=row, column=1, value="Overall status").font = Font(bold=True)
    ws.cell(row=row, column=2, value="OK" if analysis.ok() else "CHECK REQUIRED")
    row += 2
    ws.cell(row=row, column=1, value="Item").font = _HEADER_FONT
    ws.cell(row=row, column=2, value="Value").font = _HEADER_FONT
    ws.cell(row=row, column=1).fill = _HEADER_FILL
    ws.cell(row=row, column=2).fill = _HEADER_FILL
    row += 1
    summary = [
        ("Warnings", len(analysis.warnings)),
        ("Errors", len(analysis.errors)),
        ("Sections", len(analysis.sections)),
        ("Total ratio", analysis.value("gearbox_design", "Total ratio")),
        ("Selected motor power (kW)",
         analysis.value("motor_selection", "Selected motor power")),
        ("Shaft static SF", analysis.value("shaft_design", "Static safety factor")),
        ("Shaft fatigue SF", analysis.value("shaft_design", "Fatigue safety factor")),
        ("Bearing 1 L10 (h)", analysis.value("bearing_design", "Bearing 1 L10 life")),
        ("Frame SF", analysis.value("frame_design", "Safety factor")),
    ]
    for name, value in summary:
        ws.cell(row=row, column=1, value=name).border = _BORDER
        ws.cell(row=row, column=2, value=_fmt(value)).border = _BORDER
        row += 1
    row += 1
    ws.cell(row=row, column=1, value="Verification section").font = Font(bold=True)
    row += 1
    section = analysis.sections.get("verification")
    if section is not None:
        row = _write_quantity_rows(ws, row, section)
    for message in analysis.warnings + analysis.errors:
        ws.cell(row=row, column=1, value=message)
        row += 1
    for col, width in zip("ABCDEFGH", [40, 24, 18, 50, 50, 40, 36, 14]):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "A4"


def _charts_sheet(wb, analysis: SystemAnalysis) -> None:
    ws = wb.create_sheet("Charts")
    ws["A1"] = "Design safety factors"
    ws["A1"].font = _TITLE_FONT
    headers = ["Check", "Safety factor", "Target", "Margin"]
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(row=3, column=col, value=header)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
    rows = [
        ("Shaft static", analysis.value("shaft_design", "Static safety factor"), 1.0),
        ("Shaft fatigue", analysis.value("shaft_design", "Fatigue safety factor"), 1.0),
        ("Frame", analysis.value("frame_design", "Safety factor"), 2.0),
        ("Bearing 1",
         analysis.value("bearing_design", "Bearing 1 static safety factor"), 2.0),
        ("Bearing 2",
         analysis.value("bearing_design", "Bearing 2 static safety factor"), 2.0),
        ("Gear 1 bending",
         analysis.value("gear_design", "Stage 1 bending safety factor (pinion)"), 1.5),
        ("Gear 1 contact", analysis.value("gear_design", "Stage 1 contact safety factor"), 1.2),
        ("Coupling", analysis.value("coupling", "Coupling safety factor"), 1.5),
    ]
    for r, (name, value, target) in enumerate(rows, start=4):
        margin = value - target if math.isfinite(value) else 0.0
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=value if math.isfinite(value) else None)
        ws.cell(row=r, column=3, value=target)
        ws.cell(row=r, column=4, value=margin)
    chart = BarChart()
    chart.type = "bar"
    chart.style = 10
    chart.title = "Safety factors"
    data = Reference(ws, min_col=2, min_row=3, max_row=3 + len(rows))
    cats = Reference(ws, min_col=1, min_row=4, max_row=3 + len(rows))
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.height = 8
    chart.width = 16
    ws.add_chart(chart, "F3")
    for col, width in zip("ABCD", [24, 20, 14, 16]):
        ws.column_dimensions[col].width = width


def export_excel(analysis: SystemAnalysis, path: str | Path,
                 spec: SystemInput | None = None) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Input"
    ws["A1"] = "Conveyor Engineering System - input data"
    ws["A1"].font = _TITLE_FONT
    rows = [
        ("Project", spec.project.name if spec else analysis.input.project.name),
        ("Client", spec.project.client if spec else analysis.input.project.client),
        ("Project number", spec.project.project_number if spec else analysis.input.project.project_number),
        ("Design code", spec.project.design_code if spec else analysis.input.project.design_code),
        ("Conveyor length (m)", analysis.input.conveyor.length_m),
        ("Belt width (m)", analysis.input.conveyor.belt_width_m),
        ("Belt speed (m/s)", analysis.input.conveyor.speed_m_s),
        ("Throughput (t/h)", analysis.input.conveyor.throughput_t_h),
        ("Bulk density (kg/m3)", analysis.input.conveyor.bulk_density_kgm3),
        ("Fill factor", analysis.input.conveyor.fill_factor),
        ("Troughing angle (deg)", analysis.input.conveyor.troughing_angle_deg),
        ("Incline height (m)", analysis.input.conveyor.incline_height_m),
        ("Gearbox stages", len(analysis.input.drive.gearbox.stages)),
        ("Gearbox ratio", analysis.value("gearbox_design", "Total ratio")),
        ("Shaft material", analysis.input.shaft.material),
        ("Frame section", analysis.input.frame.section),
    ]
    for r, (key, value) in enumerate(rows, start=3):
        ws.cell(row=r, column=1, value=key).font = Font(bold=True)
        ws.cell(row=r, column=2, value=_fmt(value))
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 40

    _write_sheet(
        wb, analysis, "Conveyor Calculation",
        "Capacity, resistance, belt tension and belt selection",
        ["conveyor_capacity", "conveyor_resistance", "conveyor_tension",
         "belt_selection"],
    )
    _write_sheet(
        wb, analysis, "Motor Calculation",
        "Power requirement and motor selection",
        ["power_requirement", "motor_selection"],
    )
    _write_sheet(
        wb, analysis, "Gearbox Calculation",
        "Gearbox, gear tooth checks, coupling and power flow",
        ["gearbox_design", "gear_design", "power_flow", "coupling"],
    )
    _write_sheet(
        wb, analysis, "Shaft Calculation",
        "Shaft diameter, bending/torsion stress, fatigue and deflection",
        ["shaft_design"],
    )
    _write_sheet(
        wb, analysis, "Bearing Calculation",
        "Bearing selection, L10 life, static safety factor, pulley/roller/frame",
        ["bearing_design", "pulley_design", "roller_design", "frame_design"],
    )
    _verification_sheet(wb, analysis)
    _charts_sheet(wb, analysis)

    ws = wb.create_sheet("BOM")
    ws["A1"] = "Bill of materials"
    ws["A1"].font = _TITLE_FONT
    headers = ["Tag", "Description", "Quantity", "Unit", "Mass (kg)", "Note"]
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(row=3, column=col, value=header)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
    items = build_bom(analysis, analysis.input)
    total = 0.0
    for r, item in enumerate(items, start=4):
        total += item.quantity * item.mass_kg
        for col, value in enumerate(
            [item.tag, item.description, item.quantity, item.unit,
             item.mass_kg, item.note], start=1
        ):
            ws.cell(row=r, column=col, value=value).border = _BORDER
    ws.cell(row=4 + len(items), column=2, value="Total known mass (kg)").font = Font(bold=True)
    ws.cell(row=4 + len(items), column=5, value=round(total, 3))
    for col, width in zip("ABCDEF", [12, 60, 12, 12, 16, 60]):
        ws.column_dimensions[col].width = width

    ws = wb.create_sheet("Notes")
    ws["A1"] = "Assumptions, warnings and references"
    ws["A1"].font = _TITLE_FONT
    row = 3
    for warning in analysis.warnings + analysis.errors:
        ws.cell(row=row, column=1, value=warning)
        row += 1
    references = set()
    for section in analysis.sections.values():
        for qty in section.quantities:
            if qty.reference:
                references.add(qty.reference)
    for ref in sorted(references):
        ws.cell(row=row + 1, column=1, value=f"Reference: {ref}")
        row += 1

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path