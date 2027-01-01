"""Computer control: app launch/close, PyAutoGUI mouse/keyboard, and screenshots."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import psutil

from jarvis.config import SCREENSHOTS_DIR
from jarvis.security import emergency_stop

try:
    import pyautogui

    pyautogui.FAILSAFE = True  # Move mouse to top-left corner to abort immediately
    pyautogui.PAUSE = 0.08
    HAS_PYAUTOGUI = True
except Exception:
    pyautogui = None
    HAS_PYAUTOGUI = False


# Friendly application catalog mapped to Windows executables / launch targets
APP_CATALOG: dict[str, dict[str, Any]] = {
    "chrome": {
        "paths": [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ],
        "process": ["chrome.exe"],
        "cmd": "chrome",
    },
    "edge": {
        "paths": [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ],
        "process": ["msedge.exe"],
        "cmd": "msedge",
    },
    "vscode": {
        "paths": [
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"),
            r"C:\Program Files\Microsoft VS Code\Code.exe",
        ],
        "process": ["Code.exe"],
        "cmd": "code",
    },
    "notepad": {"paths": [], "process": ["notepad.exe"], "cmd": "notepad.exe"},
    "calculator": {"paths": [], "process": ["CalculatorApp.exe", "calc.exe"], "cmd": "calc.exe"},
    "explorer": {"paths": [], "process": ["explorer.exe"], "cmd": "explorer.exe"},
    "paint": {"paths": [], "process": ["mspaint.exe"], "cmd": "mspaint.exe"},
    "cmd": {"paths": [], "process": ["cmd.exe"], "cmd": "cmd.exe"},
    "powershell": {"paths": [], "process": ["powershell.exe"], "cmd": "powershell.exe"},
    "terminal": {"paths": [], "process": ["WindowsTerminal.exe"], "cmd": "wt.exe"},
    "task manager": {"paths": [], "process": ["Taskmgr.exe"], "cmd": "taskmgr.exe"},
    "settings": {"paths": [], "process": ["SystemSettings.exe"], "cmd": "ms-settings:"},
    "word": {"paths": [], "process": ["WINWORD.EXE"], "cmd": "winword"},
    "excel": {"paths": [], "process": ["EXCEL.EXE"], "cmd": "excel"},
    "powerpoint": {"paths": [], "process": ["POWERPNT.EXE"], "cmd": "powerpnt"},
    "spotify": {"paths": [os.path.expandvars(r"%APPDATA%\Spotify\Spotify.exe")], "process": ["Spotify.exe"], "cmd": "spotify:"},
    "discord": {"paths": [os.path.expandvars(r"%LOCALAPPDATA%\Discord\Update.exe")], "process": ["Discord.exe"], "cmd": "discord:"},
    "eclipse": {
        "paths": [
            os.path.expandvars(r"%USERPROFILE%\eclipse\java-2024-12\eclipse\eclipse.exe"),
            os.path.expandvars(r"%USERPROFILE%\eclipse\java-2024-09\eclipse\eclipse.exe"),
            r"C:\eclipse\eclipse.exe",
            r"C:\Program Files\Eclipse\eclipse.exe",
        ],
        "process": ["eclipse.exe"],
        "cmd": "eclipse",
    },
    "antigravity": {
        "paths": [
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Antigravity\Antigravity.exe"),
            os.path.expandvars(r"%LOCALAPPDATA%\Antigravity\Antigravity.exe"),
            r"C:\Program Files\Antigravity\Antigravity.exe",
        ],
        "process": ["Antigravity.exe"],
        "cmd": "antigravity",
    },
}

APP_ALIASES: dict[str, str] = {
    "google chrome": "chrome",
    "browser": "chrome",
    "microsoft edge": "edge",
    "vs code": "vscode",
    "visual studio code": "vscode",
    "code": "vscode",
    "note pad": "notepad",
    "calc": "calculator",
    "file explorer": "explorer",
    "files": "explorer",
    "my computer": "explorer",
    "this pc": "explorer",
    "command prompt": "cmd",
    "windows terminal": "terminal",
    "taskmgr": "task manager",
    "ms word": "word",
    "ms excel": "excel",
    "ppt": "powerpoint",
    "eclipse ide": "eclipse",
    "anti gravity": "antigravity",
    "agy": "antigravity",
}


def _normalize_app(name: str) -> str:
    low = name.strip().lower()
    return APP_ALIASES.get(low, low)


def _send_media_vk(vk_code: int) -> None:
    import ctypes

    keyeventf_extendedkey = 0x0001
    keyeventf_keyup = 0x0002
    ctypes.windll.user32.keybd_event(vk_code, 0, keyeventf_extendedkey, 0)
    ctypes.windll.user32.keybd_event(vk_code, 0, keyeventf_extendedkey | keyeventf_keyup, 0)


def media_control(action: str) -> dict[str, Any]:
    """Control media playback (play_pause, next, prev, stop) via Windows virtual media keys."""
    emergency_stop.check_or_raise()
    act = action.strip().lower().replace("-", "_").replace(" ", "_")
    vk_map = {
        "play": 0xB3,
        "pause": 0xB3,
        "play_pause": 0xB3,
        "toggle": 0xB3,
        "next": 0xB0,
        "next_track": 0xB0,
        "prev": 0xB1,
        "previous": 0xB1,
        "prev_track": 0xB1,
        "stop": 0xB2,
    }
    vk = vk_map.get(act)
    if vk is None:
        return {"success": False, "error": f"Unknown media action '{action}'. Use play_pause, next, prev, or stop."}
    try:
        _send_media_vk(vk)
        return {"success": True, "action": act, "message": f"Media {act.replace('_', ' ')} triggered."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def open_app(app_name: str, argument: Optional[str] = None) -> dict[str, Any]:
    """Open any installed Windows application by name or path."""
    emergency_stop.check_or_raise()
    key = _normalize_app(app_name)
    entry = APP_CATALOG.get(key)

    try:
        if entry:
            # 1. Try known absolute paths
            for p in entry["paths"]:
                if p and Path(p).exists():
                    args = [p, argument] if argument else [p]
                    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return {"success": True, "app": app_name, "message": f"Opened {app_name}."}

            # 2. URI protocol (ms-settings:, spotify:, discord:)
            cmd = entry["cmd"]
            if cmd.endswith(":"):
                os.startfile(cmd)
                return {"success": True, "app": app_name, "message": f"Opened {app_name}."}

            # 3. Executable on PATH
            found = shutil.which(cmd)
            if found:
                args = [found, argument] if argument else [found]
                subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return {"success": True, "app": app_name, "message": f"Opened {app_name}."}

            # 4. Windows shell `start` fallback
            subprocess.Popen(
                f'start "" "{cmd}"' + (f' "{argument}"' if argument else ""),
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return {"success": True, "app": app_name, "message": f"Launched {app_name}."}

        # Dynamic fallback: direct path or PATH lookup or Windows `start`
        raw = app_name.strip().strip('"')
        if Path(raw).exists():
            os.startfile(raw)
            return {"success": True, "app": app_name, "message": f"Opened {raw}."}
        found = shutil.which(raw)
        if found:
            subprocess.Popen([found] + ([argument] if argument else []))
            return {"success": True, "app": app_name, "message": f"Opened {app_name}."}
        subprocess.Popen(f'start "" "{raw}"', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"success": True, "app": app_name, "message": f"Attempted to launch {app_name}."}
    except Exception as exc:
        return {"success": False, "error": f"Could not open '{app_name}': {exc}"}


def close_app(app_name: str) -> dict[str, Any]:
    """Gracefully terminate processes matching the given application name."""
    emergency_stop.check_or_raise()
    key = _normalize_app(app_name)
    entry = APP_CATALOG.get(key)
    targets = [t.lower() for t in (entry["process"] if entry else [key])]

    # Never kill Explorer or core OS processes accidentally
    protected = {"explorer.exe", "csrss.exe", "wininit.exe", "services.exe", "lsass.exe", "svchost.exe", "winlogon.exe"}
    if any(t in protected for t in targets):
        return {"success": False, "error": f"Refusing to terminate protected Windows process: {app_name}"}

    closed = 0
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            pname = (proc.info["name"] or "").lower()
            if any(t == pname or t in pname for t in targets):
                proc.terminate()
                closed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    if closed == 0:
        return {"success": False, "message": f"No running process found for '{app_name}'."}
    return {"success": True, "closed_count": closed, "message": f"Closed {app_name} ({closed} process(es))."}


def list_running_apps(limit: int = 30) -> dict[str, Any]:
    names: dict[str, int] = {}
    for proc in psutil.process_iter(["name"]):
        try:
            n = proc.info["name"]
            if n:
                names[n] = names.get(n, 0) + 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    ordered = sorted(names.items(), key=lambda x: x[0].lower())[:limit]
    return {"success": True, "apps": [{"name": k, "instances": v} for k, v in ordered]}


def _require_pyautogui() -> Optional[dict[str, Any]]:
    if not HAS_PYAUTOGUI:
        return {"success": False, "error": "PyAutoGUI is not installed or display is unavailable."}
    emergency_stop.check_or_raise()
    return None


def get_mouse_position() -> dict[str, Any]:
    err = _require_pyautogui()
    if err:
        return err
    x, y = pyautogui.position()
    sw, sh = pyautogui.size()
    return {"success": True, "x": int(x), "y": int(y), "screen_width": int(sw), "screen_height": int(sh)}


def move_mouse(x: int, y: int, duration: float = 0.25) -> dict[str, Any]:
    err = _require_pyautogui()
    if err:
        return err
    try:
        pyautogui.moveTo(int(x), int(y), duration=max(0.0, min(duration, 2.0)))
        return {"success": True, "x": int(x), "y": int(y), "message": f"Mouse moved to ({x}, {y})."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def click_mouse(
    x: Optional[int] = None,
    y: Optional[int] = None,
    button: str = "left",
    clicks: int = 1,
) -> dict[str, Any]:
    err = _require_pyautogui()
    if err:
        return err
    try:
        btn = button.lower() if button.lower() in {"left", "right", "middle"} else "left"
        if x is not None and y is not None:
            pyautogui.click(x=int(x), y=int(y), button=btn, clicks=max(1, min(clicks, 3)))
            return {"success": True, "message": f"{btn.title()} clicked at ({x}, {y}) x{clicks}."}
        pyautogui.click(button=btn, clicks=max(1, min(clicks, 3)))
        cx, cy = pyautogui.position()
        return {"success": True, "message": f"{btn.title()} clicked at current position ({cx}, {cy}) x{clicks}."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def type_text(text: str, interval: float = 0.015, press_enter: bool = False) -> dict[str, Any]:
    err = _require_pyautogui()
    if err:
        return err
    try:
        # Use clipboard paste for non-ASCII (Hindi/Unicode) reliability
        if any(ord(ch) > 127 for ch in text):
            try:
                import pyperclip

                pyperclip.copy(text)
                pyautogui.hotkey("ctrl", "v")
            except Exception:
                pyautogui.write(text, interval=interval)
        else:
            pyautogui.write(text, interval=max(0.0, min(interval, 0.1)))
        if press_enter:
            pyautogui.press("enter")
        return {"success": True, "message": f"Typed {len(text)} characters."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def press_key(key: str) -> dict[str, Any]:
    err = _require_pyautogui()
    if err:
        return err
    try:
        pyautogui.press(key.strip().lower())
        return {"success": True, "message": f"Pressed key '{key}'."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def press_hotkey(keys: list[str]) -> dict[str, Any]:
    err = _require_pyautogui()
    if err:
        return err
    try:
        cleaned = [k.strip().lower() for k in keys if k.strip()]
        if not cleaned:
            return {"success": False, "error": "No keys provided."}
        pyautogui.hotkey(*cleaned)
        return {"success": True, "message": f"Pressed hotkey {' + '.join(cleaned)}."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def scroll_screen(amount: int = -500) -> dict[str, Any]:
    """Positive scrolls UP, negative scrolls DOWN."""
    err = _require_pyautogui()
    if err:
        return err
    try:
        pyautogui.scroll(int(amount))
        direction = "up" if amount > 0 else "down"
        return {"success": True, "amount": int(amount), "message": f"Scrolled {direction} by {abs(int(amount))} units."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def take_screenshot(filename: Optional[str] = None, open_after: bool = False) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    try:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        fname = filename or f"jarvis_screenshot_{stamp}.png"
        if not fname.lower().endswith(".png"):
            fname += ".png"
        out_path = SCREENSHOTS_DIR / Path(fname).name

        saved = False
        try:
            import mss
            import mss.tools

            with mss.mss() as sct:
                monitor = sct.monitors[0]
                shot = sct.grab(monitor)
                mss.tools.to_png(shot.rgb, shot.size, output=str(out_path))
                saved = True
        except Exception:
            pass

        if not saved:
            from PIL import ImageGrab

            img = ImageGrab.grab(all_screens=False)
            img.save(str(out_path))

        if open_after:
            os.startfile(str(out_path))

        return {"success": True, "path": str(out_path), "message": f"Screenshot saved to {out_path}"}
    except Exception as exc:
        return {"success": False, "error": f"Screenshot failed: {exc}"}
