"""FastAPI backend server + WebSocket real-time event hub for JARVIS 3.0."""

from __future__ import annotations

import asyncio
import threading
import time
from contextlib import asynccontextmanager
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from jarvis import __version__
from jarvis.ai.brain import brain
from jarvis.automation import reminders as reminders_mod
from jarvis.automation import routines as routines_mod
from jarvis.automation import system as sys_mod
from jarvis.automation import undo as undo_mod
from jarvis.automation import workflows as workflows_mod
from jarvis.automation.browser import browser
from jarvis.config import save_env_key, settings
from jarvis.database import db
from jarvis.hardware_check import check_hardware
from jarvis.models import (
    AssistantState,
    ChatRequest,
    ChatResponse,
    ConfirmationDecision,
    SettingsUpdateRequest,
    VoiceToggleRequest,
)
from jarvis.security import confirmation_manager, emergency_stop, get_all_permissions
from jarvis.voice.tts import tts
from jarvis.voice.voice_manager import voice_manager


class EventHub:
    """Thread-safe WebSocket broadcaster pushing live events to the PySide6 desktop UI."""

    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._lock = threading.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self.current_state: AssistantState = AssistantState.IDLE
        self.state_detail: str = f"Say '{settings.wake_word}'"
        self._last_level_ts = 0.0

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        with self._lock:
            self._clients.add(ws)
        await ws.send_json(
            {
                "type": "state",
                "state": self.current_state.value,
                "detail": self.state_detail,
                "stopped": emergency_stop.is_stopped,
            }
        )
        await ws.send_json({"type": "settings_updated", "data": settings.to_public_dict()})

    def disconnect(self, ws: WebSocket) -> None:
        with self._lock:
            self._clients.discard(ws)

    async def _broadcast_async(self, payload: dict[str, Any]) -> None:
        with self._lock:
            targets = list(self._clients)
        stale: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        if stale:
            with self._lock:
                for ws in stale:
                    self._clients.discard(ws)

    def broadcast_threadsafe(self, payload: dict[str, Any]) -> None:
        # Throttle high-frequency audio level frames (~20 Hz max)
        if payload.get("type") == "audio_level":
            now = time.time()
            if payload.get("level", 0.0) > 0.01 and (now - self._last_level_ts) < 0.05:
                return
            self._last_level_ts = now

        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self._broadcast_async(payload), self._loop)

    def set_state(self, state: AssistantState, detail: str = "") -> None:
        self.current_state = state
        self.state_detail = detail
        self.broadcast_threadsafe(
            {
                "type": "state",
                "state": state.value,
                "detail": detail,
                "stopped": emergency_stop.is_stopped,
            }
        )


hub = EventHub()
active_session_id = db.ensure_session()
_stats_stop = threading.Event()
_stats_thread: Optional[threading.Thread] = None
_chat_lock = threading.Lock()


def _load_persisted_settings() -> None:
    saved = db.load_settings()
    if saved:
        settings.apply_updates(saved)


def _handle_confirmation_request(payload: dict[str, Any]) -> None:
    hub.set_state(AssistantState.CONFIRMING, payload.get("action", "Awaiting confirmation"))
    hub.broadcast_threadsafe({"type": "confirmation_request", "data": payload})
    if settings.tts_enabled:
        tts.speak(f"Permission required, {settings.user_title}. Please confirm on screen before I proceed.")


def _execute_chat(message: str, source: str = "text", speak_override: Optional[bool] = None, session_id: Optional[str] = None) -> ChatResponse:
    global active_session_id
    sid = session_id or active_session_id
    active_session_id = sid

    # Allow fresh explicit command to clear stopped state ONLY if initiated from typed/PTT input
    if source in ("text", "quick_action") and emergency_stop.is_stopped:
        emergency_stop.reset()

    with _chat_lock:
        voice_manager.set_processing(True)
        hub.set_state(AssistantState.THINKING, "Thinking...")
        hub.broadcast_threadsafe(
            {
                "type": "user_message",
                "session_id": sid,
                "message": message,
                "source": source,
                "timestamp": time.time(),
            }
        )

        def _on_tool(ev: dict[str, Any]) -> None:
            hub.broadcast_threadsafe({"type": "tool_event", "data": ev})

        try:
            resp = brain.process_message(
                user_message=message,
                source=source,
                session_id=sid,
                on_tool_event=_on_tool,
            )
        finally:
            voice_manager.set_processing(False)

        hub.broadcast_threadsafe(
            {
                "type": "assistant_message",
                "data": resp.model_dump(),
                "timestamp": time.time(),
            }
        )

        should_speak = settings.tts_enabled if speak_override is None else bool(speak_override)
        if should_speak and not resp.aborted and not emergency_stop.is_stopped:
            tts.speak(resp.assistant_message)
        elif not emergency_stop.is_stopped:
            hub.set_state(AssistantState.IDLE, f"Say '{settings.wake_word}'")
        return resp


