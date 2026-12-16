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
            original = root / "original"
            data.rename(original)
            data.symlink_to(original, target_is_directory=True)
            self.assertIn("already restored toy", restore().stdout)
            manifest.write_text("{}")
            self.assertIn("refusing to overwrite", restore().stderr)
            manifest.write_text(recipe)
            articles.write_bytes(b"changed")
            self.assertIn("refusing to overwrite", restore().stderr)
            self.assertEqual(articles.read_bytes(), b"changed")

    def test_bad_manifests_and_partial_copies_do_not_block_later_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "output"
            digest = hashlib.sha256(b"{}\n").hexdigest()
            (root / "a.json").write_text("{")
            for name, dataset in [("b", "../outside"), ("c", "partial"), ("d", "good")]:
                recipe = json.dumps({"dataset_id": dataset, "articles_sha256": digest})
                (root / (name + ".json")).write_text(recipe)
                if name in ("c", "d"):
                    (out / dataset).mkdir(parents=True)
                    (out / dataset / "manifest.json").write_text(recipe)
            (out / "good/articles.jsonl").write_bytes(b"{}\n")
            result = subprocess.run(["bash", SCRIPTS / "restore-datasets.sh", root, out],
                                    env=dict(os.environ, PYTHON=sys.executable),
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("already restored good", result.stdout)
            self.assertIn("NOT RESTORED: a.json b.json partial\n", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse((root / "outside").exists())
            self.assertEqual((out / "partial/manifest.json").read_bytes(), (root / "c.json").read_bytes())
            self.assertFalse((out / "partial/articles.jsonl").exists())

    def test_bad_inputs_stop_before_network_access(self):
        for command, message in [
            (["bash", SCRIPTS / "restore-datasets.sh", "--cache", "",
              "--requests-per-minute", "0"], "positive and finite"),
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

    def test_publication_requires_both_fingerprints_and_positive_health_checks(self):
        # Exercise the body sent to the service account. No sudo, SSH or Hadoop.
        script = (SCRIPTS / "hadoop/publish-to-shelf.sh").read_text()
        body = script.split("source /etc/profile.d/hadoop.sh\n", 1)[1].rsplit("\nEOF", 1)[0]
        digest = hashlib.sha256(b"articles").hexdigest()
        name = "enwiki-test-" + digest[:12]
        manifest = json.dumps({"dataset_id": name, "articles_sha256": digest})
        recipe = hashlib.sha256(manifest.encode()).hexdigest()
        stubs = r"""
set -euo pipefail
whoami() { echo hadoop; }
flock() { [[ $MODE != busy ]]; }
sha256sum() { python3 -c 'import hashlib,sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())'; }
hdfs() {
  case "$1 $2" in
    "dfsadmin -report") printf 'Missing blocks: 0\nBlocks with corrupt replicas: 0\nLive datanodes (3):\n' ;;
    "dfsadmin -safemode") echo 'Safe mode is OFF' ;;
    "dfs -test")
      if [[ $MODE == offline ]]; then echo timeout >&2; return 1; fi
      [[ $4 == /datasets || $4 == "$PARENT" ]] ;;
    "dfs -getfacl") [[ $MODE != acl-error ]] ;;
    "dfs -cat")
      if [[ $3 == */articles.jsonl ]]; then printf articles
      else printf '%s' "$MANIFEST"; fi ;;
    "dfs -stat")
      if [[ $3 == "%b" ]]; then echo 8
      elif [[ $MODE == private ]]; then printf '755 hadoop\n700 hadoop\n600 hadoop\n600 hadoop\n'
      else printf '755 hadoop\n755 hadoop\n644 hadoop\n644 hadoop\n'; fi ;;
    "dfs -mv") echo RENAMED; [[ $MODE != lost-reply ]] ;;
    "fsck "*)
      case $MODE in
        no-proof) echo 'Total size: 8 B' ;;
        corrupt) echo 'Status: CORRUPT'; return 1 ;;
        stale) echo 'Status: HEALTHY'; return 1 ;;
        silent) return 1 ;;
        *) echo 'Status: HEALTHY' ;;
      esac ;;
    "getconf -confKey"|"dfs -mkdir"|"dfs -cp") return 0 ;;
    *) return 2 ;;
  esac
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            failed_checks = ("no-proof", "corrupt", "stale", "silent")
            for mode in ("ok", "offline", "acl-error", "wrong-manifest", "private",
                         "busy", "lost-reply", *failed_checks):
                with self.subTest(mode=mode):
                    data = manifest + (" " if mode == "wrong-manifest" else "")
                    result = subprocess.run(
                        ["bash", "-c", stubs + body, "test", "user", "topic", name, digest, "8", recipe],
                        env=dict(os.environ, HOME=tmp, MANIFEST=data, MODE=mode),
                        capture_output=True, text=True)
                    self.assertEqual(result.returncode == 0, mode == "ok", result.stderr)
                    self.assertEqual("RENAMED" in result.stdout, mode in ("ok", "lost-reply", *failed_checks))
                    self.assertEqual("PUBLISHED " in result.stdout, mode == "ok")
                    if mode in failed_checks:
                        self.assertIn("already on the shelf", result.stderr + result.stdout)
                    if mode == "corrupt":
                        self.assertIn("Status: CORRUPT", result.stdout)
                    if mode == "lost-reply":
                        self.assertNotIn("was not published", result.stderr)

    def test_student_check_only_reads_and_stops_on_inconclusive_permissions(self):
        """No real identities or cluster operations, even when the permission check fails."""
        script = SCRIPTS / "hadoop/student-check.sh"
        body = script.read_text().replace("source /etc/profile.d/hadoop.sh", "")
        digest = hashlib.sha256(b"articles").hexdigest()
        name = "enwiki-test-" + digest[:12]
        stubs = r"""
sha256sum() { python3 -c 'import hashlib,sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())'; }
hdfs() {
  case "$1 $2" in
    "getconf -confKey") echo simple ;;
    "dfs -ls") [[ $MODE != missing ]] ;;
    "dfs -test")
      if [[ $3 == -r ]]; then return 0; fi
      case $MODE in
        writable) return 0 ;;
        timeout) echo 'connection failed' >&2; return 1 ;;
        error) return 2 ;;
        *) return 1 ;;
      esac ;;
    "dfs -cat")
      if [[ $3 == */articles.jsonl ]]; then printf articles
      else printf '%s' "$MANIFEST"; fi ;;
    *) echo "UNEXPECTED $*" >&2; return 1 ;;
  esac
}
"""
        for mode in ("ok", "missing", "writable", "timeout", "error", "bad-hash", "wrong-id"):
            with self.subTest(mode=mode):
                manifest = json.dumps({"dataset_id": name if mode != "wrong-id" else "another",
                                       "articles_sha256": digest if mode != "bad-hash" else "a" * 64})
                result = subprocess.run(["bash", "-c", stubs + body, "test", name],
                                        env=dict(os.environ, MODE=mode, MANIFEST=manifest),
                                        capture_output=True, text=True)
                self.assertNotIn("UNEXPECTED", result.stderr + result.stdout)
                self.assertEqual(result.returncode == 0, mode == "ok", result.stderr)

    def test_health_requires_public_folders_and_rejects_failed_commands(self):
        script = SCRIPTS / "hadoop/pilot.sh"
        helpers = script.read_text().split("source /etc/profile.d/hadoop.sh")[0]
        commands = r"""
