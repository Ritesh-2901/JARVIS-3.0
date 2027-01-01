"""Universal Multi-Language Code Scanner & Full System Health Doctor.

Checks syntax, common bugs, anti-patterns, and security/secret leaks across 14+ languages
using real compilers/parsers when installed (Python AST, JSON, Node, javac, gcc/g++, HTMLParser)
plus universal static analyzers (bracket balance, secrets, SQL/shell/C risks, TODOs).
Also performs full Windows system & environment diagnostics on any PC JARVIS runs on.
"""

from __future__ import annotations

import ast
import json
import os
import platform
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import psutil

from jarvis.config import DB_PATH, ENV_PATH

EXT_TO_LANG = {
    ".py": "python",
    ".java": "java",
    ".js": "javascript",
    ".mjs": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".go": "go",
    ".rs": "rust",
    ".php": "php",
    ".rb": "ruby",
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".sql": "sql",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".sh": "bash",
    ".bash": "bash",
    ".ps1": "powershell",
    ".bat": "batch",
    ".cmd": "batch",
}

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build", "target", ".next", "backups"}

# Secret detection patterns (NEVER output actual matched secret values!)
SECRET_RULES: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"sk-[A-Za-z0-9_\-]{16,}"), "OpenAI/API Secret Key", "Key ko code se hata kar `.env` file me rakho aur old key rotate karo."),
    (re.compile(r"AIza[0-9A-Za-z_\-]{25,}"), "Google API Key", "API key hardcoded hai — `.env` me shift karo."),
    (re.compile(r"AQ\.Ab[0-9A-Za-z_\-]{20,}"), "Google AI Studio Key", "Key hardcoded hai — `.env` me shift karo aur rotate karo."),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS Access Key", "AWS key turant revoke karke environment variable me rakho."),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "Private Key Material", "Private key ko code repo me kabhi mat rakho."),
    (re.compile(r"(?i)\b(password|passwd|api_key|secret_key|access_token)\s*[:=]\s*['\"][^'\"]{6,}['\"]"), "Hardcoded Credential", "Password/token ko code ki jagah environment variable ya secure vault me rakho."),
]


def detect_language(code: str, filename: str = "") -> str:
    if filename:
        ext = Path(filename).suffix.lower()
        if ext in EXT_TO_LANG:
            return EXT_TO_LANG[ext]
    s = code.strip()
    if s.startswith(("{", "[")) and (":" in s or s.startswith("[")):
        try:
            json.loads(s)
            return "json"
        except Exception:
            if re.search(r'"\w+"\s*:', s):
                return "json"
    if re.search(r"^\s*<!DOCTYPE html|<html\b|<div\b|<head\b", s, re.I | re.M):
        return "html"
    if re.search(r"^\s*(public\s+class|class\s+\w+\s*\{|System\.out\.print)", s, re.M):
        return "java"
    if re.search(r"^\s*(#include\s*<|int\s+main\s*\()", s, re.M):
        return "cpp" if any(k in s for k in ("std::", "cout", "iostream", "vector<")) else "c"
    if re.search(r"^\s*(def\s+\w+\(|import\s+\w+|from\s+\w+\s+import)", s, re.M):
        return "python"
    if re.search(r"\b(function\s+\w+|const\s+\w+\s*=|let\s+\w+\s*=|console\.log|=>)", s):
        return "javascript"
    if re.search(r"^\s*(SELECT|INSERT|UPDATE|DELETE|CREATE\s+TABLE|DROP\s+TABLE)\b", s, re.I | re.M):
        return "sql"
    if re.search(r"^\s*package\s+main|func\s+main\s*\(", s, re.M):
        return "go"
    if re.search(r"^\s*fn\s+main\s*\(|let\s+mut\s+", s, re.M):
        return "rust"
    if re.search(r"^\s*<\?php", s, re.I):
        return "php"
    if re.search(r"^\s*[@.#]?[\w\-]+\s*\{[^}]*:[^}]*\}", s, re.M):
        return "css"
    if re.search(r"^\s*(@echo\s+off|set\s+\w+=)", s, re.I | re.M):
        return "batch"
    if re.search(r"\$[A-Za-z_]+\s*=|Write-Output|Get-ChildItem", s):
        return "powershell"
    return "generic"


