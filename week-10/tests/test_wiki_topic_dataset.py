import contextlib
import copy
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("wiki_topic_dataset", ROOT / "week-10" / "scripts" / "wiki_topic_dataset.py")
wtd = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(wtd)
TINY_WIKI = json.loads((Path(__file__).parent / "fixtures" / "tiny_wiki.json").read_text(encoding="utf-8"))
SEED = "Category:Sorting algorithms"
EXPECTED_TITLES = ["Merge sort", "Insertion sort", "Heapsort", "Counting sort", "Introsort"]
RECORD_FIELDS = {"article_id", "revision_id", "title", "topic", "source_url", "text"}


class FakeClient(wtd.Client):
    """Answers MediaWiki queries from the tiny fixture, two results per response."""

    def __init__(self, wiki=None, *_args, **_kwargs):
        super().__init__(cache_dir=None)
        self.wiki = copy.deepcopy(wiki or TINY_WIKI)

    def get(self, params):
        self.requests += 1
        if params.get("generator") == "categorymembers":
            category = self.wiki["categories"][params["gcmtitle"]]
            members = []
            for page_id in category["pages"]:
                page = self.wiki["pages"][str(page_id)]
                entry = {"pageid": page_id, "ns": 0, "title": page["title"], "lastrevid": page["revid"],
                         "length": len(page["wikitext"])}
                if page.get("redirect"):
                    entry["redirect"] = True
                if page.get("disambiguation"):
                    entry["pageprops"] = {"disambiguation": ""}
                members.append(entry)
            members += [{"pageid": -1, "ns": 14, "title": c} for c in category["subcats"]]
            return self._paged(members, params, "pages")
        if params.get("prop") == "revisions":
            by_rev = {p["revid"]: (int(k), p) for k, p in self.wiki["pages"].items()}
            pages = []
            for rev in params["revids"].split("|"):
                if int(rev) in by_rev:
                    page_id, page = by_rev[int(rev)]
                    pages.append({"pageid": page_id, "revisions": [
                        {"revid": int(rev), "slots": {"main": {"content": page["wikitext"]}}}]})
            return self._paged(pages, params, "pages")
        raise AssertionError(params)

    @staticmethod
    def _paged(items, params, key):
        start = int(params.get("continue_at", 0))
        data = {"query": {key: items[start:start + 2]}}
        if start + 2 < len(items):
            data["continue"] = {"continue_at": str(start + 2)}
        return data


def build_tiny(target_bytes=10_000, max_depth=3, wiki=None):
    return wtd.build(FakeClient(wiki), "sorting", SEED, target_bytes, max_depth)


def run_cli(argv):
    with mock.patch.object(wtd, "Client", FakeClient), contextlib.redirect_stdout(io.StringIO()) as out:
        wtd.main(argv)
    return out.getvalue()


class WikitextToTextTest(unittest.TestCase):
    """Wikitext markup becomes plain article prose."""

    def test_markup_is_removed_and_link_labels_kept(self):
        text = wtd.wikitext_to_text(TINY_WIKI["pages"]["10"]["wikitext"])
        self.assertEqual(
            text,
            "Merge sort is a divide and conquer sort.\nHistory\nInvented by John von Neumann in 1945.",
        )

    def test_tables_comments_files_and_external_links(self):
        self.assertEqual(wtd.wikitext_to_text(TINY_WIKI["pages"]["20"]["wikitext"]),
                         "Insertion sort builds the sorted array one item at a time.\nSimple\nStable")
        self.assertEqual(wtd.wikitext_to_text(TINY_WIKI["pages"]["50"]["wikitext"]),
                         "Heapsort uses a binary heap. See the paper.")
        self.assertEqual(wtd.wikitext_to_text(TINY_WIKI["pages"]["70"]["wikitext"]), "Counting sort counts keys.")
        self.assertEqual(wtd.wikitext_to_text("{{Stub}}"), "")


class SelectionTest(unittest.TestCase):
    """Articles are chosen breadth-first by depth then page ID, once each, without redirects."""

    def test_order_exclusions_and_depth(self):
        lines, pages, stats = build_tiny()
        self.assertEqual([p["title"] for p in pages], EXPECTED_TITLES)
        self.assertEqual([p["depth"] for p in pages], [0, 0, 1, 1, 2])
        self.assertEqual((stats["redirects"], stats["disambiguation"], stats["empty"]), (1, 1, 1))
        self.assertEqual(stats["depth_reached"], 2)
        self.assertFalse(stats["target_reached"])

    def test_max_depth_bounds_the_walk(self):
        _, pages, stats = build_tiny(max_depth=0)
        self.assertEqual([p["title"] for p in pages], ["Merge sort", "Insertion sort"])
        self.assertEqual(stats["depth_reached"], 0)


