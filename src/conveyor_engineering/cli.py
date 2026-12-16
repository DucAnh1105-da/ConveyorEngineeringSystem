"""Headless command-line interface for CES.

Examples:
    ces-calc
    ces-calc --input project.json --pdf report.pdf --excel report.xlsx
    ces-calc --json result.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from .core.data_models import SystemInput
from .engine import analyze_system
from .reporting import export_excel, export_pdf


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ces-calc",
        description="Calculate a conveyor system without the graphical interface.",
    )
    parser.add_argument("--input", type=str, default=None,
                        help="Path to a CES project JSON (default: built-in example)")
    parser.add_argument("--json", type=str, default=None,
                        help="Write the full calculation result to this JSON file")
    parser.add_argument("--pdf", type=str, default=None,
                        help="Export a PDF technical report to this path")
    parser.add_argument("--excel", type=str, default=None,
                        help="Export an Excel workbook to this path")
    parser.add_argument("--quiet", action="store_true", help="Suppress the summary")
    args = parser.parse_args(argv)

    if args.input:
        spec = SystemInput.model_validate_json(Path(args.input).read_text(encoding="utf-8"))
    else:
        spec = SystemInput()

    analysis = analyze_system(spec)
    if not args.quiet:
        print(analysis.summary())
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(
            json.dumps(analysis.to_dict(), ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
    if args.pdf:
        export_pdf(analysis, args.pdf, spec)
    if args.excel:
        export_excel(analysis, args.excel, spec)
    return 0 if analysis.ok() else 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())