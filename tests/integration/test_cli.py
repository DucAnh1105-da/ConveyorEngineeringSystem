import json
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_cli_headless(tmp_path: Path):
    from conveyor_engineering.cli import main

    out = tmp_path / "result.json"
    code = main(["--json", str(out), "--quiet"])
    assert code == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "sections" in data
    assert "ok" in data