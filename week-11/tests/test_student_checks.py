"""Check how the notebook responds to common unfinished or incorrect solutions."""

from contextlib import redirect_stdout
import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_notebooks import CHECKS, SOLUTION, STUDENT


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
