"""Natural Text-to-Speech engine: edge-tts neural voices with pyttsx3 offline fallback and instant interruption."""

from __future__ import annotations

import asyncio
import ctypes
import math
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Callable, Optional

from jarvis.config import TEMP_AUDIO_DIR, settings


def prepare_speech_text(text: str, max_chars: int = 750) -> str:
    """Clean markdown, code blocks, URLs, and symbols so spoken audio sounds natural."""
    if not text:
        return ""
    # Replace fenced code blocks with a brief spoken cue
    cleaned = re.sub(r"```[\s\S]*?```", " I have displayed the code on screen, sir. ", text)
    # Remove inline backticks, bold/italic markers, headers
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"[#*_~>|]+", " ", cleaned)
    # Simplify markdown links [label](url) -> label
    cleaned = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", cleaned)
    # Remove raw URLs
    cleaned = re.sub(r"https?://\S+", "the link shown on screen", cleaned)
    # Remove parenthetical notes starting with _(Note:
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_chars:
        cut = cleaned[:max_chars]
        last_dot = max(cut.rfind("."), cut.rfind("।"), cut.rfind("!"), cut.rfind("?"))
        if last_dot > 120:
            cut = cut[: last_dot + 1]
        cleaned = cut + " I've put the remaining details on screen."
    return cleaned


def has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in text)


_HINGLISH_TTS_RE = re.compile(
    r"\b(ji|hoon|hai|hain|raha|rahi|rahe|kar|karo|kardiya|diya|gaya|gayi|banao|bana|kholo|khol|band|naam|par|pe|mein|batao|batayein|nahi|haan|mera|meri|aaj|abhi|samay|awaz|dhanyawad|shukriya|bhai|yaar|theek|accha|darling|haal|mazaa|maza|dost|suno|yaad|bol|boliye|shandaar|badiya|mast|chalo|hukum|poora|ekdum|dhamaka|chal)\b",
    flags=re.I,
)


def is_hindi_or_hinglish(text: str) -> bool:
    return has_devanagari(text) or bool(_HINGLISH_TTS_RE.search(text))