yarn() {
  if [[ $1 == node ]]; then printf 'a RUNNING\nb RUNNING\nc RUNNING\n'
  else echo 'Total number of applications running:0'; fi
}
hdfs() {
  case "$1 $2" in
    "dfsadmin -report") printf 'Missing blocks: 0\nBlocks with corrupt replicas: 0\nDFS Remaining: 2000000000\n' ;;
    "dfs -ls") printf '/datasets\n/user\n'; [[ $MODE == missing ]] || echo /results ;;
    "dfs -test") return 0 ;;
    "fsck /user") echo 'Permission denied'; return 1 ;;
    "fsck /datasets") echo 'Path is HEALTHY' ;;
    "fsck /results")
      case $MODE in
        timeout) echo 'Connection refused'; return 1 ;;
        denied) echo 'Permission denied'; return 1 ;;
        stale) echo 'Path is HEALTHY'; return 1 ;;
        *) echo 'Path is HEALTHY' ;;
      esac ;;
    *) return 2 ;;
  esac
}
step=2
look
summary "$facts"
"""
        for mode in ("ok", "timeout", "missing", "denied", "stale"):
            with self.subTest(mode=mode):
                result = subprocess.run(["bash", "-c", helpers + commands, str(script)],
                                        env=dict(os.environ, MODE=mode), capture_output=True, text=True)
                self.assertEqual(result.returncode, 0 if mode == "ok" else 1, result.stdout)