def _on_voice_command(text: str) -> None:
    threading.Thread(
        target=_execute_chat,
        args=(text, "voice", True, active_session_id),
        name="jarvis-voice-cmd",
        daemon=True,
    ).start()


def _stats_monitor_loop() -> None:
    while not _stats_stop.is_set():
        try:
            stats = sys_mod.get_system_stats()
            hub.broadcast_threadsafe({"type": "system_stats", "data": stats})
        except Exception:
            pass
        try:
            due = db.get_due_reminders()
            for r in due:
                db.mark_reminder_notified(r["id"])
                hub.broadcast_threadsafe({"type": "reminder_due", "data": r})
                if settings.tts_enabled and not emergency_stop.is_stopped:
                    tts.speak(f"Reminder, {settings.user_title}: {r['text']}")
        except Exception:
            pass
        _stats_stop.wait(2.0)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _stats_thread
    _load_persisted_settings()
    hub.bind_loop(asyncio.get_running_loop())

    confirmation_manager.set_notifier(_handle_confirmation_request)
    workflows_mod.set_timer_callback(
        lambda t: (
            hub.broadcast_threadsafe({"type": "timer_done", "data": t}),
            tts.speak(f"Timer complete, {settings.user_title}: {t.get('label', 'Timer')}") if settings.tts_enabled and not emergency_stop.is_stopped else None,
        )
    )
    voice_manager.configure(
        on_command=_on_voice_command,
        on_state=lambda st, detail: hub.set_state(st, detail),
        on_level=lambda lv, src: hub.broadcast_threadsafe({"type": "audio_level", "level": lv, "source": src}),
        on_transcript=lambda txt, accepted: hub.broadcast_threadsafe({"type": "transcript", "text": txt, "accepted": accepted}),
    )

    _stats_stop.clear()
    _stats_thread = threading.Thread(target=_stats_monitor_loop, name="jarvis-stats", daemon=True)
    _stats_thread.start()

    if settings.voice_enabled:
        voice_manager.start()

    if settings.tts_enabled:
        def _startup_greet() -> None:
            time.sleep(1.2)
            if not emergency_stop.is_stopped:
                msg = (
                    f"JARVIS 3.0 online, {settings.user_title}. All systems operational. Hukum karo, kya karna hai?"
                    if settings.has_api_key
                    else f"JARVIS online, {settings.user_title}. Saare systems ready hain. Hukum karo, kya karna hai?"
                )
                tts.speak(msg)

        threading.Thread(target=_startup_greet, name="jarvis-startup-greet", daemon=True).start()

    yield

    _stats_stop.set()
    voice_manager.stop()
    try:
        browser.close()
    except Exception:
        pass


app = FastAPI(title="JARVIS 3.0 Backend", version=__version__, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1", "http://localhost"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "online",
        "name": settings.assistant_name,
        "version": __version__,
        "has_api_key": settings.has_api_key,
        "voice_running": voice_manager.is_running,
        "emergency_stopped": emergency_stop.is_stopped,
    }


@app.get("/api/state")
def get_state() -> dict[str, Any]:
    return {
        "session_id": active_session_id,
        "state": hub.current_state.value,
        "detail": hub.state_detail,
        "voice_running": voice_manager.is_running,
        "continuous_active": voice_manager.in_continuous_window,
        "speaking": tts.is_speaking,
        "emergency_stopped": emergency_stop.is_stopped,
        "pending_confirmations": confirmation_manager.list_pending(),
        "settings": settings.to_public_dict(),
    }


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    return await asyncio.to_thread(_execute_chat, req.message, req.source, req.speak, req.session_id)


