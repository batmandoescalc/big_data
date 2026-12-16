import bz2
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "week-05" / "scripts"
MAPREDUCE = SCRIPTS / "mapreduce"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prepare = load("prepare_wikipedia", SCRIPTS / "prepare_wikipedia.py")
sys.modules["prepare_wikipedia"] = prepare
fetch = load("fetch_wikipedia", SCRIPTS / "fetch_wikipedia.py")
sqlite_benchmark = load("sqlite_benchmark", SCRIPTS / "sqlite_benchmark.py")
apollo_to_generic = load("apollo_to_generic", SCRIPTS / "apollo_to_generic.py")
verify_results = load("verify_results", SCRIPTS / "verify_results.py")
local = load("run_local_streaming", SCRIPTS / "run_local_streaming.py")
summary = load("summarize_runs", SCRIPTS / "summarize_runs.py")
timer = load("shared_timer", ROOT / "common" / "benchmark" / "run_timed.py")


XML = """<?xml version="1.0" encoding="utf-8"?>
<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/">
  <siteinfo><namespaces>
    <namespace key="0" />
    <namespace key="10">Template</namespace>
  </namespaces></siteinfo>
  <page><title>Moon</title><ns>0</ns><id>1</id><revision><id>11</id>
    <text>Hello\nMoon café</text></revision></page>
  <page><title>Template:A</title><ns>10</ns><id>2</id><revision><id>12</id>
    <text>One\ttwo three</text></revision></page>
  <page><title>Malformed</title><ns>0</ns><revision><text>missing id</text></revision></page>
</mediawiki>
"""


def run_script(path, data, *args, check=True):
    return subprocess.run(
        [sys.executable, str(path), *map(str, args)],
        input=data,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=check,
    )


