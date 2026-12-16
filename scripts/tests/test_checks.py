"""Regression checks for the local verification command."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_report


class LocalChecks(unittest.TestCase):
    """A missing test or broken local reading path cannot silently pass."""

    def test_empty_suite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            suite = root / "week-02/tests"
            suite.mkdir(parents=True)
            with patch.object(check_report, "ROOT", root):
                report, ok = check_report.build_report(check_report.run_weeks(), [])
                self.assertFalse(ok)
                self.assertIn("week-02", report)
                (suite / "test_sample.py").write_text(
                    "import unittest\nclass Example(unittest.TestCase):\n"
                    "    def test_ok(self): pass\n"
                )
                self.assertTrue(check_report.build_report(check_report.run_weeks(), [])[1])

    def test_no_suites(self):
        self.assertFalse(check_report.build_report([], [])[1])

    def test_skipped_tests_are_reported_separately(self):
        skip = dict(group="OS", about="Platform", status="skip", test="test_os", detail="Linux only")
        report, ok = check_report.build_report([("sample", [skip])], [])
        self.assertFalse(ok)
        self.assertIn("1 of 1 tests skipped", report)
        self.assertIn("Linux only", report)

    def test_relative_links(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "docs").mkdir()
            page = root / "docs/index.md"
            page.write_text("[local](../My%20File.md#notes) ![missing](lost.svg) "
                            "[web](https://example.org) [heading](#title)")
            (root / "My File.md").touch()
            self.assertEqual(list(check_report.broken_links(root, ["docs/index.md"])),
                             ["docs/index.md:1: lost.svg"])

    def test_tracked_reading_paths(self):
        root = check_report.ROOT
        pages = subprocess.check_output(
            ["git", "ls-files", "-z", "*.md"], cwd=root, text=True
        ).strip("\0").split("\0")
        self.assertEqual(list(check_report.broken_links(root, pages)), [])
        guide = (root / "docs/REPOSITORY_GUIDE.md").read_text(encoding="utf-8")
        for week in root.glob("week-[0-9][0-9]"):
            self.assertIn(f"](../{week.name}/README.md)", guide)

    def test_failed_subtest_is_a_failure(self):
        class Sample(unittest.TestCase):
            def test_records(self):
                for value in (1, 2):
                    with self.subTest(record=value):
                        self.assertEqual(value, 1)

        result = check_report.RecordingResult()
        Sample("test_records").run(result)
        suites = [("sample", result.records)]
        self.assertFalse(check_report.build_report(suites, [])[1])
        self.assertIn("record=2", check_report.failure_details(suites, []))
