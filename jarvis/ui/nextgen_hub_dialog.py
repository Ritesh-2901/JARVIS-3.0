"""Next-Gen 15 Features & 7-Agent AI Studio Hub (with live 3D Holographic Projection Widget)."""

from __future__ import annotations

import math
import webbrowser
from pathlib import Path

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from jarvis.nextgen import multi_agent, personality_debate, studio_extras, vision_gestures
from jarvis.ui.theme import PALETTE


class Holo3DWidget(QWidget):
    """Feature #3: Real-time 3D-projected rotating Stark-style wireframe cube + orbital nodes."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumSize(260, 220)
        self._rx = 0.0
        self._ry = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(33)  # ~30 FPS (lightweight on Core i3)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        self._verts = [
            (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
            (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1),
        ]
        self._edges = [
            (0, 1), (1, 2), (2, 3), (3, 0),
            (4, 5), (5, 6), (6, 7), (7, 4),
            (0, 4), (1, 5), (2, 6), (3, 7),
        ]

    def _tick(self) -> None:
        self._rx += 0.025
        self._ry += 0.035
        self.update()

    def _project(self, x: float, y: float, z: float, cx: float, cy: float, scale: float) -> QPointF:
        cy_r, sy_r = math.cos(self._ry), math.sin(self._ry)
        cx_r, sx_r = math.cos(self._rx), math.sin(self._rx)
        x1 = x * cy_r - z * sy_r
        z1 = x * sy_r + z * cy_r
        y2 = y * cx_r - z1 * sx_r
        z2 = y * sx_r + z1 * cx_r
        dist = 4.2
        f = dist / (dist + z2)
        return QPointF(cx + x1 * scale * f, cy + y2 * scale * f)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        scale = min(w, h) * 0.24

        p.fillRect(self.rect(), QColor("#030712"))
        pts = [self._project(x, y, z, cx, cy, scale) for x, y, z in self._verts]
        p.setPen(QPen(QColor("#2ea8ff"), 2.0))
        for a, b in self._edges:
            p.drawLine(pts[a], pts[b])

        # Inner orbital diamond
        inner = [self._project(x * 0.55, y * 0.55, z * 0.55, cx, cy, scale) for x, y, z in self._verts]
        p.setPen(QPen(QColor("#22e58b"), 1.3))
        for a, b in self._edges:
            p.drawLine(inner[a], inner[b])

        p.setBrush(QColor("#eaf4ff"))
        p.setPen(Qt.PenStyle.NoPen)
        for pt in pts:
            p.drawEllipse(pt, 3.0, 3.0)

        p.setPen(QColor("#2ea8ff"))
        p.drawText(12, 22, "3D HOLOGRAPHIC CORE  •  STARK PROJECTION")


class NextGenHubDialog(QDialog):
    """Unified control hub for all 15 Next-Gen Features + 7-Agent AI Development Studio."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("JARVIS — Next-Gen 15 Features & 7-Agent Studio")
        self.setMinimumSize(860, 620)
        self._last_site_html: str = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        hdr = QLabel("NEXT-GEN 15 FEATURES  •  7-AGENT AI DEVELOPMENT STUDIO")
        hdr.setStyleSheet(f"color:{PALETTE['cyan']}; font-size:15px; font-weight:700; letter-spacing:2px;")
        layout.addWidget(hdr)

        tabs = QTabWidget()
        tabs.addTab(self._tab_multi_agent(), "🤖 7-Agent Builder")
        tabs.addTab(self._tab_holo_graph(), "🌐 3D Holo & Graph")
        tabs.addTab(self._tab_ai_modes(), "🎭 Personality / Debate / Client")
        tabs.addTab(self._tab_viz_wb(), "🧠 Code Viz & Whiteboard")
        tabs.addTab(self._tab_vision_demo(), "✋ Gestures / Cam / Demo")
        tabs.addTab(self._tab_ops_home(), "⚡ Resource / Mobile / Home")
        layout.addWidget(tabs, stretch=1)

        crow = QHBoxLayout()
        crow.addStretch()
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        crow.addWidget(btn_close)
        layout.addLayout(crow)

    # Tab 1: Multi-Agent Website Builder
    def _tab_multi_agent(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        self.ma_input = QLineEdit("MK Green Plus ke liye professional website banao")
        btn_run = QPushButton("🚀 Run 7-Agent Pipeline (PM → Research → Design → Dev → Test → Review → Teach + ZIP)")
        btn_run.setObjectName("PrimaryBtn")
        btn_run.clicked.connect(self._run_ma)
        self.btn_open_site = QPushButton("🌐 Open Built Website Preview")
        self.btn_open_site.setEnabled(False)
        self.btn_open_site.clicked.connect(lambda: webbrowser.open(Path(self._last_site_html).as_uri()) if self._last_site_html else None)
        self.ma_out = QTextEdit()
        self.ma_out.setReadOnly(True)
        self.ma_out.setStyleSheet("font-family:'Consolas',monospace; font-size:11px;")
        vl.addWidget(self.ma_input)
        vl.addWidget(btn_run)
        vl.addWidget(self.btn_open_site)
        vl.addWidget(self.ma_out, stretch=1)
        return w

    def _run_ma(self) -> None:
        res = multi_agent.run_multi_agent_website_builder(self.ma_input.text().strip())
        self._last_site_html = res.get("index_html", "")
        self.btn_open_site.setEnabled(bool(self._last_site_html))
        lines = [f"=== BUILT: {res['brand']} ===", f"Folder: {res['project_dir']}", f"ZIP: {res['zip_path']}", f"Audit Score: {res['audit_score']}/100 | Issues: {res['scan_summary']['issues']}", ""]
        for entry in res["agent_log"]:
            lines.append(f"[{entry['agent']}] {entry['output']}")
        self.ma_out.setText("\n".join(lines))

    # Tab 2: #3 3D Hologram & #14 Knowledge Graph
    def _tab_holo_graph(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.addWidget(Holo3DWidget(), stretch=1)
        btn_kg = QPushButton("🕸 Build Personal Knowledge Graph (Export SVG)")
        btn_kg.clicked.connect(self._run_kg)
        self.kg_out = QTextEdit()
        self.kg_out.setReadOnly(True)
        self.kg_out.setMaximumHeight(130)
        vl.addWidget(btn_kg)
        vl.addWidget(self.kg_out)
        return w

    def _run_kg(self) -> None:
        res = studio_extras.build_knowledge_graph()
        out_svg = Path("data") / "knowledge_graph.svg"
        out_svg.parent.mkdir(parents=True, exist_ok=True)
        out_svg.write_text(res["svg"], encoding="utf-8")
        self.kg_out.setText(f"Graph built: {res['node_count']} nodes, {res['edge_count']} edges.\nSaved SVG: {out_svg.resolve()}")
        webbrowser.open(out_svg.resolve().as_uri())

    # Tab 3: #4 Personality, #9 Client Simulator, #12 Translator, #13 Debate
    def _tab_ai_modes(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        prow = QHBoxLayout()
        self.pers_combo = QComboBox()
        self.pers_combo.addItems(list(personality_debate.PERSONALITIES.keys()))
        self.pers_combo.setCurrentText(personality_debate.get_personality()["mode"])
        btn_p = QPushButton("Set Personality (#4)")
        btn_p.clicked.connect(lambda: self.modes_out.setText(str(personality_debate.set_personality(self.pers_combo.currentText()))))
        prow.addWidget(QLabel("AI Personality:"))
        prow.addWidget(self.pers_combo)
        prow.addWidget(btn_p)
        vl.addLayout(prow)

        self.modes_input = QLineEdit()
        self.modes_input.setPlaceholderText("Enter topic for Debate, phrase to Translate, or Freelance pitch for Client Simulator...")
        vl.addWidget(self.modes_input)

        brow = QHBoxLayout()
        btn_deb = QPushButton("⚖ AI Debate (#13)")
        btn_deb.clicked.connect(lambda: self._show_debate())
        btn_cli = QPushButton("💼 Client Simulator (#9)")
        btn_cli.clicked.connect(lambda: self._show_client())
        btn_tr = QPushButton("🌐 Translate HI↔EN (#12)")
        btn_tr.clicked.connect(lambda: self.modes_out.setText(str(personality_debate.translate_text(self.modes_input.text()))))
        brow.addWidget(btn_deb)
        brow.addWidget(btn_cli)
        brow.addWidget(btn_tr)
        vl.addLayout(brow)

        self.modes_out = QTextEdit()
        self.modes_out.setReadOnly(True)
        vl.addWidget(self.modes_out, stretch=1)
        return w

    def _show_debate(self) -> None:
        res = personality_debate.run_debate(self.modes_input.text().strip() or "HTML vs React")
        lines = [f"Topic: {res['topic']}", ""]
        for a in res["approaches"]:
            lines.append(f"• {a['name']}\n  Pros: {', '.join(a['pros'])}\n  Cons: {', '.join(a['cons'])}")
        lines.append(f"\nVerdict: {res['verdict_hinglish']}")
        self.modes_out.setText("\n".join(lines))

    def _show_client(self) -> None:
        res = personality_debate.simulate_client_reply(self.modes_input.text().strip())
        self.modes_out.setText(
            f"{res['scenario']}\n\nNegotiation Score: {res['negotiation_score']}/100\n"
            f"Tips: {' | '.join(res['coaching_hinglish'])}\n\n{res['client_reply']}"
        )

    # Tab 4: #7 Code Visualizer & #6 Digital Whiteboard
    def _tab_viz_wb(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        self.viz_in = QTextEdit()
        self.viz_in.setPlainText("[Navbar]\n[Hero Banner]\n[Card 1][Card 2][Card 3]\n[Footer]")
        brow = QHBoxLayout()
        btn_wb = QPushButton("📝 Whiteboard → HTML/CSS (#6)")
        btn_wb.clicked.connect(lambda: self._run_wb())
        btn_viz = QPushButton("🔬 Visualize Java Stack/Heap SVG (#7)")
        btn_viz.clicked.connect(lambda: self._run_viz())
        brow.addWidget(btn_wb)
        brow.addWidget(btn_viz)
        self.viz_out = QTextEdit()
        self.viz_out.setReadOnly(True)
        self.viz_out.setStyleSheet("font-family:'Consolas',monospace; font-size:11px;")
        vl.addWidget(self.viz_in, stretch=1)
        vl.addLayout(brow)
        vl.addWidget(self.viz_out, stretch=1)
        return w

    def _run_wb(self) -> None:
        res = vision_gestures.wireframe_to_code(self.viz_in.toPlainText())
        self.viz_out.setText(f"=== HTML ({res['blocks_parsed']} bands) ===\n{res['html']}\n=== CSS ===\n{res['css']}")

    def _run_viz(self) -> None:
        sample = self.viz_in.toPlainText()
        if "new " not in sample and "int " not in sample:
            sample = 'int age = 21;\nString name = "Ritesh";\nStringBuilder sb = new StringBuilder("Hello");'
        res = studio_extras.visualize_java_memory(sample)
        out_svg = Path("data") / "java_memory.svg"
        out_svg.parent.mkdir(parents=True, exist_ok=True)
        out_svg.write_text(res["svg"], encoding="utf-8")
        self.viz_out.setText(f"Stack: {res['stack']}\nHeap: {res['heap']}\nSaved SVG: {out_svg.resolve()}")
        webbrowser.open(out_svg.resolve().as_uri())

    # Tab 5: #1 Gestures, #2 Air Mouse, #5 Camera, #10 Auto Demo
    def _tab_vision_demo(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        brow = QHBoxLayout()
        btn_g = QPushButton("✋ Check Gesture / Air Mouse (#1/#2)")
        btn_g.clicked.connect(lambda: self.vd_out.setText(str(vision_gestures.gesture_air_mouse_status())))
        btn_cam = QPushButton("📷 Capture Webcam Frame (#5)")
        btn_cam.clicked.connect(lambda: self.vd_out.setText(str(vision_gestures.capture_camera_frame())))
        btn_demo = QPushButton("🎬 Create Captioned Demo Storyboard (#10)")
        btn_demo.clicked.connect(lambda: self._run_demo())
        brow.addWidget(btn_g)
        brow.addWidget(btn_cam)
        brow.addWidget(btn_demo)
        self.vd_out = QTextEdit()
        self.vd_out.setReadOnly(True)
        vl.addLayout(brow)
        vl.addWidget(self.vd_out, stretch=1)
        return w

    def _run_demo(self) -> None:
        res = studio_extras.create_demo_storyboard("MK Green Plus")
        self.vd_out.setText(str(res))
        webbrowser.open(Path(res["storyboard_html"]).resolve().as_uri())

    # Tab 6: #11 Resource Manager, #8 Mobile Pairing, #15 Smart Home
    def _tab_ops_home(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        brow = QHBoxLayout()
        btn_res = QPushButton("⚡ Smart Resource Manager (#11)")
        btn_res.clicked.connect(lambda: self.oh_out.setText(str(studio_extras.analyze_resources())))
        btn_mob = QPushButton("📱 Mobile Pairing PIN (#8)")
        btn_mob.clicked.connect(lambda: self.oh_out.setText(str(studio_extras.generate_mobile_pairing_info())))
        btn_sh = QPushButton("🏠 Smart Home Toggle Light (Mock #15)")
        btn_sh.clicked.connect(lambda: self.oh_out.setText(str(studio_extras.control_smart_home("light", "toggle", require_confirm=False))))
        brow.addWidget(btn_res)
        brow.addWidget(btn_mob)
        brow.addWidget(btn_sh)
        self.oh_out = QTextEdit()
        self.oh_out.setReadOnly(True)
        vl.addLayout(brow)
        vl.addWidget(self.oh_out, stretch=1)
        return w
