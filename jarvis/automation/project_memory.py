"""Project Bookmarks, Decision Notes, Expiring Watchers & Regression Checks (Master Prompt v2, Sec. 14)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional

from jarvis.config import DB_PATH


def _file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class ProjectMemoryStore:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._watchers: dict[int, dict[str, Any]] = {}
        self._watcher_lock = threading.Lock()
        self._next_wid = 1
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS project_bookmarks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_name TEXT NOT NULL,
                    project_dir TEXT NOT NULL,
                    open_tasks_json TEXT,
                    decisions_json TEXT,
                    file_hashes_json TEXT,
                    next_action TEXT,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS decision_notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_name TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    evidence TEXT DEFAULT '',
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS regression_checks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    project_name TEXT NOT NULL,
                    rule_text TEXT NOT NULL,
                    expected_result TEXT NOT NULL,
                    enabled INTEGER DEFAULT 1,
                    created_at REAL NOT NULL
                );
                """
            )

    # --- Bookmarks ---
    def save_bookmark(
        self,
        project_name: str,
        project_dir: str,
        open_tasks: list[str] | None = None,
        decisions: list[str] | None = None,
        next_action: str = "",
    ) -> dict[str, Any]:
        root = Path(project_dir).expanduser().resolve()
        hashes: dict[str, str] = {}
        if root.exists() and root.is_dir():
            for p in root.iterdir():
                if p.is_file() and p.suffix.lower() in {".html", ".css", ".js", ".java", ".py", ".md"}:
                    try:
                        hashes[p.name] = _file_hash(p)
                    except OSError:
                        pass
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO project_bookmarks (project_name, project_dir, open_tasks_json, decisions_json, file_hashes_json, next_action, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    project_name.strip(),
                    str(root),
                    json.dumps(open_tasks or []),
                    json.dumps(decisions or []),
                    json.dumps(hashes),
                    next_action.strip(),
                    time.time(),
                ),
            )
            bid = int(cur.lastrowid)
        return {"success": True, "id": bid, "project": project_name, "tracked_files": len(hashes)}

    def resume_bookmark(self, project_name: str) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM project_bookmarks WHERE lower(project_name) = ? ORDER BY id DESC LIMIT 1",
                (project_name.strip().lower(),),
            ).fetchone()
        if not row:
            return {"success": False, "message": f"No bookmark found for '{project_name}'."}
        root = Path(row["project_dir"])
        old_hashes: dict[str, str] = json.loads(row["file_hashes_json"] or "{}")
        changed_since: list[str] = []
        for name, old_h in old_hashes.items():
            fp = root / name
            if not fp.exists():
                changed_since.append(f"{name} (deleted)")
            else:
                try:
                    if _file_hash(fp) != old_h:
                        changed_since.append(f"{name} (modified)")
                except OSError:
                    pass
        return {
            "success": True,
            "project": row["project_name"],
            "project_dir": str(root),
            "open_tasks": json.loads(row["open_tasks_json"] or "[]"),
            "decisions": json.loads(row["decisions_json"] or "[]"),
            "next_action": row["next_action"],
            "changed_since_bookmark": changed_since,
        }

    # --- Decision Notes ---
    def save_decision(self, project_name: str, topic: str, reason: str, evidence: str = "") -> dict[str, Any]:
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO decision_notes (project_name, topic, reason, evidence, created_at) VALUES (?, ?, ?, ?, ?)",
                (project_name.strip(), topic.strip(), reason.strip(), evidence.strip(), time.time()),
            )
        return {"success": True, "id": int(cur.lastrowid), "topic": topic}

    def explain_decision(self, topic_query: str) -> dict[str, Any]:
        q = f"%{topic_query.strip().lower()}%"
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM decision_notes WHERE lower(topic) LIKE ? OR lower(reason) LIKE ? ORDER BY id DESC LIMIT 5",
                (q, q),
            ).fetchall()
        if not rows:
            return {
                "success": True,
                "has_record": False,
                "message": "Is decision ka koi saved record nahi mila (no remembered reason).",
                "records": [],
            }
        return {
            "success": True,
            "has_record": True,
            "records": [
                {
                    "project": r["project_name"],
                    "topic": r["topic"],
                    "remembered_reason": r["reason"],
                    "evidence": r["evidence"],
                }
                for r in rows
            ],
        }

    # --- Named Regression Checks ---
    def save_regression_check(self, name: str, project_name: str, rule_text: str, expected_result: str) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO regression_checks (name, project_name, rule_text, expected_result, enabled, created_at)
                VALUES (?, ?, ?, ?, 1, ?)
                ON CONFLICT(name) DO UPDATE SET
                    rule_text=excluded.rule_text, expected_result=excluded.expected_result, enabled=1
                """,
                (name.strip(), project_name.strip(), rule_text.strip(), expected_result.strip(), time.time()),
            )
        return {"success": True, "name": name.strip()}

    def list_regression_checks(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM regression_checks ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

    def delete_regression_check(self, name: str) -> dict[str, Any]:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM regression_checks WHERE lower(name) = ?", (name.strip().lower(),))
        return {"success": cur.rowcount > 0}

    # --- Delete whole project memory ---
    def delete_project_memory(self, project_name: str) -> dict[str, Any]:
        p = project_name.strip().lower()
        with self._connect() as conn:
            c1 = conn.execute("DELETE FROM project_bookmarks WHERE lower(project_name) = ?", (p,)).rowcount
            c2 = conn.execute("DELETE FROM decision_notes WHERE lower(project_name) = ?", (p,)).rowcount
            c3 = conn.execute("DELETE FROM regression_checks WHERE lower(project_name) = ?", (p,)).rowcount
        return {"success": True, "deleted_bookmarks": c1, "deleted_decisions": c2, "deleted_checks": c3}

    # --- Expiring Condition Watcher (fires ONCE, then stops!) ---
    def start_file_watcher(
        self,
        watch_path: str | Path,
        timeout_sec: int = 1200,
        on_event: Optional[Callable[[dict[str, Any]], None]] = None,
    ) -> dict[str, Any]:
        target = Path(watch_path).expanduser().resolve()
        initial_mtime = target.stat().st_mtime if target.exists() else None
        stop_ev = threading.Event()
        with self._watcher_lock:
            wid = self._next_wid
            self._next_wid += 1
            entry = {
                "id": wid,
                "path": str(target),
                "expires_at": time.time() + max(1, int(timeout_sec)),
                "event": stop_ev,
                "status": "watching",
            }
            self._watchers[wid] = entry

        def _loop() -> None:
            while time.time() < entry["expires_at"]:
                if stop_ev.is_set():
                    entry["status"] = "cancelled"
                    return
                if target.exists():
                    cur_m = target.stat().st_mtime
                    if initial_mtime is None or cur_m != initial_mtime:
                        entry["status"] = "triggered"
                        if on_event:
                            try:
                                on_event({"id": wid, "status": "triggered", "path": str(target)})
                            except Exception:
                                pass
                        return
                time.sleep(0.5)
            entry["status"] = "expired"
            if on_event:
                try:
                    on_event({"id": wid, "status": "expired", "path": str(target)})
                except Exception:
                    pass

        threading.Thread(target=_loop, name=f"jarvis-watcher-{wid}", daemon=True).start()
        return {"success": True, "id": wid, "path": str(target), "expires_at": entry["expires_at"]}

    def cancel_watcher(self, watcher_id: int) -> dict[str, Any]:
        with self._watcher_lock:
            entry = self._watchers.get(int(watcher_id))
            if not entry:
                return {"success": False, "error": f"Watcher #{watcher_id} not found."}
            entry["event"].set()
            entry["status"] = "cancelled"
        return {"success": True, "id": watcher_id, "status": "cancelled"}


project_memory = ProjectMemoryStore()
