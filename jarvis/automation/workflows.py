"""Coding, Web Responsive Check, Study Mode & Countdown Timer workflows for Ritesh's JARVIS."""

from __future__ import annotations

import re
import threading
import time
from typing import Any, Callable, Optional

from jarvis.automation.docs_rag import docs_index

# --- Active Countdown Timers ---
_timers_lock = threading.Lock()
_timers: dict[int, dict[str, Any]] = {}
_next_timer_id = 1
_timer_callback: Optional[Callable[[dict[str, Any]], None]] = None


def set_timer_callback(cb: Callable[[dict[str, Any]], None]) -> None:
    global _timer_callback
    _timer_callback = cb


def start_timer(duration_sec: int, label: str = "Timer") -> dict[str, Any]:
    """Start a real background countdown timer that notifies on completion."""
    global _next_timer_id
    secs = max(1, min(86400, int(duration_sec)))
    stop_ev = threading.Event()
    with _timers_lock:
        tid = _next_timer_id
        _next_timer_id += 1
        ends_at = time.time() + secs
        entry = {
            "id": tid,
            "label": label.strip() or f"Timer #{tid}",
            "duration_sec": secs,
            "ends_at": ends_at,
            "event": stop_ev,
            "done": False,
        }
        _timers[tid] = entry

    def _run() -> None:
        cancelled = stop_ev.wait(secs)
        if not cancelled:
            with _timers_lock:
                entry["done"] = True
            if _timer_callback:
                try:
                    _timer_callback({"id": tid, "label": entry["label"], "duration_sec": secs})
                except Exception:
                    pass

    threading.Thread(target=_run, name=f"jarvis-timer-{tid}", daemon=True).start()
    mins, rem = divmod(secs, 60)
    human = f"{mins}m {rem}s" if mins else f"{rem}s"
    return {
        "success": True,
        "id": tid,
        "label": entry["label"],
        "duration_sec": secs,
        "ends_at": ends_at,
        "message": f"Timer #{tid} ({entry['label']}) started for {human}.",
    }


def list_timers() -> dict[str, Any]:
    now = time.time()
    with _timers_lock:
        items = [
            {
                "id": t["id"],
                "label": t["label"],
                "remaining_sec": max(0, int(t["ends_at"] - now)),
                "done": t["done"],
            }
            for t in _timers.values()
            if not t["done"]
        ]
    return {"success": True, "count": len(items), "timers": items}


def cancel_timer(timer_id: int) -> dict[str, Any]:
    with _timers_lock:
        t = _timers.get(int(timer_id))
        if not t:
            return {"success": False, "error": f"Timer #{timer_id} not found."}
        t["event"].set()
        t["done"] = True
    return {"success": True, "message": f"Timer #{timer_id} cancelled."}


# --- Java Error Explainer (Hinglish) ---
_JAVA_ERRORS: list[tuple[re.Pattern[str], str, str]] = [
    (
        re.compile(r"error:\s*';'\s*expected", re.I),
        "Is line (ya isse upar wali line) ke end me semicolon `;` missing hai.",
        "Statement ke end me `;` add karo.",
    ),
    (
        re.compile(r"error:\s*cannot find symbol", re.I),
        "Java ko ye variable/method/class name nahi mil raha — spelling mistake, case-sensitivity, ya missing `import` ho sakta hai.",
        "Variable/method ki exact spelling, declaration scope, aur required `import` statement check karo.",
    ),
    (
        re.compile(r"NullPointerException", re.I),
        "Kisi `null` reference par method call ya field access ho raha hai.",
        "Use karne se pehle `if (obj != null) { ... }` check lagao ya object initialize karo (`new ...()`).",
    ),
    (
        re.compile(r"ArrayIndexOutOfBoundsException", re.I),
        "Array ki valid range (`0` se `length - 1`) ke bahar ka index access ho raha hai.",
        "Loop condition `i <= arr.length` ki jagah `i < arr.length` rakho.",
    ),
    (
        re.compile(r"incompatible types:\s*(.+)", re.I),
        "Do alag data types assign/return ho rahe hain (jaise `String` ko `int` me daalna).",
        "Sahi type use karo ya convert karo (e.g., `Integer.parseInt(...)` ya explicit cast).",
    ),
    (
        re.compile(r"class\s+(\w+)\s+is public,\s+should be declared in a file named\s+(\w+\.java)", re.I),
        "Public class ka naam aur `.java` file ka naam exactly match hona chahiye.",
        "File ko rename karo ya class name match karo.",
    ),
    (
        re.compile(r"ClassCastException", re.I),
        "Ek object ko incompatible subclass type me force-cast kiya ja raha hai.",
        "Cast karne se pehle `if (obj instanceof TargetType)` check lagao.",
    ),
]


