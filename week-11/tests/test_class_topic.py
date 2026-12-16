"""Run the instructor commands without Wikipedia, SSH or a cluster."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

WEEK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEEK / "scripts"))
import class_topic


class ClassTopicTests(unittest.TestCase):
    """Instructors can check a version and share matching settings without guessing sizes or hashes."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "sample"
        shutil.copytree(WEEK / "tests/fixtures/toy", self.folder)
        self.recipe = self.folder / "manifest.json"
        self.m = json.loads(self.recipe.read_text())
        self.m.pop("fixture")
        self.m["requested_bytes"] = 262144
        self.digest = self.m["articles_sha256"]
        self.name = "enwiki-synthetic-demo-" + self.digest[:12]
        self.m["dataset_id"] = self.name
        self.recipe.write_text(json.dumps(self.m))
        commands = patch("subprocess.run")
        self.run_command = commands.start()
        self.absent = subprocess.CompletedProcess([], 1, stdout="", stderr="")
        self.ok = subprocess.CompletedProcess([], 0, stdout="", stderr="")
        self.run_command.side_effect = self.healthy_cluster
        self.addCleanup(commands.stop)

    def healthy_cluster(self, command, **kwargs):
        return self.absent if command[2:4] == ["-test", "-e"] else self.ok

    def invoke(self, action, path):
        output = io.StringIO()
        with redirect_stdout(output):
            class_topic.main([action, str(path)])
        return output.getvalue()

    def test_review_and_handoff_are_offline(self):
        output = self.invoke("review", self.folder)
        for value in (self.name, "Park", self.digest, "711", "4 articles"):
            self.assertIn(value, output)
        with redirect_stderr(io.StringIO()):
            settings = json.loads(self.invoke("settings", self.recipe))
            self.assertEqual(settings, json.loads(self.invoke("settings", self.folder)))
        self.assertEqual(settings["REMOTE_DATASET"], "/datasets/wikipedia-topics/" + self.name)
        self.assertEqual(settings["EXPECTED_SHA256"], self.digest)
        self.run_command.assert_not_called()

    def test_existing_chess_reproduces_student_settings(self):
        recipe = next((WEEK.parent / "week-10/manifests").glob("enwiki-chess-openings-*.json"))
        example = json.loads((WEEK / "docs/notebook-access.example.json").read_text())
        message = io.StringIO()
        with redirect_stderr(message):
            self.assertEqual(json.loads(self.invoke("settings", recipe)), example)
        self.assertIn("183 articles", message.getvalue())
        self.assertIn("1481971 bytes", message.getvalue())
        self.assertIn(recipe.stem, message.getvalue())
        self.run_command.assert_not_called()

    def test_review_flags_a_collection_stopped_by_its_byte_limit(self):
        for stopped in (False, True):
            with self.subTest(stopped=stopped):
                self.recipe.write_text(json.dumps({**self.m, "build_stats": {"target_reached": stopped}}))
                output = self.invoke("review", self.folder)
                self.assertEqual("SIZE LIMIT" in output, stopped)
                self.assertIn("Park", output)
        self.run_command.assert_not_called()

    def test_settings_refuse_a_manifest_the_class_cannot_use(self):
        for field, value in (("fixture", True), ("article_count", 1),
                             ("actual_bytes", 64 * 1024 * 1024 + 1), ("schema_version", 2)):
            with self.subTest(field=field):
                self.recipe.write_text(json.dumps({**self.m, field: value}))
                with self.assertRaisesRegex(SystemExit, "version 1 manifest"):
                    self.invoke("settings", self.recipe)
        self.run_command.assert_not_called()

    def test_wrong_hash_unsafe_topic_or_damaged_articles_stop_before_staging(self):
        for name in (self.name[:-1] + "0", "enwiki-../other-" + self.digest[:12], self.name):
            with self.subTest(name=name):
                self.m["dataset_id"] = name
                self.recipe.write_text(json.dumps(self.m))
                if name == self.name:
                    (self.folder / "articles.jsonl").write_bytes(b"changed")
                with self.assertRaises(SystemExit):
                    self.invoke("publish", self.folder)
                self.run_command.assert_not_called()

    def test_collection_needs_two_articles_with_the_assigned_topic(self):
        path = self.folder / "articles.jsonl"
        rows = path.read_bytes().splitlines(keepends=True)
        for raw in (rows[0], b"".join(rows).replace(b"synthetic-demo", b"other", 1)):
            with self.subTest(size=len(raw)):
                path.write_bytes(raw)
                digest = hashlib.sha256(raw).hexdigest()
                self.m.update(dataset_id="enwiki-synthetic-demo-" + digest[:12],
                              actual_bytes=len(raw), articles_sha256=digest,
                              article_count=len(raw.splitlines()))
                self.recipe.write_text(json.dumps(self.m))
                with self.assertRaisesRegex(SystemExit, "at least two|topic differs"):
                    self.invoke("publish", self.folder)
        self.run_command.assert_not_called()

    @patch("builtins.input", return_value="")
    def test_cancel_does_not_touch_hdfs(self, _):
        with self.assertRaises(SystemExit):
            self.invoke("publish", self.folder)
        self.run_command.assert_not_called()

    @patch("builtins.input", side_effect=EOFError)
    def test_no_input_also_cancels_before_staging(self, _):
        with self.assertRaisesRegex(SystemExit, "Cancelled before staging"):
            self.invoke("publish", self.folder)
        self.run_command.assert_not_called()

    @patch("builtins.input", return_value="publish")
    def test_publish_stages_both_files_and_uses_actual_bytes(self, _):
        self.invoke("publish", self.folder)
        commands = [list(map(str, call.args[0])) for call in self.run_command.call_args_list]
        self.assertEqual(commands[0], ["hdfs", "dfs", "-test", "-e",
                                      "/datasets/wikipedia-topics/" + self.name])
        stage = commands[1][-1]
        self.assertTrue(stage.startswith("topic-" + self.name + "-"))
        self.assertEqual(commands[1], ["hdfs", "dfs", "-mkdir", stage])
        self.assertEqual(commands[2], ["hdfs", "dfs", "-put", str(self.folder / "articles.jsonl"),
                                       str(self.recipe), stage + "/"])
        self.assertTrue(commands[3][1].endswith("/hadoop/publish-to-shelf.sh"))
        self.assertEqual(commands[3][2:], [stage, self.name, self.digest, "711",
                                           hashlib.sha256(self.recipe.read_bytes()).hexdigest()])

    @patch("builtins.input", return_value="publish")
    def test_unavailable_library_or_existing_version_never_stages(self, _):
        for code, error, reason in ((0, "", "already exists"), (1, "timeout", "Cannot check"),
                                    (2, "", "Cannot check")):
            with self.subTest(code=code):
                self.run_command.reset_mock()
                self.run_command.side_effect = [subprocess.CompletedProcess([], code, "", error)]
                with self.assertRaisesRegex(SystemExit, reason):
                    self.invoke("publish", self.folder)
                self.assertEqual(self.run_command.call_count, 1)

    @patch("builtins.input", return_value="publish")
    def test_retry_after_a_partial_upload_or_refusal_uses_a_new_folder(self, _):
        for step in (1, 2, 3):
            with self.subTest(step=step):
                self.run_command.reset_mock()
                self.run_command.side_effect = ([self.absent] + [self.ok] * (step - 1)
                                                + [subprocess.CalledProcessError(1, ["hdfs"])])
                with self.assertRaisesRegex(SystemExit, "same command"):
                    self.invoke("publish", self.folder)
                self.assertEqual(self.run_command.call_count, step + 1)
                first = self.run_command.call_args_list[1].args[0][-1]
                self.run_command.side_effect = self.healthy_cluster
                self.invoke("publish", self.folder)
                self.assertNotEqual(first, self.run_command.call_args.args[0][2])
