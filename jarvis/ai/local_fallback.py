"""Local deterministic command parser (English / Hindi / Hinglish) used when no OpenAI API key is set or offline."""

from __future__ import annotations

import random
import re
import socket
from datetime import datetime
from typing import Any

from jarvis.ai.no_key_brain import get_saved_user_name, try_no_key_intelligence
from jarvis.ai.tools import execute_tool
from jarvis.config import settings
from jarvis.models import ToolCallSummary

_HINGLISH_WORDS_RE = re.compile(
    r"\b("
    r"karo|kardo|kar\s+do|banao|banado|bana\s+do|kholo|kholdo|khol\s+do|"
    r"band|hatao|hatado|hata\s+do|dhundho|dhoondo|dikhao|dikhado|likho|padho|"
    r"chalao|chala\s+do|batao|batado|bata\s+do|sunao|karna|chahiye|"
    r"kitna|kitni|kitne|mera|meri|mere|tera|teri|tere|mujhe|tum|tumhe|tu|aap|kaun|kon|bhai|yaar|dost|"
    r"par|pe|mein|naam|kaise|kya|kahan|kab|aaj|samay|tarikh|tareekh|"
    r"awaz|awaaz|badhao|badha|kam|neeche|upar|chalu|namaste|namaskar|"
    r"shukriya|dhanyawad|theek|accha|achha|haan|nahi|wala|wali|kaunse|baje"
    r")\b",
    flags=re.I,
)

_LOC_KEYWORDS = {
    "desktop": "desktop",
    "documents": "documents",
    "document": "documents",
    "docs": "documents",
    "downloads": "downloads",
    "download": "downloads",
    "pictures": "pictures",
    "picture": "pictures",
    "photos": "pictures",
    "music": "music",
    "videos": "videos",
    "video": "videos",
    "home": "home",
}

_APP_KEYWORDS = [
    ("vs code", "vscode"), ("visual studio code", "vscode"), ("vscode", "vscode"),
    ("google chrome", "chrome"), ("chrome", "chrome"),
    ("microsoft edge", "edge"), ("edge", "edge"),
    ("notepad", "notepad"), ("calculator", "calculator"), ("calc", "calculator"),
    ("file explorer", "explorer"), ("explorer", "explorer"), ("my computer", "explorer"), ("this pc", "explorer"),
    ("paint", "paint"), ("task manager", "task manager"), ("settings", "settings"),
    ("windows terminal", "terminal"), ("terminal", "terminal"),
    ("powershell", "powershell"), ("cmd", "cmd"), ("command prompt", "cmd"),
    ("spotify", "spotify"), ("discord", "discord"), ("whatsapp", "whatsapp"),
    ("telegram", "telegram"), ("vlc", "vlc"),
    ("ms word", "word"), ("word", "word"),
    ("ms excel", "excel"), ("excel", "excel"),
    ("powerpoint", "powerpoint"), ("ppt", "powerpoint"),
]

_FILLER_TAIL_RE = re.compile(
    r"(?:^|\s+)(?:please|pls|plz|bhai|yaar|sir|jarvis|ji|karo|kardo|kar\s+do|banao|banado|bana\s+do|bana\s+de|bna|"
    r"create|make|kholo|kholdo|khol\s+do|open|dikhao|dikhado|hatao|hatado|hata\s+do|mita\s+do|delete|remove|padho|read|"
    r"folder|directory|dir|file|naam\s+ka|naam\s+ki|naam\s+ke|ka|ki|ke|ek)+\s*$",
    flags=re.I,
)
_FILLER_HEAD_RE = re.compile(
    r"^(?:(?:please|pls|plz|bhai|yaar|ek|a|an|the|new|naya|nayi|with\s+the\s+name|with\s+name|called|named|name|ka|ki|ke|me|mein|par|pe|"
    r"banao|banado|bana\s+do|bana\s+de|bna|create|make)\s+)+",
    flags=re.I,
)
_STOP_ONLY_RE = re.compile(
    r"^(?:please|pls|plz|bhai|yaar|sir|jarvis|ji|karo|kardo|kar\s+do|banao|banado|bana\s+do|bana\s+de|bna|"
    r"create|make|new|with|called|named|kholo|kholdo|khol\s+do|open|dikhao|dikhado|hatao|hatado|hata\s+do|mita\s+do|delete|remove|"
    r"padho|read|folder|directory|dir|file|naam|name|ka|ki|ke|ek|a|an|the|par|pe|me|mein)+$",
    flags=re.I,
)


_TYPO_MAP: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(?:foler|flder|foldar|foldr|fldr)\b", re.I), "folder"),
    (re.compile(r"\b(?:crome|chorme|chrom)\b", re.I), "chrome"),
    (re.compile(r"\b(?:yotube|utube|yutube|you\s+tube)\b", re.I), "youtube"),
    (re.compile(r"\b(?:screnshot|screeshot|ss\s+lo)\b", re.I), "screenshot"),
    (re.compile(r"\b(?:batry|bettry|batery)\b", re.I), "battery"),
    (re.compile(r"\b(?:volum|volumn)\b", re.I), "volume"),
    (re.compile(r"\b(?:bna|bnado|bnade|banado)\b", re.I), "banao"),
    (re.compile(r"\b(?:kholdo|kholde)\b", re.I), "kholo"),
    (re.compile(r"\b(?:btao|btado)\b", re.I), "batao"),
    (re.compile(r"\b(?:kese|kesa)\b", re.I), "kaise"),
    (re.compile(r"\b(?:dlt|dlt\s+kro)\b", re.I), "delete"),
    (re.compile(r"\bkro\b", re.I), "karo"),
    (re.compile(r"\bkrdo\b", re.I), "kardo"),
    (re.compile(r"\bkya\s+h\b", re.I), "kya hai"),
    (re.compile(r"\b(?:plz|pls)\b", re.I), ""),
]