def _issue(severity: str, category: str, message: str, fix: str, line: int | None = None, file: str = "") -> dict[str, Any]:
    return {
        "severity": severity,
        "category": category,
        "line": line,
        "file": file,
        "message": message,
        "fix_hinglish": fix,
    }


def _check_balanced_delimiters(code: str, filename: str) -> list[dict[str, Any]]:
    """Lightweight bracket/brace/paren checker skipping quoted strings and line comments."""
    pairs = {")": "(", "}": "{", "]": "["}
    stack: list[tuple[str, int]] = []
    issues: list[dict[str, Any]] = []
    in_str: str | None = None
    escape = False
    line = 1

    for i, ch in enumerate(code):
        if ch == "\n":
            line += 1
            if in_str == "//":
                in_str = None
            continue
        if in_str == "//":
            continue
        if in_str:
            if escape:
                escape = False
                continue
            if ch == "\\":
                escape = True
                continue
            if ch == in_str:
                in_str = None
            continue
        if ch == "/" and i + 1 < len(code) and code[i + 1] == "/":
            in_str = "//"
            continue
        if ch in ('"', "'"):
            in_str = ch
            continue
        if ch in ("(", "{", "["):
            stack.append((ch, line))
        elif ch in pairs:
            if not stack:
                issues.append(_issue("HIGH", "Syntax", f"Extra closing '{ch}' with no matching '{pairs[ch]}'", f"Line {line} par extra `{ch}` hatao ya matching opening bracket add karo.", line, filename))
                break
            top, top_line = stack.pop()
            if top != pairs[ch]:
                issues.append(_issue("HIGH", "Syntax", f"Mismatched bracket: opened '{top}' (line {top_line}), closed '{ch}' (line {line})", f"Line {top_line} aur line {line} ke brackets match karo.", line, filename))
                break

    if stack and not issues:
        ch, ln = stack[-1]
        issues.append(_issue("HIGH", "Syntax", f"Unclosed '{ch}' opened on line {ln}", f"Line {ln} par khula `{ch}` band karna bhool gaye ho.", ln, filename))
    return issues


