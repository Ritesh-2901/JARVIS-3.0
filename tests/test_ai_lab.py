"""Automated tests for AI Lab: Bug Explainer & Auto-Patcher + Resume & Job Matcher."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from jarvis.automation import bug_patcher, resume_matcher, undo


class TestAILab(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="jarvis_ailab_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_java_missing_semicolon_and_string_equals(self) -> None:
        broken = (
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        String s = "ok";\n'
            '        if (s == "ok") {\n'
            '            System.out.println("hi")\n'
            '        }\n'
            '    }\n'
            '}\n'
        )
        res = bug_patcher.analyze_and_patch(broken, "Main.java:5: error: ';' expected", language="java")
        self.assertTrue(res["success"])
        self.assertTrue(res["patch_applied"])
        self.assertIn('System.out.println("hi");', res["patched_code"])
        self.assertIn('s.equals("ok")', res["patched_code"])
        self.assertIn("@@", res["diff"])

    def test_java_array_bounds_fix_and_file_backup(self) -> None:
        broken = "for (int i = 0; i <= arr.length; i++) { }"
        f = self.tmp / "Loop.java"
        f.write_text(broken, encoding="utf-8")
        res = bug_patcher.analyze_and_patch(broken, "ArrayIndexOutOfBoundsException", language="java")
        self.assertIn("i < arr.length", res["patched_code"])

        orig_backup_dir = undo.BACKUP_DIR
        undo.BACKUP_DIR = self.tmp / "backups"
        undo.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        try:
            applied = bug_patcher.apply_patch_to_file(f, res["patched_code"])
            self.assertTrue(applied["success"])
            self.assertIn("i < arr.length", f.read_text(encoding="utf-8"))
            restored = undo.undo_last_action()
            self.assertTrue(restored["success"])
            self.assertEqual(f.read_text(encoding="utf-8"), broken)
        finally:
            undo.BACKUP_DIR = orig_backup_dir

    def test_python_missing_colon_fix(self) -> None:
        broken = "def greet(name)\n    print('hi', name)\n"
        res = bug_patcher.analyze_and_patch(broken, "SyntaxError: expected ':'", language="python")
        self.assertTrue(res["patch_applied"])
        self.assertIn("def greet(name):", res["patched_code"])

    def test_resume_matcher_score_missing_skills_and_cover_letter(self) -> None:
        resume = "Ritesh — Java, OOP, HTML, CSS, JavaScript, SQL, Git developer. Built portfolio website."
        jd = "Looking for a Java, Spring Boot, SQL, HTML, CSS, JavaScript, Docker, and Git developer."
        res = resume_matcher.match_resume_to_job(
            resume_text=resume,
            job_description=jd,
            candidate_name="Ritesh",
            company_name="Acme Corp",
            role_title="Java Web Developer",
        )
        self.assertTrue(res["success"])
        self.assertGreater(res["match_score"], 50)
        self.assertIn("Java", res["matched_skills"])
        self.assertIn("Spring Boot", res["missing_skills"])
        self.assertIn("Docker", res["missing_skills"])
        self.assertIn("Acme Corp", res["cover_letter_draft"])
        self.assertFalse(res["sent"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