def explain_java_error(error_text: str) -> dict[str, Any]:
    """Explain a Java compiler/runtime error in Hinglish with line number and minimal fix."""
    m_line = re.search(r":(\d+):", error_text)
    line_num = int(m_line.group(1)) if m_line else None
    for pat, explanation_hi, fix_hi in _JAVA_ERRORS:
        if pat.search(error_text):
            return {
                "success": True,
                "line": line_num,
                "explanation_hinglish": explanation_hi,
                "suggested_fix": fix_hi,
                "message": (
                    f"Line {line_num}: " if line_num else ""
                ) + f"{explanation_hi} Fix: {fix_hi}",
            }
    return {
        "success": True,
        "line": line_num,
        "explanation_hinglish": "Ye specific pattern built-in Java list me nahi mila — error line aur stack trace ka top line check karo.",
        "suggested_fix": "Code snippet share karo to minimal patch bata sakta hoon.",
    }


# --- Study Mode (Source-Grounded Q&A + Quiz + Mock Interview) ---
_BUILTIN_JAVA_CARDS: dict[str, tuple[str, str]] = {
    "stringbuilder vs stringbuffer": (
        "`StringBuilder` **non-synchronized** (not thread-safe) hai isliye **fast** hai — single-thread code ke liye best. "
        "`StringBuffer` **synchronized** (thread-safe) hai isliye thoda **slow** hai — multi-thread code me safe.",
        "Single-threaded loop me string append karna ho to `StringBuilder` ya `StringBuffer` choose karoge, aur kyun?",
    ),
    "oop": (
        "OOP ke 4 pillars hain: **Encapsulation** (data hiding), **Inheritance** (code reuse), **Polymorphism** (ek interface, multiple forms), "
        "aur **Abstraction** (complexity hide karke sirf zaroori details dikhana).",
        "Method overloading aur method overriding me kya difference hai?",
    ),
}


def study_topic_from_docs(topic: str) -> dict[str, Any]:
    """Search indexed local PDFs/notes first; clearly separate source citations from general knowledge."""
    res = docs_index.search(topic, limit=4)
    citations = res.get("citations", []) if res.get("success") else []
    low = topic.lower()

    general_note = ""
    first_question = f"{topic} ko apne shabdon me 2 line me explain karo."
    for key, (ans, q) in _BUILTIN_JAVA_CARDS.items():
        if all(tok in low for tok in key.split() if tok != "vs"):
            general_note = ans
            first_question = q
            break

    return {
        "success": True,
        "topic": topic,
        "found_in_local_docs": len(citations) > 0,
        "citations": citations,
        "general_knowledge": general_note,
        "interview_question": first_question,
        "note": (
            f"Found {len(citations)} matching passage(s) in your indexed documents."
            if citations
            else "Not found in your indexed local documents — showing general knowledge separately."
        ),
    }


# --- Web Responsive Check (Desktop + Mobile overflow, console errors, broken links) ---
def check_web_responsive(url_or_path: str) -> dict[str, Any]:
    """Open a local HTML file or localhost URL in Playwright and audit desktop & mobile layouts."""
    from pathlib import Path

    target = url_or_path.strip()
    if not target.startswith(("http://", "https://", "file://")):
        p = Path(target).expanduser().resolve()
        if p.is_dir():
            p = p / "index.html"
        if not p.exists():
            return {"success": False, "error": f"Web file not found: {p}"}
        target = p.as_uri()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {"success": False, "error": "Playwright not installed."}

    report: dict[str, Any] = {"success": True, "url": target, "console_errors": [], "viewports": {}}
    try:
        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(channel="chrome", headless=True)
            except Exception:
                browser = pw.chromium.launch(headless=True)
            for label, width, height in (("desktop", 1280, 800), ("mobile", 390, 844)):
                page = browser.new_page(viewport={"width": width, "height": height})
                page.on("console", lambda msg: report["console_errors"].append(msg.text) if msg.type == "error" else None)
                page.goto(target, wait_until="load", timeout=15000)
                metrics = page.evaluate(
                    """() => ({
                        title: document.title,
                        scrollWidth: document.documentElement.scrollWidth,
                        innerWidth: window.innerWidth,
                        overflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
                        brokenImages: Array.from(document.querySelectorAll('img')).filter(i => !i.complete || i.naturalWidth === 0).length,
                        emptyLinks: Array.from(document.querySelectorAll('a')).filter(a => !a.getAttribute('href') || a.getAttribute('href') === '#').length,
                        focusableCount: document.querySelectorAll('a,button,input,select,textarea,[tabindex]').length
                    })"""
                )
                metrics["has_horizontal_overflow"] = metrics["overflowPx"] > 1
                report["viewports"][label] = metrics
                page.close()
            browser.close()
        return report
    except Exception as exc:
        return {"success": False, "error": f"Responsive check failed: {exc}"}