class _SimpleHTMLChecker(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.void_tags = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
        self.stack: list[tuple[str, int]] = []
        self.issues: list[tuple[str, int, str, str]] = []
        self.has_viewport = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        line = self.getpos()[0]
        adict = dict(attrs)
        if tag == "meta" and adict.get("name") == "viewport":
            self.has_viewport = True
        if tag == "img" and not adict.get("alt"):
            self.issues.append(("LOW", line, "<img> tag missing alt attribute", "Accessibility/SEO ke liye `alt=\"description\"` add karo."))
        if any(k.startswith("on") for k in adict):
            self.issues.append(("LOW", line, f"Inline event handler on <{tag}>", "Clean code & security ke liye `addEventListener` JS file me use karo."))
        if tag not in self.void_tags:
            self.stack.append((tag, line))

    def handle_endtag(self, tag: str) -> None:
        if tag in self.void_tags:
            return
        line = self.getpos()[0]
        if not self.stack:
            self.issues.append(("MEDIUM", line, f"Extra closing </{tag}>", f"Extra `</{tag}>` hatao."))
            return
        if self.stack[-1][0] == tag:
            self.stack.pop()
        elif any(t == tag for t, _ in self.stack):
            while self.stack and self.stack[-1][0] != tag:
                unclosed, uline = self.stack.pop()
                self.issues.append(("MEDIUM", uline, f"Unclosed <{unclosed}> tag", f"`</{unclosed}>` band karna bhool gaye ho."))
            if self.stack:
                self.stack.pop()


def _check_with_external_tool(lang: str, code: str, filename: str) -> tuple[str | None, list[dict[str, Any]]]:
    """Run real compiler/syntax checker if installed on this machine."""
    issues: list[dict[str, Any]] = []
    if lang in ("javascript",) and shutil.which("node"):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
            tf.write(code)
            tpath = Path(tf.name)
        try:
            proc = subprocess.run(["node", "--check", str(tpath)], capture_output=True, text=True, timeout=8)
            if proc.returncode != 0:
                msg = (proc.stderr or proc.stdout).strip().splitlines()[:3]
                issues.append(_issue("HIGH", "Syntax (node --check)", " | ".join(msg), "Node syntax error fix karo.", None, filename))
            return "node --check", issues
        except Exception:
            pass
        finally:
            tpath.unlink(missing_ok=True)

    if lang == "java" and shutil.which("javac"):
        m_cls = re.search(r"public\s+class\s+(\w+)", code)
        cls_name = m_cls.group(1) if m_cls else "TempCheck"
        tmpd = Path(tempfile.mkdtemp(prefix="jarvis_javac_"))
        src = tmpd / f"{cls_name}.java"
        src.write_text(code, encoding="utf-8")
        try:
            proc = subprocess.run(["javac", str(src)], capture_output=True, text=True, timeout=12)
            if proc.returncode != 0:
                for ln in proc.stderr.splitlines()[:5]:
                    if "error:" in ln:
                        m_l = re.search(r":(\d+):", ln)
                        issues.append(_issue("HIGH", "Compiler (javac)", ln.strip(), "Java compiler error line check karo.", int(m_l.group(1)) if m_l else None, filename))
            return "javac", issues
        except Exception:
            pass
        finally:
            shutil.rmtree(tmpd, ignore_errors=True)

    if lang in ("c", "cpp"):
        compiler = shutil.which("g++") if lang == "cpp" else shutil.which("gcc")
        if compiler:
            suffix = ".cpp" if lang == "cpp" else ".c"
            with tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False, encoding="utf-8") as tf:
                tf.write(code)
                tpath = Path(tf.name)
            try:
                proc = subprocess.run([compiler, "-fsyntax-only", str(tpath)], capture_output=True, text=True, timeout=10)
                if proc.returncode != 0:
                    for ln in proc.stderr.splitlines()[:5]:
                        if "error:" in ln:
                            m_l = re.search(r":(\d+):", ln)
                            issues.append(_issue("HIGH", f"Compiler ({Path(compiler).name})", ln.strip(), "C/C++ compiler error fix karo.", int(m_l.group(1)) if m_l else None, filename))
                return Path(compiler).name, issues
            except Exception:
                pass
            finally:
                tpath.unlink(missing_ok=True)
    return None, issues


