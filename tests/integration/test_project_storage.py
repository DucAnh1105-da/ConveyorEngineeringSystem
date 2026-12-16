from pathlib import Path

from conveyor_engineering import SystemInput, analyze_system
from conveyor_engineering.specification.project import (
    append_history,
    load_project,
    list_history,
    save_project,
)


def test_project_json_roundtrip(tmp_path: Path):
    spec = SystemInput()
    spec.project.project_number = "TEST-001"
    spec.conveyor.length_m = 17.5
    path = save_project(tmp_path / "project.json", spec)
    loaded = load_project(path)
    assert loaded.project.project_number == "TEST-001"
    assert loaded.conveyor.length_m == 17.5


def test_history_append_and_list(tmp_path: Path):
    spec = SystemInput()
    analysis = analyze_system(spec)
    db = tmp_path / "history.sqlite"
    row_id = append_history(db, analysis, spec)
    assert row_id > 0
    rows = list_history(db)
    assert len(rows) == 1
    assert rows[0]["id"] == row_id
    assert rows[0]["project_name"] == spec.project.name