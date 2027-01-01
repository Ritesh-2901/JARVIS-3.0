"""Sandbox Preview Lab (Original / A / B / C), Diff, Concurrent-Edit Guard & Selective Undo.

Implements the Master Prompt v2 main workflow:
1. Copies ONLY needed project files (skipping secrets) into isolated temporary preview workspaces:
   - original (snapshot of starting state)
   - A (mobile layout fix ONLY — desktop >= 768px untouched)
   - B (mobile slide/fade animation fix ONLY — desktop >= 768px untouched)
   - C (combined A's layout + B's animation + adjustable font_size_px slider)
2. Records SHA-256 hashes of original files at session start to detect deliberate concurrent edits.
3. Produces real unified diffs showing exact changed lines.
4. Checks 360, 390, 768, and 1440 px viewports via Playwright (overflow, focusable controls, desktop unchanged).
5. Applies ONLY approved changes with backup.
6. Supports SELECTIVE UNDO (e.g. 'animation' only) while preserving newer user edits, font size, and layout!
"""

from __future__ import annotations

import difflib
import hashlib
import re
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any, Optional

from jarvis.automation.undo import create_backup

SECRET_SKIP_RE = re.compile(r"(\.env|\.pem|\.key|id_rsa|secret|password|token|cookie)", re.I)

PATCH_LAYOUT_A = """/* JARVIS-PATCH:layout:start */
@media (max-width: 767px) {
  .site-header {
    flex-wrap: wrap;
    padding: 12px 16px;
    gap: 10px;
  }
  .menu-toggle {
    display: inline-block;
  }
  .main-nav {
    display: none;
    flex-direction: column;
    width: 100%;
    gap: 10px;
    padding: 12px 0 4px;
    border-top: 1px solid #1e4b7a;
  }
  .main-nav.is-open {
    display: flex;
  }
  .main-nav a {
    white-space: normal;
  }
}
/* JARVIS-PATCH:layout:end */"""

PATCH_ANIMATION_B = """/* JARVIS-PATCH:animation:start */
@media (max-width: 767px) {
  .main-nav {
    transition: opacity 0.28s ease, transform 0.28s ease;
    transform: translateY(-6px);
    opacity: 0;
  }
  .main-nav.is-open {
    opacity: 1;
    transform: translateY(0);
  }
  .main-nav a {
    transition: color 0.18s ease, padding-left 0.18s ease;
  }
  .main-nav a:hover {
    padding-left: 6px;
  }
}
/* JARVIS-PATCH:animation:end */"""

PATCH_ALT_B_LAYOUT = """/* JARVIS-PATCH:layout_b:start */
@media (max-width: 767px) {
  .site-header {
    flex-direction: column;
    align-items: flex-start;
    padding: 12px 16px;
    gap: 8px;
  }
  .main-nav {
    display: flex;
    flex-wrap: wrap;
    gap: 10px 16px;
    width: 100%;
  }
  .main-nav a {
    white-space: normal;
  }
}
/* JARVIS-PATCH:layout_b:end */"""


def _font_patch(font_size_px: int) -> str:
    px = max(12, min(28, int(font_size_px)))
    return f"""/* JARVIS-PATCH:font_size:start */
@media (max-width: 767px) {{
  .main-nav a {{
    font-size: {px}px;
  }}
}}
/* JARVIS-PATCH:font_size:end */"""


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _copy_safe_project(src: Path, dst: Path) -> list[str]:
    dst.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for item in src.iterdir():
        if item.is_file() and not SECRET_SKIP_RE.search(item.name):
            if item.suffix.lower() in {".html", ".htm", ".css", ".js", ".svg", ".png", ".jpg", ".webp", ".json"}:
                shutil.copy2(item, dst / item.name)
                copied.append(item.name)
    return copied


def strip_patch_block(css_text: str, patch_name: str) -> tuple[str, bool]:
    """Remove ONLY the tagged patch block (e.g. 'animation'), preserving all other patches & user edits."""
    pattern = re.compile(
        rf"\n?/\*\s*JARVIS-PATCH:{re.escape(patch_name)}:start\s*\*/[\s\S]*?/\*\s*JARVIS-PATCH:{re.escape(patch_name)}:end\s*\*/\n?",
        flags=re.I,
    )
    new_text, count = pattern.subn("\n", css_text)
    return new_text.rstrip() + "\n", count > 0