def scan_code(code: str, filename: str = "", language: str = "auto") -> dict[str, Any]:
    """Deeply inspect source code in any supported language for syntax, bugs, and security issues."""
    lang = detect_language(code, filename) if language == "auto" else language.lower()
    issues: list[dict[str, Any]] = []
    engine_used = "static-rules"

    # 1. Universal Secret Scan (redacts secret values!)
    for pat, label, fix in SECRET_RULES:
        for m in pat.finditer(code):
            ln = code[: m.start()].count("\n") + 1
            issues.append(_issue("CRITICAL", "Security", f"Possible {label} detected (redacted)", fix, ln, filename))

    # 2. Language-specific real parser / compiler
    if lang == "python":
        engine_used = "python-ast"
        try:
            tree = ast.parse(code)
            for node in ast.walk(tree):
                if isinstance(node, ast.ExceptHandler) and node.type is None:
                    issues.append(_issue("MEDIUM", "Bug Risk", "Bare `except:` catches system exits & hides real bugs", "`except Exception as exc:` use karo.", node.lineno, filename))
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec"):
                    issues.append(_issue("HIGH", "Security", f"Dangerous `{node.func.id}()` call detected", "`ast.literal_eval()` ya safe parser use karo.", node.lineno, filename))
                if isinstance(node, ast.FunctionDef):
                    for d in node.args.defaults:
                        if isinstance(d, (ast.List, ast.Dict, ast.Set)):
                            issues.append(_issue("MEDIUM", "Bug Risk", f"Mutable default argument in `def {node.name}()`", "Default `None` rakho aur function ke andar init karo.", node.lineno, filename))
        except SyntaxError as exc:
            issues.append(_issue("HIGH", "Syntax (Python AST)", f"{exc.msg}", f"Line {exc.lineno} ke aas-paas syntax fix karo (colon/bracket/indent).", exc.lineno, filename))
    elif lang == "json":
        engine_used = "json-parser"
        try:
            json.loads(code)
        except json.JSONDecodeError as exc:
            issues.append(_issue("HIGH", "Syntax (JSON)", exc.msg, f"Line {exc.lineno}, col {exc.colno}: trailing comma ya missing quotes check karo.", exc.lineno, filename))
    elif lang == "html":
        engine_used = "html-parser"
        checker = _SimpleHTMLChecker()
        try:
            checker.feed(code)
            for sev, ln, msg, fix in checker.issues:
                issues.append(_issue(sev, "HTML", msg, fix, ln, filename))
            if "<html" in code.lower() and not checker.has_viewport:
                issues.append(_issue("MEDIUM", "Responsive", "Missing `<meta name='viewport'>` tag", "Mobile layout ke liye `<meta name='viewport' content='width=device-width, initial-scale=1.0'>` add karo.", 1, filename))
        except Exception:
            pass
    else:
        ext_engine, ext_issues = _check_with_external_tool(lang, code, filename)
        if ext_engine:
            engine_used = ext_engine
            issues.extend(ext_issues)
        if lang not in ("yaml", "batch", "css") and not ext_engine:
            issues.extend(_check_balanced_delimiters(code, filename))

    # 3. Line-level smart bug & security rules per language
    for idx, line in enumerate(code.splitlines(), start=1):
        s = line.strip()
        if re.search(r"\b(TODO|FIXME|HACK|BUG)\b", s):
            issues.append(_issue("INFO", "Note", s[:90], "Pending marker resolve karo.", idx, filename))
        if lang == "java":
            if re.search(r'\b\w+\s*==\s*"[^"]*"', line):
                issues.append(_issue("MEDIUM", "Bug Risk", "String compared with `==` instead of `.equals()`", 'Java me `.equals("...")` use karo.', idx, filename))
            if re.search(r"<=\s*\w+\.length\b", line):
                issues.append(_issue("HIGH", "Bug Risk", "`<= arr.length` can cause ArrayIndexOutOfBoundsException", "`< arr.length` use karo.", idx, filename))
            if re.search(r"catch\s*\([^)]*\)\s*\{\s*\}", line):
                issues.append(_issue("MEDIUM", "Bug Risk", "Empty `catch {}` block hides errors", "Error log ya handle zaroor karo.", idx, filename))
        elif lang in ("javascript", "typescript"):
            if re.search(r"\beval\s*\(", line):
                issues.append(_issue("HIGH", "Security", "Unsafe `eval()` call", "JSON.parse ya safe logic use karo.", idx, filename))
            if re.search(r"\.innerHTML\s*=", line):
                issues.append(_issue("MEDIUM", "Security (XSS)", "Direct `.innerHTML =` may allow XSS", "`textContent` ya sanitized HTML use karo.", idx, filename))
            if re.search(r"(?<![=!])==(?!=)", line):
                issues.append(_issue("LOW", "Best Practice", "Loose equality `==` used", "Strict equality `===` use karo.", idx, filename))
        elif lang in ("c", "cpp"):
            for fn, reason in (("gets(", "Buffer overflow risk! `fgets()` use karo."), ("strcpy(", "`strncpy()` use karo (buffer overflow risk)."), ("system(", "Command injection risk — avoid untrusted `system()`.")):
                if fn in line:
                    issues.append(_issue("HIGH", "Security", f"Unsafe C function `{fn[:-1]}()`", reason, idx, filename))
        elif lang == "sql":
            if re.search(r"(?i)\b(DELETE\s+FROM|UPDATE)\b", line) and "where" not in line.lower():
                issues.append(_issue("HIGH", "SQL Risk", "`DELETE`/`UPDATE` without `WHERE` modifies entire table!", "Hamesha `WHERE` condition verify karo.", idx, filename))
            if re.search(r"(?i)\bDROP\s+TABLE\b", line):
                issues.append(_issue("HIGH", "SQL Risk", "`DROP TABLE` permanently deletes data", "Backup verify karke hi run karo.", idx, filename))
        elif lang in ("bash", "powershell"):
            if re.search(r"(?i)(rm\s+-rf|remove-item.*-recurse|invoke-expression|\biex\b|curl.*\|\s*sh)", line):
                issues.append(_issue("HIGH", "Security", "Potentially destructive or remote-exec shell command", "Command carefully review karke hi chalao.", idx, filename))

    sev_counts = Counter(i["severity"] for i in issues)
    return {
        "success": True,
        "language": lang,
        "filename": filename,
        "engine": engine_used,
        "lines": len(code.splitlines()),
        "issue_count": len(issues),
        "severity_counts": dict(sev_counts),
        "issues": issues[:80],
        "status": "CLEAN" if not issues else ("CRITICAL" if sev_counts.get("CRITICAL") else ("ISSUES_FOUND" if sev_counts.get("HIGH") else "WARNINGS")),
    }


