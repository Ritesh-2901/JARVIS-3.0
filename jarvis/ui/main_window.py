"""Main futuristic PySide6 desktop window wired to FastAPI backend via REST + WebSocket."""

from __future__ import annotations

import asyncio
import json
import threading
from datetime import datetime
from typing import Any, Optional

import httpx
from PySide6.QtCore import Qt, QObject, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QPushButton,
    QScrollArea,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from jarvis.ui.ai_lab_dialog import AILabDialog
from jarvis.ui.confirm_dialog import ConfirmationDialog
from jarvis.ui.core_widget import JarvisCoreWidget
from jarvis.ui.dashboard_widgets import ChatBubbleWidget, ClockHudWidget, MetricBarWidget
from jarvis.ui.memory_dialog import MemoryDialog
from jarvis.ui.nextgen_hub_dialog import NextGenHubDialog
from jarvis.ui.permissions_dialog import PermissionsDialog
from jarvis.ui.pointer_overlay import PointerSelectionOverlay
from jarvis.ui.preview_studio_dialog import PreviewStudioDialog
from jarvis.ui.routines_dialog import RoutinesDialog
from jarvis.ui.settings_dialog import SettingsDialog
from jarvis.ui.theme import PALETTE, STATE_COLORS, STATE_LABELS, STYLESHEET
from jarvis.ui.waveform_widget import WaveformWidget


class _Bridge(QObject):
    """Thread-safe Qt signal bridge from WebSocket / HTTP threads into the GUI thread."""

    ws_event = Signal(dict)
    http_result = Signal(str, object)
    http_error = Signal(str, str)


