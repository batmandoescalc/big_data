"""Week 8 pageview sketches match Week 7 and give hand-checked answers on tiny dumps."""

import gzip
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "week-07" / "scripts"))

from download_pageviews import file_name, file_url, parse_hours  # noqa: E402
from dgim_reduced_error import DGIMReduced, week7_original_estimate  # noqa: E402
from pageviews import (HashedBloom, HashedFM, WeightedAMS, fill_exact_from,  # noqa: E402
                       find_files, key_hash, parse_line, run)
from streaming import DGIM, AMSSecondMoment, exact_second_moment  # noqa: E402
from time_algorithms import measure  # noqa: E402

# A three-hour toy day.  Hour 02 is the Bloom probe hour.
TOY_DAY = {
    0: ["en A 3 0", "en B 1 0", "de A 2 0"],
    1: ["en A 1 0", "fr C 5 0", "this line is broken"],
    2: ["en A 2 0", "fr C 1 0", "en D 4 0", "en E 100 0"],
}
# Worked out by hand:
#   keys: en A, en B, de A, fr C, en D, en E                    -> 6 distinct
#   totals: en A 3+1+2=6, en B 1, de A 2, fr C 5+1=6, en D 4, en E 100
#   F2 = 36 + 1 + 4 + 36 + 16 + 10000 = 10093; views = 119; 9 valid lines
#   probe hour 02: en A and fr C were seen before; en D and en E are new
#   bits for threshold 3, in stream order: 1 0 0 0 1 0 0 1 1


def write_day(folder: Path, day=TOY_DAY):
    """Write a toy day as gzipped hourly dump files and return the folder."""
    for hour, lines in day.items():
        path = folder / f"pageviews-20261027-{hour:02d}0000.gz"
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    return folder


class DownloadHelperTests(unittest.TestCase):
    """The downloader builds the right Wikimedia URLs and hour lists."""

    def test_hours_and_urls(self):
        self.assertEqual(parse_hours("00-23"), list(range(24)))
        self.assertEqual(parse_hours("12"), [12])
        self.assertEqual(parse_hours("0,5,7-8"), [0, 5, 7, 8])
        with self.assertRaises(ValueError):
            parse_hours("22-24")
        with self.assertRaises(ValueError):
            parse_hours("0,23-21")
        self.assertEqual(file_name("20261027", 5), "pageviews-20261027-050000.gz")
        self.assertEqual(file_url("20261027", 23),
                         "https://dumps.wikimedia.org/other/pageviews/2026/2026-10/"
                         "pageviews-20261027-230000.gz")


class ParseTests(unittest.TestCase):
    """Dump lines become (wiki + title, views); malformed lines are rejected."""

    def test_parse(self):
        self.assertEqual(parse_line(b"en.m Golden_Horn 9 0\n"), (b"en.m Golden_Horn", 9))
        self.assertEqual(parse_line(b'"" Category:Hungarian 1 0\n'), (b'"" Category:Hungarian', 1))
        self.assertIsNone(parse_line(b"broken\n"))
        self.assertIsNone(parse_line(b"en Title many 0\n"))


class BloomTests(unittest.TestCase):
    """The one-hash Bloom filter has no false negatives and its textbook false-positive rate."""

    def test_sizing_and_positions(self):
        bloom = HashedBloom.for_capacity(1000, 0.01)
        self.assertEqual((bloom.bits, bloom.hashes), (9586, 7))
        h = key_hash(b"en A")
        a, b = h & 0xFFFFFFFF, (h >> 32) | 1
        self.assertEqual(bloom.positions(h), [(a + i * b) % 9586 for i in range(7)])

    def test_no_false_negatives_and_rate_near_theory(self):
        bloom = HashedBloom.for_capacity(2000, 0.01)
        inserted = [key_hash(f"in-{i}".encode()) for i in range(2000)]
        for h in inserted:
            bloom.add_hash(h)
        self.assertTrue(all(bloom.contains_hash(h) for h in inserted))
        probes = [key_hash(f"out-{i}".encode()) for i in range(20000)]
        rate = sum(bloom.contains_hash(h) for h in probes) / len(probes)
        self.assertGreater(rate, 0.003)
        self.assertLess(rate, 0.02)
        self.assertAlmostEqual(bloom.theoretical_fp(2000), 0.01, delta=0.001)


