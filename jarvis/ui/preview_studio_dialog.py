"""Interactive Sandbox Preview Studio (Original / A / B / C, Slider, Diff, Tests & Selective Undo)."""

from __future__ import annotations

import webbrowser
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSlider,
    QTextEdit,
    QVBoxLayout,
)

from jarvis.automation.preview_lab import PreviewLabSession, selective_undo_patch
from jarvis.config import PROJECT_ROOT
from jarvis.ui.theme import PALETTE


class PreviewStudioDialog(QDialog):
    """Point-and-preview web experiment studio keeping desktop constraints active."""

    def __init__(self, project_dir: str | Path | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("JARVIS — Sandbox Preview Studio (A / B / C)")
        self.setMinimumSize(780, 620)
        default_dir = Path(project_dir) if project_dir else (PROJECT_ROOT / "sample_menu_project")
        self.project_dir = default_dir
        self.session: PreviewLabSession | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        hdr = QLabel("SANDBOX PREVIEW STUDIO  •  ORIGINAL / A / B / C")
        hdr.setStyleSheet(f"color:{PALETTE['cyan']}; font-size:15px; font-weight:700; letter-spacing:2px;")
        layout.addWidget(hdr)

        self.lbl_constraint = QLabel("🔒 Active Constraint: Desktop ko bilkul mat badalna (changes scoped to max-width: 767px)")
        self.lbl_constraint.setStyleSheet(f"color:{PALETTE['emerald']}; font-size:12px; font-weight:600;")
        layout.addWidget(self.lbl_constraint)

        # Project folder row
        prow = QHBoxLayout()
        self.lbl_proj = QLabel(f"Project: {self.project_dir}")
        self.lbl_proj.setStyleSheet(f"color:{PALETTE['muted']}; font-size:11px;")
        btn_pick = QPushButton("Choose Project...")
        btn_pick.clicked.connect(self._pick_project)
        prow.addWidget(self.lbl_proj, stretch=1)
        prow.addWidget(btn_pick)
        layout.addLayout(prow)

        # Open preview buttons
        orow = QHBoxLayout()
        for label in ("original", "A", "B", "C"):
            caption = "Open Original" if label == "original" else f"Open Preview {label}"
            btn = QPushButton(caption)
            btn.clicked.connect(lambda _=False, v=label: self._open_variant(v))
            orow.addWidget(btn)
        layout.addLayout(orow)

        # Combine traits + Text-size slider
        crow = QHBoxLayout()
        self.chk_layout_a = QCheckBox("Use A's Layout")
        self.chk_layout_a.setChecked(True)
        self.chk_layout_a.stateChanged.connect(self._rebuild_c)
        self.chk_anim_b = QCheckBox("Use B's Animation")
        self.chk_anim_b.setChecked(True)
        self.chk_anim_b.stateChanged.connect(self._rebuild_c)
        crow.addWidget(self.chk_layout_a)
        crow.addWidget(self.chk_anim_b)
        crow.addStretch()

        self.lbl_slider = QLabel("Mobile Text Size: 17px")
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(12, 28)
        self.slider.setValue(17)
        self.slider.setFixedWidth(180)
        self.slider.valueChanged.connect(self._on_slider)
        crow.addWidget(self.lbl_slider)
        crow.addWidget(self.slider)
        layout.addLayout(crow)

        # Diff viewer ("Kya change hua?")
        layout.addWidget(QLabel("Changed Lines Diff (Original → Preview C):"))
        self.diff_view = QTextEdit()
        self.diff_view.setReadOnly(True)
        self.diff_view.setStyleSheet("font-family:'Consolas',monospace; font-size:11px;")
        layout.addWidget(self.diff_view, stretch=1)

        # Results / test box
        self.test_view = QTextEdit()
        self.test_view.setReadOnly(True)
        self.test_view.setMaximumHeight(110)
        self.test_view.setPlaceholderText("Click 'Run 360/390/768/1440 px Tests' to verify overflow & unchanged desktop...")
        layout.addWidget(self.test_view)

        # Action row
        arow = QHBoxLayout()
        btn_test = QPushButton("Run 360/390/768/1440 px Tests")
        btn_test.clicked.connect(self._run_tests)
        btn_apply = QPushButton("✓ Apply Preview C")
        btn_apply.setObjectName("PrimaryBtn")
        btn_apply.clicked.connect(self._apply_c)
        btn_undo_anim = QPushButton("↶ Selective Undo: Animation")
        btn_undo_anim.clicked.connect(self._selective_undo_anim)
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        arow.addWidget(btn_test)
        arow.addWidget(btn_apply)
        arow.addWidget(btn_undo_anim)
        arow.addStretch()
        arow.addWidget(btn_close)
        layout.addLayout(arow)

        self._init_session()

    def _init_session(self) -> None:
        try:
            if self.session:
                self.session.cleanup()
            self.session = PreviewLabSession(self.project_dir)
            self._refresh_diff()
        except Exception as exc:
            self.diff_view.setText(f"Could not open project: {exc}")

    def _pick_project(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Choose Web Project Folder (with styles.css)", str(self.project_dir))
        if chosen:
            self.project_dir = Path(chosen)
            self.lbl_proj.setText(f"Project: {self.project_dir}")
            self._init_session()

    def _on_slider(self, val: int) -> None:
        self.lbl_slider.setText(f"Mobile Text Size: {val}px")
        self._rebuild_c()

    def _rebuild_c(self) -> None:
        if not self.session:
            return
        self.session.build_combined_c(
            use_layout_a=self.chk_layout_a.isChecked(),
            use_anim_b=self.chk_anim_b.isChecked(),
            font_size_px=self.slider.value(),
        )
        self._refresh_diff()

    def _refresh_diff(self) -> None:
        if self.session:
            self.diff_view.setText(self.session.get_diff("C") or "(No changes)")

    def _open_variant(self, label: str) -> None:
        if self.session:
            webbrowser.open((self.session.variants[label] / "index.html").as_uri())

    def _run_tests(self) -> None:
        if not self.session:
            return
        res = self.session.check_viewports("C")
        if not res.get("success"):
            self.test_view.setText(f"Test error: {res.get('error')}")
            return
        lines = [f"Desktop 1440px unchanged: {'YES ✓' if res['desktop_unchanged'] else 'NO ⚠'} (orig header={res['original_desktop_header_px']}px)"]
        for w, m in res["viewports"].items():
            ok = "PASS" if m["pass_no_overflow"] else f"OVERFLOW {m['overflowPx']}px"
            lines.append(f"  {w}px → {ok} | header={m['headerHeight']}px | focusable={m['focusable']}")
        self.test_view.setText("\n".join(lines))

    def _apply_c(self) -> None:
        if not self.session:
            return
        res = self.session.apply_variant("C", force=False)
        if res.get("conflict"):
            ans = QMessageBox.warning(
                self,
                "Concurrent Edit Detected",
                res["message"] + "\n\nOverwrite anyway (backup will be saved)?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if ans == QMessageBox.StandardButton.Yes:
                res = self.session.apply_variant("C", force=True)
        self.test_view.setText(res.get("message", str(res)))

    def _selective_undo_anim(self) -> None:
        res = selective_undo_patch(self.project_dir, "animation")
        self.test_view.setText(res.get("message") or res.get("error") or str(res))

    def closeEvent(self, event) -> None:
        if self.session:
            self.session.cleanup()
        super().closeEvent(event)
