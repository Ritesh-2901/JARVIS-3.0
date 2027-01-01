"""Features #4 (AI Personality), #9 (Client Simulator), #12 (Translator), and #13 (AI Debate Mode)."""

from __future__ import annotations

import re
from typing import Any

from jarvis.database import db

# --- #4: Selectable AI Personality Modes ---
PERSONALITIES: dict[str, dict[str, str]] = {
    "professional": {
        "label": "Professional (Stark JARVIS)",
        "style": "Calm, crisp, respectful, executive tone. Minimal fluff, maximum precision.",
    },
    "funny": {
        "label": "Funny (Witty Buddy)",
        "style": "Witty, light humor, friendly Hinglish banter while still completing every task accurately.",
    },
    "teacher": {
        "label": "Teacher (Mentor)",
        "style": "Patiently explains step-by-step in simple Hinglish with examples and mini-checks.",
    },
    "coding_partner": {
        "label": "Coding Partner (Dev Bro)",
        "style": "Direct, practical software-engineer vibe focusing on clean code, bugs, diffs, and tests.",
    },
}


def set_personality(mode: str) -> dict[str, Any]:
    key = mode.strip().lower().replace(" ", "_")
    if key not in PERSONALITIES:
        return {"success": False, "error": f"Unknown personality. Choose: {', '.join(PERSONALITIES)}"}
    db.save_setting("ai_personality", key)
    return {"success": True, "mode": key, "details": PERSONALITIES[key]}


def get_personality() -> dict[str, Any]:
    saved = db.load_settings().get("ai_personality", "professional")
    if saved not in PERSONALITIES:
        saved = "professional"
    return {"mode": saved, **PERSONALITIES[saved]}


# --- #9: AI Client Negotiation Simulator ---
_CLIENT_SCENARIOS = [
    "Client: 'Mujhe 5-page responsive business website chahiye contact form ke saath — budget ₹4,000 hai. 3 din me doge?'",
    "Client: 'Design achha hai, par ab ek admin panel aur payment gateway bhi free me add kar do na!'",
    "Client: 'Doosra freelancer ₹2,500 me bana raha hai, aap apna rate kyun zyada charge kar rahe ho?'",
]


def simulate_client_reply(user_pitch: str, scenario_idx: int = 0) -> dict[str, Any]:
    """Evaluate Ritesh's freelancer negotiation reply and coach in Hinglish."""
    low = user_pitch.lower()
    tips: list[str] = []
    score = 60
    if any(w in low for w in ("value", "quality", "responsive", "mobile", "seo", "speed", "support", "security")):
        score += 15
        tips.append("Great: aapne value/quality highlight ki!")
    else:
        tips.append("Tip: price ke sath value (mobile-friendly, fast load, post-launch support) mention karo.")
    if any(w in low for w in ("phase", "advance", "milestone", "scope", "extra", "separate", "timeline")):
        score += 15
        tips.append("Great: scope/milestone clearly rakha (scope creep se bacha)!")
    else:
        tips.append("Tip: extra features ko alag phase/charge me rakho aur 30-50% advance maango.")
    if any(w in low for w in ("ok free", "free me", "bilkul free", "kuch bhi")):
        score -= 20
        tips.append("Warning: core work free me mat do — trust aur rate dono girte hain.")

    client_next = (
        "Client: 'Theek hai, fair point. Agar ₹7,500 + 40% advance me Phase 1 karein to 1 week me deliver kar doge?'"
        if score >= 75
        else "Client: 'Hmm samjha, par mujhe thoda clarity chahiye ki is price me exact kya-kya milega?'"
    )
    return {
        "success": True,
        "scenario": _CLIENT_SCENARIOS[scenario_idx % len(_CLIENT_SCENARIOS)],
        "negotiation_score": max(0, min(100, score)),
        "client_reply": client_next,
        "coaching_hinglish": tips,
    }