@app.get("/api/messages")
def get_messages(session_id: Optional[str] = None, limit: int = 80) -> dict[str, Any]:
    sid = session_id or active_session_id
    return {"session_id": sid, "messages": db.get_messages(sid, limit=limit)}


@app.post("/api/messages/clear")
def clear_messages() -> dict[str, Any]:
    db.clear_session_messages(active_session_id)
    return {"success": True, "session_id": active_session_id}


@app.get("/api/history")
def get_history(limit: int = 60) -> dict[str, Any]:
    return {"history": db.get_command_history(limit=limit)}


@app.delete("/api/history")
def clear_history() -> dict[str, Any]:
    db.clear_command_history()
    return {"success": True}


@app.get("/api/system/stats")
def system_stats() -> dict[str, Any]:
    return sys_mod.get_system_stats()


@app.get("/api/system/processes")
def system_processes(limit: int = 10, sort_by: str = "memory") -> dict[str, Any]:
    return sys_mod.get_top_processes(limit=limit, sort_by=sort_by)


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    return settings.to_public_dict()


@app.post("/api/settings")
def update_settings(req: SettingsUpdateRequest) -> dict[str, Any]:
    changed = settings.apply_updates(req.settings)
    for k in changed:
        db.save_setting(k, getattr(settings, k))

    if req.openai_api_key is not None and req.openai_api_key.strip():
        save_env_key("OPENAI_API_KEY", req.openai_api_key.strip())
    if "openai_base_url" in changed:
        save_env_key("OPENAI_BASE_URL", settings.openai_base_url)
    if "openai_model" in changed:
        save_env_key("OPENAI_MODEL", settings.openai_model)

    # Sync live voice listener state
    if settings.voice_enabled and not voice_manager.is_running:
        voice_manager.start()
    elif not settings.voice_enabled and voice_manager.is_running:
        voice_manager.stop()

    public = settings.to_public_dict()
    hub.broadcast_threadsafe({"type": "settings_updated", "data": public})
    return {"success": True, "changed": changed, "settings": public}


@app.get("/api/memories")
def get_memories() -> dict[str, Any]:
    return {"memories": db.get_memories()}


@app.delete("/api/memories/{key}")
def delete_memory(key: str) -> dict[str, Any]:
    db.delete_memory(key)
    return {"success": True}


@app.get("/api/logs")
def get_logs(limit: int = 100) -> dict[str, Any]:
    return {"logs": db.get_action_logs(limit=limit)}


@app.post("/api/voice/toggle")
def voice_toggle(req: VoiceToggleRequest) -> dict[str, Any]:
    if req.enabled is not None:
        settings.voice_enabled = req.enabled
        db.save_setting("voice_enabled", req.enabled)
        if req.enabled:
            voice_manager.start()
        else:
            voice_manager.stop()
    if req.tts_enabled is not None:
        settings.tts_enabled = req.tts_enabled
        db.save_setting("tts_enabled", req.tts_enabled)
        if not req.tts_enabled:
            tts.stop()
    if req.continuous_mode is not None:
        settings.continuous_mode = req.continuous_mode
        db.save_setting("continuous_mode", req.continuous_mode)

    return {
        "voice_enabled": settings.voice_enabled,
        "voice_running": voice_manager.is_running,
        "tts_enabled": settings.tts_enabled,
        "continuous_mode": settings.continuous_mode,
    }


@app.post("/api/voice/ptt")
def voice_ptt() -> dict[str, Any]:
    if emergency_stop.is_stopped:
        emergency_stop.reset()
    voice_manager.trigger_push_to_talk()
    return {"success": True, "message": "Listening for command..."}


@app.post("/api/voice/interrupt")
def voice_interrupt() -> dict[str, Any]:
    voice_manager.interrupt()
    return {"success": True, "message": "Interrupted."}


@app.post("/api/confirm")
def confirm_action(req: ConfirmationDecision) -> dict[str, Any]:
    ok = confirmation_manager.resolve(req.request_id, req.approved)
    if not ok:
        raise HTTPException(status_code=404, detail="Confirmation request not found or already resolved.")
    hub.set_state(AssistantState.THINKING if req.approved else AssistantState.IDLE, "Processing approved action..." if req.approved else "Action denied")
    return {"success": True, "request_id": req.request_id, "approved": req.approved}


