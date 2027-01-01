"""Structured Teachable Routines Engine backed by SQLite.

Supports plain-language routine parsing, dry-run previews, editing, approval before save,
and permission-checked execution. Never records raw keystrokes or passwords.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from jarvis.config import DB_PATH

SAMPLE_ROUTINES = [
    {
        "name": "Coding Mode",
        "trigger_phrase": "coding mode",
        "steps": [
            {"tool": "open_app", "arguments": {"app_name": "vscode"}},
            {"tool": "get_system_stats", "arguments": {}},
        ],
    },
    {
        "name": "Study Mode",
        "trigger_phrase": "study mode",
        "steps": [
            {"tool": "start_timer", "arguments": {"duration_sec": 1500, "label": "Study Session (25 min)"}},
            {"tool": "list_reminders", "arguments": {"include_done": False}},
        ],
    },
]


class RoutinesStore:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self.seed_defaults()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS routines (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    trigger_phrase TEXT NOT NULL,
                    steps_json TEXT NOT NULL,
                    enabled INTEGER DEFAULT 1,
                    last_run_at REAL,
                    created_at REAL NOT NULL
                )
                """
            )

    def seed_defaults(self) -> None:
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM routines").fetchone()[0]
            if count == 0:
                now = time.time()
                for r in SAMPLE_ROUTINES:
                    conn.execute(
                        "INSERT OR IGNORE INTO routines (name, trigger_phrase, steps_json, enabled, created_at) VALUES (?, ?, ?, 1, ?)",
                        (r["name"], r["trigger_phrase"], json.dumps(r["steps"]), now),
                    )

    def save_routine(self, name: str, trigger_phrase: str, steps: list[dict[str, Any]], enabled: bool = True) -> dict[str, Any]:
        if not name.strip() or not trigger_phrase.strip() or not steps:
            return {"success": False, "error": "Routine name, trigger phrase, and at least one step are required."}
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO routines (name, trigger_phrase, steps_json, enabled, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    trigger_phrase=excluded.trigger_phrase,
                    steps_json=excluded.steps_json,
                    enabled=excluded.enabled
                """,
                (name.strip(), trigger_phrase.strip().lower(), json.dumps(steps), 1 if enabled else 0, time.time()),
            )
        return {"success": True, "name": name.strip(), "trigger_phrase": trigger_phrase.strip().lower(), "steps": steps}

    def list_routines(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM routines ORDER BY id ASC").fetchall()
        out = []
        for r in rows:
            out.append({
                "id": r["id"],
                "name": r["name"],
                "trigger_phrase": r["trigger_phrase"],
                "steps": json.loads(r["steps_json"]),
                "enabled": bool(r["enabled"]),
                "last_run_at": r["last_run_at"],
            })
        return out

    def delete_routine(self, name_or_id: str | int) -> dict[str, Any]:
        with self._connect() as conn:
            if str(name_or_id).isdigit():
                cur = conn.execute("DELETE FROM routines WHERE id = ?", (int(name_or_id),))
            else:
                cur = conn.execute("DELETE FROM routines WHERE lower(name) = ?", (str(name_or_id).strip().lower(),))
        return {"success": cur.rowcount > 0}

    def mark_run(self, routine_id: int) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE routines SET last_run_at = ? WHERE id = ?", (time.time(), int(routine_id)))


def parse_routine_plain_text(text: str) -> dict[str, Any]:
    """Convert plain-language Hinglish/English routine description into editable dry-run steps."""
    low = text.lower()
    m_trig = re.search(r"(?:jab\s+main|when\s+i\s+say)\s+[\"']?(.+?)[\"']?\s+(?:bolun|bolu|say|,)", text, flags=re.I)
    trigger = m_trig.group(1).strip().lower() if m_trig else "custom routine"
    steps: list[dict[str, Any]] = []

    if "vs code" in low or "vscode" in low:
        steps.append({"tool": "open_app", "arguments": {"app_name": "vscode"}})
    if "chrome" in low:
        steps.append({"tool": "open_app", "arguments": {"app_name": "chrome"}})
    if "eclipse" in low:
        steps.append({"tool": "open_app", "arguments": {"app_name": "eclipse"}})
    if "java" in low and ("note" in low or "pdf" in low):
        steps.append({"tool": "search_docs", "arguments": {"query": "Java"}})
    m_timer = re.search(r"(\d+)\s*(min|minute|minutes|sec|second|ghante|hour)", low)
    if m_timer:
        val = int(m_timer.group(1))
        unit = m_timer.group(2)
        secs = val * 3600 if unit.startswith(("ghant", "hour")) else (val * 60 if unit.startswith("min") else val)
        steps.append({"tool": "start_timer", "arguments": {"duration_sec": secs, "label": trigger.title()}})
    if not steps:
        steps.append({"tool": "get_system_stats", "arguments": {}})

    return {
        "name": trigger.title(),
        "trigger_phrase": trigger,
        "steps": steps,
        "dry_run": True,
        "message": f"Dry run ready for '{trigger}' with {len(steps)} step(s). Approve to save.",
    }


routines_store = RoutinesStore()