# --- #12: Offline Hindi <-> English Phrase Translator ---
_HI_EN_PHRASES: dict[str, str] = {
    "namaste": "Hello",
    "kaise ho": "How are you?",
    "kya haal hai": "How is it going?",
    "mera naam": "my name is",
    "dhanyawad": "Thank you",
    "shukriya": "Thank you",
    "kal milte hain": "See you tomorrow",
    "mujhe madad chahiye": "I need help",
    "folder banao": "Create a folder",
    "website banao": "Build a website",
    "file kholo": "Open the file",
    "ruko": "Stop / Wait",
    "bahut accha": "Very good",
    "samajh gaya": "I understood",
    "kal subah": "tomorrow morning",
    "good morning": "Suprabhat",
    "good night": "Shubh ratri",
    "thank you": "Dhanyawad",
    "how are you": "Aap kaise hain?",
    "open chrome": "Chrome kholo",
    "please wait": "Kripya intezaar karein",
    "i am working": "Main kaam kar raha hoon",
}


def translate_text(text: str, direction: str = "auto") -> dict[str, Any]:
    """Translate common Hindi/Hinglish <-> English offline (LLM enhances when API key active)."""
    raw = text.strip()
    low = raw.lower().strip(".,!? ")
    if low in _HI_EN_PHRASES:
        return {"success": True, "source": raw, "translated": _HI_EN_PHRASES[low], "engine": "offline-phrasebook"}
    out = raw
    replaced = 0
    for src, dst in sorted(_HI_EN_PHRASES.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{re.escape(src)}\b", out, flags=re.I):
            out = re.sub(rf"\b{re.escape(src)}\b", dst, out, flags=re.I)
            replaced += 1
    if replaced:
        return {"success": True, "source": raw, "translated": out, "engine": "offline-phrasebook-partial"}
    return {
        "success": True,
        "source": raw,
        "translated": raw,
        "engine": "passthrough",
        "note": "Complex sentence translation ke liye chat/AI Brain (Gemini) use karo.",
    }


# --- #13: AI Debate Mode (Multi-Approach Pros & Cons) ---
def run_debate(topic: str) -> dict[str, Any]:
    """Compare multiple engineering approaches with honest Pros, Cons & Verdict in Hinglish."""
    low = topic.lower()
    if any(k in low for k in ("html", "react", "website", "portfolio", "frontend")):
        approaches = [
            {"name": "Plain HTML + CSS + JS", "pros": ["Zero setup", "Ultra-fast load", "Beginner friendly"], "cons": ["Manual state management for huge apps"]},
            {"name": "React / Vite", "pros": ["Reusable components", "Great job market demand"], "cons": ["Node build step + heavier RAM use"]},
            {"name": "Next.js", "pros": ["SEO + SSR + full-stack"], "cons": ["Overkill for simple portfolio"]},
        ]
        verdict = "Simple portfolio ya client landing page ke liye **HTML/CSS/JS** best hai; bada dashboard ho to **React**."
    elif any(k in low for k in ("sql", "sqlite", "postgres", "mongo", "database")):
        approaches = [
            {"name": "SQLite", "pros": ["Zero server", "Built into Python", "Perfect for local apps"], "cons": ["Not meant for thousands of concurrent writers"]},
            {"name": "PostgreSQL", "pros": ["Rock-solid production DB", "Great complex queries"], "cons": ["Server setup & RAM required"]},
            {"name": "MongoDB", "pros": ["Flexible JSON docs"], "cons": ["Joins/relations weaker than SQL"]},
        ]
        verdict = "Local desktop app ke liye **SQLite** unbeatable hai; multi-user cloud production ke liye **PostgreSQL**."
    else:
        approaches = [
            {"name": "Approach A: Simple & Fast (MVP)", "pros": ["Low time", "Easy to test & debug"], "cons": ["May need refactor at huge scale"]},
            {"name": "Approach B: Modular Architecture", "pros": ["Clean maintenance", "Scales nicely"], "cons": ["Slightly more upfront planning"]},
            {"name": "Approach C: Automated / AI-Assisted", "pros": ["Saves repetitive effort"], "cons": ["Requires verification & guardrails"]},
        ]
        verdict = f"'{topic}' ke liye pehle **Approach A** se working version banao, phir **B** me modularize karo."
    return {"success": True, "topic": topic, "approaches": approaches, "verdict_hinglish": verdict}