class WikipediaPreparationTests(unittest.TestCase):
    """Wikipedia downloads are verified, split, and turned into rows without corruption."""

    def test_pinned_manifest_can_replace_mutable_dump_status(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "source-manifest.json"
            parts = [
                {
                    "name": "part.bz2",
                    "url": "https://example.test/part.bz2",
                    "bytes": 7,
                    "sha1": "abc",
                }
            ]
            path.write_text(json.dumps({"parts": parts}), encoding="utf-8")
            loaded, metadata = fetch.load_manifest_parts(path, 10)
            self.assertEqual(loaded, parts)
            self.assertEqual(metadata["parts"], parts)

    def test_download_verifies_checksum_and_existing_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.bz2"
            source.write_bytes(b"verified content")
            destination = root / "downloads"
            destination.mkdir()
            part = {
                "name": "part.bz2",
                "url": source.as_uri(),
                "bytes": source.stat().st_size,
                "sha1": hashlib.sha1(source.read_bytes()).hexdigest(),
            }
            downloaded = fetch.download(part, destination)
            self.assertEqual(downloaded.read_bytes(), source.read_bytes())
            downloaded.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "does not match manifest"):
                fetch.download(part, destination)

    def test_preparation_rechecks_checksum_before_creating_samples(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "test.xml"
            source.write_text(XML, encoding="utf-8")
            part = dict(name=source.name, url=source.as_uri(), bytes=source.stat().st_size,
                        sha1=hashlib.sha1(source.read_bytes()).hexdigest())
            manifest = root / "source-manifest.json"
            manifest.write_text(json.dumps({"parts": [part]}))
            args = ["--source-manifest", manifest, "--snapshot", "test",
                    "--output-root", root / "samples", "--target", "100"]
            source.write_text(XML.replace("Moon", "Mars"), encoding="utf-8")
            result = run_script(SCRIPTS / "prepare_wikipedia.py", "", *args, check=False)
            self.assertIn("checksum mismatch", result.stderr)
            self.assertFalse((root / "samples").exists())
            source.write_text(XML, encoding="utf-8")
            run_script(SCRIPTS / "prepare_wikipedia.py", "", *args)
            self.assertTrue((root / "samples/sample-100/pages.tsv").is_file())
            with self.assertRaisesRegex(ValueError, "missing checksum"):
                fetch.download(dict(part, sha1=None), root)

    def test_dump_part_selection_is_ordered_and_bounded(self):
        status = {
            "jobs": {
                "articles": {
                    "files": {
                        "enwiki-pages-articles-multistream2.xml-p3p4.bz2": {
                            "url": "/two.bz2", "size": 60, "sha1": "b"
                        },
                        "enwiki-pages-articles-multistream1.xml-p10p20.bz2": {
                            "url": "/later.bz2", "size": 60, "sha1": "c"
                        },
                        "enwiki-pages-articles-multistream1.xml-p1p2.bz2": {
                            "url": "/one.bz2", "size": 50, "sha1": "a"
                        },
                        "enwiki-pages-articles-multistream-index.txt.bz2": {
                            "url": "/index.bz2", "size": 2
                        },
                    }
                }
            }
        }
        with self.assertRaises(ValueError):
            fetch.select_parts(status, 10)
        selected = fetch.select_parts(status, 100)
        self.assertEqual([part["name"] for part in selected], [
            "enwiki-pages-articles-multistream1.xml-p1p2.bz2"
        ])

    def test_shards_preserve_pinned_selection_and_cannot_be_prepared(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "source-manifest.json"
            parts = [dict(name=str(i), url="unused", bytes=1, sha1="abc") for i in range(4)]
            original = json.dumps({"parts": parts})
            path.write_text(original)
            args = ["--source-manifest", path, "--output-dir", root, "--manifest-only"]
            run_script(SCRIPTS / "fetch_wikipedia.py", "", *args, "--shard-count", 2)
            self.assertEqual(path.read_text(), original)
            shard = root / "source-manifest.shard-0-of-2.json"
            captured = shard.read_bytes()
            self.assertEqual(json.loads(captured)["parts"], parts[::2])
            run_script(SCRIPTS / "fetch_wikipedia.py", "", *args, "--shard-count", 2)
            self.assertEqual(shard.read_bytes(), captured)
            result = run_script(SCRIPTS / "prepare_wikipedia.py", "", "--source-manifest",
                                shard, "--snapshot", "test", "--output-root", root / "out",
                                "--target", "1", check=False)
            self.assertIn("full selection", result.stderr)
            self.assertFalse((root / "out").exists())
            other = root / "other.json"
            other.write_text(original)
            result = run_script(SCRIPTS / "fetch_wikipedia.py", "", "--source-manifest",
                                other, "--output-dir", root, "--manifest-only", check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(path.read_text(), original)

    def test_size_parser(self):
        self.assertEqual(prepare.parse_size("2MiB"), 2 * 1024 * 1024)
        self.assertEqual(prepare.parse_size("128"), 128)
        with self.assertRaises(Exception):
            prepare.parse_size("2MB")

    def test_download_shards_are_disjoint_and_cover_every_part(self):
        parts = [{"name": str(index)} for index in range(10)]
        shards = [fetch.shard_parts(parts, 3, index) for index in range(3)]
        self.assertEqual(
            sorted(part["name"] for shard in shards for part in shard),
            [str(index) for index in range(10)],
        )
        self.assertTrue(set(map(id, shards[0])).isdisjoint(map(id, shards[1])))
        with self.assertRaises(ValueError):
            fetch.shard_parts(parts, 3, 3)

    def test_streaming_unicode_multiline_and_record_boundaries(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "fixture.xml.bz2"
            source.write_bytes(bz2.compress(XML.encode("utf-8")))
            outputs = prepare.prepare([source], root / "out", [80, 10_000], "fixture")
            small = (outputs[0] / "pages.tsv").read_text(encoding="utf-8")
            large = (outputs[1] / "pages.tsv").read_text(encoding="utf-8")
            self.assertIn("Hello Moon café", large)
            self.assertIn("One two three", large)
            self.assertNotIn("\nMoon café", large)
            self.assertTrue(large.startswith(small))
            second_outputs = prepare.prepare(
                [source], root / "out-again", [80, 10_000], "fixture"
            )
            self.assertEqual(
                hashlib.sha256(large.encode("utf-8")).hexdigest(),
                hashlib.sha256(
                    (second_outputs[1] / "pages.tsv").read_bytes()
                ).hexdigest(),
            )
            manifest = json.loads((outputs[1] / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["page_rows"], 2)
            self.assertEqual(manifest["output_rows"], 2)
            self.assertEqual(manifest["malformed_pages"], 1)
            self.assertFalse(manifest["complete"])
            self.assertTrue(manifest["source_exhausted"])
            dimensions = (outputs[1] / "namespaces.tsv").read_text(encoding="utf-8")
            self.assertIn("0\t(main)\n", dimensions)
            self.assertIn("10\tTemplate\n", dimensions)

    def test_malformed_xml_is_reported(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for index, contents in enumerate(("<mediawiki><page>", "")):
                source = root / f"bad-{index}.xml"
                source.write_text(contents, encoding="utf-8")
                with self.subTest(contents=contents), self.assertRaisesRegex(
                    ValueError, "malformed XML"
                ):
                    prepare.prepare([source], root / f"out-{index}", [100], "bad")

    def test_refuses_existing_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "out").mkdir()
            with self.assertRaises(FileExistsError):
                prepare.prepare([root / "missing.xml"], root / "out", [100])


class RelationalPipelineTests(unittest.TestCase):
    """The faster one-job Hadoop join matches SQLite and never silently drops a row."""

    def test_apollo_adapter_reports_and_excludes_unmatched_speakers(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            speakers = root / "speakers.tsv"
            utterances = root / "utterances.tsv"
            speakers.write_text(
                "speaker_code\tcategory\tdescription\nCDR\tcrew\tCommander\n",
                encoding="utf-8",
            )
            utterances.write_text(
                "utterance_id\tmission_time\tspeaker_code\ttext\tword_count\n"
                "1\t001:00:00\tCDR\tKnown speaker\t2\n"
                "2\t001:00:01\tUNK\tUnknown speaker\t2\n",
                encoding="utf-8",
            )
            summary = apollo_to_generic.convert(utterances, speakers, root / "out")
            self.assertEqual(summary["input_rows"], 2)
            self.assertEqual(summary["matched_rows"], 1)
            self.assertEqual(summary["unmatched_rows"], 1)
            self.assertEqual(summary["unmatched_speaker_codes"], ["UNK"])
            facts = (root / "out" / "pages.tsv").read_text(encoding="utf-8")
            self.assertIn("\tCDR\t", facts)
            self.assertNotIn("\tUNK\t", facts)

    def make_relations(self, root):
        facts = root / "pages.tsv"
        dimensions = root / "namespaces.tsv"
        facts.write_text(
            "record_id\tdimension_key\tword_count\ttext_bytes\ttext\n"
            "1\t0\t3\t16\tHello Moon café\n"
            "2\t10\t3\t13\tOne two three\n"
            "3\t0\t2\t11\tHello again\n",
            encoding="utf-8",
        )
        dimensions.write_text(
            "dimension_key\tcategory\n0\t(main)\n10\tTemplate\n",
            encoding="utf-8",
        )
        return facts, dimensions

    def test_map_side_join_and_aggregation_match_sqlite(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            facts, dimensions = self.make_relations(root)
            mapped = run_script(
                MAPREDUCE / "map_join_aggregate.py",
                facts.read_text(encoding="utf-8"),
                dimensions,
            ).stdout
            reduced = run_script(
                MAPREDUCE / "aggregate_reducer.py",
                "\n".join(sorted(mapped.splitlines())) + "\n",
            ).stdout
            sqlite_output = root / "sqlite.tsv"
            sqlite_benchmark.run(facts, dimensions, root / "fixture.db", sqlite_output)
            hadoop_output = root / "hadoop.tsv"
            hadoop_output.write_text(reduced, encoding="utf-8")
            verify_results.verify(sqlite_output, hadoop_output)
            self.assertEqual(
                reduced,
                "(main)\t2\t5\t27\nTemplate\t1\t3\t13\n",
            )

    def test_sqlite_accepts_wikipedia_fields_larger_than_default_csv_limit(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            facts = root / "pages.tsv"
            dimensions = root / "namespaces.tsv"
            text_value = "x" * 140_000
            facts.write_text(
                "record_id\tdimension_key\tword_count\ttext_bytes\ttext\n"
                f"1\t0\t1\t{len(text_value)}\t{text_value}\n",
                encoding="utf-8",
            )
            dimensions.write_text(
                "dimension_key\tcategory\n0\t(main)\n", encoding="utf-8"
            )
            output = root / "sqlite.tsv"
            sqlite_benchmark.run(facts, dimensions, root / "large.db", output)
            self.assertEqual(output.read_text(encoding="utf-8"), "(main)\t1\t1\t140000\n")

    def test_unknown_dimension_fails_instead_of_dropping_record(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, dimensions = self.make_relations(root)
            completed = run_script(
                MAPREDUCE / "map_join_aggregate.py",
                "record_id\tdimension_key\tword_count\ttext_bytes\ttext\n"
                "9\t999\t1\t4\ttest\n",
                dimensions,
                check=False,
            )
            self.assertNotEqual(completed.returncode, 0)
            self.assertIn("unknown dimension key", completed.stderr)

    def test_quotes_and_empty_input_match(self):
        for data, count in [('', 0), ('1\t0\t1\t3\t"hi\n2\t0\t1\t3\tabc\n', 2)]:
            with self.subTest(count=count), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                facts, dimensions = self.make_relations(root)
                facts.write_text(prepare.PAGE_HEADER + data)
                local.run(facts, dimensions, root / "local")
                result = sqlite_benchmark.run(facts, dimensions, root / "db", root / "sql")
                self.assertEqual(result["input_rows"], count)
                verify_results.verify(root / "sql", root / "local")
                (root / "local").write_text("wrong")
                with self.assertRaisesRegex(ValueError, "outputs differ"):
                    verify_results.verify(root / "sql", root / "local")

    def test_sqlite_rejects_unknown_keys_and_bad_byte_counts(self):
        for row in ["1\t999\t1\t1\ta", "1\t0\t1\t1\té"]:
            with self.subTest(row=row), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                facts, dimensions = self.make_relations(root)
                facts.write_text(prepare.PAGE_HEADER + row + "\n")
                with self.assertRaises(ValueError):
                    sqlite_benchmark.run(facts, dimensions, root / "db", root / "sql")

    def test_reducer_combines_partial_aggregates(self):
        reduced = run_script(
            MAPREDUCE / "aggregate_reducer.py",
            "crew\t2\t10\t20\ncrew\t3\t15\t30\n",
        ).stdout
        self.assertEqual(reduced, "crew\t5\t25\t50\n")


class TimingTests(unittest.TestCase):
    """Benchmark timing records save both successful and failed runs."""

    def test_summary_keeps_failed_first_attempt_and_successful_median(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for i, seconds in enumerate([99, 3, 7, 2]):
                record = dict(dataset_id="fixture", engine="sqlite", label="command",
                              elapsed_seconds=seconds, started_utc=str(i), exit_status=7 if i == 0 else 0)
                (root / f"{4-i}.json").write_text(json.dumps(record))
                row, = summary.summarize(root)
                self.assertEqual(row["first_exit_status"], 7)
                self.assertEqual(row["first_seconds"], 99)
                self.assertEqual(row["median_success_seconds"], ["", 3, 5, 3][i])

    def test_saved_fixture_reproduces_inputs_and_verified_output(self):
        saved = json.loads((SCRIPTS.parent / "results/local-fixture.json").read_text())
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "fresh.json"
            run_script(SCRIPTS / "measure_fixture.py", "", output)
            fresh = json.loads(output.read_text())
        for key in ("pages_sha256", "namespaces_sha256", "page_rows", "page_bytes"):
            self.assertEqual(fresh[key], saved[key])
        expected = b"(main)\t10000\t200000\t1200000\nTemplate\t10000\t200000\t1200000\n"
        for report in (saved, fresh):
            self.assertEqual(len(report["pairs"]), 3)
            for pair in report["pairs"]:
                self.assertEqual(pair["matched_sha256"], hashlib.sha256(expected).hexdigest())
                self.assertEqual(pair["sqlite"]["input_rows"], 20000)
                for engine in ("sqlite", "local_streaming"):
                    self.assertEqual(pair[engine]["exit_status"], 0)
                for phase in ("load_index_seconds", "query_seconds"):
                    self.assertGreater(pair["sqlite"][phase], 0)
                    self.assertLess(pair["sqlite"][phase], pair["sqlite"]["elapsed_seconds"])

    def test_versioned_record_and_counter_parsing(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest = Path(temporary) / "run.json"
            status = timer.timed_run(
                "fixture",
                manifest,
                [
                    sys.executable,
                    "-c",
                    "print('application_123_0001\\nCPU time spent (ms)=17\\nMap input records=3')",
                ],
                engine="fixture",
                dataset_id="tiny",
                input_rows=3,
                input_bytes=30,
                output_rows=1,
            )
            record = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(status, 0)
            self.assertEqual(record["schema_version"], 1)
            self.assertEqual(record["application_ids"], ["application_123_0001"])
            self.assertEqual(record["hadoop_counters"]["cpu_time_ms"], 17)
            self.assertEqual(record["hadoop_counters"]["map_input_records"], 3)

    def test_failure_status_is_recorded(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest = Path(temporary) / "failure.json"
            status = timer.timed_run(
                "intentional-failure",
                manifest,
                [sys.executable, "-c", "raise SystemExit(7)"],
                engine="fixture",
                dataset_id="tiny",
            )
            record = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(status, 7)
            self.assertEqual(record["exit_status"], 7)
            self.assertGreaterEqual(record["elapsed_seconds"], 0)


if __name__ == "__main__":
    unittest.main()
