from pathlib import Path

from openpyxl import load_workbook

from conveyor_engineering import SystemInput, analyze_system
from conveyor_engineering.reporting import build_bom, export_excel, export_pdf


def test_pdf_and_excel_export(tmp_path: Path):
    spec = SystemInput()
    analysis = analyze_system(spec)
    pdf = export_pdf(analysis, tmp_path / "report.pdf", spec)
    excel = export_excel(analysis, tmp_path / "report.xlsx", spec)
    assert pdf.stat().st_size > 10_000
    assert excel.stat().st_size > 5_000
    wb = load_workbook(excel, data_only=True)
    assert "BOM" in wb.sheetnames
    assert "Verification Summary" in wb.sheetnames
    assert "Bearing Calculation" in wb.sheetnames
    assert "Charts" in wb.sheetnames


def test_bom_has_known_items_and_masses():
    spec = SystemInput()
    analysis = analyze_system(spec)
    items = build_bom(analysis, spec)
    assert len(items) >= 8
    assert any("Belt" in item.description for item in items)
    assert any("Shaft" in item.description for item in items)
    assert any(item.mass_kg > 0 for item in items)


def test_excel_sheets_contain_quantities(tmp_path: Path):
    spec = SystemInput()
    analysis = analyze_system(spec)
    path = export_excel(analysis, tmp_path / "report.xlsx", spec)
    wb = load_workbook(path, data_only=True)
    text = " ".join(
        str(cell.value)
        for row in wb["Conveyor Calculation"].iter_rows()
        for cell in row
        if cell.value is not None
    )
    assert "Capacity" in text or "capacity" in text.lower()