class FMTests(unittest.TestCase):
    """The one-hash FM counter reads the book's trailing-zero R and counts distinct keys closely."""

    def test_register_rank_is_trailing_zeros_plus_one(self):
        fm = HashedFM(4)
        h = (0b1000 << 4) | 0b0011  # register 3, rest has 3 trailing zeros
        self.assertEqual(fm.rank(h), (3, 4))
        fm.add_hash(h)
        self.assertEqual(fm.registers[3], 4)

    def test_estimates_small_and_large_counts(self):
        fm = HashedFM(12)
        for i in range(6):
            fm.add_hash(key_hash(f"k{i}".encode()))
        self.assertAlmostEqual(fm.estimate(), 6, delta=0.5)
        fm = HashedFM(12)
        for i in range(200_000):
            fm.add_hash(key_hash(f"k{i}".encode()))
        self.assertLess(abs(fm.estimate() - 200_000) / 200_000, 0.05)


class WeightedAMSTests(unittest.TestCase):
    """Weighted AMS equals the book's AMS on the expanded stream without expanding it."""

    LINES = [("a", 3), ("b", 1), ("a", 2), ("c", 4), ("b", 2), ("a", 1)]

    def expanded(self):
        return [key for key, count in self.LINES for _ in range(count)]

    def test_book_identity_sum_over_positions_is_f2(self):
        stream = self.expanded()
        total = sum(2 * stream[pos:].count(stream[pos]) - 1 for pos in range(len(stream)))
        self.assertEqual(total, exact_second_moment(stream))  # 6^2 + 3^2 + 4^2 = 61
        self.assertEqual(total, 61)

    def test_matches_brute_force_on_expanded_stream(self):
        ams = WeightedAMS(variables=64, seed=7, groups=8)
        for key, count in self.LINES:
            ams.add(key, count)
        stream = self.expanded()
        for index in range(64):
            # Replay this variable's replacement times on the expanded stream.
            position, draw, chosen = 1, 0, 1
            while position <= len(stream):
                chosen = position
                draw += 1
                position = int(position / ams.uniform(index, draw)) + 1
            key = stream[chosen - 1]
            self.assertEqual(ams.keys[index], key)
            self.assertEqual(ams.counts[index], stream[chosen - 1:].count(key))

    def test_uniform_positions_in_one_weighted_line(self):
        ams = WeightedAMS(variables=10000, seed=12, groups=8)
        ams.add("page", 10)
        for suffix_length in range(1, 11):
            self.assertAlmostEqual(ams.counts.count(suffix_length), 1000, delta=130)

    def test_average_is_close_to_exact_like_week_seven(self):
        lines = [(f"k{i % 50}", 1 + i % 7) for i in range(400)]
        stream = [key for key, count in lines for _ in range(count)]
        exact = exact_second_moment(stream)
        ams = WeightedAMS(variables=4096, seed=11, groups=8)
        for key, count in lines:
            ams.add(key, count)
        week07 = AMSSecondMoment(estimators=512, seed=11)
        for key in stream:
            week07.add(key)
        self.assertLess(abs(ams.mean_estimate() - exact) / exact, 0.05)
        self.assertLess(abs(ams.estimate() - exact) / exact, 0.05)
        self.assertLess(abs(week07.estimate() - exact) / exact, 0.15)


