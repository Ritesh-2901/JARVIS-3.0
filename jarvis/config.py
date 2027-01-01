"""Centralized configuration for JARVIS 3.0."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Base directories
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
SCREENSHOTS_DIR = DATA_DIR / "screenshots"
DOWNLOADS_DIR = DATA_DIR / "downloads"
LOGS_DIR = DATA_DIR / "logs"
TEMP_AUDIO_DIR = DATA_DIR / "audio_tmp"
DB_PATH = DATA_DIR / "jarvis.db"
ENV_PATH = PROJECT_ROOT / ".env"

for _d in (DATA_DIR, SCREENSHOTS_DIR, DOWNLOADS_DIR, LOGS_DIR, TEMP_AUDIO_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Load .env without overriding already-set system environment variables
load_dotenv(dotenv_path=ENV_PATH, override=False)


def _env_bool(key: str, default: bool) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(key: str, default: int) -> int:
    val = os.getenv(key)
    if val is None:
        return default
    try:
        return int(val.strip())
    except ValueError:
        return default


def _env_float(key: str, default: float) -> float:
    val = os.getenv(key)
    if val is None:
        return default
    try:
        return float(val.strip())
    except ValueError:
        return default


@dataclass
class Settings:
    """Runtime settings for JARVIS 3.0. Secret API keys stay in env vars."""

    # Server
    host: str = field(default_factory=lambda: os.getenv("JARVIS_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: _env_int("JARVIS_PORT", 8765))

    # AI Brain
    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    openai_base_url: str = field(default_factory=lambda: os.getenv("OPENAI_BASE_URL", ""))
    max_history_messages: int = field(default_factory=lambda: _env_int("MAX_HISTORY_MESSAGES", 12))
    max_tool_steps: int = field(default_factory=lambda: _env_int("MAX_TOOL_STEPS", 8))
    temperature: float = field(default_factory=lambda: _env_float("OPENAI_TEMPERATURE", 0.35))

    # Voice
    wake_word: str = field(default_factory=lambda: os.getenv("WAKE_WORD", "hey jarvis"))
    voice_enabled: bool = field(default_factory=lambda: _env_bool("VOICE_ENABLED", True))
    tts_enabled: bool = field(default_factory=lambda: _env_bool("TTS_ENABLED", True))
    tts_engine: str = field(default_factory=lambda: os.getenv("TTS_ENGINE", "edge"))  # edge | pyttsx3
    tts_voice_en: str = field(default_factory=lambda: os.getenv("TTS_VOICE_EN", "hi-IN-MadhurNeural"))
    tts_voice_hi: str = field(default_factory=lambda: os.getenv("TTS_VOICE_HI", "hi-IN-MadhurNeural"))
    tts_rate: str = field(default_factory=lambda: os.getenv("TTS_RATE", "+10%"))
    stt_engine: str = field(default_factory=lambda: os.getenv("STT_ENGINE", "auto"))  # auto | whisper | google
    stt_language: str = field(default_factory=lambda: os.getenv("STT_LANGUAGE", "en-IN"))
    continuous_mode: bool = field(default_factory=lambda: _env_bool("CONTINUOUS_MODE", True))
    continuous_timeout_sec: int = field(default_factory=lambda: _env_int("CONTINUOUS_TIMEOUT_SEC", 30))
    barge_in_enabled: bool = field(default_factory=lambda: _env_bool("BARGE_IN_ENABLED", True))
    mic_energy_threshold: float = field(default_factory=lambda: _env_float("MIC_ENERGY_THRESHOLD", 0.02))
    sample_rate: int = 16000

    # Browser
    browser_headless: bool = field(default_factory=lambda: _env_bool("BROWSER_HEADLESS", False))
    browser_channel: str = field(default_factory=lambda: os.getenv("BROWSER_CHANNEL", "chrome"))

    # Assistant persona
    user_title: str = field(default_factory=lambda: os.getenv("USER_TITLE", "sir"))
    assistant_name: str = "JARVIS 3.0"
    default_projects_dir: str = field(
        default_factory=lambda: os.getenv("PROJECTS_DIR", str(Path.home() / "Documents" / "JARVIS_Projects"))
    )

    # Security
    confirm_sensitive_actions: bool = True
    command_timeout_sec: int = field(default_factory=lambda: _env_int("COMMAND_TIMEOUT_SEC", 60))

    @property
    def openai_api_key(self) -> str:
        """Read API key dynamically from environment; never persist in SQLite."""
        return os.getenv("OPENAI_API_KEY", "").strip()

    @property
    def has_api_key(self) -> bool:
        return bool(self.openai_api_key)

    @property
    def masked_api_key(self) -> str:
        key = self.openai_api_key
        if not key:
            return ""
        if len(key) <= 10:
            return "*" * len(key)
        return f"{key[:5]}...{key[-4:]}"

    def to_public_dict(self) -> dict:
        """Safe dictionary with no secrets exposed."""
        return {
            "host": self.host,
            "port": self.port,
            "openai_model": self.openai_model,
            "openai_base_url": self.openai_base_url,
            "has_api_key": self.has_api_key,
            "masked_api_key": self.masked_api_key,
            "max_history_messages": self.max_history_messages,
            "max_tool_steps": self.max_tool_steps,
            "wake_word": self.wake_word,
            "voice_enabled": self.voice_enabled,
            "tts_enabled": self.tts_enabled,
            "tts_engine": self.tts_engine,
            "tts_voice_en": self.tts_voice_en,
            "tts_voice_hi": self.tts_voice_hi,
            "tts_rate": self.tts_rate,
            "stt_engine": self.stt_engine,
            "stt_language": self.stt_language,
            "continuous_mode": self.continuous_mode,
            "continuous_timeout_sec": self.continuous_timeout_sec,
            "barge_in_enabled": self.barge_in_enabled,
            "mic_energy_threshold": self.mic_energy_threshold,
            "browser_headless": self.browser_headless,
            "user_title": self.user_title,
            "assistant_name": self.assistant_name,
            "default_projects_dir": self.default_projects_dir,
            "confirm_sensitive_actions": self.confirm_sensitive_actions,
            "command_timeout_sec": self.command_timeout_sec,
        }

    def apply_updates(self, updates: dict) -> list[str]:
        """Update allowed non-secret fields from a dict. Returns list of updated keys."""
        allowed = {
            "openai_model",
            "openai_base_url",
            "max_history_messages",
            "max_tool_steps",
            "wake_word",
            "voice_enabled",
            "tts_enabled",
            "tts_engine",
            "tts_voice_en",
            "tts_voice_hi",
            "tts_rate",
            "stt_engine",
            "stt_language",
            "continuous_mode",
            "continuous_timeout_sec",
            "barge_in_enabled",
            "mic_energy_threshold",
            "browser_headless",
            "user_title",
            "default_projects_dir",
            "confirm_sensitive_actions",
            "command_timeout_sec",
        }
        changed: list[str] = []
        for k, v in updates.items():
            if k not in allowed or v is None:
                continue
            current = getattr(self, k)
            try:
                if isinstance(current, bool):
                    coerced = v if isinstance(v, bool) else str(v).strip().lower() in {"1", "true", "yes", "on"}
                elif isinstance(current, int):
                    coerced = int(v)
                elif isinstance(current, float):
                    coerced = float(v)
                else:
                    coerced = str(v)
                setattr(self, k, coerced)
                changed.append(k)
            except (TypeError, ValueError):
                continue
        return changed


def save_env_key(key: str, value: str) -> None:
    """Safely write or update an environment variable in runtime and .env file."""
    allowed_env_keys = {"OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL"}
    if key not in allowed_env_keys:
        raise ValueError(f"Updating env key '{key}' is not allowed.")
    os.environ[key] = value.strip()

    lines: list[str] = []
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines()

    found = False
    new_lines: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith(f"{key}="):
            new_lines.append(f"{key}={value.strip()}")
            found = True
        else:
            new_lines.append(line)
    if not found:
        new_lines.append(f"{key}={value.strip()}")

    ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


# Singleton runtime settings instance
settings = Settings()