@app.post("/api/emergency-stop")
def trigger_emergency_stop() -> dict[str, Any]:
    emergency_stop.trigger()
    tts.stop()
    hub.set_state(AssistantState.STOPPED, "EMERGENCY STOP ACTIVE")
    hub.broadcast_threadsafe({"type": "emergency_stop", "active": True})
    return {"success": True, "stopped": True}


@app.post("/api/emergency-reset")
def reset_emergency_stop() -> dict[str, Any]:
    emergency_stop.reset()
    hub.set_state(AssistantState.IDLE, f"Systems restored — say '{settings.wake_word}'")
    hub.broadcast_threadsafe({"type": "emergency_stop", "active": False})
    return {"success": True, "stopped": False}


@app.get("/api/permissions")
def api_get_permissions() -> dict[str, Any]:
    return {"permissions": get_all_permissions(db.get_permissions())}


@app.post("/api/permissions")
def api_set_permissions(payload: dict[str, bool]) -> dict[str, Any]:
    for cap, enabled in payload.items():
        db.set_permission(cap, bool(enabled))
    return {"success": True, "permissions": get_all_permissions(db.get_permissions())}


@app.get("/api/memories")
def api_get_memories() -> dict[str, Any]:
    return {"memories": db.get_memories()}


@app.post("/api/memories")
def api_save_memory(payload: dict[str, Any]) -> dict[str, Any]:
    key = str(payload.get("key", "")).strip()
    val = str(payload.get("value", "")).strip()
    cat = str(payload.get("category", "general")).strip() or "general"
    if not key or not val:
        raise HTTPException(status_code=400, detail="key and value are required.")
    db.set_memory(key, val, cat)
    return {"success": True, "key": key.lower(), "value": val}


@app.delete("/api/memories/{key}")
def api_delete_memory(key: str) -> dict[str, Any]:
    db.delete_memory(key)
    return {"success": True, "key": key}


@app.get("/api/reminders")
def api_get_reminders(include_done: bool = True) -> dict[str, Any]:
    return reminders_mod.list_reminders(include_done=include_done)


@app.post("/api/reminders")
def api_add_reminder(payload: dict[str, Any]) -> dict[str, Any]:
    text = str(payload.get("text", "")).strip()
    when = str(payload.get("when", "")).strip()
    if not text:
        raise HTTPException(status_code=400, detail="text is required.")
    return reminders_mod.add_reminder(text, when)


@app.delete("/api/reminders/{reminder_id}")
def api_delete_reminder(reminder_id: int) -> dict[str, Any]:
    return reminders_mod.delete_reminder(reminder_id)


@app.get("/api/apps/frequent")
def api_frequent_apps(limit: int = 10) -> dict[str, Any]:
    return {"apps": db.get_frequent_apps(limit=limit)}


@app.get("/api/hardware")
def api_hardware() -> dict[str, Any]:
    return check_hardware()


@app.get("/api/routines")
def api_get_routines() -> dict[str, Any]:
    return {"routines": routines_mod.routines_store.list_routines()}


@app.post("/api/routines")
def api_save_routine(payload: dict[str, Any]) -> dict[str, Any]:
    return routines_mod.routines_store.save_routine(
        str(payload.get("name", "")),
        str(payload.get("trigger_phrase", "")),
        list(payload.get("steps", [])),
    )


@app.delete("/api/routines/{routine_id}")
def api_delete_routine(routine_id: int) -> dict[str, Any]:
    return routines_mod.routines_store.delete_routine(routine_id)


@app.post("/api/undo")
def api_undo() -> dict[str, Any]:
    return undo_mod.undo_last_action()


@app.websocket("/ws/events")
async def websocket_events(ws: WebSocket) -> None:
    await hub.connect(ws)
    try:
        while True:
            # Keep connection alive; ignore ping messages from client
            await ws.receive_text()
    except WebSocketDisconnect:
        hub.disconnect(ws)
    except Exception:
        hub.disconnect(ws)