class DGIMSkipTests(unittest.TestCase):
    """Skipping zeros in one step keeps Week 7's DGIM buckets and estimates exactly."""

    def test_add_zeros_matches_week_seven_bit_by_bit(self):
        rng = random.Random(3)
        bits = [1 if rng.random() < 0.2 else 0 for _ in range(3000)]
        slow, fast = DGIM(100), DGIMReduced(100, r=2)
        for t, bit in enumerate(bits, start=1):
            slow.add(bit)
            if bit:
                fast.add_zeros(t - 1 - fast.time)
                fast.add(1)
            if t % 37 == 0:
                fast.add_zeros(t - fast.time)
                self.assertEqual(list(slow.buckets), fast.buckets)
                for last in (1, 10, 50, 100):
                    self.assertEqual(fast.estimate(last), slow.estimate(last))
        with self.assertRaises(ValueError):
            fast.add_zeros(-1)

    def test_book_estimate_by_hand(self):
        slow, fast = DGIM(9), DGIMReduced(9, r=2)
        for t, bit in enumerate([1, 0, 0, 0, 1, 0, 0, 1, 1], start=1):
            slow.add(bit)
            if bit:
                fast.add_zeros(t - 1 - fast.time)
                fast.add(1)
        # Buckets newest first: size 1 @ 9, size 1 @ 8, size 2 @ 5.
        self.assertEqual(fast.buckets, [(1, 9), (1, 8), (2, 5)])
        self.assertEqual(fast.estimate(9), 1 + 1 + 2 / 2)       # exact 4
        self.assertEqual(fast.estimate(2), 1 + 1 / 2)           # exact 2
        self.assertEqual(slow.estimate(9), fast.estimate(9))    # Week 7 now uses the book rule
        self.assertEqual(slow.estimate(2), fast.estimate(2))
        # Week 7 before its fix (commit 141deb1) added the oldest bucket in full.
        self.assertEqual(week7_original_estimate(fast.buckets, fast.time, 9), 4)