def scan_project_folder(folder: str | Path, max_files: int = 200) -> dict[str, Any]:
    """Scan all source files in a project folder and summarize bugs & security alerts."""
    root = Path(folder).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        return {"success": False, "error": f"Folder not found: {root}"}

    files_scanned = 0
    langs = Counter()
    sev_totals = Counter()
    all_issues: list[dict[str, Any]] = []
    file_summary: list[dict[str, Any]] = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fname in filenames:
            if files_scanned >= max_files:
                break
            fpath = Path(dirpath) / fname
            if fpath.suffix.lower() not in EXT_TO_LANG:
                continue
            try:
                if fpath.stat().st_size > 400_000:
                    continue
                content = fpath.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            res = scan_code(content, filename=str(fpath.relative_to(root)))
            files_scanned += 1
            langs[res["language"]] += 1
            sev_totals.update(res["severity_counts"])
            if res["issues"]:
                file_summary.append({"file": str(fpath.relative_to(root)), "language": res["language"], "issues": res["issue_count"]})
                all_issues.extend(res["issues"][:15])

    file_summary.sort(key=lambda x: x["issues"], reverse=True)
    return {
        "success": True,
        "folder": str(root),
        "files_scanned": files_scanned,
        "languages": dict(langs),
        "total_issues": sum(sev_totals.values()),
        "severity_counts": dict(sev_totals),
        "top_buggy_files": file_summary[:10],
        "issues": all_issues[:60],
    }


