"""Versioned file backup & Undo manager for JARVIS 3.0.

Preserves originals before overwrite/rename/move/delete so changes can be undone cleanly.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any, Optional

from jarvis.config import DATA_DIR
from jarvis.database import db

BACKUP_DIR = DATA_DIR / "backups"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

_undo_stack: list[dict[str, Any]] = []
MAX_UNDO_ITEMS = 40


def create_backup(target: Path, action: str = "modify") -> Optional[Path]:
    """Create a timestamped backup copy of an existing file or folder before altering it."""
    try:
        if not target.exists():
            return None
        stamp = time.strftime("%Y%m%d_%H%M%S")
        backup_path = BACKUP_DIR / f"{stamp}_{action}_{target.name}"
        idx = 1
        while backup_path.exists():
            backup_path = BACKUP_DIR / f"{stamp}_{idx}_{action}_{target.name}"
            idx += 1
        if target.is_dir():
            shutil.copytree(target, backup_path)
        else:
            shutil.copy2(target, backup_path)
        entry = {
            "action": action,
            "original_path": str(target),
            "backup_path": str(backup_path),
            "created_at": time.time(),
            "is_dir": target.is_dir(),
        }
        _undo_stack.append(entry)
        if len(_undo_stack) > MAX_UNDO_ITEMS:
            _undo_stack.pop(0)
        db.log_action(
            action_name=f"backup:{action}",
            arguments={"original": str(target), "backup": str(backup_path)},
            risk_level="low",
            approved=True,
            success=True,
            result_preview=f"Backup saved: {backup_path.name}",
        )
        return backup_path
    except Exception:
        return None


def list_undo_actions() -> list[dict[str, Any]]:
    return list(reversed(_undo_stack))


def undo_last_action() -> dict[str, Any]:
    """Restore the most recent backed-up file or folder."""
    if not _undo_stack:
        return {"success": False, "message": "Nothing available to undo."}
    entry = _undo_stack.pop()
    orig = Path(entry["original_path"])
    bak = Path(entry["backup_path"])
    if not bak.exists():
        return {"success": False, "error": f"Backup file missing: {bak}"}
    try:
        orig.parent.mkdir(parents=True, exist_ok=True)
        if orig.exists():
            if orig.is_dir():
                shutil.rmtree(orig)
            else:
                orig.unlink()
        if entry.get("is_dir"):
            shutil.copytree(bak, orig)
        else:
            shutil.copy2(bak, orig)
        return {
            "success": True,
            "restored": str(orig),
            "action_undone": entry["action"],
            "message": f"Restored {orig.name} from backup ({entry['action']}).",
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}