class SizeControlTest(unittest.TestCase):
    """The dataset never exceeds the target and stops at the first record that would."""

    def test_every_target_gives_the_largest_fitting_prefix(self):
        full_lines, _, _ = build_tiny()
        sizes = [len(line) for line in full_lines]
        for target in range(0, sum(sizes) + 2):
            lines, _, stats = build_tiny(target_bytes=target)
            total = sum(len(line) for line in lines)
            self.assertLessEqual(total, target)
            self.assertEqual(lines, full_lines[:len(lines)])
            if len(lines) < len(full_lines):
                self.assertGreater(total + sizes[len(lines)], target)
                self.assertTrue(stats["target_reached"])


class ContractAndRebuildTest(unittest.TestCase):
    """build writes the six-field article format; rebuild from the manifest alone is byte-identical."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        run_cli(["build", "--topic", "sorting", "--category", "Sorting algorithms",
                 "--target-bytes", "100000", "--out", str(self.tmp / "a"), "--cache", ""])
        self.manifest = json.loads((self.tmp / "a" / "manifest.json").read_text(encoding="utf-8"))
        self.data = (self.tmp / "a" / "articles.jsonl").read_bytes()

    def rebuild(self, out, manifest=None, wiki=None):
        path = self.tmp / (out + "-manifest.json")
        path.write_text(json.dumps(manifest or self.manifest), encoding="utf-8")
        factory = lambda *_a, **_k: FakeClient(wiki)
        with mock.patch.object(wtd, "Client", factory), contextlib.redirect_stdout(io.StringIO()):
            wtd.main(["rebuild", "--manifest", str(path), "--out", str(self.tmp / out), "--cache", ""])
        return (self.tmp / out / "articles.jsonl").read_bytes()

    def test_records_and_manifest_follow_the_contract(self):
        records = [json.loads(line) for line in self.data.decode("utf-8").splitlines()]
        self.assertEqual([r["title"] for r in records], EXPECTED_TITLES)
        for record in records:
            self.assertEqual(set(record), RECORD_FIELDS)
            self.assertEqual(record["topic"], "sorting")
            self.assertEqual(record["source_url"], wtd.REVISION_URL.format(record["revision_id"]))
        m = self.manifest
        self.assertEqual(m["schema_version"], 1)
        self.assertEqual(m["articles_sha256"], wtd.sha256_hex(self.data))
        self.assertEqual(m["actual_bytes"], len(self.data))
        self.assertEqual(m["article_count"], len(records))
        self.assertEqual(m["dataset_id"], "enwiki-sorting-" + m["articles_sha256"][:12])
        self.assertEqual([(p["article_id"], p["revision_id"]) for p in m["pages"]],
                         [(r["article_id"], r["revision_id"]) for r in records])

    def test_rebuild_twice_is_byte_identical(self):
        self.assertEqual(self.rebuild("r1"), self.data)
        self.assertEqual(self.rebuild("r2"), self.data)

    def test_rebuild_keeps_build_time_title_after_rename(self):
        wiki = copy.deepcopy(TINY_WIKI)
        wiki["pages"]["10"]["title"] = "Mergesort (renamed)"
        self.assertEqual(self.rebuild("renamed", wiki=wiki), self.data)

    def test_rebuild_fails_loudly_when_a_revision_is_gone(self):
        wiki = copy.deepcopy(TINY_WIKI)
        del wiki["pages"]["50"]
        with self.assertRaisesRegex(RuntimeError, "revisions unavailable"):
            self.rebuild("gone", wiki=wiki)

    def test_restore_reports_a_missing_revision_but_rebuilds_the_next_dataset(self):
        recipes = self.tmp / "recipes"
        recipes.mkdir()
        broken = copy.deepcopy(self.manifest)
        broken["dataset_id"] = "missing"
        broken["pages"][0]["revision_id"] = 9999
        (recipes / "a.json").write_text(json.dumps(broken))
        original = (self.tmp / "a/manifest.json").read_bytes().replace(b"\n", b"\r\n")
        (recipes / "b.json").write_bytes(original)
        out = self.tmp / "restored"
        args = ["restore", str(recipes), str(out), "--cache", ""]
        client = FakeClient()
        errors = io.StringIO()
        with mock.patch.object(wtd, "Client", return_value=client), mock.patch.object(wtd, "BATCH", 2), \
                contextlib.redirect_stderr(errors), self.assertRaises(SystemExit) as stopped:
            wtd.main(args)
        self.assertEqual(stopped.exception.code, 1)
        self.assertIn("revisions unavailable", errors.getvalue())
        self.assertIn("9999", errors.getvalue())
        self.assertIn("NOT RESTORED: missing\n", errors.getvalue())
        self.assertIn("2 of 5 revisions", errors.getvalue())
        self.assertEqual(client.requests, 4)  # one failed batch, three good ones
        self.assertFalse((out / "missing").exists())
        saved = out / self.manifest["dataset_id"]
        self.assertEqual((saved / "articles.jsonl").read_bytes(), self.data)
        self.assertEqual((saved / "manifest.json").read_bytes(), original)
        (recipes / "a.json").unlink()
        with mock.patch.object(FakeClient, "get", side_effect=AssertionError("unexpected download")):
            self.assertIn("already restored " + saved.name, run_cli(args))

    def test_failed_write_leaves_no_partial_dataset_and_allows_a_retry(self):
        out = self.tmp / "restore"
        args = ["restore", str(self.tmp / "a"), str(out), "--cache", ""]
        original = Path.write_bytes

        def fail_manifest(path, content):
            if path.name == "manifest.json":
                raise OSError("disk full")
            return original(path, content)

        errors = io.StringIO()
        with mock.patch.object(Path, "write_bytes", fail_manifest), contextlib.redirect_stderr(errors), \
                self.assertRaises(SystemExit) as stopped:
            run_cli(args)
        self.assertEqual(stopped.exception.code, 1)
        self.assertIn("disk full", errors.getvalue())
        self.assertEqual(list(out.iterdir()), [])
        run_cli(args)
        saved = out / self.manifest["dataset_id"]
        self.assertEqual((saved / "articles.jsonl").read_bytes(), self.data)
        self.assertEqual(saved.stat().st_mode, (self.tmp / "a").stat().st_mode)

    def test_rebuild_fails_loudly_when_text_changes(self):
        wiki = copy.deepcopy(TINY_WIKI)
        wiki["pages"]["80"]["wikitext"] += " Edited."
        with self.assertRaisesRegex(RuntimeError, "does not match the manifest"):
            self.rebuild("edited", wiki=wiki)

    def test_rebuild_refuses_an_empty_or_miscounted_manifest_before_downloading(self):
        for changes in ({"article_count": 999}, {"pages": [], "article_count": 0,
                         "articles_sha256": wtd.sha256_hex(b""), "actual_bytes": 0}):
            with self.subTest(count=changes["article_count"]), mock.patch.object(FakeClient, "get") as get:
                with self.assertRaisesRegex(SystemExit, "article_count"):
                    self.rebuild("bad-count", manifest=dict(self.manifest, **changes))
                get.assert_not_called()
                self.assertFalse((self.tmp / "bad-count").exists())

    def test_output_holding_a_dataset_is_refused(self):
        self.rebuild("taken")
        with self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
            self.rebuild("taken")
        with self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
            run_cli(["build", "--topic", "sorting", "--category", "Sorting algorithms",
                     "--target-bytes", "100000", "--out", str(self.tmp / "a"), "--cache", ""])

    def test_empty_category_does_not_suggest_a_larger_byte_limit(self):
        with mock.patch.object(wtd, "walk_levels", return_value=iter([(0, {}, 1)])):
            with self.assertRaisesRegex(SystemExit, "category name"):
                run_cli(["build", "--topic", "sorting", "--category", "Sorting algorithms",
                         "--target-bytes", "100000", "--out", str(self.tmp / "empty")])
        self.assertFalse((self.tmp / "empty").exists())

    def test_target_too_small_writes_nothing(self):
        with self.assertRaisesRegex(SystemExit, "no article fits.*--target-bytes"):
            run_cli(["build", "--topic", "sorting", "--category", "Sorting algorithms",
                     "--target-bytes", "10", "--out", str(self.tmp / "tiny"), "--cache", ""])
        self.assertFalse((self.tmp / "tiny").exists())

    def test_build_reports_a_cutoff_but_keeps_stdout_as_two_json_records(self):
        size = len(self.data)
        # One of six candidate pages is empty after cleaning. Five articles fit exactly.
        for limit, count in ((size, 5), (size - 1, 4)):
            with self.subTest(limit=limit):
                messages = io.StringIO()
                with contextlib.redirect_stderr(messages):
                    output = run_cli(["build", "--topic", "sorting", "--category", SEED,
                                      "--target-bytes", str(limit), "--out", str(self.tmp / str(limit)),
                                      "--cache", ""])
                summary, stats = map(json.loads, output.splitlines())
                self.assertEqual(summary["article_count"], count)
                self.assertEqual(stats["target_reached"], limit < size)
                if limit == size:
                    self.assertNotIn("SIZE LIMIT", messages.getvalue())
                else:
                    self.assertIn("SIZE LIMIT: saved 4 of 6 candidate pages", messages.getvalue())
                    self.assertIn("--target-bytes", messages.getvalue())
                    self.assertIn("new folder", messages.getvalue())

    def test_unpublishable_label_fails_before_a_download(self):
        for label in ("Bad_Name", "graph theory", "a--b", "-a", "a-", ""):
            with self.subTest(label=label), mock.patch.object(wtd, "Client") as client:
                errors = io.StringIO()
                with contextlib.redirect_stderr(errors), self.assertRaises(SystemExit):
                    wtd.main(["build", "--topic=" + label, "--category", SEED,
                              "--target-bytes", "100", "--out", str(self.tmp / "bad")])
                client.assert_not_called()
                self.assertIn("lowercase letters", errors.getvalue())
                self.assertIn("graph-theory", errors.getvalue())
                self.assertFalse((self.tmp / "bad").exists())

    def test_unknown_schema_is_refused(self):
        with self.assertRaises(SystemExit):
            self.rebuild("schema", manifest=dict(self.manifest, schema_version=2))


class _Response(io.BytesIO):
    headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class ClientRetryTest(unittest.TestCase):
    """A dropped connection or a maxlag reply is retried instead of ending the build."""

    def fetch_with(self, outcomes):
        def fake_urlopen(*_args, **_kwargs):
            outcome = outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return _Response(outcome.encode())
        client = wtd.Client(cache_dir=None, requests_per_minute=60_000)
        with mock.patch.object(wtd.urllib.request, "urlopen", fake_urlopen), \
                mock.patch.object(wtd.time, "sleep"):
            return client, client._fetch("https://example.invalid/")

    def test_connection_reset_then_success(self):
        with contextlib.redirect_stderr(io.StringIO()) as messages:
            client, body = self.fetch_with([wtd.urllib.error.URLError("reset"), TimeoutError(), '{"ok":1}'])
        self.assertEqual(body, '{"ok":1}')
        self.assertEqual(client.retries, 2)
        self.assertIn("retry 1 of 6", messages.getvalue())

    def test_maxlag_reply_is_retried(self):
        maxlag = '{"error":{"code":"maxlag","info":"lagged"}}'
        client, body = self.fetch_with([maxlag, '{"ok":1}'])
        self.assertEqual(body, '{"ok":1}')
        self.assertEqual(client.retries, 1)

    def test_damaged_cached_response_names_the_file_and_how_to_bypass_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = wtd.Client(tmp)
            with mock.patch.object(client, "_fetch", return_value='{"query":{"pages":[]}}') as fetch:
                client.get({"revids": "1"})
                path = next(Path(tmp).glob("*/*.json"))
                for broken in ("{", "[]", '{"query": null}'):
                    with self.subTest(broken=broken):
                        path.write_text(broken)
                        with self.assertRaisesRegex(ValueError, path.name + ".*--cache"):
                            client.get({"revids": "1"})
                        self.assertEqual(path.read_text(), broken)
                fetch.assert_called_once()

    def test_unreadable_reply_is_distinct_from_an_unavailable_revision(self):
        client = wtd.Client(cache_dir=None)
        with mock.patch.object(client, "_fetch", return_value='{"query":{"pages":[null]}}'):
            with self.assertRaisesRegex(ValueError, "Invalid Wikipedia revision response"):
                wtd.revision_texts(client, [1])
        with mock.patch.object(client, "_fetch", return_value='{"query":{"badrevids":[{"revid":1}]}}'):
            with self.assertRaisesRegex(RuntimeError, "revisions unavailable.*1"):
                wtd.revision_texts(client, [1])

    def test_cached_missing_revision_explains_how_to_check_wikipedia_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = wtd.Client(tmp)
            with mock.patch.object(client, "_fetch", return_value='{"query":{"pages":[]}}') as fetch:
                with self.assertRaisesRegex(RuntimeError, "revisions unavailable"):
                    wtd.revision_texts(client, [1])
                with self.assertRaisesRegex(RuntimeError, "revisions unavailable.*--cache ''"):
                    wtd.revision_texts(client, [1])
                fetch.assert_called_once()


if __name__ == "__main__":
    unittest.main()
