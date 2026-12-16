"""Project persistence and calculation history (JSON + SQLite)."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List, Optional

from ..core.data_models import SystemInput
from ..core.results import SystemAnalysis

__all__ = ["save_project", "load_project", "append_history", "list_history",
           "PROJECTS_SCHEMA"]


def save_project(path: str | Path, spec: SystemInput) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(spec.model_dump_json(indent=2), encoding="utf-8")
    return out


def load_project(path: str | Path) -> SystemInput:
    return SystemInput.model_validate_json(Path(path).read_text(encoding="utf-8"))


PROJECTS_SCHEMA = """
CREATE TABLE IF NOT EXISTS calculations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    project_name TEXT NOT NULL,
    project_number TEXT,
    ok INTEGER NOT NULL,
    warnings INTEGER NOT NULL,
    errors INTEGER NOT NULL,
    input_json TEXT NOT NULL,
    result_json TEXT NOT NULL
);
"""


def append_history(db_path: str | Path, analysis: SystemAnalysis,
                   spec: SystemInput | None = None) -> int:
    db = Path(db_path)
    db.parent.mkdir(parents=True, exist_ok=True)
    spec = spec or analysis.input
    with sqlite3.connect(db) as conn:
        conn.execute(PROJECTS_SCHEMA)
        cursor = conn.execute(
            "INSERT INTO calculations "
            "(created_at, project_name, project_number, ok, warnings, errors, "
            "input_json, result_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
                spec.project.name,
                spec.project.project_number,
                1 if analysis.ok() else 0,
                len(analysis.warnings),
                len(analysis.errors),
                spec.model_dump_json(),
                json.dumps(analysis.to_dict(), ensure_ascii=False, default=str),
            ),
        )
        return int(cursor.lastrowid)


def list_history(db_path: str | Path) -> List[dict[str, Any]]:
    db = Path(db_path)
    if not db.exists():
        return []
    with sqlite3.connect(db) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, created_at, project_name, project_number, ok, warnings, "
            "errors FROM calculations ORDER BY id DESC"
        ).fetchall()
    return [dict(row) for row in rows]