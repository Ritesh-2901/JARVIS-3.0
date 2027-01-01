"""Settings dialog to configure OpenAI API key, model, voice, wake word, and automation options."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from jarvis.ui.theme import PALETTE


PROVIDER_PRESETS: dict[str, tuple[str, str, str]] = {
    "Custom / Keep Current": ("", "", "Enter your OpenAI-compatible API key & URL."),
    "Google Gemini (FREE Key)": (
        "https://generativelanguage.googleapis.com/v1beta/openai/",
        "gemini-flash-lite-latest",
        "Free API key from: aistudio.google.com/apikey  (Best for Hinglish + Tools!)",
    ),
    "Groq (FREE & Super Fast)": (
        "https://api.groq.com/openai/v1",
        "llama-3.3-70b-versatile",
        "Free API key from: console.groq.com/keys  (Ultra-fast replies!)",
    ),
    "OpenAI (GPT-4o)": (
        "",
        "gpt-4o-mini",
        "API key from: platform.openai.com/api-keys",
    ),
    "OpenRouter (Free Models)": (
        "https://openrouter.ai/api/v1",
        "google/gemini-2.0-flash-exp:free",
        "Free API key from: openrouter.ai/keys",
    ),
    "Ollama (100% Local Offline)": (
        "http://127.0.0.1:11434/v1",
        "llama3.2",
        "No cost! Install Ollama locally and enter 'ollama' as API Key.",
    ),
}


class SettingsDialog(QDialog):
    """Live configuration panel synced with FastAPI /api/settings."""

    def __init__(self, current: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("JARVIS 3.0 — System Settings")
        self.setMinimumWidth(500)
        self.result_payload: dict[str, Any] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        title = QLabel("JARVIS SYSTEM CONFIGURATION")
        title.setStyleSheet(f"color:{PALETTE['cyan']}; font-size:15px; font-weight:700; letter-spacing:2px;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)

        self.provider_combo = QComboBox()
        self.provider_combo.addItems(list(PROVIDER_PRESETS.keys()))
        self.provider_combo.currentTextChanged.connect(self._on_provider_changed)
        form.addRow("AI Provider Preset:", self.provider_combo)

        self.provider_hint = QLabel("Pick Google Gemini (FREE) or Groq (FREE) for real Iron Man AI in Hinglish!")
        self.provider_hint.setStyleSheet(f"color:{PALETTE['emerald']}; font-size:11px;")
        self.provider_hint.setWordWrap(True)
        form.addRow("", self.provider_hint)

        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        masked = current.get("masked_api_key") or ""
        if current.get("has_api_key") and masked:
            self.api_key_edit.setPlaceholderText(f"Already saved: {masked} (leave blank to keep)")
            key_status = QLabel(f"✓ API key saved ({masked}) — leave blank to keep current key")
            key_status.setStyleSheet(f"color:{PALETTE['emerald']}; font-size:11px; font-weight:600;")
        else:
            self.api_key_edit.setPlaceholderText("Paste API key here (stored safely in .env)")
            key_status = QLabel("⚠ No API key saved yet")
            key_status.setStyleSheet(f"color:{PALETTE['amber']}; font-size:11px;")
        form.addRow("API Key:", self.api_key_edit)
        form.addRow("", key_status)

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.addItems([
            "gemini-flash-lite-latest",
            "gemini-flash-latest",
            "gemini-3.5-flash",
            "llama-3.3-70b-versatile",
            "gpt-4o-mini",
            "gpt-4o",
            "llama3.2",
        ])
        self.model_combo.setCurrentText(str(current.get("openai_model", "gpt-4o-mini")))
        form.addRow("AI Model:", self.model_combo)

        self.base_url_edit = QLineEdit(str(current.get("openai_base_url", "")))
        self.base_url_edit.setPlaceholderText("Optional OpenAI-compatible base URL")
        form.addRow("API Base URL:", self.base_url_edit)

        self.wake_edit = QLineEdit(str(current.get("wake_word", "hey jarvis")))
        form.addRow("Wake Word:", self.wake_edit)

        self.stt_combo = QComboBox()
        self.stt_combo.addItems(["auto", "whisper", "google"])
        self.stt_combo.setCurrentText(str(current.get("stt_engine", "auto")))
        form.addRow("Speech-to-Text:", self.stt_combo)

        self.stt_lang = QComboBox()
        self.stt_lang.setEditable(True)
        self.stt_lang.addItems(["en-IN", "hi-IN", "en-US", "en-GB"])
        self.stt_lang.setCurrentText(str(current.get("stt_language", "en-IN")))
        form.addRow("STT Language:", self.stt_lang)

        self.tts_engine_combo = QComboBox()
        self.tts_engine_combo.addItems(["edge", "pyttsx3"])
        self.tts_engine_combo.setCurrentText(str(current.get("tts_engine", "edge")))
        form.addRow("TTS Engine:", self.tts_engine_combo)

        self.voice_en_combo = QComboBox()
        self.voice_en_combo.setEditable(True)
        self.voice_en_combo.addItems([
            "en-GB-RyanNeural",
            "en-IN-PrabhatNeural",
            "en-US-AndrewMultilingualNeural",
            "en-US-GuyNeural",
            "en-IN-NeerjaNeural",
        ])
        self.voice_en_combo.setCurrentText(str(current.get("tts_voice_en", "en-GB-RyanNeural")))
        form.addRow("English/Hinglish Voice:", self.voice_en_combo)

        self.voice_hi_combo = QComboBox()
        self.voice_hi_combo.setEditable(True)
        self.voice_hi_combo.addItems(["hi-IN-MadhurNeural", "hi-IN-SwaraNeural"])
        self.voice_hi_combo.setCurrentText(str(current.get("tts_voice_hi", "hi-IN-MadhurNeural")))
        form.addRow("Hindi Voice:", self.voice_hi_combo)

        self.cont_spin = QSpinBox()
        self.cont_spin.setRange(5, 180)
        self.cont_spin.setValue(int(current.get("continuous_timeout_sec", 30)))
        self.cont_spin.setSuffix(" sec")
        form.addRow("Continuous Timeout:", self.cont_spin)

        self.thresh_spin = QDoubleSpinBox()
        self.thresh_spin.setRange(0.005, 0.25)
        self.thresh_spin.setSingleStep(0.005)
        self.thresh_spin.setDecimals(3)
        self.thresh_spin.setValue(float(current.get("mic_energy_threshold", 0.02)))
        form.addRow("Mic Sensitivity:", self.thresh_spin)

        self.projects_edit = QLineEdit(str(current.get("default_projects_dir", "")))
        form.addRow("Projects Folder:", self.projects_edit)

        self.chk_voice = QCheckBox("Enable wake-word voice listening")
        self.chk_voice.setChecked(bool(current.get("voice_enabled", True)))
        form.addRow("", self.chk_voice)

        self.chk_tts = QCheckBox("Always respond with voice (TTS)")
        self.chk_tts.setChecked(bool(current.get("tts_enabled", True)))
        form.addRow("", self.chk_tts)

        self.chk_cont = QCheckBox("Continuous conversation (no repeated wake word)")
        self.chk_cont.setChecked(bool(current.get("continuous_mode", True)))
        form.addRow("", self.chk_cont)

        self.chk_headless = QCheckBox("Run Playwright browser in headless mode")
        self.chk_headless.setChecked(bool(current.get("browser_headless", False)))
        form.addRow("", self.chk_headless)

        self.chk_confirm_delete = QCheckBox("Ask confirmation popup before deleting files")
        self.chk_confirm_delete.setChecked(bool(current.get("confirm_sensitive_actions", True)))
        form.addRow("", self.chk_confirm_delete)

        layout.addLayout(form)

        row = QHBoxLayout()
        row.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setAutoDefault(False)
        btn_cancel.setDefault(False)
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("Save Settings")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.setAutoDefault(True)
        btn_save.setDefault(True)
        btn_save.clicked.connect(self._on_save)
        row.addWidget(btn_save)
        row.addWidget(btn_cancel)
        layout.addLayout(row)

        # Auto-select matching preset based on currently saved Base URL
        cur_base = str(current.get("openai_base_url", "")).strip().rstrip("/").lower()
        for preset_name, (p_base, _p_model, p_hint) in PROVIDER_PRESETS.items():
            if preset_name == "Custom / Keep Current":
                continue
            if p_base.rstrip("/").lower() == cur_base:
                self.provider_combo.blockSignals(True)
                self.provider_combo.setCurrentText(preset_name)
                self.provider_combo.blockSignals(False)
                self.provider_hint.setText(p_hint)
                break

    def _on_provider_changed(self, preset_name: str) -> None:
        base_url, model, hint = PROVIDER_PRESETS.get(preset_name, ("", "", ""))
        if preset_name != "Custom / Keep Current":
            self.base_url_edit.setText(base_url)
            self.model_combo.setCurrentText(model)
        if hint:
            self.provider_hint.setText(hint)

    def _on_save(self) -> None:
        self.result_payload = {
            "settings": {
                "openai_model": self.model_combo.currentText().strip(),
                "openai_base_url": self.base_url_edit.text().strip(),
                "wake_word": self.wake_edit.text().strip() or "hey jarvis",
                "stt_engine": self.stt_combo.currentText(),
                "stt_language": self.stt_lang.currentText().strip() or "en-IN",
                "tts_engine": self.tts_engine_combo.currentText(),
                "tts_voice_en": self.voice_en_combo.currentText().strip(),
                "tts_voice_hi": self.voice_hi_combo.currentText().strip(),
                "continuous_timeout_sec": self.cont_spin.value(),
                "mic_energy_threshold": self.thresh_spin.value(),
                "default_projects_dir": self.projects_edit.text().strip(),
                "voice_enabled": self.chk_voice.isChecked(),
                "tts_enabled": self.chk_tts.isChecked(),
                "continuous_mode": self.chk_cont.isChecked(),
                "browser_headless": self.chk_headless.isChecked(),
                "confirm_sensitive_actions": self.chk_confirm_delete.isChecked(),
            },
            "openai_api_key": self.api_key_edit.text().strip() or None,
        }
        self.accept()