class ToyDayTests(unittest.TestCase):
    """A hand-made three-hour dump gives the exact answers worked out by hand."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = write_day(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_exact_answers_and_estimates(self):
        result = run(find_files(self.folder, set(TOY_DAY)), bloom_capacity=1000,
                     hot_threshold=3, dgim_window=9, dgim_queries=(2, 9))
        data, algos = result["dataset"], result["algorithms"]
        self.assertEqual((data["lines"], data["views"], data["skipped_lines"]), (9, 119, 1))
        self.assertEqual(data["hours"], [0, 1, 2])
        self.assertEqual(algos["fm"]["exact"], 6)
        self.assertAlmostEqual(algos["fm"]["estimate"], 6, delta=0.5)
        self.assertEqual(algos["ams"]["exact"], 10093)
        self.assertEqual(algos["bloom"]["exact"], 2)
        self.assertEqual(algos["bloom"]["probe_keys"], 4)
        self.assertEqual(algos["bloom"]["false_negatives"], 0)
        self.assertEqual(algos["bloom"]["keys_inserted"], 4)
        self.assertEqual(algos["dgim"]["exact"], 4)
        self.assertIsNone(algos["dgim"]["exact_memory_bytes"])
        self.assertEqual(algos["dgim"]["estimate"], 3.0)
        self.assertEqual(algos["dgim"]["queries"][0]["exact"], 2)
        self.assertEqual(algos["dgim"]["queries"][1]["week07_before_fix_estimate"], 4)
        for name, algo in algos.items():
            for field in ("question", "estimate", "exact", "error_pct", "sketch_memory_bytes",
                          "exact_memory_bytes", "tells_us"):
                self.assertIn(field, algo, f"{name} lacks {field}")

    def test_inline_loops_match_the_sketch_classes(self):
        # A tiny filter forces collisions so the inline probe code is exercised.
        result = run(find_files(self.folder, set(TOY_DAY)), bloom_capacity=2,
                     bloom_fp=0.5)
        bloom = HashedBloom.for_capacity(2, 0.5)
        fm = HashedFM(12)
        for hour, lines in TOY_DAY.items():
            for line in lines:
                parsed = parse_line(line.encode())
                if parsed is None:
                    continue
                h = key_hash(parsed[0])
                fm.add_hash(h)
                if hour < 2:
                    bloom.add_hash(h)
        probes = [key_hash(parse_line(line.encode())[0]) for line in TOY_DAY[2]]
        self.assertEqual(result["algorithms"]["bloom"]["estimate"],
                         sum(bloom.contains_hash(h) for h in probes))
        self.assertEqual(result["algorithms"]["fm"]["estimate"], round(fm.estimate(), 1))


class SkipExactTests(unittest.TestCase):
    """The command line runs small hour ranges, and --skip-exact / --exact-from match a full run."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = write_day(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_skip_exact_keeps_estimates_and_nulls_exacts(self):
        files = find_files(self.folder, set(TOY_DAY))
        settings = dict(bloom_capacity=2, bloom_fp=0.5, hot_threshold=3, dgim_window=9,
                        dgim_queries=(2, 9))
        full = run(files, **settings)
        light = run(files, skip_exact=True, **settings)
        self.assertEqual(json.dumps(full["dataset"]["files"]),
                         json.dumps(light["dataset"]["files"]))
        for name in ("bloom", "fm", "ams", "dgim"):
            self.assertEqual(light["algorithms"][name]["estimate"],
                             full["algorithms"][name]["estimate"])
            self.assertIsNone(light["algorithms"][name]["exact"])
            self.assertIsNone(light["algorithms"][name]["error_pct"])
            self.assertTrue(light["algorithms"][name]["tells_us"])
        self.assertEqual(set(light["algorithms"]["bloom"]), set(full["algorithms"]["bloom"]))
        # Filling from the full run reproduces the full run's report exactly.
        filled = fill_exact_from(light, full)
        self.assertTrue(filled["estimates_match_reference"])
        self.assertEqual(filled["algorithms"], full["algorithms"])

    def test_rejects_reordered_reference_before_copying_answers(self):
        files = find_files(self.folder, set(TOY_DAY))
        for kind in ("queries", "checkpoints_end_of_each_hour"):
            with self.subTest(kind=kind):
                settings = dict(dgim_window=9, dgim_queries=(2, 9), hot_threshold=3)
                full = run(files, **settings)
                light = run(files, skip_exact=True, **settings)
                full["algorithms"]["dgim"][kind].reverse()
                with self.assertRaisesRegex(ValueError, "DGIM"):
                    fill_exact_from(light, full)
                self.assertIsNone(light["algorithms"]["fm"]["exact"])

    def test_exact_from_refuses_a_different_dataset(self):
        full = run(find_files(self.folder, set(TOY_DAY)))
        light = run(find_files(self.folder, {1, 2}), skip_exact=True)
        with self.assertRaises(ValueError):
            fill_exact_from(light, full)
        with self.assertRaises(ValueError):
            fill_exact_from(light, light)

    def test_command_line_skip_exact_with_exact_from(self):
        reference = Path(self.tmp.name) / "full.json"
        output = Path(self.tmp.name) / "light.json"
        script = str(SCRIPTS / "run_pageviews.py")
        common = ["--input-dir", str(self.folder), "--hours", "00-02"]
        subprocess.run([sys.executable, script, *common, "--output", str(reference)],
                       check=True, capture_output=True)
        subprocess.run([sys.executable, script, *common, "--skip-exact", "--exact-from",
                        str(reference), "--output", str(output)],
                       check=True, capture_output=True)
        light, full = json.loads(output.read_text()), json.loads(reference.read_text())
        self.assertTrue(light["estimates_match_reference"])
        self.assertEqual(light["algorithms"]["ams"]["exact"], 10093)
        self.assertEqual(light["algorithms"], full["algorithms"])
        refused = subprocess.run([sys.executable, script, "--input-dir", str(self.folder),
                                  "--hours", "01", "--skip-exact", "--exact-from",
                                  str(reference), "--output", str(output) + ".x"],
                                 capture_output=True, text=True)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("refusing", refused.stderr)
        self.assertFalse(Path(str(output) + ".x").exists())

        self.assertNotIn("hour 01:", refused.stderr)
        for option, message in [("--hot-threshold", "DGIM"), ("--bloom-capacity", "Bloom")]:
            refused = subprocess.run([sys.executable, script, *common, "--skip-exact", "--exact-from",
                                      str(reference), "--output", str(output) + ".x", option, "20"],
                                     capture_output=True, text=True)
            self.assertEqual(refused.returncode, 2)
            self.assertIn(f"different {message} settings", refused.stderr)
            self.assertNotIn("hour 00:", refused.stderr)
        # A gzip header change preserves file size and every uncompressed line.
        path = self.folder / full["dataset"]["files"][0]
        changed = bytearray(path.read_bytes())
        changed[4] ^= 1
        path.write_bytes(changed)
        refused = subprocess.run([sys.executable, script, *common, "--skip-exact", "--exact-from",
                                  str(reference), "--output", str(output) + ".x"],
                                 capture_output=True, text=True)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("different dataset hashes", refused.stderr)
        self.assertNotIn("hour 00:", refused.stderr)

    def test_missing_requested_hours_stop_both_commands(self):
        output = self.folder / "out.json"
        for script in ("run_pageviews.py", "time_algorithms.py"):
            result = subprocess.run([sys.executable, str(SCRIPTS / script),
                                     "--input-dir", str(self.folder), "--hours", "00-04",
                                     "--output", str(output)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("missing hours 03, 04", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(output.exists())

    def test_command_line_single_hour(self):
        output = Path(self.tmp.name) / "out.json"
        subprocess.run([sys.executable, str(SCRIPTS / "run_pageviews.py"),
                        "--input-dir", str(self.folder), "--hours", "01",
                        "--output", str(output)], check=True, capture_output=True)
        result = json.loads(output.read_text())
        self.assertEqual(result["dataset"]["hours"], [1])
        self.assertEqual(result["dataset"]["lines"], 2)
        self.assertEqual(set(result["algorithms"]), {"bloom", "fm", "ams", "dgim"})
        self.assertEqual(result["algorithms"]["fm"]["exact"], 2)
        self.assertIn("total", result["runtime_seconds"])


class PerAlgorithmTimingTests(unittest.TestCase):
    """Each sketch and exact method, run alone, gives the hand-checked toy-day answers."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "day"
        self.work = Path(self.tmp.name) / "work"
        self.folder.mkdir()
        self.work.mkdir()
        write_day(self.folder)

    def tearDown(self):
        self.tmp.cleanup()

    def test_alone_passes_match_hand_answers_and_the_combined_run(self):
        files = find_files(self.folder, set(TOY_DAY))
        report = measure(files, self.work, threshold=3, window=9)
        algos = report["algorithms"]
        self.assertEqual((report["dataset"]["lines"], report["dataset"]["views"]), (9, 119))
        self.assertEqual({name: row["exact_answer"] for name, row in algos.items()},
                         {"bloom": 2, "fm": 6, "ams": 10093, "dgim": 4})
        combined = run(files, hot_threshold=3, dgim_window=9, dgim_queries=(2, 9))
        for name, row in algos.items():
            self.assertEqual(row["estimate"], combined["algorithms"][name]["estimate"], name)
            self.assertIsNotNone(row["error_pct"])
            for side in ("sketch", "exact"):
                self.assertGreater(row[side]["peak_rss_mb"], 0)
                self.assertGreaterEqual(row[side]["pass_seconds"], 0)
        self.assertEqual(list(self.work.iterdir()), [])  # partition files are removed

    def test_command_line_writes_the_report_and_needs_two_hours(self):
        output = Path(self.tmp.name) / "timing.json"
        script = [sys.executable, str(SCRIPTS / "time_algorithms.py"),
                  "--input-dir", str(self.folder), "--work-dir", str(self.work)]
        subprocess.run([*script, "--hours", "00-02", "--output", str(output)], check=True, capture_output=True)
        report = json.loads(output.read_text())
        self.assertEqual(report["algorithms"]["fm"]["exact_answer"], 6)
        self.assertEqual(set(report["baseline_read_parse_hash"]), {"first", "last"})
        self.assertIn("python", report)
        refused = subprocess.run([*script, "--hours", "01", "--output", str(output) + ".x"],
                                 capture_output=True)
        self.assertEqual(refused.returncode, 2)


if __name__ == "__main__":
    unittest.main()
