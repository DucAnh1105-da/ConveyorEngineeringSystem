import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest


def test_gui_calculate_and_export(tmp_path: Path):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from conveyor_engineering.reporting import export_pdf
    from conveyor_engineering.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window._calculate()
    assert window.analysis is not None
    assert window.analysis.ok()
    assert window.key_table.rowCount() == 8
    pdf = tmp_path / "gui.pdf"
    export_pdf(window.analysis, pdf, window.spec)
    assert pdf.stat().st_size > 10_000
