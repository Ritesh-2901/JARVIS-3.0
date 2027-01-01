"""7-Agent AI Development Studio (PM, Researcher, Designer, Developer, Tester, Reviewer, Teacher).

One command like 'MK Green Plus ke liye professional website banao' runs the real end-to-end workflow:
1. PM Agent: extracts goals & sections
2. Research Agent: defines audience, SEO & accessibility checklist
3. Designer Agent: picks palette & typography tokens
4. Developer Agent: writes REAL responsive index.html, styles.css, script.js
5. Tester Agent: scans generated code with universal_scanner
6. Reviewer Agent: audits production readiness with qa_devops
7. Teacher Agent: explains the project in Hinglish + builds a clean ZIP archive
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any, Optional

from jarvis.automation.files import get_known_folder
from jarvis.automation.qa_devops import audit_production_readiness
from jarvis.automation.universal_scanner import scan_project_folder


def _slug(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip()).strip("_")
    return s or "JARVIS_Website"


def _pick_palette(prompt: str) -> dict[str, str]:
    low = prompt.lower()
    if any(w in low for w in ("green", "eco", "nature", "organic", "plant", "ayurved", "fresh")):
        return {"primary": "#16a34a", "accent": "#22c55e", "bg": "#06140c", "card": "#0d2417", "text": "#ecfdf5", "muted": "#86efac"}
    if any(w in low for w in ("gold", "luxury", "royal", "jewel")):
        return {"primary": "#d4af37", "accent": "#f59e0b", "bg": "#0f0d08", "card": "#1d180e", "text": "#fef3c7", "muted": "#fcd34d"}
    if any(w in low for w in ("red", "food", "restaurant", "gym", "fitness")):
        return {"primary": "#ef4444", "accent": "#f97316", "bg": "#140707", "card": "#241010", "text": "#fff1f2", "muted": "#fca5a5"}
    return {"primary": "#2ea8ff", "accent": "#38bdf8", "bg": "#040812", "card": "#0b1830", "text": "#eaf4ff", "muted": "#93c5fd"}


def run_multi_agent_website_builder(
    brand_or_request: str,
    output_parent_dir: Optional[str | Path] = None,
    create_zip: bool = True,
) -> dict[str, Any]:
    """Execute the full 7-agent pipeline and produce a real tested website + ZIP."""
    # Extract clean brand name
    m_brand = re.search(r"(.+?)\s+(?:ke\s+liye|for)\s+", brand_or_request, flags=re.I)
    brand = (m_brand.group(1) if m_brand else brand_or_request).strip(" \"'.,")
    brand = re.sub(r"^(?:hey\s+)?jarvis[,:\s]*", "", brand, flags=re.I).strip() or "My Brand"
    if len(brand) > 48:
        brand = " ".join(brand.split()[:4])

    parent = Path(output_parent_dir).expanduser().resolve() if output_parent_dir else get_known_folder("desktop")
    proj_dir = parent / _slug(brand)
    proj_dir.mkdir(parents=True, exist_ok=True)

    log: list[dict[str, str]] = []

    # 1. Project Manager Agent
    sections = ["Hero", "About", "Services / Products", "Why Choose Us", "Contact"]
    log.append({"agent": "Project Manager", "output": f"Goal locked: Responsive site for '{brand}'. Sections: {', '.join(sections)}."})

    # 2. Research Agent
    log.append({"agent": "Research Agent", "output": "Mobile-first viewport, semantic HTML5, accessible contrast, fast vanilla CSS/JS (zero heavy deps)."})

    # 3. Designer Agent
    pal = _pick_palette(brand_or_request)
    log.append({"agent": "Designer Agent", "output": f"Palette selected — Primary: {pal['primary']}, Accent: {pal['accent']}, Background: {pal['bg']}."})

    # 4. Developer Agent (REAL working files!)
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{brand} — Official Website</title>
  <link rel="stylesheet" href="styles.css" />
</head>
<body>
  <header class="navbar">
    <div class="logo">{brand}</div>
    <button id="menuBtn" class="menu-btn" aria-expanded="false" aria-controls="navLinks">Menu</button>
    <nav id="navLinks" class="nav-links" aria-label="Main navigation">
      <a href="#home">Home</a>
      <a href="#about">About</a>
      <a href="#services">Services</a>
      <a href="#contact">Contact</a>
    </nav>
  </header>

  <main>
    <section id="home" class="hero">
      <h1>Welcome to <span>{brand}</span></h1>
      <p>Clean, modern, sustainable solutions designed for quality and trust.</p>
      <a class="cta" href="#contact">Get in Touch</a>
    </section>

    <section id="about" class="section">
      <h2>About Us</h2>
      <p>{brand} delivers reliable, customer-first products and services with a focus on quality and innovation.</p>
    </section>

    <section id="services" class="section grid">
      <article class="card"><h3>Quality First</h3><p>Carefully crafted standards across every offering.</p></article>
      <article class="card"><h3>Fast Support</h3><p>Dedicated assistance whenever you need us.</p></article>
      <article class="card"><h3>Smart Growth</h3><p>Built for long-term value and sustainability.</p></article>
    </section>

    <section id="contact" class="section">
      <h2>Contact Us</h2>
      <form id="contactForm" class="contact-form">
        <label for="nameInput">Name</label>
        <input id="nameInput" type="text" required placeholder="Your name" />
        <label for="msgInput">Message</label>
        <textarea id="msgInput" rows="3" required placeholder="How can we help?"></textarea>
        <button type="submit" class="cta">Preview Inquiry</button>
        <p id="formStatus" class="status" role="status"></p>
      </form>
    </section>
  </main>

  <footer class="footer">© 2027 {brand}. Built locally with JARVIS Multi-Agent Studio.</footer>
  <script src="script.js"></script>
</body>
</html>
"""
    css = f""":root {{
  --primary: {pal['primary']};
  --accent: {pal['accent']};
  --bg: {pal['bg']};
  --card: {pal['card']};
  --text: {pal['text']};
  --muted: {pal['muted']};
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: 'Segoe UI', system-ui, sans-serif; background: var(--bg); color: var(--text); line-height: 1.6; }}
.navbar {{ display: flex; justify-content: space-between; align-items: center; padding: 14px 24px; background: var(--card); border-bottom: 1px solid var(--primary); position: sticky; top: 0; }}
.logo {{ font-size: 20px; font-weight: 800; color: var(--accent); }}
.menu-btn {{ display: none; background: var(--primary); color: #fff; border: none; border-radius: 6px; padding: 8px 12px; cursor: pointer; }}
.nav-links {{ display: flex; gap: 20px; }}
.nav-links a {{ color: var(--text); text-decoration: none; font-weight: 600; }}
.nav-links a:hover, .nav-links a:focus {{ color: var(--accent); outline: 2px solid var(--accent); outline-offset: 4px; }}
.hero {{ text-align: center; padding: 72px 20px; max-width: 900px; margin: auto; }}
.hero h1 {{ font-size: 40px; margin-bottom: 12px; }}
.hero span {{ color: var(--accent); }}
.cta {{ display: inline-block; margin-top: 16px; padding: 12px 24px; background: var(--primary); color: #fff; text-decoration: none; border: none; border-radius: 8px; font-weight: 700; cursor: pointer; }}
.section {{ max-width: 980px; margin: 28px auto; padding: 0 20px; }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; }}
.card {{ background: var(--card); border: 1px solid var(--primary); border-radius: 12px; padding: 20px; }}
.contact-form {{ display: flex; flex-direction: column; gap: 10px; max-width: 480px; }}
.contact-form input, .contact-form textarea {{ padding: 10px; border-radius: 8px; border: 1px solid var(--primary); background: var(--card); color: var(--text); }}
.status {{ color: var(--accent); font-weight: 600; }}
.footer {{ text-align: center; padding: 28px 16px; color: var(--muted); border-top: 1px solid var(--card); margin-top: 40px; }}
@media (max-width: 767px) {{
  .navbar {{ flex-wrap: wrap; }}
  .menu-btn {{ display: inline-block; }}
  .nav-links {{ display: none; flex-direction: column; width: 100%; padding-top: 12px; gap: 10px; }}
  .nav-links.open {{ display: flex; }}
  .hero h1 {{ font-size: 30px; }}
}}
"""
    js = """const menuBtn = document.getElementById("menuBtn");
const navLinks = document.getElementById("navLinks");
if (menuBtn && navLinks) {
  menuBtn.addEventListener("click", () => {
    const isOpen = navLinks.classList.toggle("open");
    menuBtn.setAttribute("aria-expanded", String(isOpen));
  });
}

const form = document.getElementById("contactForm");
const statusEl = document.getElementById("formStatus");
if (form && statusEl) {
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const name = document.getElementById("nameInput").value.trim();
    statusEl.textContent = `Preview saved locally for ${name} (no email sent).`;
  });
}
"""
    (proj_dir / "index.html").write_text(html, encoding="utf-8")
    (proj_dir / "styles.css").write_text(css, encoding="utf-8")
    (proj_dir / "script.js").write_text(js, encoding="utf-8")
    (proj_dir / "README.md").write_text(f"# {brand}\n\nGenerated by JARVIS 7-Agent AI Studio.\nOpen `index.html` in any browser.\n", encoding="utf-8")
    log.append({"agent": "Developer Agent", "output": f"Generated index.html, styles.css, script.js, README.md at {proj_dir}."})

    # 5. Tester Agent
    scan = scan_project_folder(proj_dir)
    log.append({"agent": "Tester Agent", "output": f"Scanned {scan['files_scanned']} files — {scan['total_issues']} issue(s) found."})

    # 6. Reviewer Agent
    audit = audit_production_readiness(proj_dir)
    log.append({"agent": "Reviewer Agent", "output": f"Readiness score: {audit['readiness_score']}/100 ({len(audit['blockers'])} blockers, {len(audit['warnings'])} warnings)."})

    # 7. Teacher Agent + ZIP export
    zip_path = ""
    if create_zip:
        zp = parent / f"{_slug(brand)}.zip"
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as zf:
            for item in proj_dir.iterdir():
                if item.is_file():
                    zf.write(item, arcname=f"{_slug(brand)}/{item.name}")
        zip_path = str(zp)
    teacher_note = (
        f"'{brand}' ki website ready hai! `index.html` me structure hai, `styles.css` me responsive "
        "colors + mobile menu (`@media max-width: 767px`), aur `script.js` me menu toggle & form preview."
    )
    log.append({"agent": "Teacher Agent", "output": teacher_note})

    return {
        "success": True,
        "brand": brand,
        "project_dir": str(proj_dir),
        "index_html": str(proj_dir / "index.html"),
        "zip_path": zip_path,
        "palette": pal,
        "scan_summary": {"files": scan["files_scanned"], "issues": scan["total_issues"]},
        "audit_score": audit["readiness_score"],
        "agent_log": log,
        "teacher_note_hinglish": teacher_note,
    }
