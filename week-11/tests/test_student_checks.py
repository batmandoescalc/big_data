"""Check how the notebook responds to common unfinished or incorrect solutions."""

from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

WEEK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_notebooks import CHECKS, SOLUTION, STUDENT
import notebook_support as support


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
    """A failed load clears the last topic's results, and a retry works in the same kernel."""

    def open_notebook(self, name):
        """Prepare a completed notebook in a temporary copy of the repository."""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for folder in ("scripts", "tests/fixtures"):
            shutil.copytree(WEEK / folder, self.root / "week-11" / folder)
        (self.root / ".local").mkdir()
        notebook = json.loads((WEEK / "notebooks" / name).read_text(encoding="utf-8"))
        # There is one code cell per section, so section 5 is self.sections[5].
        self.sections = [None] + ["".join(c["source"]) for c in notebook["cells"]
                                  if c["cell_type"] == "code"]
        self.sections[3] = SOLUTION
        self.names, self.short = {}, False

    def run_sections(self, *numbers):
        """Run the real cells with shared variables, as one Jupyter kernel does."""
        output = io.StringIO()
        with redirect_stdout(output), patch.dict("os.environ", {}, clear=True), \
                patch.object(sys, "path", sys.path[:]), \
                patch.object(Path, "cwd", return_value=self.root), \
                patch.object(support, "_fetch_file", side_effect=self.fetch), \
                patch.object(support.shutil, "which", return_value="ssh"):
            for number in numbers:
                exec(self.sections[number], self.names)
        return output.getvalue()

    def library(self, topic):
        rows = [{"article_id": i, "revision_id": 1, "title": f"{topic} {i}", "topic": topic,
                 "source_url": "https://example.org", "text": f"a page about {topic}"} for i in (1, 2)]
        raw = "\n".join(map(json.dumps, rows)).encode()
        return {"articles.jsonl": raw, "manifest.json": json.dumps({
            "schema_version": 1, "dataset_id": topic, "actual_bytes": len(raw), "article_count": 2,
            "articles_sha256": hashlib.sha256(raw).hexdigest()}).encode()}

    def fetch(self, command, destination, limit, timeout):
        """Stand in for SSH. A short transfer loses the end of the article file."""
        topic, filename = command[-1].split("/")[-2:]
        raw = self.library(topic)[filename]
        cut = self.short and filename == "articles.jsonl"
        Path(destination).write_bytes(raw[:-5] if cut else raw)

    def choose(self, topic):
        manifest = json.loads(self.library(topic)["manifest.json"])
        (self.root / ".local/notebook-access.json").write_text(json.dumps({
            "DATA_MODE": "vm", "SSH_TARGET": "example", "REMOTE_DATASET": "/library/" + topic,
            "EXPECTED_SHA256": manifest["articles_sha256"]}))

    def assert_cleared(self):
        for sections in ((5,), (6,), (5, 6)):
            output = self.run_sections(*sections)
            self.assertIn("Fix the error in section 2, then run all cells again.", output)
            for old in ("PASS", "Pairs", "Real topic", "chess", "Park"):
                self.assertNotIn(old, output)
        for name in ("manifest", "articles", "sample", "titles", "pairs", "scores"):
            self.assertIsNone(self.names[name], name)

    def test_failed_load_clears_old_results_and_a_retry_works(self):
        for notebook in ("student.ipynb", "instructor-key.ipynb"):
            for first in ("practice", "chess"):
                for failure in ("unreadable settings", "short transfer"):
                    with self.subTest(notebook=notebook, first=first, failure=failure):
                        self.open_notebook(notebook)
                        if first == "chess":
                            self.choose("chess")
                        output = self.run_sections(1, 2, 3, 4, 5, 6)
                        self.assertIn("1.000  " + ("chess 1" if first == "chess" else "Park"), output)
                        self.assertIn("Real topic" if first == "chess" else "PASS: all six", output)

                        self.choose("stars")
                        if failure == "short transfer":
                            self.short = True
                            message = "stopped early"
                        else:
                            (self.root / ".local/notebook-access.json").write_text("{")
                            message = "Invalid JSON"
                        with self.assertRaisesRegex(ValueError, message):
                            self.run_sections(2)
                        self.assert_cleared()

                        self.short = False
                        self.choose("stars")
                        output = self.run_sections(2, 5, 6)
                        self.assertIn("1.000  stars 1 / stars 2", output)
                        self.assertIn("Real topic", output)

    def test_password_only_replacement_line_also_clears_old_results(self):
        self.open_notebook("student.ipynb")
        self.assertIn("PASS: all six", self.run_sections(1, 2, 3, 4, 5, 6))
        lines = self.sections[2].splitlines()
        found = [i for i, line in enumerate(lines) if line.startswith("manifest, articles =")]
        self.assertEqual(len(found), 1)
        lines[found[0]] = ("from notebook_support import load_dataset\n"
                           "manifest, articles = load_dataset(ROOT / 'copy')")
        self.sections[2] = "\n".join(lines)
        with self.assertRaises(FileNotFoundError):
            self.run_sections(2)
        self.assert_cleared()

        (self.root / "copy").mkdir()
        for filename, raw in self.library("stars").items():
            (self.root / "copy" / filename).write_bytes(raw)
        self.assertIn("1.000  stars 1 / stars 2", self.run_sections(2, 5, 6))
