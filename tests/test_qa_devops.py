"""Automated tests for QA Testing, API Tester, Log Analyzer, Production Audit & CI/CD Generator."""

from __future__ import annotations

import json
import shutil
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from jarvis.automation import qa_devops as qa


class _MockHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"status": "ok", "service": "jarvis"}).encode("utf-8"))

    def log_message(self, _fmt: str, *_args) -> None:
        pass


class TestQADevOps(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="jarvis_qa_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_api_endpoint_tester_pass_and_fail(self) -> None:
        srv = HTTPServer(("127.0.0.1", 0), _MockHandler)
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            ok = qa.test_api_endpoint(f"http://127.0.0.1:{port}/health", expected_status=200, expected_contains="jarvis")
            self.assertTrue(ok["success"] and ok["passed"])
            self.assertGreaterEqual(ok["elapsed_ms"], 0)

            bad = qa.test_api_endpoint(f"http://127.0.0.1:{port}/health", expected_status=201)
            self.assertTrue(bad["success"])
            self.assertFalse(bad["passed"])
        finally:
            srv.shutdown()
            srv.server_close()

    def test_run_project_tests_unittest(self) -> None:
        tdir = self.tmp / "tests"
        tdir.mkdir()
        (tdir / "test_sample.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_ok(self): self.assertEqual(2+2, 4)\n",
            encoding="utf-8",
        )
        res = qa.run_project_tests(self.tmp)
        self.assertTrue(res["success"] and res["passed"])
        self.assertEqual(res["framework"], "unittest")

    def test_production_readiness_audit(self) -> None:
        (self.tmp / "app.py").write_text("DEBUG = True\n", encoding="utf-8")
        res = qa.audit_production_readiness(self.tmp)
        self.assertTrue(res["success"])
        self.assertFalse(res["ready_for_prod"])
        self.assertGreaterEqual(len(res["blockers"]), 2)

    def test_log_analyzer(self) -> None:
        sample = (
            "2027-01-01 10:00:01 INFO Server started\n"
            "2027-01-01 10:00:02 ERROR Database timeout\n"
            "2027-01-01 10:00:05 ERROR Database timeout\n"
            "2027-01-01 10:00:06 WARN High RAM usage\n"
        )
        res = qa.analyze_log_text(sample)
        self.assertEqual(res["severity_counts"]["ERROR"], 2)
        self.assertEqual(res["severity_counts"]["WARN"], 1)
        self.assertEqual(res["top_errors"][0]["count"], 2)

    def test_ci_workflow_generator(self) -> None:
        res = qa.generate_ci_workflow("java", save_to_project=str(self.tmp))
        self.assertTrue(res["success"])
        wf = Path(res["saved_path"])
        self.assertTrue(wf.exists())
        self.assertIn("mvn -B test", wf.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
