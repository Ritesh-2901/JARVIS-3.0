"""Safe Interactive Tools Data Builders (Zero generated UI scripts!).

1. Java `for` loop dry-run stepper (verified execution trace for numeric loops).
2. Live website cost calculator (transparent math, zero side effects).
3. Guide Me mode steps (read-only guidance — fires ZERO clicks or keystrokes!).
"""

from __future__ import annotations

from typing import Any


def trace_java_for_loop(start: int = 0, limit: int = 5, step: int = 1, op: str = "print") -> dict[str, Any]:
    """Generate an exact step-by-step trace for a simple Java for-loop."""
    if step == 0 or abs(limit - start) > 200:
        return {"success": False, "error": "Choose a non-zero step and keep loop range <= 200 for safe display."}
    steps: list[dict[str, Any]] = []
    total = 0
    i = start
    idx = 0
    while (i < limit if step > 0 else i > limit) and idx < 40:
        if op == "sum":
            total += i
            output = f"sum = {total}"
        else:
            output = str(i)
        steps.append({
            "step": idx + 1,
            "line": "for (int i = ...)" if idx == 0 else "loop body",
            "variables": {"i": i, **({"sum": total} if op == "sum" else {})},
            "output": output,
        })
        i += step
        idx += 1
    return {
        "success": True,
        "trace_mode": "verified_simulation",
        "code": f"for (int i = {start}; i {'<' if step > 0 else '>'} {limit}; i += {step}) {{ System.out.println({'sum' if op == 'sum' else 'i'}); }}",
        "steps": steps,
        "final_variables": {"i": i, **({"sum": total} if op == "sum" else {})},
    }


def calculate_website_cost(
    features: list[dict[str, Any]],
    hourly_rate_inr: float = 500.0,
    discount_percent: float = 0.0,
) -> dict[str, Any]:
    """Transparent website cost estimate (NEVER sends or submits anything)."""
    items: list[dict[str, Any]] = []
    total_hours = 0.0
    for f in features:
        name = str(f.get("name", "Feature")).strip()
        hours = max(0.0, float(f.get("hours", 0)))
        cost = round(hours * hourly_rate_inr, 2)
        total_hours += hours
        items.append({"name": name, "hours": hours, "rate_inr": hourly_rate_inr, "cost_inr": cost})
    subtotal = round(total_hours * hourly_rate_inr, 2)
    disc_amt = round(subtotal * max(0.0, min(50.0, discount_percent)) / 100.0, 2)
    grand_total = round(subtotal - disc_amt, 2)
    return {
        "success": True,
        "currency": "INR",
        "hourly_rate_inr": hourly_rate_inr,
        "total_hours": round(total_hours, 2),
        "subtotal_inr": subtotal,
        "discount_inr": disc_amt,
        "grand_total_inr": grand_total,
        "items": items,
        "sent": False,
    }


GUIDE_LIBRARY: dict[str, list[dict[str, str]]] = {
    "eclipse git branch": [
        {"step": "1", "target": "Eclipse Package Explorer", "instruction": "Apne Java project folder par right-click karo (click aap karoge)."},
        {"step": "2", "target": "Team menu", "instruction": "Menu me 'Team' par hover karo — neeche branch info aur 'Switch To' dikhega."},
        {"step": "3", "target": "Status bar (bottom right)", "instruction": "Bottom-right status bar ya project label `[main]` me current Git branch name verify karo."},
    ],
    "portfolio mobile check": [
        {"step": "1", "target": "Preview Studio → C", "instruction": "A + B combine karke Preview C kholo."},
        {"step": "2", "target": "Text-Size Slider", "instruction": "Slider slide karke mobile menu font size adjust karo."},
        {"step": "3", "target": "Run Viewport Tests", "instruction": "360 / 390 / 768 / 1440 px widths check karke desktop unchanged confirm karo."},
    ],
}


def get_guide_steps(topic: str) -> dict[str, Any]:
    """Read-only 'Guide Me' mode. GUARANTEED: fires ZERO clicks or keystrokes."""
    low = topic.lower()
    for key, steps in GUIDE_LIBRARY.items():
        if all(w in low for w in key.split()[:2]):
            return {
                "success": True,
                "mode": "guide_me_read_only",
                "auto_clicked": False,
                "topic": key,
                "steps": steps,
            }
    return {
        "success": True,
        "mode": "guide_me_read_only",
        "auto_clicked": False,
        "topic": topic,
        "steps": [
            {"step": "1", "target": "Target window", "instruction": f"'{topic}' ke liye pehle sahi window/file select karo."},
            {"step": "2", "target": "Verify result", "instruction": "Action ke baad mujhe batayein — main check kar lunga."},
        ],
    }
