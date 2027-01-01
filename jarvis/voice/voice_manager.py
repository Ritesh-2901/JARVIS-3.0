"""Voice Manager: wake-word detection ('Hey Jarvis'), continuous conversation, and barge-in interruption."""

from __future__ import annotations

import re
import threading
import time
from typing import Callable, Optional

from jarvis.config import settings
from jarvis.models import AssistantState
from jarvis.security import emergency_stop
from jarvis.voice.stt import stt
from jarvis.voice.tts import tts

WAKE_VARIANTS = [
    r"\bhey\s+jarvis\b",
    r"\bhi\s+jarvis\b",
    r"\bok\s+jarvis\b",
    r"\bhello\s+jarvis\b",
    r"\bjarvis\b",
    r"हे\s*जार्विस",
    r"जार्विस",
]


def is_windows_workstation_locked() -> bool:
    """Detect whether the Windows desktop is locked (pauses listening & automation safely)."""
    try:
        import ctypes

        user32 = ctypes.windll.user32
        hdesk = user32.OpenInputDesktop(0, False, 0x0100)  # DESKTOP_SWITCHDESKTOP
        if not hdesk:
            return True
        user32.CloseDesktop(hdesk)
        return False
    except Exception:
        return False


def is_emergency_stop_phrase(transcript: str) -> bool:
    low = transcript.strip().lower().strip(".,!? ")
    if low in {"ruko", "ruk", "bas", "stop", "रुको", "रुक", "बस"}:
        return True
    return bool(
        re.search(
            r"\b(jarvis\s+stop|stop\s+jarvis|emergency\s+stop|jarvis\s+ruko|jarvis\s+bas|जार्विस\s+स्टॉप|जार्विस\s+रुक|रुको\s+जार्विस)\b",
            low,
        )
    )


def extract_wake_command(transcript: str) -> tuple[bool, str]:
    """Check if transcript contains the wake word. Returns (detected, trailing_command)."""
    text = transcript.strip()
    if not text:
        return False, ""

    # Include configured custom wake word first
    custom = re.escape(settings.wake_word.strip().lower())
    patterns = ([rf"\b{custom}\b"] if custom else []) + WAKE_VARIANTS

    for pat in patterns:
        m = re.search(pat, text, flags=re.I)
        if m:
            trailing = (text[: m.start()] + " " + text[m.end() :]).strip(" ,.!?:-")
            # Prefer text immediately after wake word if present
            after = text[m.end() :].strip(" ,.!?:-")
            return True, after if after else trailing
    return False, ""


