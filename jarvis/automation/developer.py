"""Developer Assistant: VS Code, project scaffolding, terminal, code execution, and Git."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Optional

from jarvis.config import settings
from jarvis.security import assess_command_risk, confirmation_manager, emergency_stop, redact_secrets

MAX_OUTPUT_CHARS = 12000


def open_in_vscode(path: Optional[str] = None) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    target = str(Path(path).expanduser().resolve()) if path else ""
    code_bin = shutil.which("code") or shutil.which("code.cmd")
    try:
        if code_bin:
            args = [code_bin, target] if target else [code_bin]
            subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"success": True, "path": target, "message": f"Opened {'VS Code' if not target else target + ' in VS Code'}."}
        # Fallback to direct executable
        exe = Path.home() / "AppData/Local/Programs/Microsoft VS Code/Code.exe"
        if exe.exists():
            args = [str(exe), target] if target else [str(exe)]
            subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"success": True, "path": target, "message": f"Opened {target or 'VS Code'} in VS Code."}
        return {"success": False, "error": "Visual Studio Code ('code') was not found on this machine."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def create_project(
    name: str,
    template: str = "python",
    parent_dir: Optional[str] = None,
    open_vscode: bool = False,
) -> dict[str, Any]:
    """Create a real project directory with working starter files."""
    emergency_stop.check_or_raise()
    base = Path(parent_dir).expanduser().resolve() if parent_dir else Path(settings.default_projects_dir).expanduser().resolve()
    project_dir = base / name.strip()
    try:
        project_dir.mkdir(parents=True, exist_ok=True)
        tpl = template.strip().lower()
        created_files: list[str] = []

        if tpl in {"python", "py"}:
            (project_dir / "main.py").write_text(
                'def main():\n    print("Hello from ' + name + '!")\n\n\nif __name__ == "__main__":\n    main()\n',
                encoding="utf-8",
            )
            (project_dir / "requirements.txt").write_text("", encoding="utf-8")
            (project_dir / "README.md").write_text(f"# {name}\n\nPython project created by JARVIS 3.0.\n", encoding="utf-8")
            created_files = ["main.py", "requirements.txt", "README.md"]
        elif tpl in {"fastapi", "api"}:
            (project_dir / "app.py").write_text(
                'from fastapi import FastAPI\n\napp = FastAPI(title="' + name + '")\n\n\n@app.get("/")\ndef read_root():\n    return {"status": "online", "project": "' + name + '"}\n',
                encoding="utf-8",
            )
            (project_dir / "requirements.txt").write_text("fastapi\nuvicorn[standard]\n", encoding="utf-8")
            (project_dir / "README.md").write_text(f"# {name}\n\nRun with: `uvicorn app:app --reload`\n", encoding="utf-8")
            created_files = ["app.py", "requirements.txt", "README.md"]
        elif tpl in {"web", "html", "website"}:
            (project_dir / "index.html").write_text(
                f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{name}</title>
  <link rel="stylesheet" href="styles.css" />
</head>
<body>
  <main class="card">
    <h1>{name}</h1>
    <p>Created by JARVIS 3.0.</p>
    <button id="btn">Click Me</button>
  </main>
  <script src="script.js"></script>
</body>
</html>
""",
                encoding="utf-8",
            )
            (project_dir / "styles.css").write_text(
                "body{font-family:system-ui,sans-serif;background:#071121;color:#d8f3ff;display:grid;place-items:center;min-height:100vh;margin:0;}"
                ".card{padding:2rem 3rem;border:1px solid #00d4ff55;border-radius:16px;background:#0b1a30;text-align:center;}"
                "button{padding:.6rem 1.4rem;background:#00d4ff;border:none;border-radius:8px;font-weight:700;cursor:pointer;}\n",
                encoding="utf-8",
            )
            (project_dir / "script.js").write_text(
                'document.getElementById("btn").addEventListener("click", () => alert("Hello from JARVIS 3.0!"));\n',
                encoding="utf-8",
            )
            created_files = ["index.html", "styles.css", "script.js"]
        elif tpl in {"node", "js", "javascript"}:
            (project_dir / "index.js").write_text(f'console.log("Hello from {name}!");\n', encoding="utf-8")
            (project_dir / "package.json").write_text(
                f'{{\n  "name": "{name.lower().replace(" ", "-")}",\n  "version": "1.0.0",\n  "main": "index.js",\n  "scripts": {{ "start": "node index.js" }}\n}}\n',
                encoding="utf-8",
            )
            created_files = ["index.js", "package.json"]
        else:
            (project_dir / "README.md").write_text(f"# {name}\n\nProject created by JARVIS 3.0.\n", encoding="utf-8")
            created_files = ["README.md"]

        if open_vscode:
            open_in_vscode(str(project_dir))

        return {
            "success": True,
            "path": str(project_dir),
            "template": tpl,
            "files": created_files,
            "message": f"Created {tpl} project '{name}' at {project_dir}.",
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def run_terminal_command(
    command: str,
    cwd: Optional[str] = None,
    timeout_sec: Optional[int] = None,
    confirmed: bool = False,
) -> dict[str, Any]:
    """Run a shell command with dangerous-command detection and confirmation."""
    emergency_stop.check_or_raise()
    cmd = command.strip()
    if not cmd:
        return {"success": False, "error": "Command cannot be empty."}

    risk, reason = assess_command_risk(cmd)
    if risk == "high" and not confirmed:
        approved, decision_msg = confirmation_manager.request(
            action="run_terminal_command",
            description=f"Potentially dangerous command detected ({reason}):\n\n{cmd}",
            risk_level="high",
            details={"command": cmd, "cwd": cwd or str(Path.cwd()), "reason": reason},
        )
        if not approved:
            return {"success": False, "cancelled": True, "message": f"Command blocked: {decision_msg}"}

    work_dir = str(Path(cwd).expanduser().resolve()) if cwd else None
    timeout = timeout_sec or settings.command_timeout_sec
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            cwd=work_dir,
            capture_output=True,
            text=True,
            timeout=max(1, min(timeout, 300)),
            encoding="utf-8",
            errors="replace",
        )
        stdout = redact_secrets(proc.stdout or "")
        stderr = redact_secrets(proc.stderr or "")
        return {
            "success": proc.returncode == 0,
            "returncode": proc.returncode,
            "stdout": stdout[:MAX_OUTPUT_CHARS],
            "stderr": stderr[:MAX_OUTPUT_CHARS],
            "truncated": len(stdout) > MAX_OUTPUT_CHARS or len(stderr) > MAX_OUTPUT_CHARS,
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"Command timed out after {timeout} seconds."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def execute_code(language: str, code: str, timeout_sec: int = 20) -> dict[str, Any]:
    """Execute Python or JavaScript code in a temporary file and return stdout/stderr."""
    emergency_stop.check_or_raise()
    lang = language.strip().lower()
    suffix = ".py" if lang in {"python", "py"} else ".js" if lang in {"javascript", "js", "node"} else None
    if suffix is None:
        return {"success": False, "error": f"Unsupported language '{language}'. Supported: python, javascript."}

    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False, encoding="utf-8") as tmp:
            tmp.write(code)
            tmp_path = Path(tmp.name)

        if suffix == ".py":
            runner = [sys.executable, str(tmp_path)]
        else:
            node = shutil.which("node")
            if not node:
                return {"success": False, "error": "Node.js is not installed or not in PATH."}
            runner = [node, str(tmp_path)]

        proc = subprocess.run(
            runner,
            capture_output=True,
            text=True,
            timeout=max(1, min(timeout_sec, 60)),
            encoding="utf-8",
            errors="replace",
        )
        return {
            "success": proc.returncode == 0,
            "language": lang,
            "returncode": proc.returncode,
            "stdout": redact_secrets(proc.stdout or "")[:MAX_OUTPUT_CHARS],
            "stderr": redact_secrets(proc.stderr or "")[:MAX_OUTPUT_CHARS],
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"Code execution timed out after {timeout_sec}s."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}
    finally:
        if tmp_path and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def git_command(args: str, repo_path: Optional[str] = None, confirmed: bool = False) -> dict[str, Any]:
    """Execute Git commands inside a repository directory with safety guards."""
    emergency_stop.check_or_raise()
    git_bin = shutil.which("git")
    if not git_bin:
        return {"success": False, "error": "Git is not installed or not in PATH."}

    full_cmd = f"git {args.strip()}"
    risk, reason = assess_command_risk(full_cmd)
    if risk == "high" and not confirmed:
        approved, msg = confirmation_manager.request(
            action="git_command",
            description=f"Destructive Git command ({reason}):\n{full_cmd}",
            risk_level="high",
            details={"command": full_cmd, "repo": repo_path or str(Path.cwd())},
        )
        if not approved:
            return {"success": False, "cancelled": True, "message": f"Git command cancelled: {msg}"}

    work_dir = str(Path(repo_path).expanduser().resolve()) if repo_path else str(Path.cwd())
    try:
        proc = subprocess.run(
            f'"{git_bin}" {args}',
            cwd=work_dir,
            shell=True,
            capture_output=True,
            text=True,
            timeout=60,
            encoding="utf-8",
            errors="replace",
        )
        return {
            "success": proc.returncode == 0,
            "returncode": proc.returncode,
            "stdout": redact_secrets(proc.stdout or "")[:MAX_OUTPUT_CHARS],
            "stderr": redact_secrets(proc.stderr or "")[:MAX_OUTPUT_CHARS],
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Git command timed out."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}