def scan_system_health() -> dict[str, Any]:
    """Full diagnostic scan of ANY Windows system JARVIS runs on."""
    vm = psutil.virtual_memory()
    cpu_pct = psutil.cpu_percent(interval=0.5)
    disk = psutil.disk_usage("C:\\") if platform.system() == "Windows" else psutil.disk_usage("/")
    free_gb = round(disk.free / (1024 ** 3), 1)
    total_ram_gb = round(vm.total / (1024 ** 3), 1)
    free_ram_gb = round(vm.available / (1024 ** 3), 1)

    problems: list[dict[str, str]] = []
    score = 100

    if vm.percent >= 88:
        score -= 25
        problems.append({"severity": "HIGH", "issue": f"RAM bahut high hai ({vm.percent}%, sirf {free_ram_gb} GB free)", "fix": "Unused Chrome tabs ya heavy background apps band karo."})
    elif vm.percent >= 75:
        score -= 10
        problems.append({"severity": "MEDIUM", "issue": f"RAM moderate-high hai ({vm.percent}%)", "fix": "Heavy apps band rakhne se speed badhegi."})

    if cpu_pct >= 85:
        score -= 20
        problems.append({"severity": "HIGH", "issue": f"CPU usage high hai ({cpu_pct}%)", "fix": "Top processes check karo aur unnecessary app close karo."})

    if free_gb < 10:
        score -= 25
        problems.append({"severity": "HIGH", "issue": f"C: drive space kam hai ({free_gb} GB free)", "fix": "Temp files / Downloads clean karo."})

    # Top 5 RAM hogs
    procs: list[dict[str, Any]] = []
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            mb = (p.info["memory_info"].rss if p.info["memory_info"] else 0) / (1024 ** 2)
            procs.append({"name": p.info["name"] or "?", "ram_mb": round(mb, 1)})
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    procs.sort(key=lambda x: x["ram_mb"], reverse=True)
    top_hogs = procs[:6]

    # Battery
    bat = psutil.sensors_battery()
    battery_info = {"present": False}
    if bat:
        battery_info = {"present": True, "percent": round(bat.percent), "plugged": bool(bat.power_plugged)}
        if bat.percent < 20 and not bat.power_plugged:
            score -= 10
            problems.append({"severity": "MEDIUM", "issue": f"Battery low ({round(bat.percent)}%)", "fix": "Charger lagao."})

    # Network & localhost port check
    internet_ok = False
    try:
        socket.create_connection(("1.1.1.1", 53), timeout=2.0).close()
        internet_ok = True
    except OSError:
        score -= 10
        problems.append({"severity": "MEDIUM", "issue": "Internet unreachable", "fix": "Wi-Fi/Ethernet check karo (Local Mode phir bhi chalega)."})

    # Developer runtimes present on this PC
    runtimes = {
        tool: bool(shutil.which(tool))
        for tool in ("python", "pip", "node", "npm", "git", "java", "javac", "gcc", "g++", "code", "ollama", "tesseract")
    }

    # SQLite DB integrity check
    db_ok = True
    db_msg = "OK"
    if DB_PATH.exists():
        try:
            with sqlite3.connect(str(DB_PATH), timeout=5.0) as conn:
                res = conn.execute("PRAGMA integrity_check;").fetchone()
                db_msg = res[0] if res else "unknown"
                db_ok = db_msg.lower() == "ok"
        except Exception as exc:
            db_ok = False
            db_msg = str(exc)
        if not db_ok:
            score -= 20
            problems.append({"severity": "HIGH", "issue": f"SQLite DB error: {db_msg}", "fix": "data/jarvis.db ka backup lekar check karo."})

    # .env check
    env_present = ENV_PATH.exists()
    if not env_present:
        problems.append({"severity": "INFO", "issue": ".env API key file nahi mili", "fix": "Cloud AI ke liye Settings me FREE Gemini/Groq key add kar sakte ho."})

    score = max(0, min(100, score))
    return {
        "success": True,
        "health_score": score,
        "os": f"{platform.system()} {platform.release()}",
        "python": sys.version.split()[0],
        "cpu_percent": cpu_pct,
        "ram_percent": vm.percent,
        "ram_total_gb": total_ram_gb,
        "ram_free_gb": free_ram_gb,
        "disk_free_gb": free_gb,
        "battery": battery_info,
        "internet_online": internet_ok,
        "env_configured": env_present,
        "db_integrity": db_msg,
        "top_ram_apps": top_hogs,
        "runtimes": runtimes,
        "problems": problems,
    }
