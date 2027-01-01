"""Permissions Management Dashboard dialog synced with SQLite via /api/permissions."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from jarvis.ui.theme import PALETTE


class PermissionsDialog(QDialog):
    """Per-capability access control panel for JARVIS 3.0."""

    def __init__(self, permissions: list[dict[str, Any]], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("JARVIS 3.0 — Permissions Dashboard")
        self.setMinimumSize(520, 480)
        self.result_updates: dict[str, bool] = {}
        self._checks: dict[str, QCheckBox] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        hdr = QLabel("CAPABILITY PERMISSIONS DASHBOARD")
        hdr.setStyleSheet(f"color:{PALETTE['cyan']}; font-size:15px; font-weight:700; letter-spacing:2px;")
        layout.addWidget(hdr)

        sub = QLabel("Turn any capability ON or OFF anytime. Disabling a permission blocks JARVIS from using those tools immediately.")
        sub.setStyleSheet(f"color:{PALETTE['muted']}; font-size:11px;")
        sub.setWordWrap(True)
        layout.addWidget(sub)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        il = QVBoxLayout(inner)
        il.setSpacing(10)

        for item in permissions:
            cap = item["capability"]
            cb = QCheckBox(f"{item['label']}")
            cb.setChecked(bool(item.get("enabled", True)))
            cb.setStyleSheet("font-weight:700; font-size:13px;")
            desc = QLabel(f"    {item['description']}")
            desc.setStyleSheet(f"color:{PALETTE['muted']}; font-size:11px;")
            desc.setWordWrap(True)
            il.addWidget(cb)
            il.addWidget(desc)
            self._checks[cap] = cb

        il.addStretch()
        scroll.setWidget(inner)
        layout.addWidget(scroll, stretch=1)

        row = QHBoxLayout()
        btn_all = QPushButton("Enable All")
        btn_all.clicked.connect(lambda: [c.setChecked(True) for c in self._checks.values()])
        row.addWidget(btn_all)
        row.addStretch()

        btn_save = QPushButton("Save Permissions")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.setDefault(True)
        btn_save.clicked.connect(self._on_save)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setAutoDefault(False)
        btn_cancel.clicked.connect(self.reject)
        row.addWidget(btn_save)
        row.addWidget(btn_cancel)
        layout.addLayout(row)

    def _on_save(self) -> None:
        self.result_updates = {cap: cb.isChecked() for cap, cb in self._checks.items()}
        self.accept()
