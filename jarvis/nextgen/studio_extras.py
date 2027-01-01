"""Features #7 (Code Visualizer), #8 (Mobile Pairing), #10 (Auto Demo Creator),
#11 (Smart Resource Manager), #14 (Personal Knowledge Graph), and #15 (Smart Home Integration).
"""

from __future__ import annotations

import re
import secrets
import shutil
import socket
import time
from pathlib import Path
from typing import Any, Optional

import httpx
import psutil

from jarvis.config import DATA_DIR
from jarvis.database import db
from jarvis.security import confirmation_manager


# --- #7: AI Code Visualizer (Java Stack / Heap Memory Diagram SVG) ---
def visualize_java_memory(java_code: str) -> dict[str, Any]:
    """Parse Java primitives & `new` objects and build a clean Stack/Heap diagram + SVG."""
    stack_vars: list[dict[str, str]] = []
    heap_objs: list[dict[str, str]] = []
    addr = 0x1000

    for line in java_code.splitlines():
        s = line.strip()
        m_obj = re.match(r"(\w+(?:<[^>]+>)?)\s+(\w+)\s*=\s*new\s+([^;]+);", s)
        if m_obj:
            ctype, var, expr = m_obj.groups()
            hex_addr = f"0x{addr:X}"
            addr += 0x100
            stack_vars.append({"name": var, "type": ctype, "value": f"ref → {hex_addr}"})
            heap_objs.append({"address": hex_addr, "object": f"new {expr.strip()}"})
            continue
        m_prim = re.match(r"(int|double|float|boolean|char|long|String)\s+(\w+)\s*=\s*([^;]+);", s)
        if m_prim:
            ptype, var, val = m_prim.groups()
            stack_vars.append({"name": var, "type": ptype, "value": val.strip()})

    svg_lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="560" height="240" style="background:#040812;font-family:Consolas,monospace">',
        '<text x="20" y="28" fill="#2ea8ff" font-size="14" font-weight="bold">STACK MEMORY</text>',
        '<text x="300" y="28" fill="#22e58b" font-size="14" font-weight="bold">HEAP MEMORY</text>',
    ]
    for idx, sv in enumerate(stack_vars[:6]):
        y = 50 + idx * 30
        svg_lines.append(f'<rect x="20" y="{y}" width="230" height="24" rx="4" fill="#0b1830" stroke="#2ea8ff"/>')
        svg_lines.append(f'<text x="30" y="{y+16}" fill="#eaf4ff" font-size="11">{sv["type"]} {sv["name"]} = {sv["value"]}</text>')
    for idx, ho in enumerate(heap_objs[:6]):
        y = 50 + idx * 30
        svg_lines.append(f'<rect x="300" y="{y}" width="240" height="24" rx="4" fill="#082418" stroke="#22e58b"/>')
        svg_lines.append(f'<text x="310" y="{y+16}" fill="#d8ffea" font-size="11">[{ho["address"]}] {ho["object"][:26]}</text>')
    svg_lines.append("</svg>")
    return {
        "success": True,
        "stack": stack_vars,
        "heap": heap_objs,
        "svg": "\n".join(svg_lines),
    }


# --- #8: Mobile Integration (Opt-in Secure Pairing Token + Local URL) ---
def generate_mobile_pairing_info(port: int = 8765) -> dict[str, Any]:
    """Generate a temporary 6-digit pairing PIN and LAN preview URL (server stays 127.0.0.1 unless user enables LAN)."""
    pin = f"{secrets.randbelow(900000) + 100000}"
    try:
        lan_ip = socket.gethostbyname(socket.gethostname())
    except Exception:
        lan_ip = "127.0.0.1"
    return {
        "success": True,
        "pairing_pin": pin,
        "local_ip": lan_ip,
        "preview_url": f"http://{lan_ip}:{port}/api/health",
        "security_note": "By default JARVIS stays bound to 127.0.0.1 (private). Only expose LAN preview when you explicitly approve on trusted Wi-Fi.",
    }


