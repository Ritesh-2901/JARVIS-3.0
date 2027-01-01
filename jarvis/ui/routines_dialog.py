"""Teach a Routine & Routine Manager dialog with plain-language dry run preview."""

from __future__ import annotations

import json
from typing import Any, Callable

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)

from jarvis.automation.routines import parse_routine_plain_text
from jarvis.ui.theme import PALETTE


class RoutinesDialog(QDialog):
    """View, run, teach (dry-run preview), and delete saved routines."""

    def __init__(
        self,
        routines: list[dict[str, Any]],
        on_save: Callable[[str, str, list[dict[str, Any]]], None],
        on_delete: Callable[[int], None],
        on_run: Callable[[str], None],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("JARVIS — Routines & Teach a Task")
        self.setMinimumSize(620, 480)
        self._on_save = on_save
        self._on_delete = on_delete
        self._on_run = on_run
        self._draft_steps: list[dict[str, Any]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        hdr = QLabel("SAVED ROUTINES & TEACH A TASK")
        hdr.setStyleSheet(f"color:{PALETTE['cyan']}; font-size:15px; font-weight:700; letter-spacing:2px;")
        layout.addWidget(hdr)

        self.list_widget = QListWidget()
        for r in routines:
            steps_lbl = ", ".join(s.get("tool", "?") for s in r.get("steps", []))
            it = QListWidgetItem(f"⚡ {r['name']}  [trigger: '{r['trigger_phrase']}']  →  {steps_lbl}")
            it.setData(256, r)
            self.list_widget.addItem(it)
        layout.addWidget(self.list_widget, stretch=1)

        btn_row = QHBoxLayout()
        btn_run = QPushButton("▶ Run Selected")
        btn_run.setObjectName("PrimaryBtn")
        btn_run.clicked.connect(self._run_selected)
        btn_del = QPushButton("Delete Selected")
        btn_del.clicked.connect(self._del_selected)
        btn_row.addWidget(btn_run)
        btn_row.addWidget(btn_del)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        lbl_teach = QLabel("Teach a new routine (plain Hinglish or English — previewed before saving):")
        lbl_teach.setStyleSheet(f"color:{PALETTE['muted']}; font-size:11px;")
        layout.addWidget(lbl_teach)

        self.teach_input = QLineEdit()
        self.teach_input.setPlaceholderText("e.g., Jab main study mode bolun, Java notes kholo aur 25 minute ka timer lagao")
        layout.addWidget(self.teach_input)

        self.preview_box = QTextEdit()
        self.preview_box.setReadOnly(True)
        self.preview_box.setMaximumHeight(95)
        self.preview_box.setPlaceholderText("Dry-run step preview will appear here...")
        layout.addWidget(self.preview_box)

        teach_row = QHBoxLayout()
        btn_preview = QPushButton("Preview Dry Run")
        btn_preview.clicked.connect(self._preview)
        btn_save = QPushButton("Approve & Save Routine")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.clicked.connect(self._save)
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        teach_row.addWidget(btn_preview)
        teach_row.addWidget(btn_save)
        teach_row.addStretch()
        teach_row.addWidget(btn_close)
        layout.addLayout(teach_row)

    def _preview(self) -> None:
        raw = self.teach_input.text().strip()
        if not raw:
            return
        parsed = parse_routine_plain_text(raw)
        self._draft_name = parsed["name"]
        self._draft_trigger = parsed["trigger_phrase"]
        self._draft_steps = parsed["steps"]
        self.preview_box.setText(json.dumps(parsed, indent=2))

    def _save(self) -> None:
        if not self._draft_steps:
            self._preview()
        if self._draft_steps:
            self._on_save(self._draft_name, self._draft_trigger, self._draft_steps)
            self.list_widget.addItem(
                QListWidgetItem(f"⚡ {self._draft_name}  [trigger: '{self._draft_trigger}']  →  {', '.join(s['tool'] for s in self._draft_steps)}")
            )
            self.teach_input.clear()
            self.preview_box.clear()
            self._draft_steps = []

    def _run_selected(self) -> None:
        cur = self.list_widget.currentItem()
        if cur:
            data = cur.data(256)
            if isinstance(data, dict):
                self._on_run(str(data.get("trigger_phrase", data.get("name", ""))))
                self.accept()

    def _del_selected(self) -> None:
        cur = self.list_widget.currentItem()
        if cur:
            data = cur.data(256)
            if isinstance(data, dict) and data.get("id") is not None:
                self._on_delete(int(data["id"]))
            self.list_widget.takeItem(self.list_widget.row(cur))
