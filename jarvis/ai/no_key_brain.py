"""Zero-API-Key Intelligence Engine for JARVIS 3.0.

Lightweight (near-zero RAM — ideal even for 4 GB RAM laptops) using:
- Safe AST math calculator (supports Hinglish like '500 ka 18 percent')
- Persistent SQLite memory ('yaad rakhna mera naam Rahul hai' / 'mera naam kya hai')
- Free live weather via wttr.in (no API key)
- Free live Q&A via DuckDuckGo Instant Answer + Wikipedia REST API (EN + HI, no API key)
"""

from __future__ import annotations

import ast
import math
import operator
import re
import urllib.parse
from typing import Optional

import httpx

from jarvis.database import db

_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_SAFE_FUNCS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "sin": lambda x: math.sin(math.radians(x)),
    "cos": lambda x: math.cos(math.radians(x)),
    "tan": lambda x: math.tan(math.radians(x)),
    "log": math.log10,
}

_HTTP_HEADERS = {"User-Agent": "JARVIS-Desktop-Assistant/3.0 (personal-local-use)"}


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("Exponent too large")
        return float(_SAFE_OPS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPS:
        return float(_SAFE_OPS[type(node.op)](_eval_node(node.operand)))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _SAFE_FUNCS:
        args = [_eval_node(a) for a in node.args]
        return float(_SAFE_FUNCS[node.func.id](*args))
    if isinstance(node, ast.Name) and node.id == "pi":
        return math.pi
    raise ValueError("Unsupported expression")


def solve_math(text: str) -> Optional[str]:
    """Solve arithmetic & Hinglish percentage/root queries safely without eval()."""
    low = text.strip().lower()

    # "500 ka 18 percent" / "18% of 500"
    m_pct_hi = re.search(r"(\d+(?:\.\d+)?)\s+ka\s+(\d+(?:\.\d+)?)\s*(?:%|percent|pratishat)", low)
    if m_pct_hi:
        base, pct = float(m_pct_hi.group(1)), float(m_pct_hi.group(2))
        val = (base * pct) / 100.0
        return _fmt_num(val)

    m_pct_en = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+(\d+(?:\.\d+)?)", low)
    if m_pct_en:
        pct, base = float(m_pct_en.group(1)), float(m_pct_en.group(2))
        val = (base * pct) / 100.0
        return _fmt_num(val)

    # "144 ka square root" / "sqrt of 144"
    m_sqrt = re.search(r"(?:(\d+(?:\.\d+)?)\s+ka\s+(?:square\s+root|root)|(?:square\s+root|sqrt)\s+(?:of\s+)?(\d+(?:\.\d+)?))", low)
    if m_sqrt:
        n = float(m_sqrt.group(1) or m_sqrt.group(2))
        if n >= 0:
            return _fmt_num(math.sqrt(n))

    # Normalize spoken math words
    expr = low
    expr = re.sub(r"\b(kitna hota hai|kitna hai|calculate|what is|solve|equals|barabar|ka jawab|batao|bata)\b", " ", expr)
    expr = expr.replace("×", "*").replace("÷", "/").replace("x", "*").replace("^", "**")
    expr = re.sub(r"\b(into|guna|multiply by|multiplied by)\b", "*", expr)
    expr = re.sub(r"\b(plus|jod)\b", "+", expr)
    expr = re.sub(r"\b(minus|ghata)\b", "-", expr)
    expr = re.sub(r"\b(divide by|divided by|bhaag)\b", "/", expr)
    expr = re.sub(r"[^0-9+\-*/().,% ]", "", expr).replace(",", "").strip()
    if not expr or not re.search(r"\d", expr) or not re.search(r"[+\-*/]", expr):
        return None
    if len(expr) > 80:
        return None
    try:
        tree = ast.parse(expr, mode="eval")
        val = _eval_node(tree)
        if not math.isfinite(val):
            return None
        return _fmt_num(val)
    except Exception:
        return None


def _fmt_num(val: float) -> str:
    if abs(val - round(val)) < 1e-9:
        return str(int(round(val)))
    return f"{val:.4f}".rstrip("0").rstrip(".")


def get_saved_user_name(fallback: str = "sir") -> str:
    """Return user's saved name from SQLite memory if known."""
    try:
        for mem in db.get_memories():
            if mem["key"] in ("naam", "name"):
                return mem["value"]
    except Exception:
        pass
    return fallback


def _delete_matching_memory(target: str) -> Optional[str]:
    t = target.strip().lower()
    for mem in db.get_memories():
        if t == mem["key"] or t in mem["key"] or mem["key"] in t:
            db.delete_memory(mem["key"])
            return mem["key"]
    return None


def handle_memory(text: str, hi: bool, title: str) -> Optional[str]:
    """Auto-learn, save, recall, and forget personal facts, notes & todos in SQLite."""
    clean = text.strip().rstrip(".!")
    low = clean.lower()

    # Forget / Delete memory: "bhool jao naam" / "forget my city"
    m_forget = re.search(r"^(?:bhool\s+jao|forget|delete\s+memory)\s+(?:mera|meri|mere|my)?\s*(.+)$", clean, flags=re.I)
    if m_forget:
        removed = _delete_matching_memory(m_forget.group(1))
        if removed:
            return f"Ji {title}, '{removed}' memory se hata diya." if hi else f"Removed '{removed}' from memory, {title}."
        return f"{title.capitalize()}, is naam ki koi memory nahi mili." if hi else f"Couldn't find that memory, {title}."

    # Add Note: "note likho ..." / "save note ..." / "add note ..."
    m_note = re.search(r"^(?:note\s+likho|note\s+save\s+karo|save\s+note|add\s+note|note\s*:)\s+(.+)$", clean, flags=re.I)
    if m_note:
        body = m_note.group(1).strip()
        existing = [m for m in db.get_memories() if m["category"] == "note"]
        db.set_memory(f"note_{len(existing) + 1}", body, category="note")
        return (
            f"Ji {title}, note save kar diya (hamesha yaad rahega): '{body}'."
            if hi
            else f"Note saved permanently, {title}: '{body}'."
        )

    # Show Notes
    if any(k in low for k in ("mere notes", "show notes", "list notes", "notes dikhao", "saved notes")):
        notes = [m for m in db.get_memories() if m["category"] == "note"]
        if not notes:
            return f"{title.capitalize()}, abhi koi note saved nahi hai. Bolo: 'note likho ...'" if hi else f"No notes saved yet, {title}."
        lines = [f"• {n['value']}" for n in notes[:15]]
        return (f"{title.capitalize()}, aapke saved notes:\n" if hi else f"Your saved notes, {title}:\n") + "\n".join(lines)

    # Add Todo / Task: "todo add ..." / "task add ..." / "kaam yaad rakhna ..."
    m_todo = re.search(r"^(?:todo\s+add|add\s+todo|task\s+add|add\s+task|todo\s*:|task\s*:)\s+(.+)$", clean, flags=re.I)
    if m_todo:
        body = m_todo.group(1).strip()
        existing = [m for m in db.get_memories() if m["category"] == "todo"]
        db.set_memory(f"task_{len(existing) + 1}", body, category="todo")
        return f"Ji {title}, task list me add kar diya: '{body}'." if hi else f"Added to your task list, {title}: '{body}'."

    # Show Todos
    if any(k in low for k in ("todo list", "show tasks", "my tasks", "mere tasks", "meri todo", "kaam dikhao", "list tasks")):
        todos = [m for m in db.get_memories() if m["category"] == "todo"]
        if not todos:
            return f"{title.capitalize()}, abhi task list khali hai. Bolo: 'todo add ...'" if hi else f"Your task list is empty, {title}."
        lines = [f"{i + 1}. {t['value']}" for i, t in enumerate(todos[:15])]
        return (f"{title.capitalize()}, aapki task list:\n" if hi else f"Your tasks, {title}:\n") + "\n".join(lines)

    # Explicit Save: "yaad rakhna mera naam Rahul hai" / "remember my city is Delhi"
    m_save = re.search(r"^(?:yaad\s+rakhna|yaad\s+rakho|remember(?:\s+that)?)\s+(.+)$", clean, flags=re.I)
    if m_save:
        fact = m_save.group(1).strip().rstrip(".")
        m_kv = re.search(r"^(?:mera|meri|mere|my)\s+(.+?)\s+(?:is|hai|=)\s+(.+)$", fact, flags=re.I)
        if not m_kv:
            m_kv = re.search(r"^(?:mera|meri|mere|my)\s+([a-zA-Z_ ]+?)\s+([A-Za-z0-9_.\- ]+?)\s+hai$", fact, flags=re.I)
        if m_kv:
            key = m_kv.group(1).strip().lower()
            val = m_kv.group(2).strip()
            db.set_memory(key, val, category="user_fact")
            return (
                f"Ji {title}, hamesha ke liye save kar liya — aapka {key} '{val}' hai."
                if hi
                else f"Saved permanently, {title}. I'll remember your {key} is '{val}'."
            )
        existing = [m for m in db.get_memories() if m["category"] == "note"]
        db.set_memory(f"note_{len(existing) + 1}", fact, category="note")
        return f"Ji {title}, maine ye hamesha ke liye save kar liya: '{fact}'." if hi else f"Saved permanently, {title}: '{fact}'."

    # --- Natural AUTO-MEMORY LEARNING (even without saying 'yaad rakhna'!) ---
    if "?" not in clean and not any(q in low for q in ("kya", "kaun", "kahan", "kab", "kaise", "what", "who", "where", "when", "how")):
        auto_patterns = [
            (r"^(?:mera|meri)\s+(naam|name|city|shahar|birthday|bday|age|umar|email|number|college|school|company|kaam|job|fav(?:ou?rite)?\s+[a-zA-Z]+)\s+(.+?)\s+hai$", None),
            (r"^my\s+(name|city|birthday|age|email|college|school|company|job|fav(?:ou?rite)?\s+[a-zA-Z]+)\s+is\s+(.+)$", None),
            (r"^(?:main|mai|mein)\s+([A-Za-z ]{2,25}?)\s+(?:me|mein)\s+rehta\s+(?:hoon|hu|hun)$", "city"),
            (r"^i\s+live\s+in\s+([A-Za-z ]{2,25})$", "city"),
            (r"^mujhe\s+(.{2,40}?)\s+pasand\s+hai$", "pasand"),
            (r"^i\s+(?:like|love)\s+(.{2,40})$", "pasand"),
            (r"^(?:main|mai|mein)\s+(?:ek\s+)?([A-Za-z ]{2,30}?)\s+(?:hoon|hu|hun)$", "profession"),
            (r"^i\s+am\s+(?:a|an)\s+([A-Za-z ]{2,30})$", "profession"),
        ]
        for pat, fixed_key in auto_patterns:
            m = re.search(pat, clean, flags=re.I)
            if m:
                if fixed_key:
                    key, val = fixed_key, m.group(1).strip()
                else:
                    key, val = m.group(1).strip().lower(), m.group(2).strip()
                # Skip noisy phrases like "main ready hoon" or "main bored hoon"
                if key == "profession" and val.lower() in {"ready", "bored", "fine", "good", "okay", "ok", "here", "back", "tired", "happy", "sad"}:
                    continue
                if val and len(val) <= 60:
                    db.set_memory(key, val, category="user_fact")
                    return (
                        f"Ji {val if key in ('naam', 'name') else title}, save kar liya! Aapka {key} '{val}' — ab hamesha yaad rakhunga."
                        if hi
                        else f"Got it, {val if key in ('naam', 'name') else title}! Saved your {key} as '{val}' permanently."
                    )

    # --- Smart Recall (natural Hinglish & English) ---
    if any(k in low for k in ("kahan rehta", "mera city", "mera shahar", "where do i live")):
        for mem in db.get_memories():
            if mem["key"] in ("city", "shahar"):
                return f"{title.capitalize()}, aap {mem['value']} me rehte hain." if hi else f"You live in {mem['value']}, {title}."
    if any(k in low for k in ("kya pasand", "what do i like")):
        for mem in db.get_memories():
            if mem["key"] == "pasand":
                return f"{title.capitalize()}, aapko '{mem['value']}' pasand hai." if hi else f"You like '{mem['value']}', {title}."

    m_get = re.search(r"^(?:mera|meri|mere|my)\s+(.+?)\s+(?:kya\s+hai|kya\s+tha|kab\s+hai|batao)$", low)
    if not m_get:
        m_get = re.search(r"^(?:what|when)\s+is\s+my\s+(.+?)\??$", low)
    if m_get:
        key = m_get.group(1).strip().lower()
        for mem in db.get_memories():
            if key in mem["key"] or mem["key"] in key:
                return (
                    f"{title.capitalize()}, aapka {mem['key']} '{mem['value']}' hai."
                    if hi
                    else f"{title.capitalize()}, your {mem['key']} is '{mem['value']}'."
                )

    # Recall all
    if any(k in low for k in ("kya yaad hai", "what do you remember", "show memories", "my memories", "yaad hai kya", "mera data")):
        mems = db.get_memories()
        if not mems:
            return (
                f"{title.capitalize()}, abhi tak koi khaas baat save nahi hai — apna naam, city, notes ya pasand batao, main sab save rakhunga!"
                if hi
                else f"No saved memories yet, {title}. Tell me your name, city, or say 'note likho ...' anytime."
            )
        lines = [f"• {m['key']}: {m['value']}" for m in mems[:15]]
        hdr = f"{title.capitalize()}, aapka saved data (SQLite me safe hai):\n" if hi else f"Your saved memories, {title}:\n"
        return hdr + "\n".join(lines)

    return None


def fetch_weather(text: str, hi: bool, title: str) -> Optional[str]:
    """Fetch live weather from wttr.in (100% FREE, no API key required)."""
    low = text.lower()
    if not any(k in low for k in ("weather", "mausam", "temperature", "temp ", "barish", "garmi", "thandi")):
        return None

    city = ""
    for pat in (
        r"([a-zA-Z\s]{2,30}?)\s+(?:ka|ki|ke|me|mein)\s+(?:weather|mausam|temperature|barish)",
        r"(?:weather|mausam|temperature)\s+(?:in|of|at|for|in\s+city)?\s*([a-zA-Z\s]{2,30})$",
    ):
        m = re.search(pat, text, flags=re.I)
        if m:
            cand = re.sub(r"\b(aaj|abhi|today|now|kya|hai|batao|bata|kaise|kaisa|please|pls|ka|ki|ke)\b", "", m.group(1), flags=re.I).strip()
            if cand:
                city = cand
                break

    url = f"https://wttr.in/{urllib.parse.quote(city)}?format=j1" if city else "https://wttr.in/?format=j1"
    try:
        with httpx.Client(timeout=6.0, headers=_HTTP_HEADERS) as client:
            r = client.get(url)
            r.raise_for_status()
            data = r.json()
        cur = data["current_condition"][0]
        area = city.title() if city else (data.get("nearest_area", [{}])[0].get("areaName", [{}])[0].get("value") or "Aapke area")
        temp_c = cur.get("temp_C", "?")
        feels = cur.get("FeelsLikeC", "?")
        hum = cur.get("humidity", "?")
        desc = (cur.get("weatherDesc", [{}])[0].get("value") or "Clear").strip()
        if hi:
            return f"{title.capitalize()}, {area} me abhi {temp_c}°C hai ({desc}), feels like {feels}°C, aur humidity {hum}%."
        return f"{title.capitalize()}, current weather in {area}: {temp_c}°C ({desc}), feels like {feels}°C, humidity {hum}%."
    except Exception:
        return (
            f"Sorry {title}, abhi live weather fetch nahi ho paya — internet connection check karo."
            if hi
            else f"Sorry {title}, couldn't fetch live weather right now."
        )


def _extract_qa_query(text: str) -> str:
    q = text.strip().rstrip("?!. ")
    patterns = [
        r"^(?:who\s+is|who\s+was|what\s+is|what\s+are|what\s+was|where\s+is|when\s+was|tell\s+me\s+about|explain|define|meaning\s+of)\s+(.+)$",
        r"^(.+?)\s+(?:kaun\s+hai|kaun\s+tha|kaun\s+the|kya\s+hai|kya\s+hota\s+hai|kya\s+hoti\s+hai|kya\s+hote\s+hain|kahan\s+hai|kab\s+hua|ke\s+bare\s+me\s+batao|ke\s+baare\s+me\s+batao|ka\s+matlab\s+kya\s+hai|matlab\s+kya\s+hai|batao)$",
    ]
    for pat in patterns:
        m = re.search(pat, q, flags=re.I)
        if m:
            cleaned = re.sub(r"\b(batao|bata|please|pls|bhai|yaar|sir|jarvis|zara|thoda|ek|a|an|the)\b", " ", m.group(1), flags=re.I)
            cleaned = re.sub(r"\s+", " ", cleaned).strip()
            if len(cleaned) >= 2:
                return cleaned
    return ""


def _trim_summary(text: str, max_chars: int = 380) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) <= max_chars:
        return clean
    cut = clean[:max_chars]
    end = max(cut.rfind("."), cut.rfind("।"), cut.rfind("!"))
    if end > 120:
        return cut[: end + 1]
    return cut.rstrip() + "..."


