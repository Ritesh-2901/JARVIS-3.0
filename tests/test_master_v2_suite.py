"""Acceptance tests for Master Prompt v2 (Sections 11-15)."""

from __future__ import annotations

import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path

from jarvis.automation import interactive_tools, preview_lab, project_memory
from jarvis.config import PROJECT_ROOT


class TestMasterV2Suite(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="jarvis_v2_test_"))
        self.proj = self.tmp / "menu_copy"
        shutil.copytree(PROJECT_ROOT / "sample_menu_project", self.proj)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_full_menu_ab_c_conflict_apply_selective_undo(self) -> None:
        # Add a fake secret file to confirm preview lab skips it
        (self.proj / ".env").write_text("SECRET=never_copy", encoding="utf-8")

        lab = preview_lab.PreviewLabSession(self.proj, constraint="Desktop ko bilkul mat badalna")
        try:
            self.assertFalse((lab.variants["original"] / ".env").exists())

            # Combine A layout + B animation + larger text (19px) into C
            c_info = lab.build_combined_c(use_layout_a=True, use_anim_b=True, font_size_px=19)
            self.assertTrue(c_info["success"])
            diff = lab.get_diff("C")
            self.assertIn("font-size: 19px;", diff)
            self.assertIn("JARVIS-PATCH:layout:start", diff)
            self.assertIn("JARVIS-PATCH:animation:start", diff)

            # Deliberate concurrent edit must be detected before Apply
            html_file = self.proj / "index.html"
            html_file.write_text(html_file.read_text(encoding="utf-8").replace(">Home<", ">Welcome<"), encoding="utf-8")
            blocked = lab.apply_variant("C", force=False)
            self.assertFalse(blocked["success"])
            self.assertTrue(blocked["conflict"])
            self.assertIn("index.html", blocked["modified_files"])

            # Approved apply succeeds
            applied = lab.apply_variant("C", force=True)
            self.assertTrue(applied["success"])

            # Selective undo of ONLY animation preserves layout, font-size: 19px, AND 'Welcome' label!
            undone = preview_lab.selective_undo_patch(self.proj, "animation")
            self.assertTrue(undone["success"])
            final_css = (self.proj / "styles.css").read_text(encoding="utf-8")
            final_html = html_file.read_text(encoding="utf-8")
            self.assertNotIn("JARVIS-PATCH:animation:start", final_css)
            self.assertIn("JARVIS-PATCH:layout:start", final_css)
            self.assertIn("font-size: 19px;", final_css)
            self.assertIn(">Welcome<", final_html)
        finally:
            lab.cleanup()

    def test_bookmarks_decisions_and_watcher(self) -> None:
        pm = project_memory.ProjectMemoryStore(self.tmp / "pm.db")
        b = pm.save_bookmark("Portfolio", str(self.proj), open_tasks=["Check mobile"], next_action="Apply C")
        self.assertTrue(b["success"])

        # Modify file after bookmark -> resume detects changed file
        (self.proj / "styles.css").write_text("/* changed */\n" + (self.proj / "styles.css").read_text(encoding="utf-8"), encoding="utf-8")
        res = pm.resume_bookmark("Portfolio")
        self.assertTrue(res["success"])
        self.assertIn("styles.css (modified)", res["changed_since_bookmark"])

        # Decision note + missing record honesty
        pm.save_decision("Portfolio", "registration validation", "Prevent blank email submissions", "test_email")
        found = pm.explain_decision("validation")
        self.assertTrue(found["has_record"])
        missing = pm.explain_decision("nonexistent_feature_xyz")
        self.assertFalse(missing["has_record"])

        # Watcher fires once when file updates
        ev_box: list[dict] = []
        done = threading.Event()
        watch_file = self.tmp / "build.ok"

        def _cb(ev: dict) -> None:
            ev_box.append(ev)
            done.set()

        w = pm.start_file_watcher(watch_file, timeout_sec=5, on_event=_cb)
        time.sleep(0.3)
        watch_file.write_text("done", encoding="utf-8")
        self.assertTrue(done.wait(timeout=3.0))
        self.assertEqual(ev_box[0]["status"], "triggered")

        # Cancelled watcher
        w2 = pm.start_file_watcher(self.tmp / "never.ok", timeout_sec=10)
        c2 = pm.cancel_watcher(w2["id"])
        self.assertEqual(c2["status"], "cancelled")

    def test_interactive_tools_and_guide_me(self) -> None:
        trace = interactive_tools.trace_java_for_loop(start=1, limit=5, step=1, op="sum")
        self.assertTrue(trace["success"])
        self.assertEqual(trace["trace_mode"], "verified_simulation")
        self.assertEqual(trace["final_variables"]["sum"], 10)

        est = interactive_tools.calculate_website_cost(
            [{"name": "Home Page", "hours": 4}, {"name": "Contact Form", "hours": 2}],
            hourly_rate_inr=500,
            discount_percent=10,
        )
        self.assertEqual(est["grand_total_inr"], 2700.0)
        self.assertFalse(est["sent"])

        guide = interactive_tools.get_guide_steps("Eclipse Git branch")
        self.assertEqual(guide["mode"], "guide_me_read_only")
        self.assertFalse(guide["auto_clicked"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
