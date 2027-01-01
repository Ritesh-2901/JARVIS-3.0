"""Speech-to-Text engine using sounddevice (no PyAudio needed), Whisper API, and Google STT fallback."""

from __future__ import annotations

import io
import threading
import time
import wave
from typing import Callable, Optional

import numpy as np

from jarvis.config import settings


def _pcm_to_wav_bytes(pcm_int16: np.ndarray, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_int16.tobytes())
    return buf.getvalue()


class SpeechRecognizer:
    """Captures microphone audio with VAD and transcribes English, Hindi, and Hinglish."""

    def __init__(self) -> None:
        self._mic_lock = threading.Lock()
        self._client = None
        self._client_sig: tuple[str, str] = ("", "")

    def _get_openai_client(self):
        from openai import OpenAI

        sig = (settings.openai_api_key, settings.openai_base_url)
        if self._client is None or self._client_sig != sig:
            kwargs = {"api_key": settings.openai_api_key}
            if settings.openai_base_url.strip():
                kwargs["base_url"] = settings.openai_base_url.strip()
            self._client = OpenAI(**kwargs)
            self._client_sig = sig
        return self._client

    def record_utterance(
        self,
        max_duration: float = 20.0,
        silence_duration: float = 1.8,
        wait_for_speech_sec: float = 8.0,
        stop_flag: Optional[Callable[[], bool]] = None,
        on_level: Optional[Callable[[float], None]] = None,
    ) -> Optional[bytes]:
        """Record a single spoken phrase using RMS voice activity detection. Returns WAV bytes or None."""
        try:
            import sounddevice as sd
        except Exception:
            return None

        sr = settings.sample_rate
        block_dur = 0.05  # 50 ms frames
        block_size = int(sr * block_dur)
        threshold = max(0.005, float(settings.mic_energy_threshold))

        frames: list[np.ndarray] = []
        speech_started = False
        silence_elapsed = 0.0
        start_time = time.time()
        speech_start_time = 0.0

        if not self._mic_lock.acquire(timeout=1.2):
            return None
        try:
            with sd.InputStream(samplerate=sr, channels=1, dtype="float32", blocksize=block_size) as stream:
                while True:
                    if stop_flag and stop_flag():
                        return None
                    data, _overflow = stream.read(block_size)
                    mono = data[:, 0].copy()
                    rms = float(np.sqrt(np.mean(mono * mono)))
                    norm_level = min(1.0, rms / max(0.08, threshold * 6.0))
                    if on_level:
                        try:
                            on_level(norm_level)
                        except Exception:
                            pass

                    now = time.time()
                    if not speech_started:
                        # Keep small pre-roll buffer so start of word isn't clipped
                        frames.append(mono)
                        if len(frames) > 12:
                            frames.pop(0)
                        if rms >= threshold:
                            speech_started = True
                            speech_start_time = now
                            silence_elapsed = 0.0
                        elif now - start_time >= wait_for_speech_sec:
                            return None
                    else:
                        frames.append(mono)
                        # Gentler hold threshold so softer syllables & breathing don't cut off mid-sentence
                        if rms >= threshold * 0.48:
                            silence_elapsed = 0.0
                        else:
                            silence_elapsed += block_dur

                        if silence_elapsed >= silence_duration or (now - speech_start_time) >= max_duration:
                            break
        except Exception:
            return None
        finally:
            self._mic_lock.release()
            if on_level:
                try:
                    on_level(0.0)
                except Exception:
                    pass

        if not speech_started or not frames:
            return None

        audio = np.concatenate(frames)
        # Ignore ultra-short clicks (< 0.35s)
        if len(audio) < int(sr * 0.35):
            return None

        pcm = np.clip(audio * 32767.0, -32768, 32767).astype(np.int16)
        return _pcm_to_wav_bytes(pcm, sr)

    def transcribe(self, wav_bytes: bytes) -> str:
        """Transcribe WAV bytes using Whisper API (preferred) or Google SpeechRecognition fallback."""
        if not wav_bytes:
            return ""

        engine = settings.stt_engine.lower()
        base_low = (settings.openai_base_url or "").strip().lower()
        # Whisper endpoint only exists on OpenAI (empty base_url or api.openai.com), NOT on Gemini!
        whisper_supported = settings.has_api_key and (not base_low or "api.openai.com" in base_low)
        use_whisper = (engine == "whisper" and whisper_supported) or (engine == "auto" and whisper_supported)

        if use_whisper:
            text = self._transcribe_whisper(wav_bytes)
            if text:
                return text

        return self._transcribe_google(wav_bytes)

    def _transcribe_whisper(self, wav_bytes: bytes) -> str:
        try:
            client = self._get_openai_client()
            bio = io.BytesIO(wav_bytes)
            bio.name = "speech.wav"
            # Whisper auto-detects English, Hindi, and Hinglish seamlessly
            result = client.audio.transcriptions.create(
                model="whisper-1",
                file=bio,
                prompt="Hey Jarvis. Hindi, English, and Hinglish desktop commands like Chrome open karo, desktop par folder banao, YouTube par search karo, RAM kitni hai, file delete karo.",
            )
            return (getattr(result, "text", "") or "").strip()
        except Exception:
            return ""

    def _transcribe_google(self, wav_bytes: bytes) -> str:
        try:
            import speech_recognition as sr

            recognizer = sr.Recognizer()
            with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
                audio = recognizer.record(source)
            lang = settings.stt_language or "en-IN"
            text = recognizer.recognize_google(audio, language=lang)
            return (text or "").strip()
        except Exception:
            return ""

    def listen_once(
        self,
        stop_flag: Optional[Callable[[], bool]] = None,
        on_level: Optional[Callable[[float], None]] = None,
    ) -> str:
        wav = self.record_utterance(
            max_duration=18.0,
            silence_duration=1.15,
            wait_for_speech_sec=8.0,
            stop_flag=stop_flag,
            on_level=on_level,
        )
        if not wav:
            return ""
        return self.transcribe(wav)


stt = SpeechRecognizer()
