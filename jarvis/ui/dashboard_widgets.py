"""Reusable HUD dashboard widgets: system gauges, clock, and chat bubbles."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from jarvis.ui.theme import PALETTE


class MetricBarWidget(QWidget):
    """Glowing segmented metric gauge for CPU, RAM, Disk, and Battery."""

    def __init__(self, label: str, accent: str = "#00d4ff", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._label = label
        self._value = 0.0
        self._detail = "--"
        self._accent = QColor(accent)
        self.setMinimumHeight(46)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(4)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        self.lbl_name = QLabel(label)
        self.lbl_name.setStyleSheet(f"color:{PALETTE['muted']}; font-size:11px; font-weight:700; letter-spacing:1.2px;")
        self.lbl_val = QLabel("--")
        self.lbl_val.setStyleSheet(f"color:{PALETTE['ice']}; font-size:11px; font-weight:700;")
        top.addWidget(self.lbl_name)
        top.addStretch()
        top.addWidget(self.lbl_val)
        layout.addLayout(top)

        self._bar = _GlowProgressBar(accent=accent)
        layout.addWidget(self._bar)

        self.lbl_detail = QLabel("")
        self.lbl_detail.setStyleSheet(f"color:{PALETTE['muted']}; font-size:10px;")
        layout.addWidget(self.lbl_detail)

    def update_metric(self, percent: float, value_text: str, detail_text: str = "") -> None:
        self._value = max(0.0, min(100.0, float(percent)))
        self.lbl_val.setText(value_text)
        self.lbl_detail.setText(detail_text)
        color = "#ff3b5c" if self._value >= 90 else "#ffaa00" if self._value >= 75 else self._accent.name()
        self._bar.set_value(self._value, color)


class _GlowProgressBar(QWidget):
    def __init__(self, accent: str = "#00d4ff", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(9)
        self._val = 0.0
        self._color = QColor(accent)

    def set_value(self, value: float, color_hex: str) -> None:
        self._val = max(0.0, min(100.0, value))
        self._color = QColor(color_hex)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor("#0e3b5c"), 1))
        p.setBrush(QColor("#061224"))
        p.drawRoundedRect(0, 0, w - 1, h - 1, 4, 4)

        fill_w = int((w - 2) * (self._val / 100.0))
        if fill_w > 2:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self._color)
            p.drawRoundedRect(1, 1, fill_w, h - 2, 3, 3)


class ClockHudWidget(QWidget):
    """Live futuristic digital clock and date display."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.lbl_time = QLabel("00:00:00")
        self.lbl_time.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.lbl_time.setStyleSheet(f"color:{PALETTE['cyan']}; font-size:19px; font-weight:700; font-family:'Consolas','Segoe UI',monospace;")

        self.lbl_date = QLabel("")
        self.lbl_date.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.lbl_date.setStyleSheet(f"color:{PALETTE['muted']}; font-size:10px; letter-spacing:1px;")

        layout.addWidget(self.lbl_time)
        layout.addWidget(self.lbl_date)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update)
        self._timer.start(1000)
        self._update()

    def _update(self) -> None:
        now = datetime.now()
        self.lbl_time.setText(now.strftime("%H:%M:%S"))
        self.lbl_date.setText(now.strftime("%a, %d %b %Y").upper())


class ChatBubbleWidget(QFrame):
    """Styled message card for User and JARVIS messages, including tool execution chips."""

    def __init__(
        self,
        role: str,
        text: str,
        source: str = "",
        tool_calls: list[dict[str, Any]] | None = None,
        timestamp_str: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        is_user = role == "user"
        border = "#0077ff88" if is_user else "#00d4ff66"
        bg = "#0c2240" if is_user else "#08172b"
        self.setStyleSheet(
            f"QFrame {{ background-color:{bg}; border:1px solid {border}; border-radius:12px; }}"
            f"QLabel {{ background:transparent; border:none; }}"
        )
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(5)

        header = QHBoxLayout()
        tag = "YOU" if is_user else "JARVIS 3.0"
        if source and source != "text":
            tag += f"  •  {source.upper()}"
        lbl_role = QLabel(tag)
        lbl_role.setStyleSheet(
            f"color:{'#7ec8ff' if is_user else PALETTE['cyan']}; font-size:10px; font-weight:700; letter-spacing:1.4px;"
        )
        header.addWidget(lbl_role)
        header.addStretch()
        if timestamp_str:
            lbl_ts = QLabel(timestamp_str)
            lbl_ts.setStyleSheet(f"color:{PALETTE['muted']}; font-size:10px;")
            header.addWidget(lbl_ts)
        layout.addLayout(header)

        # Tool chips (real actions executed by JARVIS)
        if tool_calls:
            chips_row = QHBoxLayout()
            chips_row.setSpacing(6)
            for tc in tool_calls[:5]:
                ok = tc.get("success", True)
                name = tc.get("name", "tool")
                chip = QLabel(f"{'✓' if ok else '✕'} {name}")
                cc = PALETTE["emerald"] if ok else PALETTE["red"]
                chip.setStyleSheet(
                    f"background:#05101f; color:{cc}; border:1px solid {cc}66; border-radius:7px;"
                    "padding:2px 7px; font-size:10px; font-family:'Consolas',monospace;"
                )
                chips_row.addWidget(chip)
            chips_row.addStretch()
            layout.addLayout(chips_row)

        lbl_msg = QLabel(text)
        lbl_msg.setWordWrap(True)
        lbl_msg.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lbl_msg.setStyleSheet(f"color:{PALETTE['ice']}; font-size:13px; line-height:1.45;")
        layout.addWidget(lbl_msg)