# --- #10: Automatic Demo Creator (Captioned Walkthrough Storyboard + optional ffmpeg check) ---
def create_demo_storyboard(project_name: str, captions: list[str] | None = None, output_dir: str | Path | None = None) -> dict[str, Any]:
    """Create a captioned SRT subtitle track + HTML walkthrough storyboard (checks ffmpeg for MP4 export)."""
    out = Path(output_dir) if output_dir else (DATA_DIR / "demos" / re.sub(r"[^a-zA-Z0-9_-]+", "_", project_name))
    out.mkdir(parents=True, exist_ok=True)
    caps = captions or [
        f"Welcome to {project_name}",
        "Desktop responsive navigation and clean layout",
        "Mobile layout check at 390px — zero overflow",
        "Built locally with JARVIS AI Studio",
    ]
    srt_lines: list[str] = []
    for i, text in enumerate(caps, start=1):
        t0, t1 = (i - 1) * 4, i * 4
        srt_lines.append(f"{i}\n00:00:{t0:02d},000 --> 00:00:{t1:02d},000\n{text}\n")
    srt_path = out / "captions.srt"
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    html_cards = "\n".join(f'<div class="slide"><span>Scene {i+1}</span><p>{c}</p></div>' for i, c in enumerate(caps))
    html_path = out / "storyboard.html"
    html_path.write_text(
        f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{project_name} Demo</title>"
        "<style>body{background:#040812;color:#eaf4ff;font-family:Segoe UI,sans-serif;padding:24px}"
        ".slide{background:#0b1830;border:1px solid #2ea8ff;border-radius:10px;padding:18px;margin-bottom:12px}"
        "span{color:#2ea8ff;font-weight:700;font-size:12px}</style></head><body>"
        f"<h1>{project_name} — Demo Walkthrough</h1>{html_cards}</body></html>",
        encoding="utf-8",
    )
    return {
        "success": True,
        "srt_path": str(srt_path),
        "storyboard_html": str(html_path),
        "ffmpeg_installed": bool(shutil.which("ffmpeg")),
        "note": "Captions & storyboard created!" + (" ffmpeg ready for MP4 stitching." if shutil.which("ffmpeg") else " (Install ffmpeg to stitch screenshots into MP4.)"),
    }


# --- #11: Smart Resource Manager ---
def analyze_resources() -> dict[str, Any]:
    """Identify why the laptop feels slow and suggest safe optimizations (never force-kills OS processes)."""
    vm = psutil.virtual_memory()
    cpu = psutil.cpu_percent(interval=0.3)
    protected = {"system", "system idle process", "csrss.exe", "explorer.exe", "wininit.exe", "svchost.exe", "lsass.exe"}
    hogs: list[dict[str, Any]] = []
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            name = p.info["name"] or ""
            mb = (p.info["memory_info"].rss if p.info["memory_info"] else 0) / (1024 ** 2)
            if name.lower() not in protected and mb >= 80:
                hogs.append({"name": name, "ram_mb": round(mb, 1)})
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    hogs.sort(key=lambda x: x["ram_mb"], reverse=True)
    tips: list[str] = []
    if vm.percent >= 85:
        tips.append(f"RAM {vm.percent}% full hai — top heavy apps ({', '.join(h['name'] for h in hogs[:3])}) band karke 500+ MB free ho sakta hai.")
    if cpu >= 80:
        tips.append(f"CPU {cpu}% busy hai — background scans/builds finish hone do ya extra browser tabs band karo.")
    if not tips:
        tips.append("Laptop resources healthy hain — smooth chal raha hai!")
    return {"success": True, "cpu_percent": cpu, "ram_percent": vm.percent, "heavy_apps": hogs[:6], "tips_hinglish": tips}


