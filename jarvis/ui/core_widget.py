"""Animated glowing circular AI Core (Arc Reactor) rendered with QPainter at 60 FPS."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QConicalGradient, QFont, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from jarvis.ui.theme import STATE_COLORS, STATE_LABELS


class JarvisCoreWidget(QWidget):
    """Futuristic rotating Arc-Reactor core reacting live to assistant state and voice amplitude."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(210, 210)
        self.setMaximumHeight(250)
        self._state = "idle"
        self._angle = 0.0
        self._pulse_phase = 0.0
        self._target_level = 0.0
        self._level = 0.0
        self._accent = QColor(STATE_COLORS["idle"])
        self._target_accent = QColor(STATE_COLORS["idle"])

        self._timer = QTimer(self)
        self._timer.setInterval(16)  # ~60 FPS
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_state(self, state: str) -> None:
        self._state = state if state in STATE_COLORS else "idle"
        self._target_accent = QColor(STATE_COLORS[self._state])

    def set_audio_level(self, level: float) -> None:
        self._target_level = max(0.0, min(1.0, float(level)))

    def _tick(self) -> None:
        speed = 0.9
        if self._state == "thinking":
            speed = 2.6
        elif self._state == "speaking":
            speed = 1.7
        elif self._state == "listening":
            speed = 1.35
        elif self._state == "stopped":
            speed = 0.15

        self._angle = (self._angle + speed) % 360.0
        self._pulse_phase = (self._pulse_phase + 0.055 * (1.0 + speed * 0.4)) % (2 * math.pi)
        self._level += (self._target_level - self._level) * 0.28

        # Smoothly interpolate accent color
        r = int(self._accent.red() + (self._target_accent.red() - self._accent.red()) * 0.12)
        g = int(self._accent.green() + (self._target_accent.green() - self._accent.green()) * 0.12)
        b = int(self._accent.blue() + (self._target_accent.blue() - self._accent.blue()) * 0.12)
        self._accent = QColor(r, g, b)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        radius = min(w, h) * 0.42
        accent = self._accent
        pulse = 0.5 + 0.5 * math.sin(self._pulse_phase)
        energy = min(1.0, self._level + (0.18 * pulse if self._state in ("listening", "speaking", "thinking") else 0.08 * pulse))

        # 1. Outer ambient radial glow
        glow = QRadialGradient(QPointF(cx, cy), radius * (1.28 + 0.14 * energy))
        c_center = QColor(accent.red(), accent.green(), accent.blue(), int(70 + 85 * energy))
        c_mid = QColor(accent.red(), accent.green(), accent.blue(), int(22 + 30 * energy))
        c_edge = QColor(4, 8, 18, 0)
        glow.setColorAt(0.0, c_center)
        glow.setColorAt(0.55, c_mid)
        glow.setColorAt(1.0, c_edge)
        p.setBrush(glow)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), radius * 1.35, radius * 1.35)

        # 2. Outer fine telemetry ring with 60 ticks
        tick_r = radius * 1.05
        for i in range(60):
            ang = math.radians(i * 6 + self._angle * 0.18)
            major = (i % 5 == 0)
            r1 = tick_r - (8 if major else 4)
            r2 = tick_r + (3 if major else 0)
            alpha = 200 if major else 75
            pen = QPen(QColor(accent.red(), accent.green(), accent.blue(), alpha), 2.0 if major else 1.0)
            p.setPen(pen)
            p.drawLine(
                QPointF(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1),
                QPointF(cx + math.cos(ang) * r2, cy + math.sin(ang) * r2),
            )

        # 3. Voice-reactive radial waveform halo
        wave_count = 48
        base_wave_r = radius * 0.88
        for i in range(wave_count):
            ang = math.radians(i * (360.0 / wave_count) - self._angle * 0.3)
            harmonic = abs(math.sin(ang * 4 + self._pulse_phase * 2.2))
            bar_len = 3.0 + (22.0 * energy * (0.35 + 0.65 * harmonic))
            alpha = int(110 + 135 * energy)
            pen = QPen(QColor(accent.red(), accent.green(), accent.blue(), alpha), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(
                QPointF(cx + math.cos(ang) * base_wave_r, cy + math.sin(ang) * base_wave_r),
                QPointF(cx + math.cos(ang) * (base_wave_r + bar_len), cy + math.sin(ang) * (base_wave_r + bar_len)),
            )

        # 4. Rotating segmented outer arcs (Arc Reactor blades)
        arc_r = radius * 0.78
        arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2, arc_r * 2)
        p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 220), 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for k in range(3):
            start_deg = int((self._angle + k * 120) * 16)
            span_deg = int(74 * 16)
            p.drawArc(arc_rect, start_deg, span_deg)

        # 5. Counter-rotating inner tech ring
        inner_r = radius * 0.64
        inner_rect = QRectF(cx - inner_r, cy - inner_r, inner_r * 2, inner_r * 2)
        p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 150), 2.5, Qt.PenStyle.DashLine))
        for k in range(4):
            start_deg = int((-self._angle * 1.4 + k * 90) * 16)
            p.drawArc(inner_rect, start_deg, int(60 * 16))

        # 6. Luminous conic energy ring
        conic = QConicalGradient(QPointF(cx, cy), -self._angle * 1.6)
        conic.setColorAt(0.0, QColor(255, 255, 255, 220))
        conic.setColorAt(0.25, QColor(accent.red(), accent.green(), accent.blue(), 190))
        conic.setColorAt(0.6, QColor(accent.red(), accent.green(), accent.blue(), 40))
        conic.setColorAt(1.0, QColor(255, 255, 255, 220))
        ring_r = radius * 0.51
        p.setPen(QPen(conic, 5.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), ring_r, ring_r)

        # 7. Inner core reactor sphere
        core_r = radius * (0.41 + 0.05 * energy)
        core_grad = QRadialGradient(QPointF(cx, cy), core_r)
        core_grad.setColorAt(0.0, QColor(230, 245, 255, int(210 + 40 * energy)))
        core_grad.setColorAt(0.35, QColor(accent.red(), accent.green(), accent.blue(), 185))
        core_grad.setColorAt(0.85, QColor(7, 25, 58, 235))
        core_grad.setColorAt(1.0, QColor(4, 12, 30, 250))
        p.setBrush(core_grad)
        p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 220), 1.8))
        p.drawEllipse(QPointF(cx, cy), core_r, core_r)

        # 8. Core labels ("JARVIS" + live state)
        p.setPen(QColor("#041022" if energy > 0.7 else "#eaf4ff"))
        font_title = QFont("Segoe UI", max(10, int(radius * 0.145)), QFont.Weight.Bold)
        font_title.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 3.0)
        p.setFont(font_title)
        p.drawText(QRectF(cx - core_r, cy - core_r * 0.34, core_r * 2, core_r * 0.45), Qt.AlignmentFlag.AlignCenter, "JARVIS")

        p.setPen(QColor(accent.red(), accent.green(), accent.blue(), 255))
        font_sub = QFont("Segoe UI", max(7, int(radius * 0.075)), QFont.Weight.DemiBold)
        font_sub.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.5)
        p.setFont(font_sub)
        label = STATE_LABELS.get(self._state, "ONLINE")
        p.drawText(QRectF(cx - core_r, cy + core_r * 0.08, core_r * 2, core_r * 0.3), Qt.AlignmentFlag.AlignCenter, label)
