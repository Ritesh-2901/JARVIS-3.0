"""Live voice activity spectrum bar visualizer."""

from __future__ import annotations

import math

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from jarvis.ui.theme import STATE_COLORS


class WaveformWidget(QWidget):
    """Animated horizontal audio visualizer driven by real mic/TTS RMS levels."""

    def __init__(self, bars: int = 28, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(42)
        self._bars = bars
        self._heights = [0.08] * bars
        self._target_level = 0.0
        self._state = "idle"
        self._phase = 0.0

        self._timer = QTimer(self)
        self._timer.setInterval(33)  # ~30 FPS
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_level(self, level: float) -> None:
        self._target_level = max(0.0, min(1.0, float(level)))

    def set_state(self, state: str) -> None:
        self._state = state if state in STATE_COLORS else "idle"

    def _tick(self) -> None:
        self._phase += 0.24
        center = (self._bars - 1) / 2.0
        active = self._state in ("listening", "speaking", "thinking")
        base_amp = max(self._target_level, 0.22 if self._state == "thinking" else 0.05 if active else 0.03)
        for i in range(self._bars):
            dist = abs(i - center) / max(1.0, center)
            envelope = max(0.15, 1.0 - dist * 0.72)
            osc = 0.45 + 0.55 * abs(math.sin(self._phase + i * 0.55))
            tgt = min(1.0, max(0.07, base_amp * envelope * osc))
            self._heights[i] += (tgt - self._heights[i]) * 0.35
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        color = QColor(STATE_COLORS.get(self._state, "#00d4ff"))
        step = w / self._bars
        bar_w = max(2.0, step * 0.55)
        for i, val in enumerate(self._heights):
            bh = max(3.0, val * (h - 8))
            x = i * step + (step - bar_w) / 2.0
            y = (h - bh) / 2.0
            alpha = int(105 + 150 * val)
            p.setBrush(QColor(color.red(), color.green(), color.blue(), alpha))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(x, y, bar_w, bh), 2.5, 2.5)
