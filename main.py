"""Single-command launcher for JARVIS 3.0 (Backend + Desktop UI in one window!).

Run with:
    python main.py
or double-click start_jarvis.bat
"""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

# Under pythonw.exe (Desktop shortcut), sys.stdout & sys.stderr are None,
# which crashes uvicorn's default log formatter. Redirect safely to a log file!
if sys.stdout is None or sys.stderr is None:
    _log_dir = Path(__file__).resolve().parent / "data" / "logs"
    _log_dir.mkdir(parents=True, exist_ok=True)
    _log_file = open(_log_dir / "jarvis_desktop.log", "a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = _log_file
    if sys.stderr is None:
        sys.stderr = _log_file

import httpx
import uvicorn
from PySide6.QtWidgets import QApplication

from jarvis.config import settings
from jarvis.ui.main_window import JarvisMainWindow


def _is_backend_online(base_url: str) -> bool:
    try:
        r = httpx.get(f"{base_url}/api/health", timeout=1.5)
        return r.status_code == 200
    except Exception:
        return False


def _start_embedded_backend(host: str, port: int) -> tuple[uvicorn.Server, threading.Thread]:
    config = uvicorn.Config(
        "jarvis.backend.server:app",
        host=host,
        port=port,
        log_level="warning",
        access_log=False,
        log_config=None,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="jarvis-embedded-backend", daemon=True)
    thread.start()
    return server, thread


def main() -> int:
    host = settings.host
    port = settings.port
    base_url = f"http://{host}:{port}"

    server: uvicorn.Server | None = None
    backend_thread: threading.Thread | None = None

    if not _is_backend_online(base_url):
        server, backend_thread = _start_embedded_backend(host, port)
        # Wait up to 25s for FastAPI + voice manager startup
        for _ in range(50):
            if _is_backend_online(base_url):
                break
            time.sleep(0.5)

    app = QApplication(sys.argv)
    window = JarvisMainWindow(api_base=base_url)
    window.show()
    exit_code = app.exec()

    if server is not None:
        server.should_exit = True
    if backend_thread is not None and backend_thread.is_alive():
        backend_thread.join(timeout=3.0)

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
