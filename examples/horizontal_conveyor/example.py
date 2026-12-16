"""Worked horizontal conveyor example.

Runs the full engine and writes PDF, Excel and JSON outputs to
``outputs/horizontal_conveyor/`` next to the project root.

Usage:
    python examples/horizontal_conveyor/example.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from conveyor_engineering import SystemInput, analyze_system  # noqa: E402
from conveyor_engineering.core.data_models import CouplingSpec, DriveSpec  # noqa: E402
from conveyor_engineering.reporting import export_excel, export_pdf  # noqa: E402


def main() -> int:
    base = SystemInput()
    spec = SystemInput(
        project=base.project,
        conveyor=base.conveyor.model_copy(
            update={"length_m": 20.0, "throughput_t_h": 250.0}
        ),
        drive=DriveSpec(
            motor=base.drive.motor,
            gearbox=base.drive.gearbox,
            coupling=CouplingSpec(rated_torque_nm=200.0),
        ),
        shaft=base.shaft,
        bearings=base.bearings,
        pulley=base.pulley,
        frame=base.frame,
        options=base.options,
    )
    analysis = analyze_system(spec)
    print(analysis.summary())

    out = PROJECT_ROOT / "outputs" / "horizontal_conveyor"
    out.mkdir(parents=True, exist_ok=True)
    pdf = export_pdf(analysis, out / "conveyor_report.pdf", spec)
    excel = export_excel(analysis, out / "conveyor_report.xlsx", spec)
    (out / "conveyor_result.json").write_text(
        json.dumps(analysis.to_dict(), ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    print(f"\nPDF:   {pdf}")
    print(f"Excel: {excel}")
    print(f"JSON:  {out / 'conveyor_result.json'}")
    return 0 if analysis.ok() else 2


if __name__ == "__main__":
    raise SystemExit(main())