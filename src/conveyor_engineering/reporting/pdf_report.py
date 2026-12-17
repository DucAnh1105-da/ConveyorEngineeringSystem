"""PDF technical report generation with ReportLab."""

from __future__ import annotations

import atexit
import math
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from ..core.data_models import SystemInput
from ..core.results import SystemAnalysis
from .bom import build_bom

__all__ = ["export_pdf"]


def _register_fonts():
    """Use a system Unicode font when available; Matplotlib is not required."""
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont

        candidates = [
            (Path("C:/Windows/Fonts/arial.ttf"),
             Path("C:/Windows/Fonts/arialbd.ttf")),
            (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
             Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
            (Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
             Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf")),
        ]
        for regular, bold in candidates:
            if regular.exists() and bold.exists():
                pdfmetrics.registerFont(TTFont("CESUnicode", str(regular)))
                pdfmetrics.registerFont(TTFont("CESUnicode-Bold", str(bold)))
                return "CESUnicode", "CESUnicode-Bold"
    except Exception:
        pass
    return "Helvetica", "Helvetica-Bold"


def _fmt(value: Any, digits: int = 8) -> str:
    if isinstance(value, float):
        if math.isinf(value):
            return "inf"
        if math.isnan(value):
            return "nan"
        ax = abs(value)
        if ax != 0 and (ax < 1e-4 or ax >= 1e7):
            return f"{value:.{digits - 1}e}"
        return f"{value:.{digits}g}"
    return str(value)


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(text)), style)


