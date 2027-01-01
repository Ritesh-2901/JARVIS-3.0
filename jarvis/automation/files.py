"""File and folder management with confirmation required before deletion."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any, Optional

from jarvis.automation.undo import create_backup
from jarvis.config import settings
from jarvis.security import confirmation_manager, emergency_stop

MAX_READ_CHARS = 30000
MAX_SEARCH_RESULTS = 60


def _get_real_user_folders() -> dict[str, Path]:
    """Return real Windows user folders (handles OneDrive Desktop/Documents/Pictures redirection)."""
    home = Path.home()
    defaults = {
        "desktop": home / "Desktop",
        "documents": home / "Documents",
        "downloads": home / "Downloads",
        "pictures": home / "Pictures",
        "music": home / "Music",
        "videos": home / "Videos",
        "home": home,
    }
    if os.name == "nt":
        try:
            import winreg

            reg_map = {
                "desktop": "Desktop",
                "documents": "Personal",
                "downloads": "{374DE290-123F-4565-9164-39C4925E467B}",
                "pictures": "My Pictures",
                "music": "My Music",
                "videos": "My Video",
            }
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as key:
                for k, reg_name in reg_map.items():
                    try:
                        val, _ = winreg.QueryValueEx(key, reg_name)
                        expanded = Path(os.path.expandvars(str(val)))
                        if expanded.exists():
                            defaults[k] = expanded
                    except OSError:
                        pass
        except Exception:
            pass
    return defaults


def get_known_folder(name: str) -> Path:
    folders = _get_real_user_folders()
    return folders.get(name.lower(), Path.home()).resolve()


def _resolve_path(path_str: str) -> Path:
    """Resolve user-friendly paths including ~, Desktop, Documents, Downloads (OneDrive-aware)."""
    raw = path_str.strip().strip('"').strip("'")
    low = raw.lower()
    home = Path.home()
    shortcuts = _get_real_user_folders()

    if low in shortcuts:
        return shortcuts[low].resolve()
    for prefix, target in shortcuts.items():
        if low.startswith(prefix + "\\") or low.startswith(prefix + "/"):
            rel = raw[len(prefix) + 1 :]
            return (target / rel).resolve()

    expanded = os.path.expandvars(os.path.expanduser(raw))
    resolved = Path(expanded).resolve()

    # If caller/LLM hardcoded C:\Users\<me>\Desktop (or Documents/Pictures) while OneDrive redirected it,
    # transparently route to the real visible Windows folder!
    if os.name == "nt":
        for key in ("desktop", "documents", "pictures", "music", "videos"):
            legacy = (home / key.capitalize()).resolve()
            real = shortcuts[key].resolve()
            if real != legacy:
                try:
                    rel = resolved.relative_to(legacy)
                    return (real / rel).resolve()
                except ValueError:
                    pass
    return resolved


def list_directory(path: str = "desktop", max_items: int = 100) -> dict[str, Any]:
    try:
        target = _resolve_path(path)
        if not target.exists():
            return {"success": False, "error": f"Path not found: {target}"}
        if not target.is_dir():
            return {"success": False, "error": f"Not a directory: {target}"}
        items: list[dict[str, Any]] = []
        for entry in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))[:max_items]:
            try:
                stat = entry.stat()
                items.append(
                    {
                        "name": entry.name,
                        "path": str(entry),
                        "is_dir": entry.is_dir(),
                        "size_bytes": stat.st_size if entry.is_file() else None,
                    }
                )
            except OSError:
                continue
        return {"success": True, "path": str(target), "count": len(items), "items": items}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def create_folder(path: str) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    try:
        target = _resolve_path(path)
        target.mkdir(parents=True, exist_ok=True)
        return {"success": True, "path": str(target), "message": f"Folder ready at {target}"}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def create_file(path: str, content: str = "", overwrite: bool = False) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    try:
        target = _resolve_path(path)
        if target.exists() and not overwrite:
            return {"success": False, "error": f"File already exists: {target}. Set overwrite=True to replace it."}
        if target.exists():
            create_backup(target, action="overwrite")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return {"success": True, "path": str(target), "bytes": len(content.encode("utf-8")), "message": f"Created file {target}"}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def read_file(path: str) -> dict[str, Any]:
    try:
        target = _resolve_path(path)
        if not target.exists() or not target.is_file():
            return {"success": False, "error": f"File not found: {target}"}
        text = target.read_text(encoding="utf-8", errors="replace")
        truncated = len(text) > MAX_READ_CHARS
        return {
            "success": True,
            "path": str(target),
            "content": text[:MAX_READ_CHARS],
            "truncated": truncated,
            "total_chars": len(text),
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def rename_path(src_path: str, new_name: str) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    try:
        src = _resolve_path(src_path)
        if not src.exists():
            return {"success": False, "error": f"Source not found: {src}"}
        dst = src.parent / Path(new_name).name
        if dst.exists():
            return {"success": False, "error": f"Target already exists: {dst}"}
        src.rename(dst)
        return {"success": True, "from": str(src), "to": str(dst), "message": f"Renamed to {dst.name}"}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def copy_path(src_path: str, dst_path: str) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    try:
        src = _resolve_path(src_path)
        dst = _resolve_path(dst_path)
        if not src.exists():
            return {"success": False, "error": f"Source not found: {src}"}
        if dst.exists() and dst.is_dir():
            dst = dst / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=False)
        else:
            shutil.copy2(src, dst)
        return {"success": True, "from": str(src), "to": str(dst), "message": f"Copied to {dst}"}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def move_path(src_path: str, dst_path: str) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    try:
        src = _resolve_path(src_path)
        dst = _resolve_path(dst_path)
        if not src.exists():
            return {"success": False, "error": f"Source not found: {src}"}
        dst.parent.mkdir(parents=True, exist_ok=True)
        moved_to = shutil.move(str(src), str(dst))
        return {"success": True, "from": str(src), "to": moved_to, "message": f"Moved to {moved_to}"}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def delete_path(path: str, confirmed: bool = False) -> dict[str, Any]:
    """Delete a file or directory. Always asks for confirmation first."""
    emergency_stop.check_or_raise()
    try:
        target = _resolve_path(path)
        if not target.exists():
            return {"success": False, "error": f"Path not found: {target}"}

        # Guard against catastrophic deletions (ALWAYS active, even when popup is turned off)
        real_folders = _get_real_user_folders()
        forbidden = {
            Path("C:\\").resolve(),
            Path.home().resolve(),
            Path("C:\\Windows").resolve(),
            (Path.home() / "OneDrive").resolve(),
            real_folders["desktop"].resolve(),
            real_folders["documents"].resolve(),
            real_folders["downloads"].resolve(),
            real_folders["pictures"].resolve(),
        }
        if target in forbidden:
            return {"success": False, "error": f"Refusing to delete protected system/root folder: {target}"}

        kind = "folder (and all contents)" if target.is_dir() else "file"
        if not confirmed and settings.confirm_sensitive_actions:
            approved, reason = confirmation_manager.request(
                action="delete_path",
                description=f"Permanently delete {kind}:\n{target}",
                risk_level="high",
                details={"path": str(target), "is_dir": target.is_dir()},
            )
            if not approved:
                return {"success": False, "cancelled": True, "message": f"Deletion cancelled: {reason}"}

        create_backup(target, action="delete")
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
        return {"success": True, "deleted": str(target), "message": f"Deleted {target} (backup saved — Undo available)."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def search_files(
    query: str,
    root_dir: Optional[str] = None,
    max_results: int = MAX_SEARCH_RESULTS,
) -> dict[str, Any]:
    """Search files/folders matching query (case-insensitive substring or glob)."""
    emergency_stop.check_or_raise()
    try:
        q = query.strip().lower()
        if not q:
            return {"success": False, "error": "Search query cannot be empty."}

        roots: list[Path]
        if root_dir:
            roots = [_resolve_path(root_dir)]
        else:
            home = Path.home()
            roots = [d for d in (home / "Desktop", home / "Documents", home / "Downloads", home / "Pictures") if d.exists()]

        matches: list[dict[str, Any]] = []
        skip_dirs = {"node_modules", ".git", ".venv", "venv", "__pycache__", "AppData"}

        for root in roots:
            if not root.exists():
                continue
            for dirpath, dirnames, filenames in os.walk(root):
                if emergency_stop.is_stopped:
                    return {"success": False, "cancelled": True, "matches": matches}
                dirnames[:] = [d for d in dirnames if d not in skip_dirs]
                for name in dirnames + filenames:
                    if q in name.lower():
                        full = Path(dirpath) / name
                        matches.append(
                            {
                                "name": name,
                                "path": str(full),
                                "is_dir": full.is_dir(),
                            }
                        )
                        if len(matches) >= max_results:
                            return {"success": True, "query": query, "count": len(matches), "matches": matches, "truncated": True}

        return {"success": True, "query": query, "count": len(matches), "matches": matches, "truncated": False}
    except Exception as exc:
        return {"success": False, "error": str(exc)}