def fetch_knowledge(query: str, prefer_hindi: bool = False) -> Optional[str]:
    """Look up factual answers via free DuckDuckGo Instant Answer + Wikipedia API (NO API KEY)."""
    q = query.strip()
    if not q or len(q) < 2:
        return None

    # 1. Try Wikipedia REST API (exact + search)
    langs = ["hi", "en"] if prefer_hindi else ["en"]
    for lang in langs:
        try:
            search_url = f"https://{lang}.wikipedia.org/w/api.php"
            with httpx.Client(timeout=6.0, headers=_HTTP_HEADERS) as client:
                sr = client.get(
                    search_url,
                    params={"action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": 1},
                )
                if sr.status_code == 200:
                    hits = sr.json().get("query", {}).get("search") or []
                    if hits:
                        title = hits[0]["title"]
                        sum_url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title)}"
                        ar = client.get(sum_url)
                        if ar.status_code == 200:
                            extract = (ar.json().get("extract") or "").strip()
                            if extract and "may refer to" not in extract.lower()[:80]:
                                return _trim_summary(extract)
        except Exception:
            pass

    # 2. Fallback: DuckDuckGo Instant Answer API
    try:
        with httpx.Client(timeout=5.0, headers=_HTTP_HEADERS) as client:
            r = client.get(
                "https://api.duckduckgo.com/",
                params={"q": q, "format": "json", "no_html": 1, "skip_disambig": 1},
            )
            if r.status_code == 200:
                data = r.json()
                abstract = (data.get("AbstractText") or "").strip()
                if abstract:
                    return _trim_summary(abstract)
                answer = (data.get("Answer") or "").strip()
                if answer:
                    return _trim_summary(answer)
    except Exception:
        pass

    return None


