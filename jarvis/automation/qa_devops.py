"""QA Testing, API Assertion Runner, Log Root-Cause Analyzer, Production Audit & CI/CD Generator."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Optional

import httpx

from jarvis.automation.undo import create_backup
from jarvis.security import emergency_stop, redact_secrets

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "backups"}


# ---------------------------------------------------------------------------
# 1. Automated REST / HTTP API Tester
# ---------------------------------------------------------------------------
def test_api_endpoint(
    url: str,
    method: str = "GET",
    expected_status: int = 200,
    expected_contains: str = "",
    json_body: Optional[dict[str, Any]] = None,
    headers: Optional[dict[str, str]] = None,
    timeout_sec: float = 12.0,
) -> dict[str, Any]:
    """Send an HTTP request, measure latency, verify status/body assertions, and redact secrets."""
    emergency_stop.check_or_raise()
    m = method.strip().upper()
    if m not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"}:
        return {"success": False, "error": f"Unsupported HTTP method: {method}"}
    if not url.strip().startswith(("http://", "https://")):
        return {"success": False, "error": "URL must start with http:// or https://"}

    t0 = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_sec, follow_redirects=True) as client:
            resp = client.request(m, url.strip(), json=json_body, headers=headers)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        body_text = redact_secrets(resp.text[:4000])
        status_ok = resp.status_code == int(expected_status)
        contains_ok = (not expected_contains) or (expected_contains.lower() in resp.text.lower())
        passed = status_ok and contains_ok
        return {
            "success": True,
            "passed": passed,
            "url": url.strip(),
            "method": m,
            "status_code": resp.status_code,
            "expected_status": int(expected_status),
            "status_ok": status_ok,
            "contains_ok": contains_ok,
            "elapsed_ms": elapsed_ms,
            "content_type": resp.headers.get("content-type", ""),
            "response_preview": body_text[:1200],
            "verdict": (
                f"PASS ({resp.status_code} in {elapsed_ms} ms)"
                if passed
                else f"FAIL (got {resp.status_code}, expected {expected_status}, contains_ok={contains_ok})"
            ),
        }
    except Exception as exc:
        return {"success": False, "passed": False, "error": redact_secrets(str(exc))}


# ---------------------------------------------------------------------------
# 2. Automated Project Test Runner (Python / Node / Java)
# ---------------------------------------------------------------------------
def run_project_tests(folder: str | Path, timeout_sec: int = 90) -> dict[str, Any]:
    """Auto-detect and execute unit tests in a Python, Node.js, or Java (Maven/Gradle) project."""
    emergency_stop.check_or_raise()
    root = Path(folder).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        return {"success": False, "error": f"Folder not found: {root}"}

    cmd: list[str] | None = None
    framework = "unknown"

    # Prefer project .venv python if present
    venv_py = root / ".venv" / "Scripts" / "python.exe"
    py_exe = str(venv_py) if venv_py.exists() else sys.executable

    if (root / "pytest.ini").exists() or (root / "pyproject.toml").exists() or list(root.glob("tests/test_*.py")) or list(root.glob("test_*.py")):
        # Try pytest first if installed inside chosen python
        chk = subprocess.run([py_exe, "-c", "import pytest"], capture_output=True)
        if chk.returncode == 0:
            cmd = [py_exe, "-m", "pytest", "-q"]
            framework = "pytest"
        else:
            cmd = [py_exe, "-m", "unittest", "discover", "-s", "tests" if (root / "tests").is_dir() else ".", "-v"]
            framework = "unittest"
    elif (root / "package.json").exists() and shutil.which("npm"):
        try:
            pkg = json.loads((root / "package.json").read_text(encoding="utf-8"))
            test_script = str(pkg.get("scripts", {}).get("test", ""))
            if test_script and "no test specified" not in test_script.lower():
                cmd = ["npm", "test"]
                framework = "npm test"
        except Exception:
            pass
    elif (root / "pom.xml").exists() and shutil.which("mvn"):
        cmd = ["mvn", "test"]
        framework = "maven"
    elif (root / "build.gradle").exists() and shutil.which("gradle"):
        cmd = ["gradle", "test"]
        framework = "gradle"

    if not cmd:
        return {"success": False, "error": "No supported test suite detected (Python tests / npm test / Maven / Gradle)."}

    t0 = time.perf_counter()
    try:
        proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=timeout_sec)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        combined = redact_secrets(((proc.stdout or "") + "\n" + (proc.stderr or "")).strip())
        return {
            "success": True,
            "passed": proc.returncode == 0,
            "framework": framework,
            "exit_code": proc.returncode,
            "elapsed_ms": elapsed_ms,
            "output": combined[-3500:],
            "verdict": f"{'PASS' if proc.returncode == 0 else 'FAIL'} ({framework}, {elapsed_ms} ms)",
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "passed": False, "error": f"Test run timed out after {timeout_sec}s."}
    except Exception as exc:
        return {"success": False, "passed": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# 3. Production Readiness & Release Audit
# ---------------------------------------------------------------------------
def audit_production_readiness(folder: str | Path) -> dict[str, Any]:
    """Audit any project folder for real production/release readiness blockers."""
    root = Path(folder).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        return {"success": False, "error": f"Folder not found: {root}"}

    score = 100
    blockers: list[str] = []
    warnings: list[str] = []
    passed: list[str] = []

    # 1. .gitignore check
    gi = root / ".gitignore"
    if gi.exists():
        gi_txt = gi.read_text(encoding="utf-8", errors="replace")
        passed.append(".gitignore present")
        for must_ignore in (".env",):
            if must_ignore not in gi_txt:
                score -= 15
                blockers.append(f".gitignore does not ignore `{must_ignore}` — secret leak risk!")
    else:
        score -= 15
        blockers.append("Missing `.gitignore` (secrets/.venv/node_modules accidentally push ho sakte hain).")

    # 2. Dependency manifest
    manifests = [m for m in ("requirements.txt", "pyproject.toml", "package.json", "pom.xml", "build.gradle") if (root / m).exists()]
    if manifests:
        passed.append(f"Dependency manifest found ({', '.join(manifests)})")
    else:
        score -= 15
        blockers.append("No dependency manifest (`requirements.txt` / `package.json` / `pom.xml`).")

    # 3. Docs & License
    if any((root / r).exists() for r in ("README.md", "README-HINGLISH.md", "README.txt")):
        passed.append("README documentation present")
    else:
        score -= 5
        warnings.append("Missing README documentation.")

    if (root / "LICENSE").exists():
        passed.append("LICENSE file present")
    else:
        score -= 5
        warnings.append("Missing LICENSE file.")

    # 4. Automated tests presence
    has_tests = (root / "tests").is_dir() or bool(list(root.rglob("*test*.py"))) or bool(list(root.rglob("*.test.js")))
    if has_tests:
        passed.append("Automated tests directory/files found")
    else:
        score -= 15
        warnings.append("No automated tests found (`tests/` add karo before production!).")

    # 5. Walk for DEBUG=True, oversized files (>20 MB), hardcoded secrets
    secret_hits = 0
    debug_hits: list[str] = []
    large_files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fname in filenames:
            fpath = Path(dirpath) / fname
            if fname == ".env":
                continue
            try:
                sz_mb = fpath.stat().st_size / (1024 * 1024)
                if sz_mb > 20:
                    large_files.append(f"{fname} ({sz_mb:.1f} MB)")
                if fpath.suffix.lower() in {".py", ".js", ".ts", ".java", ".json", ".yml", ".yaml"} and sz_mb < 0.5:
                    txt = fpath.read_text(encoding="utf-8", errors="replace")
                    if re.search(r"\bDEBUG\s*=\s*True\b|\"debug\"\s*:\s*true", txt):
                        debug_hits.append(str(fpath.relative_to(root)))
                    if re.search(r"(sk-[A-Za-z0-9_\-]{16,}|AIza[0-9A-Za-z_\-]{25,}|AQ\.Ab[0-9A-Za-z_\-]{20,}|AKIA[0-9A-Z]{16})", txt):
                        secret_hits += 1
            except OSError:
                continue

    if secret_hits:
        score -= 25
        blockers.append(f"Possible hardcoded API key/secret found in {secret_hits} file(s)! Immediately move to `.env`.")
    else:
        passed.append("No hardcoded API keys detected in source files")

    if debug_hits:
        score -= 10
        warnings.append(f"DEBUG mode enabled in: {', '.join(debug_hits[:5])}")

    if large_files:
        score -= 10
        warnings.append(f"Large files (>20 MB) found: {', '.join(large_files[:5])}")

    # 6. CI workflow check
    if (root / ".github" / "workflows").is_dir():
        passed.append("CI/CD workflow (`.github/workflows`) present")
    else:
        score -= 5
        warnings.append("No `.github/workflows/ci.yml` found (use CI Generator to add one!).")

    score = max(0, min(100, score))
    return {
        "success": True,
        "folder": str(root),
        "readiness_score": score,
        "ready_for_prod": score >= 80 and not blockers,
        "blockers": blockers,
        "warnings": warnings,
        "passed": passed,
    }


# ---------------------------------------------------------------------------
# 4. Log File Analyzer & Root-Cause Finder
# ---------------------------------------------------------------------------
def analyze_log_text(log_text_or_path: str) -> dict[str, Any]:
    """Parse log lines (file path or raw text), count severities, and extract top unique errors."""
    raw = log_text_or_path.strip()
    if len(raw) < 260 and "\n" not in raw:
        p = Path(raw.strip('"').strip("'")).expanduser()
        if p.exists() and p.is_file():
            raw = p.read_text(encoding="utf-8", errors="replace")[:200000]

    lines = raw.splitlines()
    counts = Counter({"CRITICAL": 0, "ERROR": 0, "WARN": 0, "INFO": 0})
    error_sigs: Counter[str] = Counter()

    for ln in lines:
        up = ln.upper()
        if "CRITICAL" in up or "FATAL" in up:
            counts["CRITICAL"] += 1
        elif "ERROR" in up or "EXCEPTION" in up or "TRACEBACK" in up:
            counts["ERROR"] += 1
        elif "WARN" in up:
            counts["WARN"] += 1
        elif "INFO" in up:
            counts["INFO"] += 1

        if any(k in up for k in ("ERROR", "CRITICAL", "FATAL", "EXCEPTION", "FAILED")):
            sig = re.sub(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}[.,\dZ]*", "<TS>", ln).strip()
            sig = redact_secrets(sig[:160])
            error_sigs[sig] += 1

    top_errors = [{"signature": s, "count": c} for s, c in error_sigs.most_common(10)]
    return {
        "success": True,
        "total_lines": len(lines),
        "severity_counts": dict(counts),
        "top_errors": top_errors,
        "verdict": (
            "HEALTHY"
            if counts["CRITICAL"] == 0 and counts["ERROR"] == 0
            else f"ISSUES_DETECTED ({counts['CRITICAL']} critical, {counts['ERROR']} error)"
        ),
    }


# ---------------------------------------------------------------------------
# 5. CI/CD GitHub Actions Workflow Generator
# ---------------------------------------------------------------------------
CI_TEMPLATES: dict[str, str] = {
    "python": """name: CI Pipeline

on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt
      - run: python -m unittest discover -s tests -v
""",
    "node": """name: Node CI Pipeline

on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: '20'
      - run: npm ci
      - run: npm test
""",
    "java": """name: Java Maven CI

on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: 'temurin'
          java-version: '17'
      - run: mvn -B test
""",
}


def generate_ci_workflow(stack: str = "python", save_to_project: Optional[str] = None) -> dict[str, Any]:
    """Generate a ready-to-use GitHub Actions CI workflow YAML (optionally saves with backup)."""
    key = stack.strip().lower()
    if key not in CI_TEMPLATES:
        return {"success": False, "error": f"Unsupported stack '{stack}'. Choose: python, node, java."}
    yaml_text = CI_TEMPLATES[key]
    saved_path = ""
    if save_to_project:
        wf_path = Path(save_to_project).expanduser().resolve() / ".github" / "workflows" / "ci.yml"
        wf_path.parent.mkdir(parents=True, exist_ok=True)
        if wf_path.exists():
            create_backup(wf_path, action="ci_yml")
        wf_path.write_text(yaml_text, encoding="utf-8")
        saved_path = str(wf_path)
    return {"success": True, "stack": key, "yaml": yaml_text, "saved_path": saved_path}