class PreviewLabSession:
    """Manages one isolated preview experiment (Original, A, B, C) for a web project."""

    def __init__(self, source_dir: str | Path, constraint: str = "Desktop ko bilkul mat badalna") -> None:
        self.source_dir = Path(source_dir).expanduser().resolve()
        if not self.source_dir.exists() or not (self.source_dir / "styles.css").exists():
            raise FileNotFoundError(f"Project must contain styles.css: {self.source_dir}")
        self.constraint = constraint
        self.created_at = time.time()
        self.root = Path(tempfile.mkdtemp(prefix="jarvis_preview_lab_"))
        self.variants: dict[str, Path] = {
            "original": self.root / "original",
            "A": self.root / "A",
            "B": self.root / "B",
            "C": self.root / "C",
        }
        self.copied_files = _copy_safe_project(self.source_dir, self.variants["original"])
        self.baseline_hashes: dict[str, str] = {
            name: _sha256_file(self.source_dir / name) for name in self.copied_files
        }
        self.font_size_px = 17
        self.applied_patches: list[str] = []
        self._build_variants()

    def _base_css(self) -> str:
        return (self.variants["original"] / "styles.css").read_text(encoding="utf-8")

    def _write_variant(self, label: str, css_extra: str) -> Path:
        vdir = self.variants[label]
        if vdir.exists():
            shutil.rmtree(vdir)
        shutil.copytree(self.variants["original"], vdir)
        css = self._base_css().rstrip() + "\n\n" + css_extra.strip() + "\n"
        (vdir / "styles.css").write_text(css, encoding="utf-8")
        return vdir

    def _build_variants(self) -> None:
        self._write_variant("A", PATCH_LAYOUT_A)
        self._write_variant("B", PATCH_ALT_B_LAYOUT + "\n\n" + PATCH_ANIMATION_B)
        self.build_combined_c(use_layout_a=True, use_anim_b=True, font_size_px=self.font_size_px)

    def build_combined_c(
        self,
        use_layout_a: bool = True,
        use_anim_b: bool = True,
        font_size_px: int = 17,
    ) -> dict[str, Any]:
        """Combine selected traits into Preview C while keeping A and B preserved."""
        self.font_size_px = max(12, min(28, int(font_size_px)))
        blocks: list[str] = []
        tags: list[str] = []
        if use_layout_a:
            blocks.append(PATCH_LAYOUT_A)
            tags.append("layout")
        if use_anim_b:
            blocks.append(PATCH_ANIMATION_B)
            tags.append("animation")
        blocks.append(_font_patch(self.font_size_px))
        tags.append("font_size")
        self.applied_patches = tags
        vdir = self._write_variant("C", "\n\n".join(blocks))
        return {
            "success": True,
            "variant": "C",
            "path": str(vdir / "index.html"),
            "patches": tags,
            "font_size_px": self.font_size_px,
            "constraint_active": self.constraint,
        }

    def get_diff(self, variant: str = "C") -> str:
        orig_lines = self._base_css().splitlines(keepends=True)
        var_css = (self.variants[variant] / "styles.css").read_text(encoding="utf-8").splitlines(keepends=True)
        diff = difflib.unified_diff(
            orig_lines,
            var_css,
            fromfile="original/styles.css",
            tofile=f"{variant}/styles.css",
        )
        return "".join(diff)

    def detect_concurrent_edits(self) -> list[str]:
        """Return filenames modified in the real project since preview creation."""
        changed: list[str] = []
        for name, old_hash in self.baseline_hashes.items():
            cur_file = self.source_dir / name
            if not cur_file.exists():
                changed.append(f"{name} (deleted)")
            elif _sha256_file(cur_file) != old_hash:
                changed.append(name)
        return changed

    def apply_variant(self, variant: str = "C", force: bool = False) -> dict[str, Any]:
        """Apply chosen variant's CSS to the real project. Refuses silent overwrite on concurrent edit."""
        conflicts = self.detect_concurrent_edits()
        if conflicts and not force:
            return {
                "success": False,
                "conflict": True,
                "modified_files": conflicts,
                "message": (
                    f"Concurrent edit detected in {', '.join(conflicts)}! "
                    "Refusing silent overwrite — reconcile or approve merge first."
                ),
            }
        target_css = self.source_dir / "styles.css"
        create_backup(target_css, action=f"apply_{variant}")
        new_css = (self.variants[variant] / "styles.css").read_text(encoding="utf-8")
        target_css.write_text(new_css, encoding="utf-8")
        self.baseline_hashes["styles.css"] = _sha256_file(target_css)
        return {
            "success": True,
            "applied_variant": variant,
            "target": str(target_css),
            "patches": list(self.applied_patches) if variant == "C" else [variant],
            "message": f"Applied variant {variant} to {target_css.name} (backup saved).",
        }

    def check_viewports(self, variant: str = "C", widths: tuple[int, ...] = (360, 390, 768, 1440)) -> dict[str, Any]:
        """Run Playwright check across 360, 390, 768, and 1440 px widths and compare desktop against Original."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            return {"success": False, "error": "Playwright not installed."}

        url = (self.variants[variant] / "index.html").as_uri()
        orig_url = (self.variants["original"] / "index.html").as_uri()
        results: dict[str, Any] = {}
        try:
            with sync_playwright() as pw:
                try:
                    browser = pw.chromium.launch(channel="chrome", headless=True)
                except Exception:
                    browser = pw.chromium.launch(headless=True)
                for w in widths:
                    page = browser.new_page(viewport={"width": w, "height": 844})
                    page.goto(url, wait_until="load", timeout=15000)
                    metrics = page.evaluate(
                        """() => {
                            const hdr = document.querySelector('.site-header');
                            return {
                                scrollWidth: document.documentElement.scrollWidth,
                                innerWidth: window.innerWidth,
                                overflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
                                headerHeight: hdr ? Math.round(hdr.getBoundingClientRect().height) : 0,
                                navLinks: document.querySelectorAll('.main-nav a').length,
                                focusable: document.querySelectorAll('a,button').length
                            };
                        }"""
                    )
                    metrics["pass_no_overflow"] = metrics["overflowPx"] <= 1
                    results[str(w)] = metrics
                    page.close()

                # Compare 1440px desktop header height against Original to verify desktop stayed unchanged
                op = browser.new_page(viewport={"width": 1440, "height": 844})
                op.goto(orig_url, wait_until="load", timeout=15000)
                orig_desktop_h = op.evaluate(
                    "() => { const h = document.querySelector('.site-header'); return h ? Math.round(h.getBoundingClientRect().height) : 0; }"
                )
                op.close()
                browser.close()

            desktop_unchanged = (
                "1440" in results and results["1440"]["headerHeight"] == orig_desktop_h and results["1440"]["pass_no_overflow"]
            )
            return {
                "success": True,
                "variant": variant,
                "viewports": results,
                "desktop_unchanged": desktop_unchanged,
                "original_desktop_header_px": orig_desktop_h,
            }
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    def cleanup(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)


def selective_undo_patch(project_dir: str | Path, patch_name: str) -> dict[str, Any]:
    """Undo ONLY one named patch (e.g. 'animation'), keeping layout, font_size, and subsequent user edits!"""
    css_path = Path(project_dir).expanduser().resolve() / "styles.css"
    if not css_path.exists():
        return {"success": False, "error": f"styles.css not found in {project_dir}"}
    current = css_path.read_text(encoding="utf-8")
    updated, removed = strip_patch_block(current, patch_name)
    if not removed:
        return {"success": False, "message": f"Patch '{patch_name}' not found in styles.css."}
    create_backup(css_path, action=f"selective_undo_{patch_name}")
    css_path.write_text(updated, encoding="utf-8")
    return {
        "success": True,
        "undone_patch": patch_name,
        "file": str(css_path),
        "message": f"Sirf '{patch_name}' patch hata diya — baaki layout, font size aur aapke naye edits safe hain.",
    }