def _clean_text(text: str) -> str:
    t = text.strip()
    t = re.sub(
        r"^(?:(?:hey|hi|ok|okay|hello|arey|oye|bhai|yo)\s+)*jarvis[,:\s]*",
        "",
        t,
        flags=re.I,
    )
    for pat, repl in _TYPO_MAP:
        t = pat.sub(repl, t)
    t = re.sub(r"\s+", " ", t).strip().rstrip(".")
    return t


def _is_hinglish(text: str) -> bool:
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return True
    return bool(_HINGLISH_WORDS_RE.search(text))


def _has_explicit_root(raw: str) -> bool:
    s = raw.strip().strip('"').strip("'")
    if re.match(r"^[A-Za-z]:[\\/]", s) or s.startswith("~"):
        return True
    low = s.lower()
    return any(low == k or low.startswith(k + "\\") or low.startswith(k + "/") for k in _LOC_KEYWORDS)


def _extract_location(text: str) -> tuple[str | None, str]:
    """Detect a location (drive path or Desktop/Documents/Downloads/...) and return (location, remaining_text)."""
    # Explicit drive path like D:\projects or C:/Users/foo/bar
    m_drive = re.search(
        r"(?:(?:in|on|inside|at|par|pe|mein|me)\s+)?([A-Za-z]:[\\/][^\s\"']+)",
        text,
        flags=re.I,
    )
    if m_drive:
        loc = m_drive.group(1).strip().rstrip("\\/")
        rem = (text[: m_drive.start()] + " " + text[m_drive.end() :]).strip()
        return loc, rem

    # Hinglish: "desktop par / pe / me / mein"
    m_hi = re.search(
        r"\b(desktop|documents|document|docs|downloads|download|pictures|picture|photos|music|videos|video|home)\s+(?:par|pe|mein|me|ke\s+andar|mai)\b",
        text,
        flags=re.I,
    )
    if m_hi:
        loc = _LOC_KEYWORDS[m_hi.group(1).lower()]
        rem = (text[: m_hi.start()] + " " + text[m_hi.end() :]).strip()
        return loc, rem

    # English: "on/in/inside desktop"
    m_en = re.search(
        r"\b(?:on|in|inside|at|to|from)\s+(?:my\s+|the\s+)?(desktop|documents|document|docs|downloads|download|pictures|picture|photos|music|videos|video|home)\b",
        text,
        flags=re.I,
    )
    if m_en:
        loc = _LOC_KEYWORDS[m_en.group(1).lower()]
        rem = (text[: m_en.start()] + " " + text[m_en.end() :]).strip()
        return loc, rem

    return None, text