def try_no_key_intelligence(text: str, hi: bool, title: str) -> Optional[str]:
    """Handle memory, math, live weather, and free live Q&A without any API key."""
    # 1. Persistent SQLite memory
    mem_reply = handle_memory(text, hi, title)
    if mem_reply:
        return mem_reply

    # 2. Safe calculator
    math_res = solve_math(text)
    if math_res is not None:
        return (
            f"Ji {title}, iska jawab hai: **{math_res}**."
            if hi
            else f"{title.capitalize()}, the answer is **{math_res}**."
        )

    # 3. Live free weather
    weather_reply = fetch_weather(text, hi, title)
    if weather_reply:
        return weather_reply

    # 4. Free live knowledge lookup (Wikipedia + DuckDuckGo)
    has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in text)
    qa_q = _extract_qa_query(text)
    if not qa_q and len(text.strip()) >= 4:
        # Open-ended fallback: strip common Hinglish filler words and try live lookup anyway
        cleaned_open = re.sub(
            r"\b(batao|bata|btao|bhai|yaar|sir|jarvis|zara|plz|please|kya|hota|hoti|hote|hai|hain|ka|ki|ke|ko|me|mein|par|pe)\b",
            " ",
            text,
            flags=re.I,
        )
        cleaned_open = re.sub(r"[?!.,]+", " ", cleaned_open)
        cleaned_open = re.sub(r"\s+", " ", cleaned_open).strip()
        if len(cleaned_open) >= 3 and len(cleaned_open.split()) <= 6:
            qa_q = cleaned_open
    if qa_q:
        ans = fetch_knowledge(qa_q, prefer_hindi=has_devanagari)
        if ans:
            prefix = f"Ji {title}, " if hi else f"{title.capitalize()}, "
            return f"{prefix}{ans}"

    return None