def export_pdf(analysis: SystemAnalysis, path: str | Path,
               spec: SystemInput | None = None) -> Path:
    spec = spec or analysis.input
    font, font_bold = _register_fonts()
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)

    body = ParagraphStyle(
        "body", fontName=font, fontSize=9, leading=12, alignment=TA_JUSTIFY,
        spaceAfter=5,
    )
    small = ParagraphStyle("small", parent=body, fontSize=7.5, leading=9.5)
    cell = ParagraphStyle("cell", fontName=font, fontSize=7.3, leading=9)
    cell_bold = ParagraphStyle("cellb", parent=cell, fontName=font_bold)
    h1 = ParagraphStyle("h1", fontName=font_bold, fontSize=15, leading=19,
                       spaceBefore=12, spaceAfter=7)
    h2 = ParagraphStyle("h2", fontName=font_bold, fontSize=11.5, leading=15,
                       spaceBefore=9, spaceAfter=4)
    title = ParagraphStyle("title", fontName=font_bold, fontSize=22, leading=27,
                          alignment=TA_CENTER, spaceAfter=8)
    subtitle = ParagraphStyle("subtitle", fontName=font, fontSize=12,
                             alignment=TA_CENTER, spaceAfter=14)
    center = ParagraphStyle("center", parent=body, alignment=TA_CENTER)

    def header_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(font, 7.5)
        canvas.setFillColor(colors.grey)
        canvas.drawString(18 * mm, 12 * mm,
                         "CES - Conveyor Engineering System - preliminary engineering calculation")
        canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(out), pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=20 * mm,
        title="Conveyor Engineering System - Technical Report",
        author="CES",
    )
    story: List[Any] = []

    # ---------- cover ----------
    story.append(Spacer(1, 35 * mm))
    story.append(_p("Conveyor Engineering System (CES)", title))
    story.append(_p("Technical calculation report", subtitle))
    story.append(_p(f"Project: {escape(spec.project.name)}", center))
    story.append(_p(f"Client: {escape(spec.project.client or 'not specified')}", center))
    story.append(_p(
        f"Project number: {escape(spec.project.project_number or 'not specified')}",
        center,
    ))
    story.append(_p(f"Design code: {escape(spec.project.design_code)}", center))
    story.append(Spacer(1, 12 * mm))
    cover_data = [
        ["Report generated", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")],
        ["CES version", "1.1.0"],
        ["Calculation status", "OK" if analysis.ok() else "WITH ERRORS/WARNINGS"],
        ["Number of sections", str(len(analysis.sections))],
        ["Warnings / errors", f"{len(analysis.warnings)} / {len(analysis.errors)}"],
    ]
    table = Table([[ _p(a, cell_bold), _p(b, cell)] for a, b in cover_data],
                 colWidths=[55 * mm, 120 * mm])
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8EEF7")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(table)
    story.append(Spacer(1, 10 * mm))
    story.append(_p(
        "This report is a preliminary engineering calculation. It is not a substitute "
        "for a certified design, manufacturer approval, site survey or statutory "
        "verification. Catalogue values used by CES are representative and must be "
        "replaced with actual supplier data before procurement.",
        ParagraphStyle("notice", parent=body, fontSize=8.5,
                       backColor=colors.HexColor("#FFF4E5"),
                       borderColor=colors.HexColor("#E0A800"),
                       borderWidth=0.6, borderPadding=6),
    ))
    story.append(PageBreak())

    # ---------- inputs ----------
    story.append(_p("1. Design inputs", h1))
    input_rows = [
        ["Project", spec.project.name],
        ["Conveyor length (m)", _fmt(spec.conveyor.length_m)],
        ["Belt width (m)", _fmt(spec.conveyor.belt_width_m)],
        ["Belt speed (m/s)", _fmt(spec.conveyor.speed_m_s)],
        ["Throughput (t/h)", _fmt(spec.conveyor.throughput_t_h)],
        ["Bulk density (kg/m3)", _fmt(spec.conveyor.bulk_density_kgm3)],
        ["Fill factor", _fmt(spec.conveyor.fill_factor)],
        ["Troughing / surcharge angle (deg)",
         f"{spec.conveyor.troughing_angle_deg} / {spec.conveyor.surcharge_angle_deg}"],
        ["Friction / secondary factor",
         f"{spec.conveyor.friction_factor} / {spec.conveyor.secondary_friction_factor}"],
        ["Incline height (m)", _fmt(spec.conveyor.incline_height_m)],
        ["Belt thickness / density (mm / kg/m3)",
         f"{spec.conveyor.belt_thickness_mm} / {spec.conveyor.belt_density_kgm3}"],
        ["Motor (kW / rpm / eta)",
         f"{spec.drive.motor.power_kw if spec.drive.motor.power_kw else 'catalogue'} / "
         f"{spec.drive.motor.speed_rpm} / {spec.drive.motor.efficiency}"],
        ["Gearbox stages", len(spec.drive.gearbox.stages)],
        ["Gear ratio", _fmt(analysis.value("gearbox_design", "Total ratio"))],
        ["Coupling rated torque (N.m)",
         _fmt(spec.drive.coupling.rated_torque_nm or 0.0)],
        ["Shaft material / keyway", f"{spec.shaft.material} / "
         f"{'yes' if spec.shaft.include_keyway else 'no'}"],
        ["Pulley / idler dimensions (m)",
         f"{spec.pulley.drive_diameter_m}/{spec.pulley.drive_face_m} / "
         f"{spec.pulley.idler_diameter_m}/{spec.pulley.idler_face_m}"],
        ["Frame section / span",
         f"{spec.frame.section} / {spec.frame.span_m}"],
    ]
    data = [[_p("Item", cell_bold), _p("Value", cell_bold)]]
    data += [[_p(a, cell), _p(b, cell)] for a, b in input_rows]
    t = Table(data, colWidths=[85 * mm, 100 * mm], repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9E2F3")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(t)

    # ---------- method ----------
    story.append(_p("2. Calculation method and references", h1))
    method_text = [
        "Conveyor capacity: approximate three-roll troughed belt geometry, "
        "Q = 3600*A*v*rho*fill/1000. The cross-section is a transparent "
        "approximation; final selection must use idler/belt manufacturer tables.",
        "Resistance: F = F_H + F_N + F_A + F_S + F_SG, following the structure "
        "of ISO 5048 / DIN 22101. F_H and F_S are friction terms, F_N is the "
        "material-lifting force m_G*g*H, and F_A is a start-up acceleration force.",
        "Belt tension: Euler friction relation T1/T2 = exp(mu*theta) at the slip "
        "limit, with T1 - T2 = F. This gives minimum tensions; actual take-up "
        "tension is not modelled.",
        "Power and motor: P_belt = F*v, motor shaft power includes gearbox and "
        "coupling efficiency, and the motor is selected from a generic size "
        "series with a service factor.",
        "Gears: module/teeth geometry, tangential/radial/axial forces, Lewis "
        "bending and a Hertz line-contact estimate. These are preliminary checks; "
        "final design requires ISO 6336-1/-2 and supplier data.",
        "Shaft: solid circular shaft, simply supported beam bending, constant "
        "torque, iterative sizing for static/fatigue strength and deflection. "
        "Fatigue uses a modified Goodman relation with an assumed alternating "
        "fraction and a keyway fatigue factor applied to torsion; nominal "
        "bending is not combined in a bimoment diagram.",
        "Bearings: equivalent dynamic/static loads, ISO 281 basic L10 life and "
        "static safety factor using representative catalogue values. Variable "
        "load, reliability and ISO 281 modification factors are not applied.",
        "Frame: simply supported beam under UDL with standard rolled-section "
        "properties; preliminary screening only. Point loads, drive loads and "
        "local buckling are not modelled.",
        "Start-up: equivalent mass m_eq=(m_belt+m_G)*L, J_mass=m_eq*R^2, "
        "J_drive=J_pulley+n*J_idler and J_motor_eq=J_m+J_c+J_gb/i^2. "
        "T_acc=J_total*omega/t_start and F_A=(J_mass+J_drive)*v/(R^2*t_start). "
        "This is a quasi-static constant-acceleration model; motor/gearbox/"
        "coupling inertias must be supplied for a complete assessment.",
        "Pulley: shell, end discs, hub and lagging are massed separately. "
        "Radial load is the vector sum sqrt(T1^2+T2^2+2*T1*T2*cos(180-wrap)). "
        "Default shell/end-disc/hub dimensions are preliminary assumptions.",
    ]
    for text in method_text:
        story.append(_p("- " + text, body))
    story.append(_p(
        "References: ISO 5048, DIN 22101, ISO 281, ISO 6336-1/-2, "
        "Shigley's Mechanical Engineering Design, and the bearing/gear/belt "
        "handbooks cited in the per-quantity reference fields.",
        small,
    ))

    # ---------- results ----------
    story.append(_p("3. Calculation results", h1))
    for key, section in analysis.sections.items():
        story.append(_p(f"3.{list(analysis.sections).index(key) + 1} {section.title}", h2))
        story.append(_p(
            f"Status: {section.status} | "
            f"Warnings: {len(section.warnings)}",
            small,
        ))
        data = [[_p("Quantity", cell_bold), _p("Value", cell_bold),
                _p("Unit", cell_bold), _p("Formula / basis", cell_bold),
                _p("Status", cell_bold)]]
        for qty in section.quantities:
            data.append([
                _p(qty.name, cell),
                _p(_fmt(qty.value), cell),
                _p(qty.unit, cell),
                _p(qty.formula or "-", cell),
                _p(qty.status, cell),
            ])
        t = Table(data, colWidths=[45 * mm, 22 * mm, 18 * mm, 105 * mm, 18 * mm],
                  repeatRows=1)
        style = [
            ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9E2F3")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]
        if section.status == "error":
            style.append(("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F8D7DA")))
        elif section.status == "warning":
            style.append(("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#FFF3CD")))
        t.setStyle(TableStyle(style))
        story.append(t)
        if section.warnings:
            for warning in section.warnings:
                story.append(_p("- WARNING: " + warning, small))

    # ---------- step-by-step substitution ----------
    story.append(PageBreak())
    story.append(_p("4. Step-by-step substitution", h1))
    story.append(_p(
        "The tables below show representative equations with numeric substitution. "
        "They are illustrative of the calculation path, not a replacement for the "
        "full quantity tables above or for a final certified design.",
        body,
    ))

    def val(section: str, name: str, default: float = 0.0) -> float:
        return analysis.value(section, name, default)

    rows = [["Calculation", "Formula", "Substitution", "Result"]]
    rows.append([
        "Conveyor capacity",
        "Q = 3600*A*v*rho*fill/1000",
        f"A={_fmt(val('conveyor_capacity', 'Material cross-section'))} m^2, "
        f"v={_fmt(analysis.input.conveyor.speed_m_s)} m/s, "
        f"rho={_fmt(analysis.input.conveyor.bulk_density_kgm3)} kg/m^3, "
        f"fill={_fmt(analysis.input.conveyor.fill_factor)}",
        f"{_fmt(val('conveyor_capacity', 'Capacity'))} t/h",
    ])
    rows.append([
        "Running resistance",
        "F = F_H + F_N + F_S + F_SG",
        f"{_fmt(val('conveyor_resistance', 'Main friction force'))} + "
        f"{_fmt(val('conveyor_resistance', 'Incline force'))} + "
        f"{_fmt(val('conveyor_resistance', 'Secondary resistance'))} + "
        f"{_fmt(val('conveyor_resistance', 'Special resistance'))} N",
        f"{_fmt(val('conveyor_resistance', 'Running resistance'))} N",
    ])
    rows.append([
        "Starting force",
        "F_start = F_running + F_A",
        f"{_fmt(val('conveyor_resistance', 'Running resistance'))} + "
        f"{_fmt(val('conveyor_resistance', 'Starting acceleration force'))} N",
        f"{_fmt(val('conveyor_resistance', 'Starting force'))} N",
    ])
    rows.append([
        "Belt tension",
        "T1/T2 = exp(mu*theta); T1 - T2 = F",
        f"T1={_fmt(val('conveyor_tension', 'Minimum tight-side tension'))} N, "
        f"T2={_fmt(val('conveyor_tension', 'Minimum slack-side tension'))} N, "
        f"mu={_fmt(val('conveyor_tension', 'Friction coefficient'))}, "
        f"theta={_fmt(val('conveyor_tension', 'Wrap angle'))} deg",
        f"ratio={_fmt(val('conveyor_tension', 'Tension ratio'))}",
    ])
    rows.append([
        "Belt power",
        "P = F*v",
        f"{_fmt(val('conveyor_resistance', 'Running resistance'))} N * "
        f"{_fmt(analysis.input.conveyor.speed_m_s)} m/s",
        f"{_fmt(val('power_requirement', 'Belt power'))} W",
    ])
    rows.append([
        "Shaft bending stress",
        "sigma_b = 32*M/(pi*d^3)",
        f"M={_fmt(val('shaft_design', 'Maximum bending moment'))} N.m, "
        f"d={_fmt(val('shaft_design', 'Shaft diameter'))} m",
        f"{_fmt(val('shaft_design', 'Bending stress'))} Pa",
    ])
    rows.append([
        "Equivalent shaft stress",
        "sigma_eq = sqrt(sigma_b^2 + 3*tau^2)",
        f"sigma_b={_fmt(val('shaft_design', 'Bending stress')/1e6)} MPa, "
        f"tau={_fmt(val('shaft_design', 'Torsion shear stress')/1e6)} MPa",
        f"{_fmt(val('shaft_design', 'Equivalent stress')/1e6)} MPa",
    ])
    data = [[_p(c, cell_bold) for c in rows[0]]]
    for row in rows[1:]:
        data.append([_p(row[0], cell), _p(row[1], cell),
                    _p(row[2], cell), _p(row[3], cell)])
    t = Table(data, colWidths=[35 * mm, 42 * mm, 85 * mm, 45 * mm], repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9E2F3")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(t)

    # ---------- intermediate inputs ----------
    story.append(PageBreak())
    story.append(_p("5. Intermediate calculation inputs", h1))
    story.append(_p(
        "The tables below record the inputs carried by each calculation block. "
        "They allow traceability from a reported result back to the data used.",
        body,
    ))
    for key, section in analysis.sections.items():
        if not section.inputs:
            continue
        story.append(_p(f"5.{list(analysis.sections).index(key) + 1} {section.title}", h2))
        pretty = _json_dumps(section.inputs)
        story.append(_p(pretty, small))

    # ---------- assumptions ----------
    story.append(_p("6. Assumptions, warnings and references", h1))
    assumptions: List[str] = []
    references: List[str] = []
    for section in analysis.sections.values():
        for qty in section.quantities:
            assumptions.extend(qty.assumptions)
            if qty.reference:
                references.append(qty.reference)
    story.append(_p("6.1 Assumptions", h2))
    for item in _unique(assumptions) or ["No explicit assumptions recorded."]:
        story.append(_p("- " + item, body))
    story.append(_p("6.2 Warnings and errors", h2))
    messages = list(analysis.warnings) + list(analysis.errors)
    for message in _unique(messages) or ["No warnings or errors."]:
        story.append(_p("- " + message, body))
    story.append(_p("6.3 References", h2))
    for ref in _unique(references) or ["No reference recorded."]:
        story.append(_p("- " + ref, body))

    # ---------- BOM ----------
    story.append(_p("7. Bill of materials", h1))
    items = build_bom(analysis, spec)
    data = [[_p("Tag", cell_bold), _p("Description", cell_bold),
            _p("Qty", cell_bold), _p("Mass (kg)", cell_bold), _p("Note", cell_bold)]]
    total = 0.0
    for item in items:
        total += item.quantity * item.mass_kg
        data.append([
            _p(item.tag, cell), _p(item.description, cell),
            _p(str(item.quantity), cell), _p(f"{item.mass_kg:.3f}", cell),
            _p(item.note, cell),
        ])
    data.append([_p("", cell), _p("Total known mass", cell_bold), _p("", cell),
                _p(f"{total:.3f}", cell_bold), _p("", cell)])
    t = Table(data, colWidths=[20 * mm, 75 * mm, 15 * mm, 25 * mm, 65 * mm],
              repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9E2F3")),
        ("SPAN", (1, -1), (2, -1)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(t)

    # ---------- charts ----------
    story.append(PageBreak())
    story.append(_p("8. Charts", h1))
    story.append(_p(
        "Charts are generated from the same analysis objects as the tables. "
        "Red bars indicate a safety factor below its target.",
        small,
    ))
    try:
        from .charts import make_charts
        charts = make_charts(analysis)
    except ImportError:
        charts = {}
        story.append(_p(
            "Optional charts were omitted. Install the plot extra to include figures.",
            small,
        ))
    tmpdir = Path(tempfile.mkdtemp(prefix="ces_charts_")) if charts else None
    if tmpdir is not None:
        atexit.register(shutil.rmtree, tmpdir, True)
    paths: dict[str, Path] = {}
    for key, figure in charts.items():
        path = tmpdir / f"{key}.png"
        figure.savefig(path, dpi=130, bbox_inches="tight")
        paths[key] = path
    def scaled_image(path: Path, width_mm: float) -> RLImage:
        from PIL import Image as PILImage

        with PILImage.open(path) as img:
            w, h = img.size
        return RLImage(str(path), width=width_mm * mm,
                       height=width_mm * mm * h / w)

    if {"resistance_tension", "power_flow"}.issubset(paths):
        pair = Table([[
            scaled_image(paths["resistance_tension"], 88),
            scaled_image(paths["power_flow"], 88),
        ]], colWidths=[92 * mm, 92 * mm])
        pair.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(pair)
        story.append(Spacer(1, 4 * mm))
    if "safety_factors" in paths:
        story.append(scaled_image(paths["safety_factors"], 170))

    # ---------- conclusion ----------
    story.append(_p("9. Conclusion and limitations", h1))
    key_values = [
        ("Total ratio", analysis.value("gearbox_design", "Total ratio")),
        ("Motor selected power (kW)",
         analysis.value("motor_selection", "Selected motor power")),
        ("Shaft diameter (m)", analysis.value("shaft_design", "Shaft diameter")),
        ("Shaft static SF", analysis.value("shaft_design", "Static safety factor")),
        ("Shaft fatigue SF", analysis.value("shaft_design", "Fatigue safety factor")),
        ("Bearing 1 L10 (h)", analysis.value("bearing_design", "Bearing 1 L10 life")),
        ("Frame SF", analysis.value("frame_design", "Safety factor")),
    ]
    data = [[_p("Item", cell_bold), _p("Value", cell_bold)]]
    for name, value in key_values:
        data.append([_p(name, cell), _p(_fmt(value), cell)])
    t = Table(data, colWidths=[100 * mm, 60 * mm])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9E2F3")),
    ]))
    story.append(t)
    story.append(Spacer(1, 4 * mm))
    story.append(_p(
        "Overall status: " + ("PASSED" if analysis.ok() else "CHECK REQUIRED") +
        ". The calculation is a preliminary engineering estimate. It does not "
        "replace FEA, fatigue testing, manufacturer rating, or a site-specific "
        "design review. CAD/CAE export interfaces are implemented as extension "
        "points only; no FEM model or CAD geometry is generated automatically.",
        body,
    ))
    story.append(Spacer(1, 3 * mm))
    story.append(_p("Model limitations:", body))
    for text in [
        "Start-up torque is incomplete without motor/gearbox/coupling inertia "
        "values; the model then uses mass, pulley and roller inertia only.",
        "Pulley shell/end-disc/hub dimensions are defaults or user inputs; they "
        "are not a supplier drawing. The shaft is solid with constant torsion "
        "and nominal bending, not a bimoment/keyway/shoulder detailed check.",
        "Bearings use basic L10 life and representative catalogue values; "
        "variable load, reliability and ISO 281 modification factors are not "
        "applied. The frame is a UDL beam; point/drive loads and buckling are "
        "not modelled. Gear checks are preliminary and not a full ISO 6336 "
        "calculation.",
        "All catalogues are generic representative values. Replace them with "
        "manufacturer data before procurement or final design.",
    ]:
        story.append(_p("- " + text, small))
    story.append(Spacer(1, 10 * mm))
    story.append(_p("Prepared by: ________________________ | "
                   "Date: ________________________", center))
    story.append(_p("Reviewed by: ________________________ | "
                   "Date: ________________________", center))

    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    return out


def _json_dumps(value: Any) -> str:
    import json

    return json.dumps(value, ensure_ascii=False, indent=2, default=str, sort_keys=True)


def _unique(items: List[str]) -> List[str]:
    return list(dict.fromkeys(items))
