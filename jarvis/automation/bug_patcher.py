"""Real-Time Code Bug Explainer & 1-Click Auto-Patch Agent (Java & Python).

Works deterministically offline (zero RAM overhead) and can also be paired with the
configured LLM brain. Always creates a backup via undo.create_backup() before patching a file.
"""

from __future__ import annotations

import difflib
import re
from pathlib import Path
from typing import Any, Optional

from jarvis.automation.undo import create_backup


def _extract_line_number(error_log: str) -> Optional[int]:
    for pat in (
        r":(\d+):\s*(?:error|warning)",
        r"line\s+(\d+)",
        r"\.java:(\d+)",
        r"\.py\", line\s+(\d+)",
    ):
        m = re.search(pat, error_log, flags=re.I)
        if m:
            return int(m.group(1))
    return None


def analyze_and_patch(
    code: str,
    error_log: str = "",
    language: str = "auto",
) -> dict[str, Any]:
    """Analyze broken code + error log, explain in Hinglish, and propose a minimal patch + diff."""
    lines = code.splitlines()
    low_err = error_log.lower()
    lang = language.lower()
    if lang == "auto":
        if any(k in code for k in ("public class", "System.out", "void main")) or ".java" in low_err:
            lang = "java"
        elif any(k in code for k in ("def ", "import ", "print(")) or ".py" in low_err:
            lang = "python"
        else:
            lang = "java" if ";" in code else "python"

    line_no = _extract_line_number(error_log)
    patched = list(lines)
    explanations: list[str] = []
    error_type = "UnknownError"
    patch_applied = False

    def _safe_idx(ln: Optional[int]) -> Optional[int]:
        if ln is None:
            return None
        idx = ln - 1
        return idx if 0 <= idx < len(patched) else None

    target_idx = _safe_idx(line_no)

    # --- JAVA Rules ---
    if lang == "java":
        if "';' expected" in low_err or "missing semicolon" in low_err:
            error_type = "SyntaxError (Missing Semicolon)"
            idx = target_idx
            if idx is None:
                for i, l in enumerate(patched):
                    s = l.strip()
                    if s and not s.endswith((";", "{", "}", "*/", "//")) and not s.startswith(("//", "/*", "*", "if", "for", "while", "else", "public class", "class")):
                        idx = i
                        line_no = i + 1
                        break
            if idx is not None and not patched[idx].rstrip().endswith(";"):
                patched[idx] = patched[idx].rstrip() + ";"
                patch_applied = True
                explanations.append(f"Line {idx + 1} ke end me semicolon `;` missing tha — add kar diya.")
        elif "arrayindexoutofboundsexception" in low_err or re.search(r"<=\s*\w+\.length\b", code):
            error_type = "ArrayIndexOutOfBoundsException"
            for i, l in enumerate(patched):
                if re.search(r"<=\s*(\w+)\.length\b", l):
                    patched[i] = re.sub(r"<=\s*(\w+)\.length\b", r"< \1.length", l)
                    patch_applied = True
                    line_no = line_no or (i + 1)
                    explanations.append(f"Line {i + 1} me `<= arr.length` array range se bahar ja raha tha — `< arr.length` fix kar diya.")
                    break
        elif "cannot find symbol" in low_err:
            error_type = "CannotFindSymbol"
            explanations.append("Java ko variable/class/method nahi mil raha. Spelling, case-sensitivity, ya missing `import` (jaise `import java.util.*;`) check karo.")
            if ("Scanner" in code or "ArrayList" in code or "HashMap" in code or "List<" in code) and "import java.util." not in code:
                patched.insert(0, "import java.util.*;")
                patch_applied = True
                explanations.append("Top par `import java.util.*;` add kar diya.")
        elif "nullpointerexception" in low_err:
            error_type = "NullPointerException"
            explanations.append("Kisi `null` object par method call ho raha hai — use se pehle `if (obj != null)` null-check lagao.")
        elif "incompatible types" in low_err:
            error_type = "IncompatibleTypes"
            explanations.append("Data type mismatch hai (e.g., `String` ko `int` me assign karna). `Integer.parseInt(...)` ya sahi variable type use karo.")

        # Proactive Java string `==` warning/fix
        for i, l in enumerate(patched):
            m_eq = re.search(r'(\b\w+)\s*==\s*("[^"]*")', l)
            if m_eq:
                patched[i] = l.replace(m_eq.group(0), f"{m_eq.group(1)}.equals({m_eq.group(2)})")
                patch_applied = True
                explanations.append(f"Line {i + 1}: Java me String compare karne ke liye `==` ki jagah `.equals()` use karna chahiye — patch kar diya.")

    # --- PYTHON Rules ---
    else:
        if "syntaxerror" in low_err or "expected ':'" in low_err or re.search(r"^\s*(def|class|if|elif|else|for|while)\b.*[^:]$", code, re.M):
            for i, l in enumerate(patched):
                s = l.strip()
                if re.match(r"^(def|class|if|elif|else|for|while)\b", s) and not s.endswith(":") and "#" not in s:
                    if target_idx is None or i == target_idx:
                        patched[i] = l.rstrip() + ":"
                        patch_applied = True
                        error_type = "SyntaxError (Missing Colon)"
                        line_no = line_no or (i + 1)
                        explanations.append(f"Line {i + 1} me Python block ke baad colon `:` missing tha — add kar diya.")
                        break
        if "missing parentheses in call to 'print'" in low_err or re.search(r"^\s*print\s+['\"]", code, re.M):
            for i, l in enumerate(patched):
                m_p = re.match(r"^(\s*)print\s+(.+)$", l)
                if m_p and not m_p.group(2).startswith("("):
                    patched[i] = f"{m_p.group(1)}print({m_p.group(2).strip()})"
                    patch_applied = True
                    error_type = "SyntaxError (Python 3 print)"
                    explanations.append(f"Line {i + 1}: Python 3 me `print(...)` parentheses zaroori hain — fix kar diya.")
        if "zerodivisionerror" in low_err:
            error_type = "ZeroDivisionError"
            explanations.append("Number `0` se divide ho raha hai — divide se pehle `if denom != 0:` check lagao.")
        if "nameerror" in low_err:
            error_type = "NameError"
            m_name = re.search(r"name '(\w+)' is not defined", error_log)
            sym = m_name.group(1) if m_name else "variable"
            explanations.append(f"`{sym}` define karne se pehle use ho raha hai — spelling ya import check karo.")
        if "modulenotfounderror" in low_err:
            error_type = "ModuleNotFoundError"
            m_mod = re.search(r"No module named '([\w.]+)'", error_log)
            mod = m_mod.group(1) if m_mod else "<package>"
            explanations.append(f"Package `{mod}` installed nahi hai — run: `pip install {mod}`.")
        if "indentationerror" in low_err:
            error_type = "IndentationError"
            explanations.append("Python indentation (spaces/tabs) mismatch hai — consistently 4 spaces use karo.")

    if not explanations:
        explanations.append(
            f"Error line {line_no or '?'} ke aas-paas logic/syntax review karo."
            + (f" Log: {error_log[:180]}" if error_log else "")
        )

    patched_code = "\n".join(patched) + ("\n" if code.endswith("\n") else "")
    diff = "".join(
        difflib.unified_diff(
            code.splitlines(keepends=True),
            patched_code.splitlines(keepends=True),
            fromfile=f"broken.{ 'java' if lang == 'java' else 'py' }",
            tofile=f"patched.{ 'java' if lang == 'java' else 'py' }",
        )
    )
    return {
        "success": True,
        "language": lang,
        "line": line_no,
        "error_type": error_type,
        "patch_applied": patch_applied,
        "explanation_hinglish": " ".join(explanations),
        "patched_code": patched_code,
        "diff": diff,
    }


def apply_patch_to_file(file_path: str | Path, patched_code: str) -> dict[str, Any]:
    """Safely overwrite a source file with backup (so Undo restores the original!)."""
    target = Path(file_path).expanduser().resolve()
    if not target.exists() or not target.is_file():
        return {"success": False, "error": f"File not found: {target}"}
    create_backup(target, action="bug_patch")
    target.write_text(patched_code, encoding="utf-8")
    return {
        "success": True,
        "file": str(target),
        "message": f"Patch applied to {target.name} (backup saved — Undo available!).",
    }
