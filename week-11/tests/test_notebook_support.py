"""Behavior checks for notebook access, corrupted data and bounded analysis."""

import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import notebook_support as support


class DatasetChecks(unittest.TestCase):
    """Reject damaged datasets rather than teaching from silently changed inputs."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "toy"
        shutil.copytree(Path(__file__).parent / "fixtures/toy", self.root)

    def tearDown(self):
        self.temporary.cleanup()

    def test_fixture(self):
        manifest, records = support.load_dataset(self.root)
        self.assertTrue(manifest["fixture"])
        self.assertEqual(len(records), 4)

    def test_unicode_separator_inside_article_is_not_a_record_boundary(self):
        articles = self.root / "articles.jsonl"
        raw = articles.read_bytes().replace(b"red dogs", "red\u2028dogs".encode())
        articles.write_bytes(raw)
        path = self.root / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest.update(actual_bytes=len(raw), articles_sha256=hashlib.sha256(raw).hexdigest())
        path.write_text(json.dumps(manifest))
        _, records = support.load_dataset(self.root)
        self.assertIn("red\u2028dogs", records[0]["text"])

    def test_changed_bytes(self):
        p = self.root / "articles.jsonl"
        p.write_bytes(p.read_bytes().replace(b"dogs", b"cats"))
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            support.load_dataset(self.root)

    def test_duplicate_and_missing_fields(self):
        for failure in ("duplicate", "missing"):
            with self.subTest(failure=failure):
                rows = [json.loads(line) for line in (self.root / "articles.jsonl").read_text().splitlines()]
                if failure == "duplicate":
                    rows[1]["article_id"] = rows[0]["article_id"]
                else:
                    rows[0].pop("text", None)
                raw = ("\n".join(map(json.dumps, rows)) + "\n").encode()
                (self.root / "articles.jsonl").write_bytes(raw)
                p = self.root / "manifest.json"
                m = json.loads(p.read_text())
                m.update(actual_bytes=len(raw), articles_sha256=hashlib.sha256(raw).hexdigest())
                p.write_text(json.dumps(m))
                with self.assertRaises(ValueError):
                    support.load_dataset(self.root)

    def test_size_cap(self):
        with self.assertRaises(ValueError):
            support.load_dataset(self.root, max_bytes=10)

    def test_existing_verified_cache_needs_no_ssh(self):
        with patch("subprocess.Popen", side_effect=AssertionError("network used")):
            self.assertEqual(len(support.download_dataset("alias", "/data/x", self.root)[1]), 4)

    def test_partial_cache_gives_recovery_instructions_and_preserves_files(self):
        (self.root / "articles.jsonl").unlink()
        saved = (self.root / "manifest.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "Incomplete local copy.*toy.*[Ww]ait.*[Mm]ove"):
            support.download_dataset("alias", "/data/x", self.root)
        self.assertEqual((self.root / "manifest.json").read_bytes(), saved)

    def test_unreadable_saved_manifest_points_to_the_local_copy(self):
        (self.root / "manifest.json").write_text("{")
        with self.assertRaisesRegex(ValueError, "Cannot read local manifest.json.*toy"):
            support.download_dataset("alias", "/data", self.root)
        self.assertEqual((self.root / "manifest.json").read_text(), "{")

    def test_a_saved_copy_must_identify_the_dataset(self):
        path = self.root / "manifest.json"
        manifest = json.loads(path.read_bytes())
        del manifest["dataset_id"]
        for label in ({}, {"dataset_id": "  "}, {"dataset_id": 123}):
            with self.subTest(label=label):
                path.write_text(json.dumps({**manifest, **label}))
                with self.assertRaisesRegex(ValueError, "dataset ID.*toy"):
                    support.download_dataset("alias", "/data", self.root)

    def test_cut_saved_file_names_only_its_own_folder_and_stays_in_place(self):
        articles = self.root / "articles.jsonl"
        articles.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Article file size differs.*toy") as error:
            support.download_dataset("alias", "/data", self.root)
        self.assertNotIn(self.temporary.name, str(error.exception))
        self.assertEqual(articles.read_bytes(), b"changed")

    def test_all_pairs_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "limited"):
            support.exact_pairs([{}] * 31, lambda x, k: set(), lambda a, b: 0)

    def test_trusted_hash_rejects_consistent_but_wrong_dataset(self):
        with self.assertRaisesRegex(ValueError, "instructor"):
            support.load_dataset(self.root, expected_sha256="0" * 64)
        expected = json.loads((self.root / "manifest.json").read_text())["articles_sha256"]
        self.assertEqual(len(support.load_dataset(self.root, expected_sha256=expected)[1]), 4)

    def test_cache_cannot_bypass_trusted_hash(self):
        with self.assertRaisesRegex(ValueError, "instructor"):
            support.download_dataset("alias", "/data/x", self.root, expected_sha256="0" * 64)

    def test_vm_configuration_requires_trusted_hash(self):
        with patch.dict("os.environ", {"CSE4099_DATA_MODE": "vm"}, clear=True):
            with self.assertRaisesRegex(ValueError, "EXPECTED_SHA256"):
                support.configured_dataset(Path(self.temporary.name))

    def test_saved_settings_select_vm_without_terminal_environment(self):
        root = Path(self.temporary.name)
        (root / ".local").mkdir()
        settings = {"DATA_MODE": "vm", "SSH_TARGET": "alias", "SOURCE_KIND": "hdfs",
                    "REMOTE_DATASET": "/datasets/topic", "EXPECTED_SHA256": "a" * 64}
        (root / ".local/notebook-access.json").write_text(json.dumps(settings))
        with patch.dict("os.environ", {}, clear=True), patch.object(support, "download_dataset") as download:
            support.configured_dataset(root)
            self.assertEqual(download.call_args.args[:2], ("alias", "/datasets/topic"))
            self.assertEqual(download.call_args.kwargs["expected_sha256"], "a" * 64)

    def test_environment_can_override_saved_vm_mode_for_offline_checks(self):
        root = Path(self.temporary.name)
        (root / ".local").mkdir()
        (root / ".local/notebook-access.json").write_text(json.dumps({"DATA_MODE": "vm"}))
        with patch.dict("os.environ", {"CSE4099_DATA_MODE": "fixture"}, clear=True), patch.object(support, "load_dataset") as load:
            support.configured_dataset(root)
            self.assertEqual(load.call_args.args[0], root / "week-11/tests/fixtures/toy")

    def test_practice_works_with_broken_settings_and_keeps_them_intact(self):
        root = Path(self.temporary.name)
        shutil.copytree(self.root, root / "week-11/tests/fixtures/toy")
        settings = root / ".local/notebook-access.json"
        settings.parent.mkdir()
        settings.write_bytes(b'{"DATA_MODE":')
        with patch.dict("os.environ", {"CSE4099_DATA_MODE": "fixture"}, clear=True):
            manifest, records = support.configured_dataset(root)
        self.assertEqual((manifest["dataset_id"], len(records)), ("synthetic-dogs-v1", 4))
        self.assertEqual(settings.read_bytes(), b'{"DATA_MODE":')

    def test_invalid_settings_explain_the_fix_before_downloading(self):
        root = Path(self.temporary.name)
        settings = root / ".local/notebook-access.json"
        settings.parent.mkdir()
        example = (Path(__file__).parents[1] / "docs/notebook-access.example.json").read_text(encoding="utf-8")
        cases = [(example.replace('"', "“", 1), r"notebook-access.json.*line 2.*curly"),
                 (example.replace(",", "", 1), r"notebook-access.json.*line 3.*comma"),
                 (example, "Replace YOUR_SSH_ALIAS")]
        for text, message in cases:
            with self.subTest(message=message), patch.dict("os.environ", {}, clear=True):
                settings.write_text(text, encoding="utf-8")
                with patch.object(support, "download_dataset") as download:
                    with self.assertRaisesRegex(ValueError, message):
                        support.configured_dataset(root)
                    download.assert_not_called()

    def test_unknown_saved_settings_fail_clearly(self):
        root = Path(self.temporary.name)
        (root / ".local").mkdir()
        (root / ".local/notebook-access.json").write_text(json.dumps({"PASSWORD": "not-supported"}))
        with patch.dict("os.environ", {}, clear=True), self.assertRaisesRegex(ValueError, "supported string"):
            support.configured_dataset(root)

    def test_thirty_record_boundary(self):
        records = [{"article_id": i, "text": "text"} for i in range(30)]
        self.assertEqual(len(support.exact_pairs(records, lambda x, k: {x}, lambda a, b: 1)), 435)


class TransportChecks(unittest.TestCase):
    """Keep reads quoted, bounded and separate from remote execution of analytics."""

    def test_key_auth_and_quoting(self):
        command = support.ssh_command("student@host", "/data/topic's set", "articles.jsonl")
        self.assertIn("BatchMode=yes", command)
        self.assertIn("StrictHostKeyChecking=yes", command)
        self.assertTrue(command[-1].startswith("exec cat -- "))
        self.assertIn("'\"'\"'", command[-1])

    def test_unsafe_inputs(self):
        for target, root, name in [("-oProxyCommand=bad", "/data", "articles.jsonl"),
                                   ("alias", "/data/../secret", "articles.jsonl"),
                                   ("alias", "/data", "private-key")]:
            with self.subTest(target=target, root=root, name=name):
                with self.assertRaises(ValueError):
                    support.ssh_command(target, root, name)

    def test_hdfs_is_read_only(self):
        command = support.ssh_command("alias", "/datasets/topic", "manifest.json", "hdfs")
        self.assertIn("exec hdfs dfs -cat", command[-1])

    def test_transfer_stops_at_byte_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "limit"):
                support._fetch_file([sys.executable, "-c", "print('x'*1000)"],
                                    Path(tmp) / "result", 10, 10)

    def test_transfer_times_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(TimeoutError):
                support._fetch_file([sys.executable, "-c", "import time; time.sleep(10)"],
                                    Path(tmp) / "result", 10, 0.1)

    def test_read_failure_mentions_the_path_and_keeps_ssh_details_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            command = [sys.executable, "-c", "import sys; sys.exit('private detail')"]
            with self.assertRaisesRegex(RuntimeError, "path") as error:
                support._fetch_file(command, Path(tmp) / "result", 10, 10)
            self.assertNotIn("private detail", str(error.exception))

    def download_replies(self, folder, manifest, articles):
        # Real subprocess output exercises the byte limit, even for one extra newline.
        commands = [[sys.executable, "-c", f"import sys; sys.stdout.buffer.write({data!r})"]
                    for data in (manifest, articles)]
        with patch.object(support, "ssh_command", side_effect=commands), \
                patch.object(support.shutil, "which", return_value="ssh"):
            return support.download_dataset("alias", "/data", folder)

    def test_failed_downloads_give_recovery_steps_and_leave_no_saved_copy(self):
        fixture = Path(__file__).parent / "fixtures/toy"
        manifest = (fixture / "manifest.json").read_bytes()
        articles = (fixture / "articles.jsonl").read_bytes()
        unnamed = json.loads(manifest)
        del unnamed["dataset_id"]
        cases = [
            (b"private greeting\n" + manifest, articles, "downloaded manifest.*whoami"),
            (b"\n" + manifest, b"\n" + articles, "byte limit.*whoami"),
            (manifest, b"extra" + articles, "byte limit.*whoami"),
            (manifest[:50], articles, "downloaded manifest.*again"),
            (b"", articles, "downloaded manifest.*again"),
            (b"[]", articles, "downloaded manifest.*again"),
            (json.dumps(unnamed).encode(), articles, "Download failed verification"),
            (manifest, articles[:-1], "stopped early.*again"),
            (manifest, b"x" + articles[1:], "Download failed verification"),
        ]
        for recipe, data, message in cases:
            with self.subTest(message=message), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp) / "cache"
                with self.assertRaisesRegex(ValueError, message) as error:
                    self.download_replies(folder, recipe, data)
                self.assertNotIn("private greeting", str(error.exception))
                self.assertEqual(list(Path(tmp).iterdir()), [])
                _, records = self.download_replies(folder, manifest, articles)
                self.assertEqual(len(records), 4)

    def test_valid_json_whitespace_in_the_manifest_is_preserved(self):
        fixture = Path(__file__).parent / "fixtures/toy"
        manifest = b"\n  " + (fixture / "manifest.json").read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "cache"
            self.download_replies(folder, manifest, (fixture / "articles.jsonl").read_bytes())
            self.assertEqual((folder / "manifest.json").read_bytes(), manifest)

    def test_another_notebook_finishes_first(self):
        fixture = Path(__file__).parent / "fixtures/toy"
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "cache"

            def read(command, path, limit, timeout):
                shutil.copyfile(fixture / path.name, path)
                if path.name == "articles.jsonl":
                    shutil.copytree(fixture, folder)
                    (folder / "other-work").write_text("keep")

            with patch.object(support, "_fetch_file", side_effect=read), \
                    patch.object(support.shutil, "which", return_value="ssh"):
                with self.assertRaisesRegex(ValueError, "run all cells again") as error:
                    support.download_dataset("alias", "/data", folder)
            self.assertNotIn(tmp, str(error.exception))
            self.assertEqual(list(Path(tmp).iterdir()), [folder])
            self.assertEqual((folder / "other-work").read_text(), "keep")
            with patch("subprocess.Popen", side_effect=AssertionError("network used")):
                self.assertEqual(len(support.download_dataset("alias", "/data", folder)[1]), 4)

    def test_failed_transfer_leaves_no_final_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "cache"
            with patch.object(support, "_fetch_file", side_effect=RuntimeError("no access")):
                with self.assertRaises(RuntimeError):
                    support.download_dataset("alias", "/data", destination)
            self.assertFalse(destination.exists())
            self.assertEqual(list(Path(tmp).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
