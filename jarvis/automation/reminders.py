"""Local Reminders & Time Parser (English / Hinglish / Hindi) backed by SQLite."""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta
from typing import Any, Optional

from jarvis.database import db


def parse_reminder_time(text: str) -> Optional[float]:
    """Parse natural English/Hinglish reminder times into a Unix timestamp."""
    now = datetime.now()
    low = text.lower()

    # Relative: "in 10 minutes", "10 minute baad", "2 ghante baad", "in 30 seconds"
    m_rel = re.search(
        r"(?:in\s+)?(\d+)\s*(sec|second|seconds|min|minute|minutes|hr|hour|hours|ghante|ghanta|ghanton)(?:\s*(?:baad|later))?",
        low,
    )
    if m_rel:
        amount = int(m_rel.group(1))
        unit = m_rel.group(2)
        if unit.startswith("sec"):
            return (now + timedelta(seconds=amount)).timestamp()
        if unit.startswith("min"):
            return (now + timedelta(minutes=amount)).timestamp()
        return (now + timedelta(hours=amount)).timestamp()

    # Day offset
    day_offset = 0
    if any(w in low for w in ("parso", "day after tomorrow")):
        day_offset = 2
    elif any(w in low for w in ("kal", "tomorrow")):
        day_offset = 1

    # Explicit clock time: "8 baje", "8:30 pm", "subah 8 baje", "raat 9 baje", "shaam 6:15"
    m_time = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|baje)?", low)
    if m_time and (m_time.group(3) or m_time.group(2) or any(w in low for w in ("subah", "shaam", "raat", "dopahar", "at "))):
        hour = int(m_time.group(1))
        minute = int(m_time.group(2) or 0)
        ampm = m_time.group(3) or ""
        if ampm == "pm" and hour < 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0
        elif not ampm or ampm == "baje":
            if any(w in low for w in ("raat", "shaam", "evening", "night")) and hour < 12:
                hour += 12
            elif any(w in low for w in ("dopahar", "afternoon")) and hour < 12:
                hour += 12
            elif any(w in low for w in ("subah", "morning")) and hour == 12:
                hour = 0
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            target = now.replace(hour=hour, minute=minute, second=0, microsecond=0) + timedelta(days=day_offset)
            if target <= now and day_offset == 0:
                target += timedelta(days=1)
            return target.timestamp()

    if day_offset > 0:
        target = (now + timedelta(days=day_offset)).replace(hour=9, minute=0, second=0, microsecond=0)
        return target.timestamp()

    return None


def add_reminder(text: str, when: str = "") -> dict[str, Any]:
    """Create a persistent SQLite reminder. Accepts ISO/HH:MM or natural Hinglish time."""
    due_ts: Optional[float] = None
    if when:
        try:
            due_ts = datetime.fromisoformat(when.strip()).timestamp()
        except ValueError:
            due_ts = parse_reminder_time(when)
    if due_ts is None:
        due_ts = parse_reminder_time(text)
    if due_ts is None:
        due_ts = time.time() + 3600  # default 1 hour if no time detected

    rid = db.add_reminder(text.strip(), due_ts)
    due_str = datetime.fromtimestamp(due_ts).strftime("%d %b %Y, %I:%M %p")
    return {
        "success": True,
        "id": rid,
        "text": text.strip(),
        "due_at": due_ts,
        "due_str": due_str,
        "message": f"Reminder #{rid} set for {due_str}: {text.strip()}",
    }


def list_reminders(include_done: bool = False) -> dict[str, Any]:
    rows = db.get_reminders(include_done=include_done)
    items = [
        {
            "id": r["id"],
            "text": r["text"],
            "due_at": r["due_at"],
            "due_str": datetime.fromtimestamp(r["due_at"]).strftime("%d %b %Y, %I:%M %p"),
            "done": bool(r["done"]),
        }
        for r in rows
    ]
    return {"success": True, "count": len(items), "reminders": items}


def complete_reminder(reminder_id: int) -> dict[str, Any]:
    ok = db.mark_reminder_done(reminder_id, True)
    return {"success": ok, "message": f"Reminder #{reminder_id} marked done." if ok else "Reminder not found."}


def delete_reminder(reminder_id: int) -> dict[str, Any]:
    ok = db.delete_reminder(reminder_id)
    return {"success": ok, "message": f"Reminder #{reminder_id} deleted." if ok else "Reminder not found."}
