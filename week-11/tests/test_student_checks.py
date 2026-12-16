"""Check how the notebook responds to common unfinished or incorrect solutions."""

from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

WEEK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEEK / "scripts"))
from build_notebooks import ANALYTICS, CHECKS, DOWNLOAD, EXPECTED, SOLUTION, STUDENT
from notebook_support import MAX_EXACT_ARTICLES, exact_pairs, load_dataset


class StudentCheckTests(unittest.TestCase):
    """Students see the first function to fix before comparing any articles."""

    def run_checks(self, code):
        output, names = io.StringIO(), {}
        with redirect_stdout(output):
            exec(code, names)
            exec(CHECKS, names)
        return names["IMPLEMENTED"], output.getvalue()

    def test_blank_partial_and_complete_notebooks(self):
        for code in (STUDENT, SOLUTION + "\ndef tokenize(text): return None"):
            passed, output = self.run_checks(code)
            self.assertFalse(passed)
            self.assertIn("tokenize returned nothing yet", output)
        self.assertTrue(self.run_checks(SOLUTION)[0])

    def test_wrong_answers_name_the_function_and_show_the_result(self):
        for function, body in (
                ("tokenize(text)", 're.findall("[a-z]+", text)'),
                ("tokenize(text)", 're.findall("[a-z]{2,}", text.lower())'),
                ("tokenize(text)", 're.findall("[a-z\']+", text.lower())'),
                ("tokenize(text)", 're.findall("[a-zé]+", text.lower())'),
                ("shingles(text, k=2)", "set(zip(text.split(), text.split()[1:]))"),
                ("shingles(text, k=2)", "set(zip(tokenize(text), tokenize(text)[1:]))"),
                ("shingles(text, k=2)", "set()"),
                ("jaccard(left, right)", "len(left & right) / max(len(left), len(right))")):
            with self.subTest(body=body):
                passed, output = self.run_checks(SOLUTION + f"\ndef {function}: return {body}")
                self.assertFalse(passed)
                self.assertIn(function.split("(")[0] + " needs a fix", output)
                self.assertIn("Expected", output)
                self.assertIn("Yours gave", output)
                self.assertNotIn("PASS:", output)

    def test_groups_cannot_have_zero_or_negative_length(self):
        code = SOLUTION + """
original = shingles
def shingles(text, k=2):
    return original(text, k) if k >= 0 else set()
"""
        passed, output = self.run_checks(code)
        self.assertFalse(passed)
        self.assertIn("k=-1", output)

    def test_shingles_must_follow_the_same_word_rules_as_tokenize(self):
        for pattern in (r"\w+", "[a-z']+"):
            with self.subTest(pattern=pattern):
                code = SOLUTION + f"""
def shingles(text, k=2):
    if k < 1:
        raise ValueError
    words = re.findall({pattern!r}, text.lower())
    return set(zip(*(words[i:] for i in range(k))))
"""
                passed, output = self.run_checks(code)
                self.assertFalse(passed)
                self.assertIn("shingles needs a fix", output)


class ChangedTopicTests(unittest.TestCase):
    """A failed reload must stop both scoring and answer checks in the same kernel."""

    def setUp(self):
        self.toy = load_dataset(WEEK / "tests/fixtures/toy")
        self.load = Mock(return_value=self.toy)
        self.kernel = dict(os=os, ROOT=WEEK.parent, configured_dataset=self.load,
                           exact_pairs=exact_pairs, MAX_EXACT_ARTICLES=MAX_EXACT_ARTICLES)

    def run_cells(self, *cells):
        output = io.StringIO()
        with redirect_stdout(output):
            for cell in cells:
                exec(cell, self.kernel)
        return output.getvalue()

    def test_failed_load_then_retry(self):
        text = self.run_cells(DOWNLOAD, SOLUTION, CHECKS, ANALYTICS, EXPECTED)
        self.assertIn("PASS: all six", text)
        self.load.side_effect = ValueError("interrupted")
        with self.assertRaisesRegex(ValueError, "interrupted"):
            self.run_cells(DOWNLOAD)

        # Run the answer check first to catch scores left over from the previous run.
        for cell in (EXPECTED, ANALYTICS):
            text = self.run_cells(cell)
            self.assertIn("NO ARTICLES LOADED", text)
            self.assertNotIn("PASS:", text)
            self.assertNotIn("Pairs:", text)
        self.assertIsNone(self.kernel["sample"])

        self.load.side_effect = None
        text = self.run_cells(DOWNLOAD, ANALYTICS, EXPECTED)
        self.assertIn("PASS: all six", text)

    def test_a_successful_switch_still_requires_a_new_comparison(self):
        self.run_cells(DOWNLOAD, SOLUTION, CHECKS, ANALYTICS)
        manifest, rows = self.toy
        self.load.return_value = ({**manifest, "fixture": False}, rows)
        self.assertIn("INCOMPLETE", self.run_cells(DOWNLOAD, EXPECTED))
        self.assertIn("Real topic:", self.run_cells(ANALYTICS, EXPECTED))

    def test_the_local_folder_replacement_also_invalidates_old_scores(self):
        manifest, rows = self.toy
        self.load.return_value = ({**manifest, "fixture": False}, rows)
        self.assertIn("Real topic:", self.run_cells(DOWNLOAD, SOLUTION, CHECKS, ANALYTICS, EXPECTED))
        line, = (s for s in DOWNLOAD.splitlines() if s.startswith("manifest, articles ="))
        manual = DOWNLOAD.replace(line, "manifest, articles = load_folder()")
        self.kernel["load_folder"] = Mock(side_effect=FileNotFoundError)
        with self.assertRaises(FileNotFoundError):
            self.run_cells(manual)
        self.assertIn("NO ARTICLES LOADED", self.run_cells(EXPECTED))
        self.assertIn("NO ARTICLES LOADED", self.run_cells(ANALYTICS))
