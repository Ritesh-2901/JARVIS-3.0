"""AI Lab Dialog: Bug Explainer & Auto-Patch Agent + Smart Resume & Job Matcher."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from jarvis.automation.bug_patcher import analyze_and_patch, apply_patch_to_file
from jarvis.automation.files import get_known_folder
from jarvis.automation.qa_devops import (
    analyze_log_text,
    audit_production_readiness,
    generate_ci_workflow,
    run_project_tests,
    test_api_endpoint,
)
from jarvis.automation.resume_matcher import match_resume_to_job
from jarvis.automation.universal_scanner import scan_code, scan_project_folder, scan_system_health
from jarvis.ui.theme import PALETTE


class AILabDialog(QDialog):
    """Houses Next-Gen tools #2 (Bug Explainer & Auto-Patch) and #3 (Resume & Job Matcher)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("JARVIS — AI Lab (Bug Auto-Patch & Resume Matcher)")
        self.setMinimumSize(820, 620)
        self._current_code_file: Path | None = None
        self._latest_patched_code: str = ""
        self._latest_cover_letter: str = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        hdr = QLabel("AI LAB  •  BUG AUTO-PATCHER & RESUME MATCHER")
        hdr.setStyleSheet(f"color:{PALETTE['cyan']}; font-size:15px; font-weight:700; letter-spacing:2px;")
        layout.addWidget(hdr)

        tabs = QTabWidget()
        tabs.addTab(self._build_bug_tab(), "🐞 Bug Explainer & Auto-Patch")
        tabs.addTab(self._build_resume_tab(), "📄 Resume & Job Matcher")
        tabs.addTab(self._build_scanner_tab(), "🔍 Universal Code Scanner")
        tabs.addTab(self._build_doctor_tab(), "🩺 Full System Doctor")
        tabs.addTab(self._build_qa_tab(), "🧪 QA & DevOps")
        layout.addWidget(tabs, stretch=1)

        row = QHBoxLayout()
        row.addStretch()
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        row.addWidget(btn_close)
        layout.addLayout(row)

    # --- Tab 1: Bug Explainer & Auto-Patch ---
    def _build_bug_tab(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setSpacing(8)

        frow = QHBoxLayout()
        self.lbl_code_file = QLabel("Paste broken Java/Python code or load a file:")
        self.lbl_code_file.setStyleSheet(f"color:{PALETTE['muted']}; font-size:11px;")
        btn_load = QPushButton("Load File...")
        btn_load.clicked.connect(self._load_code_file)
        frow.addWidget(self.lbl_code_file, stretch=1)
        frow.addWidget(btn_load)
        vl.addLayout(frow)

        self.code_edit = QTextEdit()
        self.code_edit.setStyleSheet("font-family:'Consolas',monospace; font-size:12px;")
        self.code_edit.setPlaceholderText("public class Main {\n    public static void main(String[] args) {\n        System.out.println(\"Hello\")\n    }\n}")
        vl.addWidget(self.code_edit, stretch=1)

        self.err_edit = QLineEdit()
        self.err_edit.setPlaceholderText("Paste error log here (e.g., Main.java:3: error: ';' expected)")
        vl.addWidget(self.err_edit)

        brow = QHBoxLayout()
        btn_fix = QPushButton("⚡ Analyze & Generate Patch")
        btn_fix.setObjectName("PrimaryBtn")
        btn_fix.clicked.connect(self._run_bug_patch)
        self.btn_apply_patch = QPushButton("✓ Apply Patch to File (Backup Saved)")
        self.btn_apply_patch.setEnabled(False)
        self.btn_apply_patch.clicked.connect(self._apply_patch)
        brow.addWidget(btn_fix)
        brow.addWidget(self.btn_apply_patch)
        brow.addStretch()
        vl.addLayout(brow)

        self.bug_out = QTextEdit()
        self.bug_out.setReadOnly(True)
        self.bug_out.setStyleSheet("font-family:'Consolas',monospace; font-size:11px;")
        self.bug_out.setPlaceholderText("Hinglish explanation & unified diff will appear here...")
        vl.addWidget(self.bug_out, stretch=1)
        return w

    def _load_code_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Source File", str(get_known_folder("desktop")), "Code Files (*.java *.py *.js *.html *.css *.txt);;All Files (*)"
        )
        if path:
            p = Path(path)
            self._current_code_file = p
            self.lbl_code_file.setText(f"Loaded: {p}")
            self.code_edit.setText(p.read_text(encoding="utf-8", errors="replace"))
            self.btn_apply_patch.setEnabled(False)

    def _run_bug_patch(self) -> None:
        code = self.code_edit.toPlainText()
        err = self.err_edit.text().strip()
        if not code.strip():
            self.bug_out.setText("Pehle broken code paste karo ya 'Load File...' se file chuno.")
            return
        res = analyze_and_patch(code, err)
        self._latest_patched_code = res["patched_code"]
        self.btn_apply_patch.setEnabled(bool(self._current_code_file and res["patch_applied"]))
        out = [
            f"Language: {res['language'].upper()}  |  Error Type: {res['error_type']}  |  Line: {res['line'] or '?'}",
            f"Hinglish Fix: {res['explanation_hinglish']}",
            "",
            "--- UNIFIED DIFF ---",
            res["diff"] or "(No automatic line patch generated — review explanation above.)",
        ]
        self.bug_out.setText("\n".join(out))

    def _apply_patch(self) -> None:
        if not self._current_code_file or not self._latest_patched_code:
            return
        res = apply_patch_to_file(self._current_code_file, self._latest_patched_code)
        if res.get("success"):
            self.code_edit.setText(self._latest_patched_code)
            self.bug_out.append(f"\n✓ {res['message']}")
        else:
            self.bug_out.append(f"\n✕ {res.get('error')}")

    # --- Tab 2: Resume & Job Matcher ---
    def _build_resume_tab(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setSpacing(8)

        top = QHBoxLayout()
        self.resume_edit = QTextEdit()
        self.resume_edit.setPlaceholderText("Paste your Resume text (or click 'Load Resume File...')")
        self.jd_edit = QTextEdit()
        self.jd_edit.setPlaceholderText("Paste target Job Description text here...")
        top.addWidget(self.resume_edit)
        top.addWidget(self.jd_edit)
        vl.addLayout(top, stretch=1)

        meta = QHBoxLayout()
        self.job_url_edit = QLineEdit()
        self.job_url_edit.setPlaceholderText("Optional public Job URL (if JD box is empty)")
        self.company_edit = QLineEdit()
        self.company_edit.setPlaceholderText("Company name")
        self.role_edit = QLineEdit()
        self.role_edit.setPlaceholderText("Role title (e.g., Java Developer)")
        meta.addWidget(self.job_url_edit, stretch=2)
        meta.addWidget(self.company_edit, stretch=1)
        meta.addWidget(self.role_edit, stretch=1)
        vl.addLayout(meta)

        brow = QHBoxLayout()
        btn_load_res = QPushButton("Load Resume File...")
        btn_load_res.clicked.connect(self._load_resume_file)
        btn_match = QPushButton("⚡ Calculate Match Score")
        btn_match.setObjectName("PrimaryBtn")
        btn_match.clicked.connect(self._run_resume_match)
        self.btn_save_cover = QPushButton("Save Cover Letter Draft")
        self.btn_save_cover.setEnabled(False)
        self.btn_save_cover.clicked.connect(self._save_cover_letter)
        brow.addWidget(btn_load_res)
        brow.addWidget(btn_match)
        brow.addWidget(self.btn_save_cover)
        brow.addStretch()
        vl.addLayout(brow)

        self.res_out = QTextEdit()
        self.res_out.setReadOnly(True)
        self.res_out.setPlaceholderText("Match Score %, Matched/Missing Skills, Hinglish tips & Cover Letter draft...")
        vl.addWidget(self.res_out, stretch=1)
        return w

    def _load_resume_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Resume", str(get_known_folder("desktop")), "Documents (*.pdf *.docx *.txt *.md);;All Files (*)"
        )
        if path:
            self.resume_edit.setText(path)

    def _run_resume_match(self) -> None:
        res = match_resume_to_job(
            resume_text=self.resume_edit.toPlainText().strip(),
            job_description=self.jd_edit.toPlainText().strip(),
            company_name=self.company_edit.text().strip() or "Hiring Team",
            role_title=self.role_edit.text().strip() or "Software Developer",
            job_url=self.job_url_edit.text().strip() or None,
        )
        if not res.get("success"):
            self.res_out.setText(f"Error: {res.get('error')}")
            return
        self._latest_cover_letter = res["cover_letter_draft"]
        self.btn_save_cover.setEnabled(True)
        lines = [
            f"🎯 MATCH SCORE: {res['match_score']}%",
            f"✓ Matched Skills: {', '.join(res['matched_skills']) or 'None'}",
            f"⚠ Missing Skills: {', '.join(res['missing_skills']) or 'None'}",
            f"Verdict: {res['verdict_hinglish']}",
            "",
            "--- TAILORED COVER LETTER DRAFT (NOT SENT) ---",
            res["cover_letter_draft"],
        ]
        self.res_out.setText("\n".join(lines))

    def _save_cover_letter(self) -> None:
        if not self._latest_cover_letter:
            return
        out_path = get_known_folder("desktop") / "Cover_Letter_Draft.txt"
        idx = 1
        while out_path.exists():
            out_path = get_known_folder("desktop") / f"Cover_Letter_Draft_{idx}.txt"
            idx += 1
        out_path.write_text(self._latest_cover_letter, encoding="utf-8")
        self.res_out.append(f"\n✓ Saved draft to: {out_path}")

    # --- Tab 3: Universal Multi-Language Code Scanner ---
    def _build_scanner_tab(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setSpacing(8)

        lbl = QLabel("Paste ANY code (Python, Java, JS, TS, C, C++, HTML, CSS, SQL, JSON, PowerShell, Bash...) or scan an entire folder:")
        lbl.setStyleSheet(f"color:{PALETTE['muted']}; font-size:11px;")
        lbl.setWordWrap(True)
        vl.addWidget(lbl)

        self.scan_edit = QTextEdit()
        self.scan_edit.setStyleSheet("font-family:'Consolas',monospace; font-size:12px;")
        self.scan_edit.setPlaceholderText("Paste code here to scan syntax, bugs & security leaks...")
        vl.addWidget(self.scan_edit, stretch=1)

        brow = QHBoxLayout()
        btn_scan = QPushButton("🔍 Scan Pasted Code")
        btn_scan.setObjectName("PrimaryBtn")
        btn_scan.clicked.connect(self._run_code_scan)
        btn_scan_folder = QPushButton("📁 Scan Entire Project Folder...")
        btn_scan_folder.clicked.connect(self._run_folder_scan)
        brow.addWidget(btn_scan)
        brow.addWidget(btn_scan_folder)
        brow.addStretch()
        vl.addLayout(brow)

        self.scan_out = QTextEdit()
        self.scan_out.setReadOnly(True)
        self.scan_out.setStyleSheet("font-family:'Consolas',monospace; font-size:11px;")
        vl.addWidget(self.scan_out, stretch=1)
        return w

    def _run_code_scan(self) -> None:
        code = self.scan_edit.toPlainText()
        if not code.strip():
            self.scan_out.setText("Pehle code paste karo ya 'Scan Entire Project Folder...' click karo.")
            return
        res = scan_code(code)
        lines = [
            f"Language: {res['language'].upper()}  |  Engine: {res['engine']}  |  Lines: {res['lines']}  |  Status: {res['status']}",
            f"Issues: {res['issue_count']}  {res['severity_counts']}",
            "",
        ]
        for i in res["issues"]:
            ln = f"L{i['line']}" if i["line"] else "GLOBAL"
            lines.append(f"[{i['severity']}] ({ln}) {i['category']}: {i['message']}")
            lines.append(f"    → Fix: {i['fix_hinglish']}")
        if not res["issues"]:
            lines.append("✓ Koi syntax, bug ya security issue nahi mila!")
        self.scan_out.setText("\n".join(lines))

    def _run_folder_scan(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Choose Project Folder to Scan", str(get_known_folder("desktop")))
        if not chosen:
            return
        res = scan_project_folder(chosen)
        if not res.get("success"):
            self.scan_out.setText(f"Error: {res.get('error')}")
            return
        lines = [
            f"Folder: {res['folder']}",
            f"Files Scanned: {res['files_scanned']}  |  Languages: {res['languages']}",
            f"Total Issues: {res['total_issues']}  |  By Severity: {res['severity_counts']}",
            "",
            "--- Top Buggy Files ---",
        ]
        for f in res["top_buggy_files"]:
            lines.append(f"  {f['file']} ({f['language']}) — {f['issues']} issue(s)")
        lines.append("\n--- Findings (Top 40) ---")
        for i in res["issues"][:40]:
            ln = f"L{i['line']}" if i["line"] else "?"
            lines.append(f"[{i['severity']}] {i['file']}:{ln} — {i['message']}")
            lines.append(f"    → {i['fix_hinglish']}")
        self.scan_out.setText("\n".join(lines))

    # --- Tab 4: Full System Health Doctor ---
    def _build_doctor_tab(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setSpacing(8)

        lbl = QLabel("1-click full diagnostic scan: RAM hogs, CPU, Disk, Battery, Network, SQLite DB integrity, and installed dev compilers.")
        lbl.setStyleSheet(f"color:{PALETTE['muted']}; font-size:11px;")
        lbl.setWordWrap(True)
        vl.addWidget(lbl)

        btn_doc = QPushButton("🩺 Run Full System Scan Now")
        btn_doc.setObjectName("PrimaryBtn")
        btn_doc.clicked.connect(self._run_system_doctor)
        vl.addWidget(btn_doc)

        self.doc_out = QTextEdit()
        self.doc_out.setReadOnly(True)
        self.doc_out.setStyleSheet("font-family:'Consolas',monospace; font-size:11px;")
        self.doc_out.setPlaceholderText("Click 'Run Full System Scan Now' to inspect this PC...")
        vl.addWidget(self.doc_out, stretch=1)
        return w

    def _run_system_doctor(self) -> None:
        res = scan_system_health()
        lines = [
            f"=== SYSTEM HEALTH SCORE: {res['health_score']} / 100 ===",
            f"OS: {res['os']}  |  Python: {res['python']}  |  Internet: {'ONLINE' if res['internet_online'] else 'OFFLINE'}",
            f"CPU: {res['cpu_percent']}%  |  RAM: {res['ram_percent']}% ({res['ram_free_gb']} / {res['ram_total_gb']} GB free)  |  C: Free: {res['disk_free_gb']} GB",
            f"SQLite DB: {res['db_integrity']}  |  .env Configured: {'YES' if res['env_configured'] else 'NO'}",
            "",
            "--- Problems Found ---",
        ]
        if not res["problems"]:
            lines.append("✓ Koi critical problem nahi mili!")
        for p in res["problems"]:
            lines.append(f"[{p['severity']}] {p['issue']}")
            lines.append(f"    → Fix: {p['fix']}")
        lines.append("\n--- Top RAM-Using Apps ---")
        for a in res["top_ram_apps"]:
            lines.append(f"  {a['name']:28s} {a['ram_mb']} MB")
        lines.append("\n--- Developer Runtimes ---")
        lines.append("  " + ", ".join(f"{k}:{'OK' if v else 'NO'}" for k, v in res["runtimes"].items()))
        self.doc_out.setText("\n".join(lines))

    # --- Tab 5: QA Testing, API Tester, Log Analyzer & Production Audit ---
    def _build_qa_tab(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setSpacing(8)

        # API Tester Row
        api_row = QHBoxLayout()
        self.api_method = QComboBox()
        self.api_method.addItems(["GET", "POST", "PUT", "DELETE"])
        self.api_url = QLineEdit("http://127.0.0.1:8765/api/health")
        self.api_status = QLineEdit("200")
        self.api_status.setFixedWidth(56)
        btn_api = QPushButton("Test API")
        btn_api.setObjectName("PrimaryBtn")
        btn_api.clicked.connect(self._run_api_test)
        api_row.addWidget(self.api_method)
        api_row.addWidget(self.api_url, stretch=1)
        api_row.addWidget(QLabel("Expect:"))
        api_row.addWidget(self.api_status)
        api_row.addWidget(btn_api)
        vl.addLayout(api_row)

        # Action Buttons Row
        brow = QHBoxLayout()
        btn_tests = QPushButton("▶ Run Project Tests...")
        btn_tests.clicked.connect(self._run_proj_tests)
        btn_audit = QPushButton("🛡 Production Audit...")
        btn_audit.clicked.connect(self._run_prod_audit)
        btn_log = QPushButton("📜 Analyze Log File...")
        btn_log.clicked.connect(self._run_log_analyze)
        self.ci_stack = QComboBox()
        self.ci_stack.addItems(["python", "node", "java"])
        btn_ci = QPushButton("⚙ Generate CI YAML")
        btn_ci.clicked.connect(self._run_gen_ci)
        brow.addWidget(btn_tests)
        brow.addWidget(btn_audit)
        brow.addWidget(btn_log)
        brow.addWidget(self.ci_stack)
        brow.addWidget(btn_ci)
        vl.addLayout(brow)

        self.qa_out = QTextEdit()
        self.qa_out.setReadOnly(True)
        self.qa_out.setStyleSheet("font-family:'Consolas',monospace; font-size:11px;")
        self.qa_out.setPlaceholderText("API test results, test suite output, production readiness score, log root-cause, or CI/CD YAML will appear here...")
        vl.addWidget(self.qa_out, stretch=1)
        return w

    def _run_api_test(self) -> None:
        try:
            exp = int(self.api_status.text().strip() or "200")
        except ValueError:
            exp = 200
        res = test_api_endpoint(self.api_url.text().strip(), method=self.api_method.currentText(), expected_status=exp)
        if not res.get("success"):
            self.qa_out.setText(f"API Test Error: {res.get('error')}")
            return
        self.qa_out.setText(
            f"=== {res['verdict']} ===\n"
            f"URL: {res['method']} {res['url']}\n"
            f"Status: {res['status_code']} (expected {res['expected_status']})  |  Latency: {res['elapsed_ms']} ms\n"
            f"Content-Type: {res['content_type']}\n\n--- Response Preview ---\n{res['response_preview']}"
        )

    def _run_proj_tests(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose Project Folder to Run Tests", str(Path.cwd()))
        if not folder:
            return
        res = run_project_tests(folder)
        if not res.get("success"):
            self.qa_out.setText(f"Error: {res.get('error')}")
            return
        self.qa_out.setText(f"=== TEST SUITE: {res['verdict']} ===\n\n{res['output']}")

    def _run_prod_audit(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose Project Folder for Production Audit", str(Path.cwd()))
        if not folder:
            return
        res = audit_production_readiness(folder)
        if not res.get("success"):
            self.qa_out.setText(f"Error: {res.get('error')}")
            return
        lines = [
            f"=== PRODUCTION READINESS SCORE: {res['readiness_score']} / 100  ({'READY' if res['ready_for_prod'] else 'NOT READY'}) ===",
            f"Folder: {res['folder']}",
            "\n--- Blockers ---",
            *([f"  ✕ {b}" for b in res["blockers"]] or ["  ✓ None"]),
            "\n--- Warnings ---",
            *([f"  ⚠ {w}" for w in res["warnings"]] or ["  ✓ None"]),
            "\n--- Passed ---",
            *[f"  ✓ {p}" for p in res["passed"]],
        ]
        self.qa_out.setText("\n".join(lines))

    def _run_log_analyze(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose Log File", str(Path.cwd()), "Logs (*.log *.txt);;All Files (*)")
        if not path:
            return
        res = analyze_log_text(path)
        lines = [
            f"=== LOG ANALYSIS: {res['verdict']} ===",
            f"Total lines: {res['total_lines']}  |  Counts: {res['severity_counts']}",
            "\n--- Top Repeated Errors ---",
        ]
        for e in res["top_errors"]:
            lines.append(f"  [{e['count']}x] {e['signature']}")
        if not res["top_errors"]:
            lines.append("  ✓ No errors found.")
        self.qa_out.setText("\n".join(lines))

    def _run_gen_ci(self) -> None:
        res = generate_ci_workflow(self.ci_stack.currentText())
        self.qa_out.setText(f"=== .github/workflows/ci.yml ({res['stack'].upper()}) ===\n\n{res['yaml']}")
