"""Autonomous Web Scraper & Smart Resume / Job Description Matcher.

Extracts text from local resume files or pasted text, optionally fetches a public job URL
(wrapped with UNTRUSTED_EXTERNAL_CONTENT markers), computes weighted skill match score (0-100%),
lists matched & missing skills, and drafts a tailored cover letter (NEVER sends automatically).
"""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any, Optional

import httpx

from jarvis.automation.docs_rag import _read_docx_text, _read_pdf_pages
from jarvis.security import wrap_untrusted

# Curated developer skill catalog (canonical name -> regex aliases)
SKILL_CATALOG: dict[str, str] = {
    "Java": r"\bjava\b(?!\s*script)",
    "Spring Boot": r"\bspring\s*boot\b|\bspring\b",
    "OOP": r"\boops?\b|\bobject[- ]oriented\b",
    "DSA": r"\bdsa\b|\bdata\s+structures?\b|\balgorithms?\b",
    "HTML": r"\bhtml5?\b",
    "CSS": r"\bcss3?\b|\bflexbox\b|\bgrid\b",
    "JavaScript": r"\bjavascript\b|\bjs\b|\bes6\b",
    "TypeScript": r"\btypescript\b|\bts\b",
    "React": r"\breact(?:\.js|js)?\b",
    "Node.js": r"\bnode(?:\.js|js)?\b",
    "Express": r"\bexpress(?:\.js|js)?\b",
    "Python": r"\bpython\b",
    "FastAPI": r"\bfastapi\b",
    "Django": r"\bdjango\b",
    "Flask": r"\bflask\b",
    "SQL": r"\bsql\b|\bmysql\b|\bpostgresql\b|\bpostgres\b|\bsqlite\b",
    "MongoDB": r"\bmongodb\b|\bmongo\b",
    "REST API": r"\brest(?:ful)?\s*apis?\b|\bapis?\b",
    "Git": r"\bgit\b|\bgithub\b",
    "Docker": r"\bdocker\b",
    "AWS": r"\baws\b|\bamazon\s+web\s+services\b",
    "Linux": r"\blinux\b",
    "Bootstrap": r"\bbootstrap\b",
    "Tailwind CSS": r"\btailwind\b",
    "Testing": r"\bjunit\b|\bpytest\b|\bunit\s*test(?:ing)?\b",
    "Hibernate": r"\bhibernate\b|\bjpa\b",
    "Maven": r"\bmaven\b|\bgradle\b",
}


def load_resume_text(path_or_text: str) -> str:
    """Load resume from a file path (.txt/.md/.docx/.pdf) or return pasted text as-is."""
    raw = path_or_text.strip()
    if len(raw) < 260 and "\n" not in raw:
        p = Path(raw.strip('"').strip("'")).expanduser()
        if p.exists() and p.is_file():
            ext = p.suffix.lower()
            if ext == ".pdf":
                return "\n".join(c[2] for c in _read_pdf_pages(p))
            if ext == ".docx":
                return "\n".join(c[2] for c in _read_docx_text(p))
            return p.read_text(encoding="utf-8", errors="replace")
    return raw


def fetch_job_text_from_url(url: str) -> dict[str, Any]:
    """Safely fetch visible text from a public job URL (stripped HTML, marked untrusted)."""
    target = url.strip()
    if not target.startswith(("http://", "https://")):
        return {"success": False, "error": "URL must start with http:// or https://"}
    try:
        with httpx.Client(
            timeout=10.0,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; JARVIS-Local/3.0)"},
        ) as client:
            r = client.get(target)
            r.raise_for_status()
            body = r.text
        # Strip script/style/tags
        cleaned = re.sub(r"<(script|style)[^>]*>[\s\S]*?</\1>", " ", body, flags=re.I)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        cleaned = html.unescape(cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()[:12000]
        return {"success": True, "url": target, "text": cleaned, "untrusted_preview": wrap_untrusted(cleaned[:1000])}
    except Exception as exc:
        return {"success": False, "error": f"Could not fetch URL: {exc}"}


def _extract_skills(text: str) -> set[str]:
    low = text.lower()
    found: set[str] = set()
    for skill, pattern in SKILL_CATALOG.items():
        if re.search(pattern, low, flags=re.I):
            found.add(skill)
    return found


def match_resume_to_job(
    resume_text: str,
    job_description: str,
    candidate_name: str = "Ritesh",
    company_name: str = "Hiring Team",
    role_title: str = "Software Developer",
    job_url: Optional[str] = None,
) -> dict[str, Any]:
    """Compute resume-vs-JD skill score, list missing skills, Hinglish tips, and draft cover letter."""
    res_text = load_resume_text(resume_text)
    jd_text = job_description.strip()
    scraped_note = ""

    if job_url and not jd_text:
        fetched = fetch_job_text_from_url(job_url)
        if not fetched.get("success"):
            return fetched
        jd_text = fetched["text"]
        scraped_note = f"Fetched job description from {job_url}."

    if not res_text or not jd_text:
        return {"success": False, "error": "Both resume text and job description (or URL) are required."}

    res_skills = _extract_skills(res_text)
    jd_skills = _extract_skills(jd_text)

    if jd_skills:
        matched = sorted(res_skills & jd_skills)
        missing = sorted(jd_skills - res_skills)
        skill_score = (len(matched) / len(jd_skills)) * 100.0
    else:
        matched = sorted(res_skills)
        missing = []
        skill_score = 50.0 if res_skills else 20.0

    # Lightweight keyword overlap bonus (stop-word filtered)
    stop = {"the", "and", "for", "with", "that", "this", "from", "have", "will", "your", "are", "you", "our", "must", "plus", "good"}
    jd_words = {w for w in re.findall(r"[a-zA-Z]{4,}", jd_text.lower()) if w not in stop}
    res_words = {w for w in re.findall(r"[a-zA-Z]{4,}", res_text.lower()) if w not in stop}
    kw_overlap = (len(jd_words & res_words) / max(1, len(jd_words))) * 100.0 if jd_words else 0.0

    final_score = round(min(100.0, skill_score * 0.78 + kw_overlap * 0.22), 1)
    if final_score >= 75:
        verdict_hi = "Bahut strong match hai! Apply karna zaroor worth hai."
    elif final_score >= 50:
        verdict_hi = "Decent match hai — missing skills ko resume projects me highlight karke apply karo."
    else:
        verdict_hi = "Abhi gap zyada hai — neeche di gayi missing skills par 1 chhota project bana kar apply karo."

    top_matched = ", ".join(matched[:6]) if matched else "strong problem-solving fundamentals"
    top_missing = ", ".join(missing[:5])
    cover_letter = (
        f"Subject: Application for {role_title} — {candidate_name}\n\n"
        f"Dear {company_name},\n\n"
        f"I am excited to apply for the {role_title} role. With hands-on experience in {top_matched}, "
        f"I focus on building clean, reliable software and responsive web experiences.\n\n"
        f"I reviewed your requirements carefully and would love to discuss how my projects and practical "
        f"approach can add immediate value to your team.\n\n"
        f"Thank you for your time and consideration.\n\n"
        f"Best regards,\n{candidate_name}"
    )

    return {
        "success": True,
        "match_score": final_score,
        "matched_skills": matched,
        "missing_skills": missing,
        "resume_skills_detected": sorted(res_skills),
        "verdict_hinglish": verdict_hi + (f" Missing: {top_missing}." if top_missing else ""),
        "cover_letter_draft": cover_letter,
        "source_note": scraped_note,
        "sent": False,
    }
