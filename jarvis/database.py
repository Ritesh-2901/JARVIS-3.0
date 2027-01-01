"""SQLite persistence layer for JARVIS 3.0."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Optional

from jarvis.config import DB_PATH


class JarvisDatabase:
    """Thread-safe SQLite store for conversations, history, memories, settings, and audit logs."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    source TEXT DEFAULT 'text',
                    tool_calls_json TEXT,
                    created_at REAL NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS command_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    command TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'text',
                    status TEXT NOT NULL DEFAULT 'ok',
                    response_preview TEXT,
                    elapsed_ms INTEGER DEFAULT 0,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT UNIQUE NOT NULL,
                    value TEXT NOT NULL,
                    category TEXT DEFAULT 'general',
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS action_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    action_name TEXT NOT NULL,
                    arguments_json TEXT,
                    risk_level TEXT DEFAULT 'low',
                    approved INTEGER DEFAULT 1,
                    success INTEGER DEFAULT 1,
                    result_preview TEXT,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text TEXT NOT NULL,
                    due_at REAL NOT NULL,
                    done INTEGER DEFAULT 0,
                    notified INTEGER DEFAULT 0,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS app_usage (
                    app_name TEXT PRIMARY KEY,
                    launch_count INTEGER DEFAULT 0,
                    last_used_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS permissions (
                    capability TEXT PRIMARY KEY,
                    enabled INTEGER DEFAULT 1,
                    updated_at REAL NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id);
                CREATE INDEX IF NOT EXISTS idx_history_created ON command_history(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_reminders_due ON reminders(done, notified, due_at);
                """
            )

    # --- Sessions ---
    def ensure_session(self, session_id: Optional[str] = None, title: str = "Main Session") -> str:
        with self._lock, self._connect() as conn:
            if session_id:
                row = conn.execute("SELECT id FROM sessions WHERE id = ?", (session_id,)).fetchone()
                if row:
                    return session_id
            else:
                row = conn.execute("SELECT id FROM sessions ORDER BY updated_at DESC LIMIT 1").fetchone()
                if row:
                    return row["id"]

            new_id = session_id or uuid.uuid4().hex[:12]
            now = time.time()
            conn.execute(
                "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (new_id, title, now, now),
            )
            return new_id

    def create_session(self, title: str = "New Session") -> str:
        return self.ensure_session(session_id=uuid.uuid4().hex[:12], title=title)

    # --- Messages ---
    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        source: str = "text",
        tool_calls: Optional[list[dict[str, Any]]] = None,
    ) -> int:
        now = time.time()
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (session_id, "Main Session", now, now),
            )
            cur = conn.execute(
                """
                INSERT INTO messages (session_id, role, content, source, tool_calls_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, role, content, source, json.dumps(tool_calls) if tool_calls else None, now),
            )
            conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id))
            return int(cur.lastrowid)

    def get_messages(self, session_id: str, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, session_id, role, content, source, tool_calls_json, created_at
                FROM messages
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        result: list[dict[str, Any]] = []
        for row in reversed(rows):
            result.append(
                {
                    "id": row["id"],
                    "session_id": row["session_id"],
                    "role": row["role"],
                    "content": row["content"],
                    "source": row["source"],
                    "tool_calls": json.loads(row["tool_calls_json"]) if row["tool_calls_json"] else [],
                    "created_at": row["created_at"],
                }
            )
        return result

    def clear_session_messages(self, session_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))

    # --- Command History ---
    def add_command_history(
        self,
        command: str,
        source: str = "text",
        status: str = "ok",
        response_preview: str = "",
        elapsed_ms: int = 0,
    ) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO command_history (command, source, status, response_preview, elapsed_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (command, source, status, response_preview[:300], elapsed_ms, time.time()),
            )
            return int(cur.lastrowid)

    def get_command_history(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, command, source, status, response_preview, elapsed_ms, created_at
                FROM command_history
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def clear_command_history(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM command_history")

    # --- Memories ---
    def set_memory(self, key: str, value: str, category: str = "general") -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO memories (key, value, category, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value, category=excluded.category, updated_at=excluded.updated_at
                """,
                (key.strip().lower(), value.strip(), category, time.time()),
            )

    def get_memories(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT key, value, category, updated_at FROM memories ORDER BY updated_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def delete_memory(self, key: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM memories WHERE key = ?", (key.strip().lower(),))

    # --- Settings (non-secret only!) ---
    def save_setting(self, key: str, value: Any) -> None:
        if "api_key" in key.lower() or "password" in key.lower() or "secret" in key.lower():
            return
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json, updated_at=excluded.updated_at
                """,
                (key, json.dumps(value), time.time()),
            )

    def load_settings(self) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT key, value_json FROM settings").fetchall()
        out: dict[str, Any] = {}
        for row in rows:
            try:
                out[row["key"]] = json.loads(row["value_json"])
            except json.JSONDecodeError:
                continue
        return out

    # --- Action Audit Logs ---
    def log_action(
        self,
        action_name: str,
        arguments: dict[str, Any],
        risk_level: str = "low",
        approved: bool = True,
        success: bool = True,
        result_preview: str = "",
    ) -> None:
        # Redact any potentially sensitive argument values before logging
        safe_args = {}
        for k, v in arguments.items():
            lk = k.lower()
            if any(tok in lk for tok in ("password", "secret", "token", "api_key")):
                safe_args[k] = "***REDACTED***"
            else:
                safe_args[k] = v
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO action_logs (action_name, arguments_json, risk_level, approved, success, result_preview, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    action_name,
                    json.dumps(safe_args, default=str)[:2000],
                    risk_level,
                    1 if approved else 0,
                    1 if success else 0,
                    str(result_preview)[:500],
                    time.time(),
                ),
            )

    def get_action_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM action_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    # --- Reminders ---
    def add_reminder(self, text: str, due_at: float) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO reminders (text, due_at, done, notified, created_at) VALUES (?, ?, 0, 0, ?)",
                (text.strip(), float(due_at), time.time()),
            )
            return int(cur.lastrowid)

    def get_reminders(self, include_done: bool = True) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if include_done:
                rows = conn.execute("SELECT * FROM reminders ORDER BY done ASC, due_at ASC").fetchall()
            else:
                rows = conn.execute("SELECT * FROM reminders WHERE done = 0 ORDER BY due_at ASC").fetchall()
        return [dict(r) for r in rows]

    def get_due_reminders(self, now_ts: Optional[float] = None) -> list[dict[str, Any]]:
        now = time.time() if now_ts is None else now_ts
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE done = 0 AND notified = 0 AND due_at <= ? ORDER BY due_at ASC",
                (now,),
            ).fetchall()
        return [dict(r) for r in rows]

    def mark_reminder_notified(self, reminder_id: int) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("UPDATE reminders SET notified = 1 WHERE id = ?", (int(reminder_id),))

    def mark_reminder_done(self, reminder_id: int, done: bool = True) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("UPDATE reminders SET done = ?, notified = 1 WHERE id = ?", (1 if done else 0, int(reminder_id)))
            return cur.rowcount > 0

    def delete_reminder(self, reminder_id: int) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM reminders WHERE id = ?", (int(reminder_id),))
            return cur.rowcount > 0

    # --- Frequently Used Apps ---
    def record_app_usage(self, app_name: str) -> None:
        key = app_name.strip().lower()
        if not key:
            return
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO app_usage (app_name, launch_count, last_used_at)
                VALUES (?, 1, ?)
                ON CONFLICT(app_name) DO UPDATE SET
                    launch_count = launch_count + 1,
                    last_used_at = excluded.last_used_at
                """,
                (key, time.time()),
            )

    def get_frequent_apps(self, limit: int = 10) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT app_name, launch_count, last_used_at FROM app_usage ORDER BY launch_count DESC, last_used_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    # --- Capability Permissions ---
    def set_permission(self, capability: str, enabled: bool) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO permissions (capability, enabled, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(capability) DO UPDATE SET
                    enabled = excluded.enabled,
                    updated_at = excluded.updated_at
                """,
                (capability.strip().lower(), 1 if enabled else 0, time.time()),
            )

    def get_permissions(self) -> dict[str, bool]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT capability, enabled FROM permissions").fetchall()
        return {r["capability"]: bool(r["enabled"]) for r in rows}


db = JarvisDatabase()
