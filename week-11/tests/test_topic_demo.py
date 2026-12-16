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
        inputs, collect = ["".join(cell["source"]) for cell in cells if cell["cell_type"] == "code"][:2]
        self.values = {}
        exec(inputs, self.values)
        # A local stand-in keeps this test offline even in a shallow checkout.
        source = b"# Offline collection stand-in"
        self.collect = re.sub(r"[a-f0-9]{64}", hashlib.sha256(source).hexdigest(), collect, count=1)
        download = patch("urllib.request.urlopen", return_value=io.BytesIO(source))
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
        with self.assertRaisesRegex(RuntimeError, "4 minutes.*smaller category"):
            self.run_cell()

    def test_changed_download_never_runs(self):
        self.download.return_value = io.BytesIO(b"unexpected builder")
        with self.assertRaisesRegex(ValueError, "reviewed version"):
            self.run_cell()
        self.build.assert_not_called()

    def test_builder_download_timeout_is_distinct_from_a_large_category(self):
        self.download.side_effect = TimeoutError("timed out")
        with self.assertRaisesRegex(RuntimeError, "GitHub.*connection"):
            self.run_cell()
        self.build.assert_not_called()