class SpeechSynthesizer:
    """Thread-safe neural TTS engine with instant stop/interruption and level callbacks."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._is_speaking = False
        self._worker: Optional[threading.Thread] = None
        self._on_state: Optional[Callable[[bool], None]] = None
        self._on_level: Optional[Callable[[float], None]] = None
        self._mci_alias: Optional[str] = None
        self._pygame_ready = False
        self._pyttsx_engine = None

    def set_callbacks(
        self,
        on_state: Optional[Callable[[bool], None]] = None,
        on_level: Optional[Callable[[float], None]] = None,
    ) -> None:
        self._on_state = on_state
        self._on_level = on_level

    @property
    def is_speaking(self) -> bool:
        return self._is_speaking

    def _emit_state(self, speaking: bool) -> None:
        self._is_speaking = speaking
        if self._on_state:
            try:
                self._on_state(speaking)
            except Exception:
                pass
        if not speaking and self._on_level:
            try:
                self._on_level(0.0)
            except Exception:
                pass

    def _emit_level(self, level: float) -> None:
        if self._on_level:
            try:
                self._on_level(max(0.0, min(1.0, level)))
            except Exception:
                pass

    def stop(self) -> None:
        """Immediately interrupt active speech output."""
        self._stop_event.set()
        try:
            if self._pygame_ready:
                import pygame

                if pygame.mixer.get_init():
                    pygame.mixer.music.stop()
                    pygame.mixer.music.unload()
        except Exception:
            pass
        if self._mci_alias:
            try:
                ctypes.windll.winmm.mciSendStringW(f"stop {self._mci_alias}", None, 0, None)
                ctypes.windll.winmm.mciSendStringW(f"close {self._mci_alias}", None, 0, None)
            except Exception:
                pass
            self._mci_alias = None
        if self._pyttsx_engine is not None:
            try:
                self._pyttsx_engine.stop()
            except Exception:
                pass

    def speak(self, text: str, blocking: bool = False) -> None:
        """Speak text aloud using neural voice (edge-tts) or pyttsx3 fallback."""
        if not settings.tts_enabled:
            return
        spoken = prepare_speech_text(text)
        if not spoken:
            return

        # Cancel any prior speech before starting the new utterance
        self.stop()
        if self._worker and self._worker.is_alive() and self._worker is not threading.current_thread():
            self._worker.join(timeout=1.5)

        self._stop_event.clear()

        if blocking:
            self._speak_impl(spoken)
        else:
            self._worker = threading.Thread(target=self._speak_impl, args=(spoken,), name="jarvis-tts", daemon=True)
            self._worker.start()

    def _speak_impl(self, spoken: str) -> None:
        with self._lock:
            self._emit_state(True)
            try:
                if settings.tts_engine == "pyttsx3":
                    self._speak_pyttsx3(spoken)
                else:
                    ok = self._speak_edge_tts(spoken)
                    if not ok and not self._stop_event.is_set():
                        self._speak_pyttsx3(spoken)
            except Exception:
                if not self._stop_event.is_set():
                    try:
                        self._speak_pyttsx3(spoken)
                    except Exception:
                        pass
            finally:
                self._emit_state(False)

    def _speak_edge_tts(self, text: str) -> bool:
        mp3_path = TEMP_AUDIO_DIR / f"tts_{uuid.uuid4().hex[:10]}.mp3"
        # ALWAYS use ONE consistent voice so JARVIS never flip-flops between British & Indian voices!
        # hi-IN-MadhurNeural speaks English, Hindi, AND Hinglish naturally in a single steady voice.
        voice = settings.tts_voice_hi or "hi-IN-MadhurNeural"
        try:
            import edge_tts

            async def _synth() -> None:
                comm = edge_tts.Communicate(text=text, voice=voice, rate=settings.tts_rate)
                await comm.save(str(mp3_path))

            # Retry once quickly before falling back to robotic pyttsx3
            for attempt in range(2):
                if self._stop_event.is_set():
                    return False
                try:
                    asyncio.run(_synth())
                    if mp3_path.exists() and mp3_path.stat().st_size > 0:
                        break
                except Exception:
                    if attempt == 1:
                        return False
                    time.sleep(0.15)

            if self._stop_event.is_set() or not mp3_path.exists() or mp3_path.stat().st_size == 0:
                return False

            played = self._play_mp3_pygame(mp3_path)
            if not played and not self._stop_event.is_set():
                played = self._play_mp3_mci(mp3_path)
            return played
        except Exception:
            return False
        finally:
            try:
                if mp3_path.exists():
                    mp3_path.unlink()
            except OSError:
                pass

    def _play_mp3_pygame(self, path: Path) -> bool:
        try:
            import os

            os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
            import pygame

            if not self._pygame_ready or not pygame.mixer.get_init():
                pygame.mixer.init()
                self._pygame_ready = True

            pygame.mixer.music.load(str(path))
            pygame.mixer.music.play()
            t0 = time.time()
            while pygame.mixer.music.get_busy():
                if self._stop_event.is_set():
                    pygame.mixer.music.stop()
                    pygame.mixer.music.unload()
                    return True
                # Smooth reactive pulse for UI AI core during speech
                elapsed = time.time() - t0
                lvl = 0.42 + 0.35 * abs(math.sin(elapsed * 9.5)) * (0.65 + 0.35 * abs(math.sin(elapsed * 3.1)))
                self._emit_level(lvl)
                time.sleep(0.05)
            pygame.mixer.music.unload()
            return True
        except Exception:
            return False

    def _play_mp3_mci(self, path: Path) -> bool:
        """Windows built-in MCI MP3 playback fallback (no extra dependencies)."""
        try:
            alias = f"jarvis_{uuid.uuid4().hex[:8]}"
            self._mci_alias = alias
            mci = ctypes.windll.winmm.mciSendStringW
            open_res = mci(f'open "{path}" type mpegvideo alias {alias}', None, 0, None)
            if open_res != 0:
                self._mci_alias = None
                return False
            mci(f"play {alias}", None, 0, None)
            buf = ctypes.create_unicode_buffer(64)
            t0 = time.time()
            while True:
                if self._stop_event.is_set():
                    break
                mci(f"status {alias} mode", buf, 64, None)
                if buf.value.strip().lower() != "playing":
                    break
                elapsed = time.time() - t0
                self._emit_level(0.4 + 0.35 * abs(math.sin(elapsed * 8.5)))
                time.sleep(0.06)
            mci(f"stop {alias}", None, 0, None)
            mci(f"close {alias}", None, 0, None)
            self._mci_alias = None
            return True
        except Exception:
            self._mci_alias = None
            return False

    def _speak_pyttsx3(self, text: str) -> None:
        import pyttsx3

        engine = pyttsx3.init()
        self._pyttsx_engine = engine
        try:
            engine.setProperty("rate", 178)
            engine.setProperty("volume", 1.0)
            voices = engine.getProperty("voices") or []
            for v in voices:
                name_low = (getattr(v, "name", "") or "").lower()
                if any(k in name_low for k in ("david", "george", "ravi", "mark", "zira")):
                    engine.setProperty("voice", v.id)
                    break
            if not self._stop_event.is_set():
                engine.say(text)
                engine.runAndWait()
        finally:
            self._pyttsx_engine = None


tts = SpeechSynthesizer()
