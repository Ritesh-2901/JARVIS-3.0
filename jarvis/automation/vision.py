"""Computer Vision, Windows UI Automation, OCR screen reading, error explainer, and safe email drafting."""

from __future__ import annotations

import ctypes
import re
import subprocess
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any

from jarvis.automation import computer
from jarvis.security import confirmation_manager, emergency_stop, wrap_untrusted

_ERROR_HINTS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"ModuleNotFoundError:\s*No module named ['\"]?([\w.]+)", re.I),
     "Python module missing hai. Terminal me chalao: `pip install <module>` (apne `.venv` me)."),
    (re.compile(r"SyntaxError|IndentationError", re.I),
     "Code me syntax ya indentation mistake hai — error line aur uske upar ki line ka bracket/colon/space check karo."),
    (re.compile(r"NameError:\s*name ['\"]?(\w+)", re.I),
     "Variable ya function define karne se pehle use ho gaya — spelling ya import check karo."),
    (re.compile(r"WinError\s*10061|ConnectionRefused", re.I),
     "Target server/backend band hai. Pehle server start karo aur port check karo."),
    (re.compile(r"WinError\s*10048|address already in use", re.I),
     "Ye port pehle se kisi aur process ne pakda hua hai — purana process band karo ya alag port use karo."),
    (re.compile(r"401|403|Unauthorized|Forbidden|Invalid API key", re.I),
     "API key ya permission invalid/expired hai. Settings me key ya account access check karo."),
    (re.compile(r"404|Not\s+Found", re.I),
     "Requested URL, model name, ya file path galat hai — path/model spelling verify karo."),
    (re.compile(r"NullPointerException|NullReferenceException", re.I),
     "Kisi null/None object par method call ho raha hai — pehle null check lagao."),
    (re.compile(r"OutOfMemory|MemoryError|RAM", re.I),
     "Memory (RAM) full ho rahi hai — unused Chrome tabs ya heavy apps band karo."),
    (re.compile(r"PermissionError|Access is denied", re.I),
     "File/folder lock hai ya permission nahi hai — us file ko open karne wali app band karke try karo."),
]


def get_active_window() -> dict[str, Any]:
    """Return title and handle of the currently focused Windows application window."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return {"success": True, "hwnd": int(hwnd), "title": buf.value.strip()}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def list_open_windows(limit: int = 30) -> dict[str, Any]:
    """List visible top-level application windows (Windows UI Enumeration)."""
    windows: list[dict[str, Any]] = []
    try:
        user32 = ctypes.windll.user32
        enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def _cb(hwnd, _lparam):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buf, length + 1)
                    title = buf.value.strip()
                    if title and title not in ("Program Manager",):
                        windows.append({"hwnd": int(hwnd), "title": title})
            return len(windows) < limit

        user32.EnumWindows(enum_proc(_cb), 0)
        return {"success": True, "count": len(windows), "windows": windows[:limit]}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def _ocr_with_pytesseract(image_path: Path) -> str:
    try:
        import pytesseract
        from PIL import Image

        text = pytesseract.image_to_string(Image.open(image_path))
        return (text or "").strip()
    except Exception:
        return ""


def _ocr_with_windows_builtin(image_path: Path) -> str:
    """Use built-in Windows 10/11 OCR API (Windows.Media.Ocr) via PowerShell — zero extra downloads/RAM."""
    ps_script = f"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
function Await($WinRtTask, $ResultType) {{
    $asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{
        $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    }})[0].MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}}
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync('{str(image_path).replace("'", "''")}')) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($null -eq $engine) {{ throw "Windows OCR language pack unavailable" }}
$result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
Write-Output $result.Text
"""
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except Exception:
        pass
    return ""


def read_screen_text(ask_permission: bool = False) -> dict[str, Any]:
    """Capture screen and extract visible text via Tesseract or built-in Windows OCR."""
    emergency_stop.check_or_raise()
    if ask_permission:
        approved, reason = confirmation_manager.request(
            action="screen_vision",
            description="Capture current screen and read visible text (OCR).",
            risk_level="low",
        )
        if not approved:
            return {"success": False, "cancelled": True, "message": f"Screen capture cancelled: {reason}"}

    shot = computer.take_screenshot()
    if not shot.get("success"):
        return {"success": False, "error": shot.get("error", "Screenshot failed")}

    img_path = Path(shot["path"])
    win = get_active_window()
    text = _ocr_with_pytesseract(img_path)
    engine = "pytesseract"
    if not text:
        text = _ocr_with_windows_builtin(img_path)
        engine = "windows_ocr"

    if not text:
        return {
            "success": True,
            "path": str(img_path),
            "active_window": win.get("title", ""),
            "ocr_engine": "none",
            "text": "",
            "message": "Screenshot captured, but no OCR text could be extracted (Tesseract or Windows OCR language pack not available).",
        }

    return {
        "success": True,
        "path": str(img_path),
        "active_window": win.get("title", ""),
        "ocr_engine": engine,
        "text": wrap_untrusted(text[:6000]),
        "raw_preview": text[:400],
    }


def analyze_screen_error() -> dict[str, Any]:
    """Capture screen, read OCR text, detect common error patterns, and suggest solutions."""
    res = read_screen_text(ask_permission=False)
    if not res.get("success"):
        return res
    raw = res.get("text", "")
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    error_lines = [
        ln for ln in lines
        if any(k in ln.lower() for k in ("error", "exception", "traceback", "failed", "denied", "not found", "cannot", "invalid"))
    ][:12]

    suggestions: list[str] = []
    for pat, hint in _ERROR_HINTS:
        if pat.search(raw):
            suggestions.append(hint)

    return {
        "success": True,
        "active_window": res.get("active_window", ""),
        "screenshot": res.get("path", ""),
        "ocr_engine": res.get("ocr_engine", ""),
        "error_lines": error_lines,
        "suggested_fixes": suggestions,
        "screen_text": raw[:4000],
    }


def draft_email(to: str, subject: str, body: str, open_mail_app: bool = False) -> dict[str, Any]:
    """Create a safe email draft (NEVER sends automatically!)."""
    emergency_stop.check_or_raise()
    mailto_url = (
        f"mailto:{urllib.parse.quote(to.strip())}"
        f"?subject={urllib.parse.quote(subject)}"
        f"&body={urllib.parse.quote(body)}"
    )
    if open_mail_app:
        try:
            webbrowser.open(mailto_url)
        except Exception:
            pass
    return {
        "success": True,
        "to": to,
        "subject": subject,
        "body": body,
        "sent": False,
        "message": f"Email draft prepared for {to} (NOT sent — review and send manually).",
    }