def _clean_item_name(raw: str) -> str:
    s = raw.strip().strip('"').strip("'")
    # Remove quotes/phrases inside e.g. 'Rahul naam ka' or 'with name Hello World'
    s = re.sub(r"\b(?:with\s+the\s+name|with\s+name|naam\s+ka|naam\s+ki|naam\s+ke|named|called)\b", " ", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip()
    prev = None
    while prev != s:
        prev = s
        s = _FILLER_HEAD_RE.sub("", s).strip()
        s = _FILLER_TAIL_RE.sub("", s).strip()
    s = s.strip().strip('"').strip("'")
    if not s or _STOP_ONLY_RE.fullmatch(s):
        return ""
    return s


def _resolve_target(name_or_path: str, default_dir: str = "desktop") -> str:
    raw = name_or_path.strip().strip('"').strip("'")
    if _has_explicit_root(raw):
        return raw
    base = default_dir.rstrip("\\/")
    sep = "\\" if ":" in base or "\\" in base else "/"
    return f"{base}{sep}{raw}"


_HINDI_JOKES = [
    "Sir, ek programmer shaadi me gaya… Pandit ji ne kaha 'Saat phere lo', usne kaha 'Loop condition kya hai, exit kab hoga?'",
    "Boss, Windows update aur traffic jam me ek hi farq hai — traffic jam me kam se kam horn baja sakte ho!",
    "Sir, Wi-Fi aur dosti dono tabhi best lagte hain jab signal strong ho — warna sirf 'Connecting...' dikhta hai.",
    "Boss, AI se sab darte hain ki duniya kabza kar lega… mujhe to abhi bas 'folder banao' ke liye bulaya jata hai!",
]

_MOTIVATION_HI = [
    "Sir, Tony Stark ne bhi cave me scrap se Mark-I banaya tha. Aaj shuru karo, perfection kal apne aap aa jayegi.",
    "Boss, focus rakho — aapka next level bas ek consistent ghante door hai. Bolo kya start karein?",
    "Sir, systems 100% online hain, ab bas aapki energy chahiye. Chalo aaj kuch bada banate hain!",
]

_HINDI_SHAYARI = [
    "Sir, arz hai: *Khud ko itna kaabil bana lo ki naseeb ko bhi aapki marzi ke hisaab se likhna pade.*",
    "Boss, suniye: *Manzil mile ya na mile ye muqaddar ki baat hai, hum koshish bhi na karein ye to galat baat hai.*",
    "Sir: *Waqt lagega par banenge zaroor, aaj code compile nahi hua to kya, kal duniya chalayenge zaroor!*",
]


def _run_single_local_command(raw_text: str) -> tuple[str, list[ToolCallSummary]]:
    """Parse and execute a single desktop/file/terminal/browser/system command without an API key."""
    title = get_saved_user_name(settings.user_title)
    text = _clean_text(raw_text)
    low = text.lower()
    hi = _is_hinglish(raw_text)
    calls: list[ToolCallSummary] = []

    def _r(hi_msg: str, en_msg: str) -> str:
        return hi_msg if hi else en_msg

    def _call(name: str, args: dict[str, Any]) -> dict[str, Any]:
        res = execute_tool(name, args)
        calls.append(
            ToolCallSummary(
                name=name,
                arguments=args,
                success=bool(res.get("success", False)),
                summary=str(res.get("message") or res.get("error") or ("Done" if res.get("success") else "Failed"))[:160],
            )
        )
        return res

    # Casual JARVIS-style greetings & banter (Hinglish + Hindi + English)
    if re.fullmatch(
        r"(hi+|ho+|hello+|hey+|helo+|yo+|namaste|namaskar|suno|bhai|arey|oye|jarvis|wake\s+up|uth\s+ja|jaag\s+ja|"
        r"hello\s+darling|hey\s+darling|hi\s+darling|hello\s+buddy|hey\s+boss|hi\s+boss|kya\s+chal\s+raha\s+hai|"
        r"good\s+morning|good\s+evening|good\s+afternoon|good\s+night|shubh\s+ratri|suprabhat)[!.?]*",
        low,
    ):
        if "night" in low or "ratri" in low:
            return (
                _r(
                    f"Good night {title}! Systems standby par daal raha hoon — jab bhi bulao, turant online ho jaunga.",
                    f"Good night, {title}. Powering down to standby — just call when you need me.",
                ),
                calls,
            )
        if "darling" in low:
            return (
                random.choice([
                    f"Ji {title}, poora Iron Man mode ON hai! Batayein aaj kya dhamaka karna hai?",
                    f"At your service, {title}! Aaj to mood ekdum Stark Tower jaisa lag raha hai — hukum karo.",
                ]),
                calls,
            )
        if "wake" in low or "uth" in low or "jaag" in low:
            return (
                _r(
                    f"Always online, {title}! Saare systems ready hain — bolo kya order hai?",
                    f"Always awake, {title}. All core systems operational. Awaiting your orders.",
                ),
                calls,
            )
        return (
            _r(
                random.choice([
                    f"Ji {title}, main ready hoon! Batayein aaj kya karna hai?",
                    f"Online hoon, {title}! Poora laptop ready hai — bolo kya order hai?",
                    f"Hukum {title}! Systems active hain, aage kya karna hai?",
                ]),
                random.choice([
                    f"At your service, {title}. All local systems are online. How may I assist you?",
                    f"Always online, {title}. Ready for your command.",
                ]),
            ),
            calls,
        )

    # How are you / kya haal hai
    if any(k in low for k in ("kaise ho", "kya haal", "haal chaal", "how are you", "sab badhiya", "sab theek")):
        return (
            _r(
                f"Main ekdum 100% charged aur sharp hoon, {title}! Aap batayein — aaj kya banayein ya kaunsa mission complete karein?",
                f"Running at peak efficiency, {title}. What's our mission today?",
            ),
            calls,
        )

    # Identity ("who are you" / "tu kaun hai" / "iron man") — skip if searching/playing on YouTube/Google
    if not any(w in low for w in ("youtube", "google", "search", "play", "chalao", "chala", "folder", "file")) and any(
        k in low for k in ("who are you", "tu kaun hai", "aap kaun ho", "tera naam", "tumhara naam", "what is your name", "iron man")
    ):
        return (
            _r(
                f"Main {settings.assistant_name} hoon, {title} — aapka personal AI desktop assistant. "
                "Files, folders, apps, browser, code, terminal, voice — sab mera ilaka hai. Bolo kya hukum hai?",
                f"I am {settings.assistant_name}, {title} — your personal desktop AI operator. Full system, browser, voice, and code control at your command.",
            ),
            calls,
        )

    # Jokes & Shayari & fun banter
    if any(k in low for k in ("shayari", "shayar", "poetry", "kavita")):
        return random.choice(_HINDI_SHAYARI), calls
    if any(k in low for k in ("joke", "chutkula", "hasao", "mazak", "funny")):
        return random.choice(_HINDI_JOKES), calls

    # Motivation
    if any(k in low for k in ("motivate", "motivation", "bored", "bore ho raha", "man nahi lag")):
        return random.choice(_MOTIVATION_HI), calls

    # Praise / Thanks / Love
    if any(k in low for k in ("love you", "miss you", "mast hai", "badiya", "shandaar", "awesome", "best")):
        return (
            _r(
                f"Shukriya {title}! Aap jaise boss honge to main bhi Tony Stark ke level pe perform karunga.",
                f"Much appreciated, {title}. I do try to live up to the Stark standard.",
            ),
            calls,
        )
    if re.fullmatch(r"(thanks|thank you|thx|shukriya|dhanyawad|bahut accha|nice|great|ok|okay|theek hai|accha)[!.?]*", low):
        return (
            _r(f"Ji {title}, kabhi bhi! Aur koi order ho to batana.", f"You're welcome, {title}. Standing by for your next command."),
            calls,
        )

    # IP address / network info
    if any(k in low for k in ("ip address", "mera ip", "my ip", "network status")):
        try:
            ip = socket.gethostbyname(socket.gethostname())
        except Exception:
            ip = "unavailable"
        return (
            _r(f"{title.capitalize()}, is laptop ka local IP address hai: {ip}.", f"{title.capitalize()}, your local IP address is {ip}."),
            calls,
        )

    # Help
    if any(k in low for k in ("what can you do", "kya kar sakte", "help", "commands")):
        return (
            _r(
                f"{title.capitalize()}, Local Mode me main ye sab kar sakta hoon: "
                "folder/file banana-padhna-rename-delete-dhundhna, apps kholna/band karna, Google & YouTube search, "
                "screenshot, CPU/RAM/battery status, volume/brightness, mouse/keyboard type/hotkey, terminal commands, "
                "Python project banana, aur PC lock/restart/shutdown. "
                "Full AI reasoning ke liye Settings me OPENAI_API_KEY add kar sakte ho.",
                f"{title.capitalize()}, in Local Mode I can create/read/rename/delete/search files & folders, open/close apps, "
                "search Google & YouTube, take screenshots, check CPU/RAM/disk/battery, control volume/brightness, "
                "type/press hotkeys/scroll, run terminal commands, scaffold projects, and lock/restart/shut down your PC.",
            ),
            calls,
        )

    # Time / Date
    if any(k in low for k in ("time", "samay", "kitne baje", "date", "aaj ki tarikh", "tareekh")):
        now = datetime.now()
        t_str = now.strftime("%I:%M %p")
        d_str = now.strftime("%A, %d %B %Y")
        return (
            _r(f"{title.capitalize()}, abhi {t_str} ho rahe hain, aur aaj {d_str} hai.", f"{title.capitalize()}, it is {t_str} on {d_str}."),
            calls,
        )

    # Top processes / running apps
    if any(k in low for k in ("top process", "running process", "running apps", "kaunse apps", "kaun se apps", "kya chal raha hai")):
        res = _call("get_top_processes", {"limit": 6, "sort_by": "memory"})
        if res.get("success") and res.get("processes"):
            top = ", ".join(f"{p['name']} ({p['memory_mb']} MB)" for p in res["processes"][:6])
            return (
                _r(f"{title.capitalize()}, abhi ye top apps/processes chal rahe hain: {top}.", f"{title.capitalize()}, top running processes: {top}."),
                calls,
            )

    # System stats: RAM / CPU / Disk / Battery
    if any(k in low for k in ("ram", "cpu", "battery", "disk", "storage", "system status", "system stats", "pc status", "laptop status")):
        stats = _call("get_system_stats", {})
        parts = [
            f"CPU {stats['cpu_percent']}%",
            f"RAM {stats['ram_percent']}% ({stats['ram_used_gb']} GB / {stats['ram_total_gb']} GB)",
            f"Disk {stats['disk_percent']}% ({stats['disk_free_gb']} GB free)",
        ]
        bat = stats.get("battery", {})
        if bat.get("present"):
            plug = "charging" if bat.get("plugged") else "on battery"
            parts.append(f"Battery {bat['percent']}% ({plug})")
        return (
            _r(
                f"{title.capitalize()}, laptop ka current status: " + ", ".join(parts) + ".",
                f"{title.capitalize()}, your current system status: " + ", ".join(parts) + ".",
            ),
            calls,
        )

    # Screenshot
    if any(k in low for k in ("screenshot", "screen shot", "capture screen")):
        res = _call("take_screenshot", {})
        if res.get("success"):
            return (
                _r(f"Ji {title}, screenshot le liya hai aur save kar diya: {res['path']}", f"Certainly, {title}. Screenshot captured and saved to {res['path']}."),
                calls,
            )
        return _r(f"Sorry {title}, screenshot nahi ho paya: {res.get('error')}", f"Sorry {title}, I couldn't take a screenshot: {res.get('error')}"), calls

    # Volume controls
    if "mute" in low and "unmute" not in low:
        _call("mute_volume", {"mute": True})
        return _r(f"Ji {title}, audio mute kar diya.", f"Audio muted, {title}."), calls
    if "unmute" in low:
        _call("mute_volume", {"mute": False})
        return _r(f"Ji {title}, audio unmute kar diya.", f"Audio unmuted, {title}."), calls
    m_vol = re.search(r"(?:volume|awaz|awaaz)\s*(?:ko|to|set)?\s*(\d{1,3})", low)
    if m_vol:
        lvl = max(0, min(100, int(m_vol.group(1))))
        _call("set_volume", {"level": lvl})
        return _r(f"Ji {title}, volume {lvl}% par set kar diya.", f"Certainly, {title}. Volume set to {lvl} percent."), calls
    if any(k in low for k in ("volume up", "volume badha", "awaz badha", "awaaz badha", "louder", "increase volume")):
        _call("adjust_volume", {"delta": 10})
        return _r(f"Volume 10% badha diya, {title}.", f"Increased volume by 10%, {title}."), calls
    if any(k in low for k in ("volume down", "volume kam", "awaz kam", "awaaz kam", "quieter", "decrease volume")):
        _call("adjust_volume", {"delta": -10})
        return _r(f"Volume 10% kam kar diya, {title}.", f"Decreased volume by 10%, {title}."), calls

    # Brightness
    m_bri = re.search(r"brightness\s*(?:ko|to|set)?\s*(\d{1,3})", low)
    if m_bri:
        lvl = max(0, min(100, int(m_bri.group(1))))
        res = _call("set_brightness", {"level": lvl})
        if res.get("success"):
            return _r(f"Ji {title}, brightness {lvl}% kar diya.", f"Certainly, {title}. Brightness set to {lvl} percent."), calls
        return f"{title.capitalize()}, {res.get('error', 'brightness adjustment failed.')}", calls
    if any(k in low for k in ("brightness badha", "brightness up", "increase brightness")):
        cur = _call("get_brightness", {})
        if cur.get("success") and isinstance(cur.get("brightness"), (int, float)):
            nxt = min(100, int(cur["brightness"]) + 15)
            _call("set_brightness", {"level": nxt})
            return _r(f"Brightness {nxt}% kar diya, {title}.", f"Brightness set to {nxt}%, {title}."), calls
    if any(k in low for k in ("brightness kam", "brightness down", "decrease brightness")):
        cur = _call("get_brightness", {})
        if cur.get("success") and isinstance(cur.get("brightness"), (int, float)):
            nxt = max(5, int(cur["brightness"]) - 15)
            _call("set_brightness", {"level": nxt})
            return _r(f"Brightness {nxt}% kar diya, {title}.", f"Brightness set to {nxt}%, {title}."), calls

    # Power controls (safe confirmation baked into tools!)
    if any(k in low for k in ("lock pc", "lock computer", "lock laptop", "lock screen", "system lock", "computer lock", "screen lock")):
        _call("lock_computer", {})
        return _r(f"Ji {title}, laptop lock kar raha hoon.", f"Locking the workstation, {title}."), calls
    if any(k in low for k in ("cancel shutdown", "abort shutdown", "shutdown cancel", "shutdown rok")):
        res = _call("cancel_shutdown", {})
        return f"{title.capitalize()}, {res.get('message', 'Done.')}", calls
    if any(k in low for k in ("restart", "reboot")):
        res = _call("restart_computer", {})
        return f"{title.capitalize()}, {res.get('message', 'Restart requested.')}", calls
    if any(k in low for k in ("shut down", "shutdown", "pc band kar", "laptop band kar")):
        res = _call("shutdown_computer", {})
        return f"{title.capitalize()}, {res.get('message', 'Shutdown requested.')}", calls

    # Create Project (check before create folder)
    if "project" in low and any(v in low for v in ("create", "make", "new", "banao", "banado", "bana do")):
        tpl = "python"
        if "fastapi" in low or "api" in low:
            tpl = "fastapi"
        elif "web" in low or "html" in low or "website" in low:
            tpl = "web"
        elif "node" in low or "javascript" in low or " js " in f" {low} ":
            tpl = "node"
        loc, rem = _extract_location(text)
        m_proj = re.search(r"project\s+(?:called\s+|named\s+)?([A-Za-z0-9_\-.]+)", rem, flags=re.I)
        if not m_proj:
            m_proj = re.search(r"([A-Za-z0-9_\-.]+)\s+(?:naam\s+ka\s+)?project", rem, flags=re.I)
        if m_proj:
            pname = m_proj.group(1).strip()
            open_vs = "vs code" in low or "vscode" in low
            res = _call("create_project", {"name": pname, "template": tpl, "parent_dir": loc, "open_vscode": open_vs})
            if res.get("success"):
                return (
                    _r(
                        f"Ji {title}, {tpl} project '{pname}' ready hai: {res['path']}",
                        f"Certainly, {title}. Created {tpl} project '{pname}' at {res['path']}.",
                    ),
                    calls,
                )
            return f"Sorry {title}, {res.get('error')}", calls

    # Create Folder (English & Hinglish)
    if any(v in low for v in ("folder", "directory", "dir")) and any(
        v in low for v in ("create", "make", "new", "banao", "banado", "bana do", "bana de", "bna")
    ):
        loc, rem = _extract_location(text)
        target_name = ""
        patterns = [
            r"[\"']([^\"']+)[\"']\s+(?:naam\s+(?:ka|ki|ke)\s+)?(?:folder|directory|dir)",
            r"(.+?)\s+(?:naam\s+(?:ka|ki|ke)\s+)?(?:folder|directory|dir)\s+(?:create|make|banao|banado|bana\s+do|bana\s+de|bna)",
            r"(?:create|make|new|banao|banado|bana\s+do|bana\s+de)\s+(?:ek\s+|a\s+|new\s+)?(?:folder|directory|dir)\s+(.+)",
            r"(?:folder|directory|dir)\s+(?:called|named|name|ka\s+naam)?\s*[:=-]?\s*[\"']?([^\"']+?)[\"']?$",
        ]
        for pat in patterns:
            m = re.search(pat, rem, flags=re.I)
            if m:
                candidate = _clean_item_name(m.group(1))
                if candidate:
                    target_name = candidate
                    break
        # Handle "D:\Work\Demo folder create karo" where loc itself IS the folder to create
        if not target_name and loc and re.match(r"^[A-Za-z]:[\\/]", loc):
            full_path = loc
        elif target_name:
            full_path = _resolve_target(target_name, loc or "desktop")
        else:
            full_path = ""
        if full_path:
            res = _call("create_folder", {"path": full_path})
            if res.get("success"):
                return (
                    _r(
                        f"Ji {title}, folder bana diya hai: {res['path']}",
                        f"Certainly, {title}. Folder created at {res['path']}.",
                    ),
                    calls,
                )
            return _r(f"Sorry {title}, folder nahi ban paya: {res.get('error')}", f"Sorry {title}, couldn't create folder: {res.get('error')}"), calls
        return (
            _r(
                f"{title.capitalize()}, folder ka naam bhi batayein — jaise 'desktop par demo naam ka folder banao'.",
                f"{title.capitalize()}, please specify the folder name — e.g. 'create folder demo on desktop'.",
            ),
            calls,
        )

    # Create File (English & Hinglish)
    if "file" in low and any(v in low for v in ("create", "make", "new", "banao", "banado", "bana do", "bana de")):
        content = ""
        work_text = text
        m_content = re.search(r"\b(?:with\s+content|content|with\s+text|text)\s*[:=]?\s*(.+)$", work_text, flags=re.I)
        if m_content:
            content = m_content.group(1).strip()
            work_text = work_text[: m_content.start()].strip()
        loc, rem = _extract_location(work_text)
        target_name = ""
        for pat in (
            r"(.+?)\s+(?:naam\s+(?:ki|ka|ke)\s+)?file\s+(?:create|make|banao|banado|bana\s+do|bana\s+de)",
            r"file\s+(?:called|named|name)?\s*[:=-]?\s*[\"']?([^\"']+?)[\"']?$",
        ):
            m = re.search(pat, rem, flags=re.I)
            if m:
                candidate = _clean_item_name(m.group(1))
                if candidate:
                    target_name = candidate
                    break
        if target_name:
            full_path = _resolve_target(target_name, loc or "desktop")
            res = _call("create_file", {"path": full_path, "content": content, "overwrite": False})
            if res.get("success"):
                return (
                    _r(f"Ji {title}, file bana di hai: {res['path']}", f"Certainly, {title}. File created at {res['path']}."),
                    calls,
                )
            return _r(f"Sorry {title}, file nahi ban payi: {res.get('error')}", f"Sorry {title}, couldn't create file: {res.get('error')}"), calls

    # Read File
    m_read = re.search(r"(?:read\s+file|file\s+padho|padho)\s+[\"']?(.+?)[\"']?$", text, flags=re.I)
    if m_read and ("read" in low or "padho" in low):
        loc, rem = _extract_location(m_read.group(1))
        fname = _clean_item_name(rem)
        if fname:
            full_path = _resolve_target(fname, loc or "desktop")
            res = _call("read_file", {"path": full_path})
            if res.get("success"):
                preview = res["content"][:800]
                return (
                    _r(f"{title.capitalize()}, {res['path']} ka content:\n\n{preview}", f"{title.capitalize()}, contents of {res['path']}:\n\n{preview}"),
                    calls,
                )
            return _r(f"Sorry {title}, file nahi mili: {res.get('error')}", f"Sorry {title}, couldn't read file: {res.get('error')}"), calls

    # Delete File / Folder (confirmation dialog runs automatically inside delete_path!)
    if any(v in low for v in ("delete", "remove", "hatao", "hatado", "hata do", "mita do")):
        loc, rem = _extract_location(text)
        name = ""
        for pat in (
            r"(.+?)\s+(?:folder|file|directory)?\s*(?:delete|remove|hatao|hatado|hata\s+do|mita\s+do)(?:\s+karo|\s+kar\s+do|\s+kardo)?$",
            r"(?:delete|remove|hatao|hatado|hata\s+do|mita\s+do)\s+(?:folder|file|directory)?\s*[\"']?(.+?)[\"']?$",
        ):
            m_del = re.search(pat, rem, flags=re.I)
            if m_del:
                candidate = _clean_item_name(m_del.group(1))
                if candidate:
                    name = candidate
                    break
        if name:
            full_path = _resolve_target(name, loc or "desktop")
            res = _call("delete_path", {"path": full_path})
            if res.get("success"):
                return _r(f"Ji {title}, delete kar diya: {res['deleted']}", f"Done, {title}. Deleted {res['deleted']}."), calls
            return f"{title.capitalize()}, {res.get('message') or res.get('error')}", calls

    # Rename File / Folder
    m_ren = re.search(r"rename\s+[\"']?(.+?)[\"']?\s+(?:to|as)\s+[\"']?(.+?)[\"']?$", text, flags=re.I)
    if m_ren:
        src = _resolve_target(m_ren.group(1).strip(), "desktop")
        new_name = m_ren.group(2).strip()
        res = _call("rename_path", {"src_path": src, "new_name": new_name})
        if res.get("success"):
            return _r(f"Ji {title}, naam badal kar '{new_name}' kar diya.", f"Certainly, {title}. Renamed to '{new_name}'."), calls
        return f"Sorry {title}, {res.get('error')}", calls

    # Copy / Move
    m_cp = re.search(r"\b(copy|move)\s+[\"']?(.+?)[\"']?\s+to\s+[\"']?(.+?)[\"']?$", text, flags=re.I)
    if m_cp:
        action = m_cp.group(1).lower()
        src = _resolve_target(m_cp.group(2).strip(), "desktop")
        dst = _resolve_target(m_cp.group(3).strip(), "desktop")
        res = _call("copy_path" if action == "copy" else "move_path", {"src_path": src, "dst_path": dst})
        if res.get("success"):
            return f"{title.capitalize()}, {res['message']}.", calls
        return f"Sorry {title}, {res.get('error')}", calls

    # List Directory
    if any(
        k in low
        for k in ("list files", "show files", "files dikhao", "ke files", "ki files", "me kya hai", "mein kya hai", "list folder", "list directory", "list desktop", "list downloads", "list documents")
    ):
        loc, _ = _extract_location(text)
        if not loc:
            for k, v in _LOC_KEYWORDS.items():
                if k in low:
                    loc = v
                    break
        target_dir = loc or "desktop"
        res = _call("list_directory", {"path": target_dir})
        if res.get("success"):
            names = ", ".join((f"[DIR] {i['name']}" if i["is_dir"] else i["name"]) for i in res["items"][:15])
            if not names:
                return _r(f"{title.capitalize()}, {res['path']} khali hai.", f"{title.capitalize()}, {res['path']} is empty."), calls
            return (
                _r(
                    f"{title.capitalize()}, {res['path']} me {res['count']} item(s) hain: {names}.",
                    f"{title.capitalize()}, {res['path']} has {res['count']} item(s): {names}.",
                ),
                calls,
            )
        return f"Sorry {title}, {res.get('error')}", calls

    # File search
    m_find = re.search(r"(?:find|search)\s+file\s+(.+)", text, flags=re.I)
    if not m_find:
        m_find = re.search(r"(?:file\s+dhundho|file\s+dhoondo|dhundho|dhoondo)\s+(.+)", text, flags=re.I)
    if not m_find:
        m_find = re.search(r"(.+?)\s+(?:file\s+)?(?:dhundho|dhoondo)$", text, flags=re.I)
    if m_find:
        q = _clean_item_name(m_find.group(1))
        if q:
            res = _call("search_files", {"query": q})
            if res.get("success") and res.get("matches"):
                names = ", ".join(m["name"] for m in res["matches"][:6])
                return (
                    _r(f"{title.capitalize()}, {res['count']} match mile: {names}.", f"{title.capitalize()}, found {res['count']} match(es): {names}."),
                    calls,
                )
            return (
                _r(f"{title.capitalize()}, '{q}' naam ki koi file nahi mili.", f"{title.capitalize()}, no files matching '{q}' were found."),
                calls,
            )

    # Run Terminal / PowerShell command
    m_cmd = re.search(
        r"^(?:run\s+cmd|run\s+command|terminal\s+command|powershell|command\s+chalao|cmd\s+chalao)\s+(.+)$",
        text,
        flags=re.I,
    )
    if m_cmd:
        cmd = m_cmd.group(1).strip()
        res = _call("run_terminal_command", {"command": cmd})
        if res.get("cancelled"):
            return f"{title.capitalize()}, {res.get('message', 'Cancelled.')}", calls
        out = (res.get("stdout") or res.get("stderr") or res.get("error") or "").strip()[:1200]
        return (
            _r(
                f"{title.capitalize()}, command output:\n```\n{out or '(no output)'}\n```",
                f"{title.capitalize()}, command output:\n```\n{out or '(no output)'}\n```",
            ),
            calls,
        )

    # Execute Python code
    m_py = re.search(r"^(?:run\s+python|python\s+chalao)\s+(.+)$", text, flags=re.I)
    if m_py:
        code = m_py.group(1).strip()
        res = _call("execute_code", {"language": "python", "code": code})
        out = (res.get("stdout") or res.get("stderr") or res.get("error") or "").strip()[:1200]
        return f"{title.capitalize()}, Python output:\n```\n{out or '(no output)'}\n```", calls

    # Type text / Press key / Hotkey
    m_type = re.search(r"^(?:type|likho)\s+(.+)$", text, flags=re.I)
    if m_type:
        val = m_type.group(1).strip()
        _call("type_text", {"text": val})
        return _r(f"Ji {title}, type kar diya: {val}", f"Typed: {val}"), calls

    m_hotkey = re.search(r"^(?:hotkey|shortcut|press)\s+([a-z0-9+\s_-]+)$", low)
    if m_hotkey:
        combo = m_hotkey.group(1).strip()
        if "+" in combo:
            keys = [k.strip() for k in combo.split("+") if k.strip()]
            _call("press_hotkey", {"keys": keys})
            return _r(f"Ji {title}, shortcut {'+'.join(keys)} daba diya.", f"Pressed hotkey {'+'.join(keys)}, {title}."), calls
        _call("press_key", {"key": combo})
        return _r(f"Ji {title}, '{combo}' key daba di.", f"Pressed key '{combo}', {title}."), calls

    # YouTube search / play
    m_yt = re.search(
        r"(?:youtube\s+(?:par|pe|on)?\s*|on\s+youtube\s+)(.+?)(?:\s+(?:search|play|dikhao|chala|chalao)(?:\s+karo)?)?$",
        low,
    )
    if m_yt and "youtube" in low:
        query = re.sub(r"\b(search|play|video|videos|karo|dikhao|chalao|chala|please|pls|mein|me)\b", "", m_yt.group(1), flags=re.I).strip()
        if query:
            play = any(w in low for w in ("play", "chala", "chalao"))
            res = _call("browser_youtube_search", {"query": query, "play_first": play})
            if res.get("success"):
                return _r(f"Ji {title}, YouTube par '{query}' chala raha hoon.", f"{title.capitalize()}, {res['message']}"), calls
            return f"Sorry {title}, browser automation error: {res.get('error')}", calls

    # Google search
    m_g = re.search(r"(?:google\s+(?:par|pe)?\s*|search\s+(?:for\s+)?)(.+?)(?:\s+(?:search|karo|on google))?$", low)
    if ("google" in low or low.startswith("search ")) and m_g:
        query = re.sub(r"\b(google|par|pe|search|karo|please|for|on)\b", "", m_g.group(1), flags=re.I).strip()
        if query:
            res = _call("browser_google_search", {"query": query})
            if res.get("success"):
                return _r(f"Ji {title}, Google par '{query}' search kar raha hoon.", f"Certainly, {title}. Searching Google for {query}."), calls
            return f"Sorry {title}, browser error: {res.get('error')}", calls

    # Open website
    m_site = re.search(r"(?:open|go to|visit|kholo|kholdo)\s+(https?://\S+|\S+\.(?:com|org|in|io|dev|net|ai)\S*)", text, flags=re.I)
    if m_site:
        url = m_site.group(1)
        res = _call("browser_navigate", {"url": url})
        if res.get("success"):
            return _r(f"Ji {title}, {url} khol raha hoon.", f"Certainly, {title}. Opening {url}."), calls
        return f"Sorry {title}, couldn't open {url}: {res.get('error')}", calls

    # Open / Close Apps & standard folders (handles English & Hinglish + dynamic fallback!)
    if any(v in low for v in ("open", "launch", "start", "kholo", "kholdo", "khol do", "chalu")):
        # Check folder shortcuts like "open downloads folder" / "desktop kholo"
        for k, v in _LOC_KEYWORDS.items():
            if re.search(rf"\b{k}\b", low) and ("folder" in low or re.fullmatch(rf"(?:open|kholo|khol do|kholdo)\s+{k}|{k}\s+(?:open|kholo|khol do|kholdo)(?:\s+karo)?", low)):
                from jarvis.automation.files import _resolve_path

                target = str(_resolve_path(v))
                res = _call("open_app", {"app_name": target})
                if res.get("success"):
                    return _r(f"Ji {title}, {v.title()} folder khol diya.", f"Certainly, {title}. Opening {v.title()} folder."), calls

        for phrase, target in _APP_KEYWORDS:
            if phrase in low:
                res = _call("open_app", {"app_name": target})
                if res.get("success"):
                    label = "Visual Studio Code" if target == "vscode" else "Google Chrome" if target == "chrome" else target.title()
                    return _r(f"Ji {title}, {label} khol raha hoon.", f"Certainly, {title}. Opening {label}."), calls
                return f"Sorry {title}, I couldn't open {target}: {res.get('error')}", calls

        # Dynamic fallback for ANY app name on Windows
        m_app = re.search(r"^(?:open|launch|start|kholo|kholdo|khol\s+do)\s+(.+)$", text, flags=re.I)
        if not m_app:
            m_app = re.search(r"^(.+?)\s+(?:open\s+karo|open|kholo|kholdo|khol\s+do|chalu\s+karo)$", text, flags=re.I)
        if m_app:
            app_name = _clean_item_name(m_app.group(1))
            if app_name and len(app_name) <= 80:
                res = _call("open_app", {"app_name": app_name})
                if res.get("success"):
                    return _r(f"Ji {title}, {app_name} open karne ki koshish kar raha hoon.", f"Certainly, {title}. Launching {app_name}."), calls

    if any(v in low for v in ("close", "band karo", "band kar", "exit", "kill")):
        for phrase, target in _APP_KEYWORDS:
            if phrase in low:
                res = _call("close_app", {"app_name": target})
                return _r(f"Ji {title}, {res.get('message', 'band kar diya.')}", f"{title.capitalize()}, {res.get('message', 'Done.')}"), calls

    # Scroll
    if "scroll down" in low or "neeche scroll" in low:
        _call("scroll_screen", {"amount": -500})
        return _r(f"Neeche scroll kar raha hoon, {title}.", f"Scrolling down, {title}."), calls
    if "scroll up" in low or "upar scroll" in low:
        _call("scroll_screen", {"amount": 500})
        return _r(f"Upar scroll kar raha hoon, {title}.", f"Scrolling up, {title}."), calls

    # Zero-API-Key Intelligence: Memory, Math, Live Weather, Wikipedia / DuckDuckGo Q&A
    smart_reply = try_no_key_intelligence(text, hi=hi, title=title)
    if smart_reply:
        return smart_reply, calls

    # Short, natural JARVIS reply (no robotic menu dump!)
    if not settings.has_api_key:
        return (
            _r(
                f"Sun raha hoon {title} — poori AI baat-cheet ke liye **⚙ Settings** me apni API key daal do, abhi ek second me chalu ho jayega.",
                f"I hear you, {title} — add your API key in **⚙ Settings** to activate full AI mode instantly.",
            ),
            calls,
        )

    return (
        _r(
            f"Sorry {title}, ye command samajh nahi aaya. Thoda alag tarike se bolkar try karo.",
            f"I didn't quite catch that local command, {title}. Please rephrase or check your API connection.",
        ),
        calls,
    )


def run_local_command(raw_text: str) -> tuple[str, list[ToolCallSummary]]:
    """Support single or chained commands like 'chrome kholo aur youtube par iron man chalao'."""
    cleaned = _clean_text(raw_text)
    low = cleaned.lower()
    # Don't split file content, typing, terminal commands, or code execution
    skip_split = any(
        low.startswith(p) for p in ("type ", "likho ", "run cmd ", "run command ", "powershell ", "run python ", "python chalao ")
    ) or ("with content" in low) or ("content " in low and "file" in low)

    if not skip_split and re.search(r"\s+(?:aur|and\s+then|uske\s+baad|phir)\s+", cleaned, flags=re.I):
        parts = [p.strip() for p in re.split(r"\s+(?:aur|and\s+then|uske\s+baad|phir)\s+", cleaned, flags=re.I) if p.strip()]
        if 2 <= len(parts) <= 4:
            replies: list[str] = []
            all_calls: list[ToolCallSummary] = []
            any_tool = False
            for part in parts:
                r, c = _run_single_local_command(part)
                if c:
                    any_tool = True
                replies.append(r)
                all_calls.extend(c)
            if any_tool:
                return "\n".join(replies), all_calls

    return _run_single_local_command(raw_text)
