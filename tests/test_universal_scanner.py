"""Tests for Universal Multi-Language Code Scanner & Full System Doctor."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from jarvis.automation import universal_scanner as us


class TestUniversalScanner(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="jarvis_scan_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_python_ast_and_security(self) -> None:
        bad = "def foo(x=[]):\n    eval('1+1')\n    try:\n        pass\n    except:\n        pass\n"
        res = us.scan_code(bad, "bad.py")
        self.assertEqual(res["language"], "python")
        self.assertEqual(res["engine"], "python-ast")
        msgs = " ".join(i["message"] for i in res["issues"])
        self.assertIn("eval()", msgs)
        self.assertIn("Bare `except:`", msgs)
        self.assertIn("Mutable default", msgs)

    def test_secret_detection_redacted(self) -> None:
        fake_key = "sk-" + "A" * 24
        res = us.scan_code(f'key = "{fake_key}"\n', "cfg.py")
        self.assertEqual(res["status"], "CRITICAL")
        self.assertNotIn(fake_key, str(res))

    def test_java_js_c_sql_html_json(self) -> None:
        self.assertTrue(us.scan_code('if (a == "x") { }', "Test.java")["issue_count"] >= 1)
        self.assertTrue(us.scan_code('el.innerHTML = userInput; eval(x);', "app.js")["issue_count"] >= 2)
        self.assertTrue(us.scan_code('#include <stdio.h>\nint main(){ gets(buf); }', "a.c")["issue_count"] >= 1)
        self.assertTrue(us.scan_code("DELETE FROM users;", "q.sql")["issue_count"] >= 1)
        self.assertTrue(us.scan_code("<html><body><img src='x.png'></body></html>", "p.html")["issue_count"] >= 2)
        self.assertEqual(us.scan_code('{"a": 1,}', "bad.json")["engine"], "json-parser")

    def test_project_folder_scan(self) -> None:
        (self.tmp / "a.py").write_text("eval('x')", encoding="utf-8")
        (self.tmp / "q.sql").write_text("DROP TABLE users;", encoding="utf-8")
        res = us.scan_project_folder(self.tmp)
        self.assertTrue(res["success"])
        self.assertEqual(res["files_scanned"], 2)
        self.assertGreaterEqual(res["total_issues"], 2)

    def test_system_health_doctor(self) -> None:
        res = us.scan_system_health()
        self.assertTrue(res["success"])
        self.assertGreaterEqual(res["health_score"], 0)
        self.assertLessEqual(res["health_score"], 100)
        self.assertIn("runtimes", res)
        self.assertGreater(len(res["top_ram_apps"]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
