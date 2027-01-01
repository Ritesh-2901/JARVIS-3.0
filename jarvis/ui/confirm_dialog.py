"""Futuristic confirmation dialog for sensitive actions (delete, shutdown, restart, risky commands)."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)

from jarvis.ui.theme import PALETTE


class ConfirmationDialog(QDialog):
    """Modal permission prompt requiring explicit user approval before high-risk actions."""

    def __init__(self, payload: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("JARVIS 3.0 — Security Authorization Required")
        self.setMinimumWidth(460)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setStyleSheet(
            f"QDialog {{ background-color:#0b0f1b; border:2px solid {PALETTE['amber']}; }}"
            f"QLabel {{ color:{PALETTE['ice']}; }}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        hdr = QLabel("⚠  PERMISSION REQUIRED")
        hdr.setStyleSheet(f"color:{PALETTE['amber']}; font-size:15px; font-weight:800; letter-spacing:2px;")
        layout.addWidget(hdr)

        action_lbl = QLabel(f"Action: {payload.get('action', 'sensitive_action').upper()}")
        action_lbl.setStyleSheet(f"color:{PALETTE['cyan']}; font-size:12px; font-weight:700;")
        layout.addWidget(action_lbl)

        desc = QTextEdit()
        desc.setReadOnly(True)
        desc.setMaximumHeight(140)
        desc.setPlainText(str(payload.get("description", "Do you authorize this action?")))
        desc.setStyleSheet(
            f"background-color:#060a14; color:{PALETTE['ice']}; border:1px solid {PALETTE['amber']}66;"
            "border-radius:8px; padding:8px; font-family:'Consolas',monospace; font-size:12px;"
        )
        layout.addWidget(desc)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_deny = QPushButton("DENY")
        btn_deny.setStyleSheet(
            f"background-color:#3a0e19; border:1px solid {PALETTE['red']}; color:#ffd6de; padding:9px 22px; font-weight:700;"
        )
        btn_deny.clicked.connect(self.reject)

        btn_allow = QPushButton("APPROVE & EXECUTE")
        btn_allow.setStyleSheet(
            f"background-color:#0c4d36; border:1px solid {PALETTE['emerald']}; color:#e6fff3; padding:9px 22px; font-weight:700;"
        )
        btn_allow.clicked.connect(self.accept)

        btn_row.addStretch()
        btn_row.addWidget(btn_deny)
        btn_row.addWidget(btn_allow)
        layout.addLayout(btn_row)
