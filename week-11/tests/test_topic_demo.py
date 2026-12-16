"""Exercise the optional demo's collection cell without GitHub or Wikipedia."""

from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch


WEEK = Path(__file__).resolve().parents[1]
NOTEBOOK = WEEK / "notebooks/choose-a-wikipedia-topic.ipynb"


class TopicDemoTests(unittest.TestCase):
    """The online demo tells readers why collection stopped and what they can change."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(folder.name)
        cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
        inputs, collect, *self.later = ["".join(cell["source"]) for cell in cells if cell["cell_type"] == "code"]
        self.values = {}
        exec(inputs, self.values)
        # A local stand-in keeps this test offline even in a shallow checkout.
        self.source = b"# Offline collection stand-in"
        self.collect = re.sub(r"[a-f0-9]{64}", hashlib.sha256(self.source).hexdigest(), collect, count=1)
        download = patch("urllib.request.urlopen", side_effect=lambda *a, **kw: io.BytesIO(self.source))
        self.download = download.start()
        self.addCleanup(download.stop)
        command = patch("subprocess.run")
        self.build = command.start()
        self.addCleanup(command.stop)

    def run_cell(self):
        text = io.StringIO()
        with redirect_stdout(text):
            exec(self.collect, self.values)
        return text.getvalue()

    def sample(self, stopped):
        def build(command, cwd, **kwargs):
            folder = shutil.copytree(WEEK / "tests/fixtures/toy", cwd / "dataset")
            recipe = folder / "manifest.json"
            manifest = json.loads(recipe.read_text())
            manifest.update(generator={}, build_stats={"target_reached": stopped, "candidates_seen": 6})
            recipe.write_text(json.dumps(manifest))
            return subprocess.CompletedProcess(command, 0, "", "")
        self.build.side_effect = build
        return self.run_cell()

    def test_complete_sample_can_have_fewer_articles_than_candidate_pages(self):
        self.assertNotIn("SIZE LIMIT", self.sample(False))
        args = self.build.call_args.args[0]
        self.assertEqual(int(args[args.index("--target-bytes") + 1]), 4 * 1024 * 1024)

    def test_cutoff_at_demo_maximum_suggests_a_smaller_category(self):
        result = self.sample(True)
        self.assertIn("SIZE LIMIT", result)
        self.assertIn("4 of 6 candidate pages", result)
        self.assertIn("narrower category", result)
        self.assertNotIn("Increase MAX_KIB", result)

    def test_small_limit_names_the_setting_in_the_notebook(self):
        self.values["MAX_KIB"] = 1
        self.build.return_value = subprocess.CompletedProcess(
            [], 1, "", "no article fits in 1024 bytes. Nothing written. Increase --target-bytes to fit the first article.")
        with self.assertRaisesRegex(RuntimeError, "MAX_KIB") as error:
            self.run_cell()
        self.assertNotIn("--target-bytes", str(error.exception))

    def test_unknown_category_points_to_the_spelling(self):
        self.values["CATEGORY"] = "dog breads"
        self.build.return_value = subprocess.CompletedProcess(
            [], 1, "", "No usable articles in Category:dog breads. Check the category name and search depth.")
        with self.assertRaisesRegex(RuntimeError, "dog breads.*spelling.*CATEGORY") as error:
            self.run_cell()
        self.assertNotIn("MAX_KIB", str(error.exception))

    def test_slow_collection_has_a_recovery_step(self):
        self.build.side_effect = subprocess.TimeoutExpired(["builder"], 240)
        with self.assertRaisesRegex(RuntimeError, "4 minutes.*retry.*smaller category"):
            self.run_cell()

    def test_wikipedia_connection_errors_are_distinct_from_collection_limits(self):
        for error, hint in (("urllib.error.URLError: unreachable", "Wikipedia.*connection"),
                            ("urllib.error.HTTPError: HTTP Error 403: Forbidden", "Wikipedia.*403")):
            with self.subTest(error=error):
                self.build.return_value = subprocess.CompletedProcess([], 1, "", "Traceback\n" + error)
                with self.assertRaisesRegex(RuntimeError, hint):
                    self.run_cell()

    def test_changing_the_topic_requires_a_new_collection(self):
        self.sample(False)
        self.values["CATEGORY"] = "Sorting algorithms"
        with self.assertRaisesRegex(RuntimeError, "Collect the articles"):
            exec(self.later[0], self.values)

    def test_failed_rerun_cannot_reuse_previous_results_or_create_an_archive(self):
        self.sample(False)
        self.build.side_effect = subprocess.TimeoutExpired(["builder"], 240)
        with self.assertRaises(RuntimeError):
            self.run_cell()
        for index, cell in enumerate(self.later):
            with self.subTest(index=index), self.assertRaisesRegex(RuntimeError, "Collect the articles"):
                exec(cell, self.values)
        self.assertFalse(list(Path("data").glob("*/*.zip")))
        self.sample(False)
        with redirect_stdout(io.StringIO()):
            for cell in self.later:
                exec(cell, self.values)
        self.assertEqual(len(list(Path("data").glob("*/*.zip"))), 1)

    def test_changed_download_never_runs(self):
        self.source = b"unexpected builder"
        with self.assertRaisesRegex(ValueError, "reviewed version"):
            self.run_cell()
        self.build.assert_not_called()

    def test_builder_download_timeout_is_distinct_from_a_large_category(self):
        self.download.side_effect = TimeoutError("timed out")
        with self.assertRaisesRegex(RuntimeError, "GitHub.*connection"):
            self.run_cell()
        self.build.assert_not_called()
