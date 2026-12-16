"""Offline checks for the saved recipes and pilot entry points."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


WEEK = Path(__file__).resolve().parents[1]
SCRIPTS = WEEK / "scripts"


class PilotTest(unittest.TestCase):
    """Saved topic identities, restore behavior and launch guards work offline."""

    def test_manifests(self):
        files = list((WEEK / "manifests").glob("*.json"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(path=path):
                recipe = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(path.stem, recipe["dataset_id"])
                self.assertRegex(recipe["articles_sha256"], r"^[a-f0-9]{64}$")
                self.assertTrue(path.stem.endswith("-" + recipe["articles_sha256"][:12]))
                self.assertLessEqual(recipe["actual_bytes"], recipe["requested_bytes"])
                ids = [page["article_id"] for page in recipe["pages"]]
                self.assertEqual(len(ids), recipe["article_count"])
                self.assertEqual(len(ids), len(set(ids)))
                self.assertTrue(all(page["revision_id"] > 0 for page in recipe["pages"]))

    def test_restore_skips_only_complete_matching_copies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "toy"
            data.mkdir()
            articles = data / "articles.jsonl"
            articles.write_bytes(b"{}\n")
            recipe = json.dumps({"dataset_id": "toy", "articles_sha256":
                                 hashlib.sha256(articles.read_bytes()).hexdigest()})
            (root / "toy.json").write_text(recipe)
            manifest = data / "manifest.json"
            manifest.write_text(recipe)

            def restore():
                return subprocess.run(["bash", SCRIPTS / "restore-datasets.sh", root, root],
                                      env=dict(os.environ, PYTHON=sys.executable),
                                      capture_output=True, text=True)

            self.assertIn("already restored toy", restore().stdout)
            manifest.write_text("{}")
            self.assertIn("refusing to overwrite", restore().stderr)
            manifest.write_text(recipe)
            articles.write_bytes(b"changed")
            self.assertIn("refusing to overwrite", restore().stderr)
            self.assertEqual(articles.read_bytes(), b"changed")

    def test_bad_inputs_stop_before_network_access(self):
        for command, message in [
            ([sys.executable, SCRIPTS / "wiki_topic_dataset.py", "survey", "--category",
              "X", "--requests-per-minute", "0"], "positive and finite"),
            (["bash", SCRIPTS / "hadoop/publish-to-shelf.sh"], "Usage:"),
            ([sys.executable, SCRIPTS / "hadoop/assignment.py"], "HADOOP_HOME"),
        ]:
            with self.subTest(command=command):
                result = subprocess.run(command, env=dict(os.environ, HADOOP_HOME=""),
                                        capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