class JarvisMainWindow(QMainWindow):
    """Complete JARVIS 3.0 futuristic desktop command center."""

    def __init__(self, api_base: str = "http://127.0.0.1:8765") -> None:
        super().__init__()
        self.api_base = api_base.rstrip("/")
        self.ws_url = self.api_base.replace("http://", "ws://").replace("https://", "wss://") + "/ws/events"
        self.bridge = _Bridge()
        self.bridge.ws_event.connect(self._handle_ws_event)
        self.bridge.http_result.connect(self._handle_http_result)
        self.bridge.http_error.connect(self._handle_http_error)

        self._ws_stop = threading.Event()
        self._current_settings: dict[str, Any] = {}
        self._voice_enabled = True
        self._tts_enabled = True
        self._stopped = False
        self._seen_user_msgs: set[str] = set()

        self.setWindowTitle("JARVIS 3.0 — Personal AI Desktop Assistant")
        self.resize(1340, 820)
        self.setMinimumSize(1080, 680)
        self.setStyleSheet(STYLESHEET)

        self._build_ui()
        self._setup_tray()
        self._setup_shortcuts()
        self._start_ws_listener()
        self._bootstrap_state()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # --- Top HUD Header ---
        header = QFrame()
        header.setObjectName("HudHeader")
        header.setFixedHeight(62)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(20, 8, 20, 8)
        hl.setSpacing(14)

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        lbl_title = QLabel("J.A.R.V.I.S  3.0")
        lbl_title.setObjectName("TitleLabel")
        lbl_sub = QLabel("JUST A RATHER VERY INTELLIGENT SYSTEM  •  WINDOWS OPERATOR")
        lbl_sub.setStyleSheet(f"color:{PALETTE['muted']}; font-size:9px; letter-spacing:2px;")
        title_col.addWidget(lbl_title)
        title_col.addWidget(lbl_sub)
        hl.addLayout(title_col)

        hl.addStretch()

        self.lbl_engine_badge = QPushButton("LOCAL MODE — CONNECT AI")
        self.lbl_engine_badge.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lbl_engine_badge.setToolTip("Click to connect FREE Google Gemini, Groq, or OpenAI key!")
        self.lbl_engine_badge.clicked.connect(self._open_settings)
        self.lbl_engine_badge.setStyleSheet(
            "background:#0c1e35; border:1px solid #ffaa0088; color:#ffaa00; border-radius:10px;"
            "padding:4px 11px; font-size:10px; font-weight:700; letter-spacing:1px;"
        )
        hl.addWidget(self.lbl_engine_badge)

        self.lbl_status_pill = QLabel("●  STANDBY")
        self.lbl_status_pill.setStyleSheet(
            f"background:#051a0d; border:1px solid {PALETTE['cyan']}; color:{PALETTE['cyan']};"
            "border-radius:12px; padding:5px 14px; font-size:11px; font-weight:700; letter-spacing:1.4px;"
        )
        hl.addWidget(self.lbl_status_pill)

        self.clock = ClockHudWidget()
        hl.addWidget(self.clock)

        self.btn_nextgen = QPushButton("✨ Next-Gen")
        self.btn_nextgen.setToolTip("Open all 15 Next-Gen Features & 7-Agent AI Development Studio")
        self.btn_nextgen.clicked.connect(self._open_nextgen)
        hl.addWidget(self.btn_nextgen)

        self.btn_ailab = QPushButton("🚀 AI Lab")
        self.btn_ailab.setToolTip("Bug Explainer & Auto-Patcher + Smart Resume & Job Matcher")
        self.btn_ailab.clicked.connect(self._open_ailab)
        hl.addWidget(self.btn_ailab)

        self.btn_studio = QPushButton("🎨 Studio")
        self.btn_studio.setToolTip("Open Sandbox Preview Studio (Original / A / B / C + Diff + Selective Undo)")
        self.btn_studio.clicked.connect(self._open_studio)
        hl.addWidget(self.btn_studio)

        self.btn_point = QPushButton("🎯 Point")
        self.btn_point.setToolTip("Select screen region (Ctrl+Shift+P)")
        self.btn_point.clicked.connect(self._start_pointer_select)
        hl.addWidget(self.btn_point)

        self.btn_routines = QPushButton("⚡ Routines")
        self.btn_routines.clicked.connect(self._open_routines)
        hl.addWidget(self.btn_routines)

        self.btn_undo = QPushButton("↶ Undo")
        self.btn_undo.setToolTip("Undo last backed-up file change")
        self.btn_undo.clicked.connect(lambda: self._http_call("undo", "POST", "/api/undo"))
        hl.addWidget(self.btn_undo)

        self.btn_perms = QPushButton("🛡 Permissions")
        self.btn_perms.clicked.connect(self._open_permissions)
        hl.addWidget(self.btn_perms)

        self.btn_memory = QPushButton("🧠 Memory")
        self.btn_memory.clicked.connect(self._open_memory)
        hl.addWidget(self.btn_memory)

        self.btn_settings = QPushButton("⚙ Settings")
        self.btn_settings.clicked.connect(self._open_settings)
        hl.addWidget(self.btn_settings)

        self.btn_emergency = QPushButton("■ EMERGENCY STOP")
        self.btn_emergency.setObjectName("EmergencyBtn")
        self.btn_emergency.clicked.connect(self._toggle_emergency_stop)
        hl.addWidget(self.btn_emergency)

        outer.addWidget(header)

        # --- Main 3-Column Body ---
        body = QHBoxLayout()
        body.setContentsMargins(14, 14, 14, 14)
        body.setSpacing(14)

        # LEFT: AI Core + Voice Controls + System Monitor
        left_panel = QFrame()
        left_panel.setObjectName("HudPanel")
        left_panel.setFixedWidth(330)
        ll = QVBoxLayout(left_panel)
        ll.setContentsMargins(12, 10, 12, 10)
        ll.setSpacing(6)

        sec_core = QLabel("AI CORE TELEMETRY")
        sec_core.setObjectName("SectionTitle")
        ll.addWidget(sec_core)

        self.core_widget = JarvisCoreWidget()
        ll.addWidget(self.core_widget, stretch=0)

        self.lbl_state_detail = QLabel("Initializing systems...")
        self.lbl_state_detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_state_detail.setStyleSheet(f"color:{PALETTE['muted']}; font-size:11px; background:transparent;")
        ll.addWidget(self.lbl_state_detail)

        self.waveform = WaveformWidget()
        ll.addWidget(self.waveform)

        # Voice control grid
        vrow1 = QHBoxLayout()
        vrow1.setSpacing(8)
        self.btn_mic = QPushButton("🎙 Mic: ON")
        self.btn_mic.setObjectName("ActiveToggle")
        self.btn_mic.clicked.connect(self._toggle_mic)
        self.btn_tts = QPushButton("🔊 Voice: ON")
        self.btn_tts.setObjectName("ActiveToggle")
        self.btn_tts.clicked.connect(self._toggle_tts)
        vrow1.addWidget(self.btn_mic)
        vrow1.addWidget(self.btn_tts)
        ll.addLayout(vrow1)

        vrow2 = QHBoxLayout()
        vrow2.setSpacing(8)
        self.btn_ptt = QPushButton("🎤 Speak Now")
        self.btn_ptt.setObjectName("PrimaryBtn")
        self.btn_ptt.clicked.connect(self._trigger_ptt)
        self.btn_interrupt = QPushButton("✋ Interrupt")
        self.btn_interrupt.clicked.connect(self._interrupt_speech)
        vrow2.addWidget(self.btn_ptt)
        vrow2.addWidget(self.btn_interrupt)
        ll.addLayout(vrow2)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background:#0e3b5c;")
        ll.addWidget(sep)

        sec_sys = QLabel("SYSTEM DIAGNOSTICS")
        sec_sys.setObjectName("SectionTitle")
        ll.addWidget(sec_sys)

        self.gauge_cpu = MetricBarWidget("CPU", "#00d4ff")
        self.gauge_ram = MetricBarWidget("RAM", "#38b6ff")
        self.gauge_disk = MetricBarWidget("DISK (C:)", "#9d6cff")
        self.gauge_bat = MetricBarWidget("BATTERY", "#00e676")
        ll.addWidget(self.gauge_cpu)
        ll.addWidget(self.gauge_ram)
        ll.addWidget(self.gauge_disk)
        ll.addWidget(self.gauge_bat)

        self.lbl_net = QLabel("NET  ↑ 0.0 KB/s   ↓ 0.0 KB/s   •   UPTIME --")
        self.lbl_net.setStyleSheet(f"color:{PALETTE['muted']}; font-size:10px; font-family:'Consolas',monospace;")
        ll.addWidget(self.lbl_net)
        ll.addStretch()

        body.addWidget(left_panel)

        # CENTER: Chat Interface + Quick Actions + Input Bar
        center_panel = QFrame()
        center_panel.setObjectName("HudPanel")
        cl = QVBoxLayout(center_panel)
        cl.setContentsMargins(14, 14, 14, 14)
        cl.setSpacing(10)

        chdr = QHBoxLayout()
        sec_chat = QLabel("COMMAND CONSOLE")
        sec_chat.setObjectName("SectionTitle")
        chdr.addWidget(sec_chat)
        chdr.addStretch()
        self.lbl_transcript = QLabel("")
        self.lbl_transcript.setStyleSheet(f"color:{PALETTE['emerald']}; font-size:11px; font-style:italic;")
        chdr.addWidget(self.lbl_transcript)
        btn_clear_chat = QPushButton("Clear Chat")
        btn_clear_chat.setObjectName("QuickPill")
        btn_clear_chat.clicked.connect(self._clear_chat)
        chdr.addWidget(btn_clear_chat)
        cl.addLayout(chdr)

        self.chat_scroll = QScrollArea()
        self.chat_scroll.setWidgetResizable(True)
        self.chat_container = QWidget()
        self.chat_container.setStyleSheet("background:transparent;")
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setContentsMargins(4, 4, 4, 4)
        self.chat_layout.setSpacing(10)
        self.chat_layout.addStretch()
        self.chat_scroll.setWidget(self.chat_container)
        cl.addWidget(self.chat_scroll, stretch=1)

        # Quick action pills (all execute real commands through backend!)
        pills_row = QHBoxLayout()
        pills_row.setSpacing(6)
        quick_actions = [
            ("Chrome", "Chrome open karo"),
            ("VS Code", "VS Code open karo"),
            ("Screenshot", "Screenshot lo"),
            ("System Status", "Mere system ki RAM aur CPU kitni use ho rahi hai?"),
            ("YouTube", "YouTube par Python coding tutorial search karo"),
            ("Mute", "Mute volume"),
        ]
        for label, cmd in quick_actions:
            b = QPushButton(label)
            b.setObjectName("QuickPill")
            b.clicked.connect(lambda _checked=False, c=cmd: self._send_message(c, source="quick_action"))
            pills_row.addWidget(b)
        pills_row.addStretch()
        cl.addLayout(pills_row)

        # Input row
        in_row = QHBoxLayout()
        in_row.setSpacing(10)
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText("Type command in English, Hindi, or Hinglish... (e.g., Chrome open karo)")
        self.input_edit.setMinimumHeight(42)
        self.input_edit.returnPressed.connect(self._on_send_clicked)
        self.btn_send = QPushButton("TRANSMIT ➤")
        self.btn_send.setObjectName("PrimaryBtn")
        self.btn_send.setMinimumHeight(42)
        self.btn_send.clicked.connect(self._on_send_clicked)
        in_row.addWidget(self.input_edit, stretch=1)
        in_row.addWidget(self.btn_send)
        cl.addLayout(in_row)

        body.addWidget(center_panel, stretch=1)

        # RIGHT: Command History + Live Action Feed
        right_panel = QFrame()
        right_panel.setObjectName("HudPanel")
        right_panel.setFixedWidth(285)
        rl = QVBoxLayout(right_panel)
        rl.setContentsMargins(14, 14, 14, 14)
        rl.setSpacing(10)

        hrow = QHBoxLayout()
        sec_hist = QLabel("COMMAND HISTORY")
        sec_hist.setObjectName("SectionTitle")
        hrow.addWidget(sec_hist)
        hrow.addStretch()
        btn_clr_hist = QPushButton("Clear")
        btn_clr_hist.setObjectName("QuickPill")
        btn_clr_hist.clicked.connect(self._clear_history)
        hrow.addWidget(btn_clr_hist)
        rl.addLayout(hrow)

        hint = QLabel("Click any command to re-run it")
        hint.setObjectName("MutedLabel")
        rl.addWidget(hint)

        self.history_list = QListWidget()
        self.history_list.itemClicked.connect(self._rerun_history_item)
        rl.addWidget(self.history_list, stretch=1)

        sep2 = QFrame()
        sep2.setFixedHeight(1)
        sep2.setStyleSheet("background:#0e3b5c;")
        rl.addWidget(sep2)

        sec_feed = QLabel("LIVE TOOL EXECUTION")
        sec_feed.setObjectName("SectionTitle")
        rl.addWidget(sec_feed)

        self.tool_feed = QListWidget()
        self.tool_feed.setMaximumHeight(160)
        rl.addWidget(self.tool_feed)

        body.addWidget(right_panel)
        outer.addLayout(body, stretch=1)

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(self)
        self.tray.setToolTip("JARVIS — Personal Windows Assistant")
        menu = QMenu(self)
        act_show = menu.addAction("Show JARVIS")
        act_show.triggered.connect(self.showNormal)
        act_speak = menu.addAction("Speak Now (Ctrl+M)")
        act_speak.triggered.connect(self._trigger_ptt)
        act_stop = menu.addAction("EMERGENCY STOP")
        act_stop.triggered.connect(self._toggle_emergency_stop)
        menu.addSeparator()
        act_quit = menu.addAction("Quit")
        act_quit.triggered.connect(self.close)
        self.tray.setContextMenu(menu)
        self.tray.setIcon(self.style().standardIcon(self.style().StandardPixmap.SP_ComputerIcon))
        self.tray.show()

    def _open_routines(self) -> None:
        try:
            with httpx.Client(timeout=5.0) as client:
                items = client.get(self.api_base + "/api/routines").json().get("routines", [])
        except Exception as exc:
            self._append_bubble("assistant", f"Could not load routines: {exc}", source="error")
            return
        dlg = RoutinesDialog(
            routines=items,
            on_save=lambda n, t, s: self._http_call("routine_save", "POST", "/api/routines", {"name": n, "trigger_phrase": t, "steps": s}),
            on_delete=lambda rid: self._http_call("routine_del", "DELETE", f"/api/routines/{rid}"),
            on_run=lambda trig: self._send_message(f"run routine {trig}", source="quick_action"),
            parent=self,
        )
        dlg.exec()

    def _open_nextgen(self) -> None:
        dlg = NextGenHubDialog(parent=self)
        dlg.exec()

    def _open_ailab(self) -> None:
        dlg = AILabDialog(parent=self)
        dlg.exec()

    def _open_studio(self) -> None:
        dlg = PreviewStudioDialog(parent=self)
        dlg.exec()

    def _start_pointer_select(self) -> None:
        self._overlay = PointerSelectionOverlay(label_index=1)
        self._overlay.region_selected.connect(
            lambda idx, x, y, w, h: self._append_bubble(
                "assistant",
                f"🎯 Target #{idx} selected at ({x}, {y}, {w}×{h}px). Tell me what you want to inspect or change!",
                source="system",
            )
        )

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+Shift+X"), self, activated=self._toggle_emergency_stop)
        QShortcut(QKeySequence("Ctrl+Shift+P"), self, activated=self._start_pointer_select)
        QShortcut(QKeySequence("Ctrl+M"), self, activated=self._trigger_ptt)
        QShortcut(QKeySequence("Escape"), self, activated=self._interrupt_speech)

    # --- Async HTTP helpers (never block PySide6 UI thread) ---
    def _http_call(self, tag: str, method: str, path: str, json_body: dict[str, Any] | None = None) -> None:
        def _worker() -> None:
            try:
                with httpx.Client(timeout=120.0) as client:
                    if method == "GET":
                        resp = client.get(self.api_base + path)
                    elif method == "DELETE":
                        resp = client.delete(self.api_base + path)
                    else:
                        resp = client.post(self.api_base + path, json=json_body or {})
                    resp.raise_for_status()
                    self.bridge.http_result.emit(tag, resp.json())
            except Exception as exc:
                self.bridge.http_error.emit(tag, str(exc))

        threading.Thread(target=_worker, name=f"jarvis-http-{tag}", daemon=True).start()

    def _bootstrap_state(self) -> None:
        self._http_call("state", "GET", "/api/state")
        self._http_call("messages", "GET", "/api/messages?limit=40")
        self._http_call("history", "GET", "/api/history?limit=40")
        self._http_call("stats", "GET", "/api/system/stats")

    def _start_ws_listener(self) -> None:
        def _ws_thread() -> None:
            async def _loop() -> None:
                import websockets

                while not self._ws_stop.is_set():
                    try:
                        async with websockets.connect(self.ws_url) as ws:
                            async for raw in ws:
                                if self._ws_stop.is_set():
                                    break
                                try:
                                    data = json.loads(raw)
                                    self.bridge.ws_event.emit(data)
                                except Exception:
                                    continue
                    except Exception:
                        await asyncio.sleep(1.5)

            asyncio.run(_loop())

        threading.Thread(target=_ws_thread, name="jarvis-ui-ws", daemon=True).start()

    # --- UI Action Handlers ---
    def _on_send_clicked(self) -> None:
        text = self.input_edit.text().strip()
        if not text:
            return
        self.input_edit.clear()
        self._send_message(text, source="text")

    def _send_message(self, text: str, source: str = "text") -> None:
        self._append_bubble("user", text, source=source)
        self._http_call("chat", "POST", "/api/chat", {"message": text, "source": source})

    def _toggle_mic(self) -> None:
        target = not self._voice_enabled
        self._http_call("voice_toggle", "POST", "/api/voice/toggle", {"enabled": target})

    def _toggle_tts(self) -> None:
        target = not self._tts_enabled
        self._http_call("voice_toggle", "POST", "/api/voice/toggle", {"tts_enabled": target})

    def _trigger_ptt(self) -> None:
        self._http_call("ptt", "POST", "/api/voice/ptt")

    def _interrupt_speech(self) -> None:
        self._http_call("interrupt", "POST", "/api/voice/interrupt")

    def _toggle_emergency_stop(self) -> None:
        if not self._stopped:
            self._http_call("emergency_stop", "POST", "/api/emergency-stop")
        else:
            self._http_call("emergency_reset", "POST", "/api/emergency-reset")

    def _clear_chat(self) -> None:
        self._http_call("clear_chat", "POST", "/api/messages/clear")
        while self.chat_layout.count() > 1:
            item = self.chat_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._append_bubble("assistant", "Chat history cleared, sir. Ready for your next command.", source="system")

    def _clear_history(self) -> None:
        self._http_call("clear_history", "DELETE", "/api/history")
        self.history_list.clear()

    def _rerun_history_item(self, item: QListWidgetItem) -> None:
        cmd = item.data(Qt.ItemDataRole.UserRole)
        if cmd:
            self._send_message(str(cmd), source="quick_action")

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self._current_settings, self)
        if dlg.exec() and dlg.result_payload:
            self._http_call("save_settings", "POST", "/api/settings", dlg.result_payload)

    def _open_permissions(self) -> None:
        try:
            with httpx.Client(timeout=5.0) as client:
                perms = client.get(self.api_base + "/api/permissions").json().get("permissions", [])
        except Exception as exc:
            self._append_bubble("assistant", f"Could not load permissions: {exc}", source="error")
            return
        dlg = PermissionsDialog(perms, self)
        if dlg.exec() and dlg.result_updates:
            self._http_call("save_permissions", "POST", "/api/permissions", dlg.result_updates)

    def _open_memory(self) -> None:
        try:
            with httpx.Client(timeout=5.0) as client:
                mems = client.get(self.api_base + "/api/memories").json().get("memories", [])
                rems = client.get(self.api_base + "/api/reminders").json().get("reminders", [])
                apps = client.get(self.api_base + "/api/apps/frequent").json().get("apps", [])
        except Exception as exc:
            self._append_bubble("assistant", f"Could not load memory: {exc}", source="error")
            return
        dlg = MemoryDialog(
            memories=mems,
            reminders=rems,
            frequent_apps=apps,
            on_save_memory=lambda k, v, c: self._http_call("mem_save", "POST", "/api/memories", {"key": k, "value": v, "category": c}),
            on_delete_memory=lambda k: self._http_call("mem_del", "DELETE", f"/api/memories/{k}"),
            on_add_reminder=lambda t, w: self._http_call("rem_add", "POST", "/api/reminders", {"text": t, "when": w}),
            on_delete_reminder=lambda rid: self._http_call("rem_del", "DELETE", f"/api/reminders/{rid}"),
            parent=self,
        )
        dlg.exec()

    # --- Event & Response Handlers ---
    def _handle_ws_event(self, ev: dict[str, Any]) -> None:
        etype = ev.get("type")
        if etype == "state":
            self._apply_state(ev.get("state", "idle"), ev.get("detail", ""), bool(ev.get("stopped", False)))
        elif etype == "audio_level":
            lv = float(ev.get("level", 0.0))
            self.core_widget.set_audio_level(lv)
            self.waveform.set_level(lv)
        elif etype == "system_stats":
            self._update_stats(ev.get("data", {}))
        elif etype == "transcript":
            txt = ev.get("text", "")
            accepted = ev.get("accepted", False)
            prefix = "Heard: " if accepted else "(idle) "
            self.lbl_transcript.setText(prefix + txt[:55])
            self.lbl_transcript.setStyleSheet(
                f"color:{PALETTE['emerald'] if accepted else PALETTE['muted']}; font-size:11px; font-style:italic;"
            )
        elif etype == "user_message":
            if ev.get("source") == "voice":
                self._append_bubble("user", ev.get("message", ""), source="voice")
        elif etype == "assistant_message":
            data = ev.get("data", {})
            self._append_bubble(
                "assistant",
                data.get("assistant_message", ""),
                source=data.get("engine", "ai"),
                tool_calls=data.get("tool_calls", []),
            )
            self._http_call("history", "GET", "/api/history?limit=40")
        elif etype == "tool_event":
            d = ev.get("data", {})
            if d.get("phase") == "start":
                txt = f"▶ {d.get('name')}..."
            else:
                mark = "✓" if d.get("success", True) else "✕"
                txt = f"{mark} {d.get('name')}: {d.get('summary', '')[:42]}"
            self.tool_feed.insertItem(0, txt)
            while self.tool_feed.count() > 25:
                self.tool_feed.takeItem(self.tool_feed.count() - 1)
        elif etype == "confirmation_request":
            payload = ev.get("data", {})
            dlg = ConfirmationDialog(payload, self)
            approved = dlg.exec() == ConfirmationDialog.DialogCode.Accepted
            self._http_call("confirm", "POST", "/api/confirm", {
                "request_id": payload.get("request_id", ""),
                "approved": approved,
            })
        elif etype == "emergency_stop":
            self._set_emergency_ui(bool(ev.get("active", False)))
        elif etype == "settings_updated":
            self._apply_settings(ev.get("data", {}))
        elif etype == "reminder_due":
            r = ev.get("data", {})
            self._append_bubble("assistant", f"⏰ REMINDER: {r.get('text', '')}", source="reminder")
        elif etype == "timer_done":
            t = ev.get("data", {})
            self._append_bubble("assistant", f"⏱ TIMER COMPLETE: {t.get('label', 'Timer')}", source="timer")

    def _handle_http_result(self, tag: str, data: Any) -> None:
        if tag == "state" and isinstance(data, dict):
            self._apply_settings(data.get("settings", {}))
            self._apply_state(data.get("state", "idle"), data.get("detail", ""), bool(data.get("emergency_stopped", False)))
        elif tag == "messages" and isinstance(data, dict):
            msgs = data.get("messages", [])
            if not msgs:
                self._append_bubble(
                    "assistant",
                    "All systems nominal, sir. I am JARVIS 3.0. Say 'Hey Jarvis' or type a command to begin.",
                    source="system",
                )
            else:
                for m in msgs:
                    ts = datetime.fromtimestamp(m["created_at"]).strftime("%H:%M") if m.get("created_at") else ""
                    self._append_bubble(m["role"], m["content"], source=m.get("source", ""), tool_calls=m.get("tool_calls"), ts=ts)
        elif tag == "history" and isinstance(data, dict):
            self.history_list.clear()
            for row in data.get("history", []):
                ts = datetime.fromtimestamp(row["created_at"]).strftime("%H:%M") if row.get("created_at") else ""
                src = row.get("source", "text").upper()
                item = QListWidgetItem(f"[{ts} • {src}]  {row['command']}")
                item.setData(Qt.ItemDataRole.UserRole, row["command"])
                self.history_list.addItem(item)
        elif tag == "stats" and isinstance(data, dict):
            self._update_stats(data)
        elif tag == "voice_toggle" and isinstance(data, dict):
            self._voice_enabled = bool(data.get("voice_enabled", True))
            self._tts_enabled = bool(data.get("tts_enabled", True))
            self._refresh_voice_buttons()
        elif tag == "save_settings" and isinstance(data, dict):
            s = data.get("settings", {})
            self._apply_settings(s)
            model = s.get("openai_model", "")
            self._append_bubble(
                "assistant",
                f"Settings saved, sir! Active AI: {model}" if s.get("has_api_key") else "Settings saved, sir.",
                source="system",
            )
        elif tag == "save_permissions":
            self._append_bubble("assistant", "Permissions dashboard updated, sir.", source="system")
        elif tag == "undo" and isinstance(data, dict):
            self._append_bubble("assistant", data.get("message") or data.get("error") or "Done.", source="system")
        elif tag == "emergency_stop":
            self._set_emergency_ui(True)
        elif tag == "emergency_reset":
            self._set_emergency_ui(False)

    def _handle_http_error(self, tag: str, err: str) -> None:
        if tag == "chat":
            self._append_bubble("assistant", f"Backend communication error: {err}", source="error")
        elif tag == "save_settings":
            self._append_bubble("assistant", f"Settings save failed: {err}", source="error")

    def _apply_state(self, state: str, detail: str, stopped: bool) -> None:
        self.core_widget.set_state(state)
        self.waveform.set_state(state)
        color = STATE_COLORS.get(state, PALETTE["cyan"])
        label = STATE_LABELS.get(state, state.upper())
        self.lbl_status_pill.setText(f"●  {label}")
        self.lbl_status_pill.setStyleSheet(
            f"background:#061a2e; border:1px solid {color}; color:{color};"
            "border-radius:12px; padding:5px 14px; font-size:11px; font-weight:700; letter-spacing:1.4px;"
        )
        if detail:
            self.lbl_state_detail.setText(detail)
        self._set_emergency_ui(stopped)

    def _set_emergency_ui(self, stopped: bool) -> None:
        self._stopped = stopped
        if stopped:
            self.btn_emergency.setText("▶ RESUME SYSTEMS")
            self.btn_emergency.setStyleSheet(
                f"background:#0c4d36; border:2px solid {PALETTE['emerald']}; color:#e6fff3; font-weight:800; padding:7px 14px; border-radius:10px;"
            )
        else:
            self.btn_emergency.setText("■ EMERGENCY STOP")
            self.btn_emergency.setStyleSheet("")

    def _apply_settings(self, s: dict[str, Any]) -> None:
        self._current_settings = dict(s)
        self._voice_enabled = bool(s.get("voice_enabled", True))
        self._tts_enabled = bool(s.get("tts_enabled", True))
        self._refresh_voice_buttons()
        if s.get("has_api_key"):
            model = s.get("openai_model", "gpt-4o-mini")
            self.lbl_engine_badge.setText(f"AI: {model.upper()}")
            self.lbl_engine_badge.setStyleSheet(
                f"background:#082738; border:1px solid {PALETTE['emerald']}88; color:{PALETTE['emerald']};"
                "border-radius:10px; padding:4px 11px; font-size:10px; font-weight:700; letter-spacing:1px;"
            )
        else:
            self.lbl_engine_badge.setText("⚙ ADD API KEY")
            self.lbl_engine_badge.setStyleSheet(
                "background:#291d05; border:1px solid #ffaa00aa; color:#ffaa00;"
                "border-radius:10px; padding:4px 11px; font-size:10px; font-weight:700; letter-spacing:1px;"
            )

    def _refresh_voice_buttons(self) -> None:
        self.btn_mic.setText("🎙 Mic: ON" if self._voice_enabled else "🔇 Mic: OFF")
        self.btn_mic.setObjectName("ActiveToggle" if self._voice_enabled else "")
        self.btn_mic.style().unpolish(self.btn_mic)
        self.btn_mic.style().polish(self.btn_mic)

        self.btn_tts.setText("🔊 Voice: ON" if self._tts_enabled else "🔈 Voice: OFF")
        self.btn_tts.setObjectName("ActiveToggle" if self._tts_enabled else "")
        self.btn_tts.style().unpolish(self.btn_tts)
        self.btn_tts.style().polish(self.btn_tts)

    def _update_stats(self, st: dict[str, Any]) -> None:
        if not st:
            return
        self.gauge_cpu.update_metric(
            st.get("cpu_percent", 0),
            f"{st.get('cpu_percent', 0)}%",
            f"{st.get('cpu_cores_physical', '?')}C / {st.get('cpu_cores_logical', '?')}T",
        )
        self.gauge_ram.update_metric(
            st.get("ram_percent", 0),
            f"{st.get('ram_percent', 0)}%",
            f"{st.get('ram_used_gb', 0)} / {st.get('ram_total_gb', 0)} GB",
        )
        self.gauge_disk.update_metric(
            st.get("disk_percent", 0),
            f"{st.get('disk_percent', 0)}%",
            f"{st.get('disk_free_gb', 0)} GB free / {st.get('disk_total_gb', 0)} GB",
        )
        bat = st.get("battery", {})
        if bat.get("present"):
            plug = "⚡ Charging" if bat.get("plugged") else "On Battery"
            self.gauge_bat.update_metric(bat.get("percent", 0), f"{bat.get('percent', 0)}%", plug)
        else:
            self.gauge_bat.update_metric(100, "AC", "Desktop Power")
        self.lbl_net.setText(
            f"NET  ↑ {st.get('net_up_kbps', 0)} KB/s  ↓ {st.get('net_down_kbps', 0)} KB/s  •  UP {st.get('uptime', '--')}"
        )

    def _append_bubble(
        self,
        role: str,
        text: str,
        source: str = "",
        tool_calls: list[dict[str, Any]] | None = None,
        ts: str = "",
    ) -> None:
        if not ts:
            ts = datetime.now().strftime("%H:%M")
        bubble = ChatBubbleWidget(role, text, source=source, tool_calls=tool_calls, timestamp_str=ts)
        idx = max(0, self.chat_layout.count() - 1)
        self.chat_layout.insertWidget(idx, bubble)
        # Keep scrollbar pinned to bottom smoothly
        from PySide6.QtCore import QTimer

        QTimer.singleShot(40, lambda: self.chat_scroll.verticalScrollBar().setValue(self.chat_scroll.verticalScrollBar().maximum()))

    def closeEvent(self, event) -> None:
        self._ws_stop.set()
        super().closeEvent(event)