class VoiceManager:
    """Runs background voice listener loop with wake word, continuous conversation, and interrupt support."""

    def __init__(self) -> None:
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._paused = False
        self._ptt_active = False
        self._active_until = 0.0
        self._busy_processing = False
        self._on_command: Optional[Callable[[str], None]] = None
        self._on_state: Optional[Callable[[AssistantState, str], None]] = None
        self._on_level: Optional[Callable[[float, str], None]] = None
        self._on_transcript: Optional[Callable[[str, bool], None]] = None

        tts.set_callbacks(on_state=self._handle_tts_state, on_level=lambda lv: self._emit_level(lv, "tts"))
        emergency_stop.register_callback(self.interrupt)

    def configure(
        self,
        on_command: Callable[[str], None],
        on_state: Callable[[AssistantState, str], None],
        on_level: Callable[[float, str], None],
        on_transcript: Optional[Callable[[str, bool], None]] = None,
    ) -> None:
        self._on_command = on_command
        self._on_state = on_state
        self._on_level = on_level
        self._on_transcript = on_transcript

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def in_continuous_window(self) -> bool:
        return settings.continuous_mode and time.time() < self._active_until

    def extend_conversation(self) -> None:
        if settings.continuous_mode:
            self._active_until = time.time() + max(5, settings.continuous_timeout_sec)

    def _emit_state(self, state: AssistantState, detail: str = "") -> None:
        if self._on_state:
            try:
                self._on_state(state, detail)
            except Exception:
                pass

    def _emit_level(self, level: float, source: str) -> None:
        if self._on_level:
            try:
                self._on_level(level, source)
            except Exception:
                pass

    def _handle_tts_state(self, speaking: bool) -> None:
        if speaking:
            self._emit_state(AssistantState.SPEAKING, "Speaking...")
        else:
            if not self._busy_processing and not emergency_stop.is_stopped:
                if self.in_continuous_window:
                    self._emit_state(AssistantState.LISTENING, "Continuous mode active")
                else:
                    self._emit_state(AssistantState.IDLE, "Standby — say 'Hey Jarvis'")

    def set_processing(self, busy: bool) -> None:
        self._busy_processing = busy
        if busy:
            self._emit_state(AssistantState.THINKING, "Processing...")
        else:
            self.extend_conversation()

    def start(self) -> bool:
        if self._running:
            return True
        if not settings.voice_enabled:
            return False
        self._running = True
        self._paused = False
        self._thread = threading.Thread(target=self._loop, name="jarvis-voice-loop", daemon=True)
        self._thread.start()
        self._emit_state(AssistantState.IDLE, f"Say '{settings.wake_word}'")
        return True

    def stop(self) -> None:
        self._running = False
        self._active_until = 0.0
        tts.stop()
        self._emit_state(AssistantState.IDLE, "Microphone off")

    def interrupt(self) -> None:
        """Stop JARVIS speaking immediately (barge-in)."""
        tts.stop()
        self.extend_conversation()
        if not emergency_stop.is_stopped:
            self._emit_state(AssistantState.LISTENING, "Interrupted — listening")

    def trigger_push_to_talk(self) -> None:
        """Start a single immediate voice command capture (pauses background loop so mic never conflicts)."""
        if self._ptt_active:
            return

        def _ptt() -> None:
            self._ptt_active = True
            try:
                if tts.is_speaking:
                    tts.stop()
                # Give background loop a brief moment to release InputStream cleanly
                time.sleep(0.12)
                self._emit_state(AssistantState.LISTENING, "Listening... boliye")
                text = stt.listen_once(
                    stop_flag=lambda: emergency_stop.is_stopped,
                    on_level=lambda lv: self._emit_level(lv, "mic"),
                )
                if text and is_emergency_stop_phrase(text):
                    emergency_stop.trigger()
                    tts.stop()
                    self._emit_state(AssistantState.STOPPED, "EMERGENCY STOP ('Jarvis Stop')")
                    return
                if text and self._on_command:
                    if self._on_transcript:
                        self._on_transcript(text, True)
                    self.extend_conversation()
                    self._on_command(text)
                elif not self._busy_processing:
                    self._emit_state(AssistantState.IDLE, "Didn't catch that — try again")
            finally:
                self._ptt_active = False

        threading.Thread(target=_ptt, name="jarvis-ptt", daemon=True).start()

    def _loop(self) -> None:
        while self._running:
            if not settings.voice_enabled or emergency_stop.is_stopped or self._paused or self._ptt_active:
                time.sleep(0.15)
                continue
            if is_windows_workstation_locked():
                time.sleep(1.5)
                continue

            if self._busy_processing:
                time.sleep(0.15)
                continue

            # If JARVIS is speaking, pause capture to avoid self-triggering echo unless barge-in is triggered manually
            if tts.is_speaking:
                time.sleep(0.15)
                continue

            active = self.in_continuous_window
            if active:
                self._emit_state(AssistantState.LISTENING, "Listening (continuous)")
            else:
                self._emit_state(AssistantState.IDLE, f"Standby — say '{settings.wake_word}'")

            wav = stt.record_utterance(
                max_duration=16.0,
                silence_duration=1.05,
                wait_for_speech_sec=3.5 if active else 2.5,
                stop_flag=lambda: (
                    not self._running
                    or not settings.voice_enabled
                    or emergency_stop.is_stopped
                    or tts.is_speaking
                    or self._busy_processing
                    or self._ptt_active
                ),
                on_level=lambda lv: self._emit_level(lv, "mic"),
            )
            if not wav or self._ptt_active:
                continue

            transcript = stt.transcribe(wav)
            if not transcript:
                continue

            # Voice emergency stop works IMMEDIATELY at any time (even outside continuous window!)
            if is_emergency_stop_phrase(transcript):
                emergency_stop.trigger()
                tts.stop()
                if self._on_transcript:
                    self._on_transcript("[EMERGENCY STOP]", True)
                self._emit_state(AssistantState.STOPPED, "EMERGENCY STOP ('Jarvis Stop')")
                continue

            if active:
                # In continuous mode, treat any utterance directly as a command (strip wake word if user repeated it)
                detected, after = extract_wake_command(transcript)
                cmd = after if (detected and after) else transcript
                if self._on_transcript:
                    self._on_transcript(cmd, True)
                self.extend_conversation()
                if self._on_command:
                    self._on_command(cmd)
            else:
                detected, trailing = extract_wake_command(transcript)
                if not detected:
                    if self._on_transcript:
                        self._on_transcript(transcript, False)
                    continue

                self.extend_conversation()
                if trailing:
                    if self._on_transcript:
                        self._on_transcript(trailing, True)
                    if self._on_command:
                        self._on_command(trailing)
                else:
                    # Acknowledge wake word and keep continuous window open for the command
                    tts.speak(f"Yes, {settings.user_title}? I'm listening.")
                    if self._on_transcript:
                        self._on_transcript(f"[{settings.wake_word}]", True)


voice_manager = VoiceManager()