# --- #14: Personal Knowledge Graph (Nodes + Edges + Interactive SVG) ---
def build_knowledge_graph() -> dict[str, Any]:
    """Build an interconnected graph from SQLite memories, frequent apps & reminders."""
    nodes: list[dict[str, str]] = [{"id": "user:ritesh", "label": "Ritesh", "group": "user"}]
    edges: list[dict[str, str]] = []
    for m in db.get_memories()[:15]:
        nid = f"mem:{m['key']}"
        nodes.append({"id": nid, "label": f"{m['key']}: {m['value'][:18]}", "group": m.get("category", "memory")})
        edges.append({"from": "user:ritesh", "to": nid, "label": "remembers"})
    for a in db.get_frequent_apps(6):
        aid = f"app:{a['app_name']}"
        nodes.append({"id": aid, "label": f"{a['app_name'].title()} ({a['launch_count']}x)", "group": "app"})
        edges.append({"from": "user:ritesh", "to": aid, "label": "uses"})
    for r in db.get_reminders(include_done=False)[:6]:
        rid = f"rem:{r['id']}"
        nodes.append({"id": rid, "label": r["text"][:20], "group": "reminder"})
        edges.append({"from": "user:ritesh", "to": rid, "label": "reminded"})

    # Render radial SVG graph
    import math
    cx, cy, rad = 280, 180, 125
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="560" height="360" style="background:#040812;font-family:Segoe UI,sans-serif">']
    satellites = nodes[1:]
    for idx, nd in enumerate(satellites):
        ang = (2 * math.pi * idx) / max(1, len(satellites))
        x, y = cx + rad * math.cos(ang), cy + rad * math.sin(ang)
        color = "#22e58b" if nd["group"] == "app" else ("#ffc107" if nd["group"] == "reminder" else "#2ea8ff")
        svg.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="#1c4e78" stroke-width="1.5"/>')
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="{color}"/>')
        svg.append(f'<text x="{x+11:.1f}" y="{y+4:.1f}" fill="#eaf4ff" font-size="10">{nd["label"]}</text>')
    svg.append(f'<circle cx="{cx}" cy="{cy}" r="22" fill="#0077dd" stroke="#2ea8ff" stroke-width="2"/>')
    svg.append(f'<text x="{cx}" y="{cy+4}" text-anchor="middle" fill="#fff" font-size="11" font-weight="bold">Ritesh</text>')
    svg.append("</svg>")
    return {"success": True, "node_count": len(nodes), "edge_count": len(edges), "nodes": nodes, "edges": edges, "svg": "\n".join(svg)}


# --- #15: Smart Home Integration (Permission-Gated Webhook / Safe Mock) ---
_MOCK_DEVICES = {"light": "off", "fan": "off", "ac": "off"}


def control_smart_home(
    device: str,
    action: str,
    webhook_url: Optional[str] = None,
    require_confirm: bool = True,
) -> dict[str, Any]:
    """Control a compatible smart device (Home Assistant webhook) or simulate safely when no hardware is paired."""
    dev = device.strip().lower()
    act = action.strip().lower()
    if act not in {"on", "off", "toggle"}:
        return {"success": False, "error": "Action must be: on, off, or toggle."}
    if require_confirm:
        ok, reason = confirmation_manager.request(
            action="smart_home",
            description=f"Smart Home: turn '{dev}' -> '{act}'",
            risk_level="low",
        )
        if not ok:
            return {"success": False, "cancelled": True, "message": f"Cancelled: {reason}"}
    if webhook_url and webhook_url.startswith(("http://", "https://")):
        try:
            with httpx.Client(timeout=5.0) as client:
                r = client.post(webhook_url, json={"device": dev, "action": act})
            return {"success": r.is_success, "mode": "webhook", "status_code": r.status_code, "device": dev, "action": act}
        except Exception as exc:
            return {"success": False, "mode": "webhook", "error": str(exc)}
    # Safe local mock state (clearly labeled!)
    cur = _MOCK_DEVICES.get(dev, "off")
    nxt = ("on" if cur == "off" else "off") if act == "toggle" else act
    _MOCK_DEVICES[dev] = nxt
    return {
        "success": True,
        "mode": "mock_simulation",
        "device": dev,
        "state": nxt,
        "message": f"[MOCK — no physical smart device paired] '{dev}' set to {nxt.upper()}.",
    }
