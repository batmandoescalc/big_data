"""Streaming sketches stay bounded and give defensible estimates on known streams."""

from pathlib import Path
import math
import sys
import json
import subprocess
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from fm_bias import trial
from run_experiment import run
from event_generator import generate_events  # noqa: E402
from streaming import (  # noqa: E402
    AMSSecondMoment, BloomFilter, DGIM, FlajoletMartin, exact_recent_ones,
    exact_second_moment,
)
from benchmark_sizes import run_once, summarize  # noqa: E402


class BloomTests(unittest.TestCase):
    """Bloom filters retain every inserted value while using a fixed bit array."""

    def test_inserted_values_are_never_false_negatives(self):
        filter_ = BloomFilter(bits=256, hashes=4)
        values = ["Eagle", "Tranquility", "Houstøn", "α"]
        for value in values:
            filter_.add(value)
        self.assertTrue(all(value in filter_ for value in values))
        self.assertEqual(filter_.memory_bytes, 32)

    def test_absent_probes_approximate_expected_false_positive_rate(self):
        bloom = BloomFilter(2048, 4)
        for user in range(400):
            bloom.add(user)
        measured = sum(key in bloom for key in range(400, 10400)) / 10000
        self.assertAlmostEqual(measured, (1 - math.exp(-4 * 400 / 2048)) ** 4, delta=0.015)

    def test_invalid_shape_is_rejected(self):
        with self.assertRaises(ValueError):
            BloomFilter(0, 1)


class FlajoletMartinTests(unittest.TestCase):
    """FM registers merge by maximum and estimate distinct values without a set."""

    def test_merge_matches_single_stream_registers(self):
        values = [f"user-{index % 73}" for index in range(500)]
        whole = FlajoletMartin(32)
        left = FlajoletMartin(32)
        right = FlajoletMartin(32)
        for value in values:
            whole.add(value)
        for value in values[:250]:
            left.add(value)
        for value in values[250:]:
            right.add(value)
        self.assertEqual(whole.registers, left.merge(right).registers)
        self.assertGreater(whole.estimate(), 20)
        self.assertLess(whole.estimate(), 200)

    def test_documented_signed_error_across_twenty_key_sets(self):
        errors = [trial(seed) for seed in range(20)]
        self.assertAlmostEqual(sum(errors) / len(errors), -5.33, places=2)
        self.assertAlmostEqual(min(errors), -18.39, places=2)
        self.assertAlmostEqual(max(errors), 11.87, places=2)

    def test_incompatible_merges_fail(self):
        with self.assertRaises(ValueError):
            FlajoletMartin(4).merge(FlajoletMartin(5))


class AMSTests(unittest.TestCase):
    """AMS distinguishes uniform from concentrated frequency distributions."""

    def test_skew_has_larger_second_moment_and_estimate(self):
        uniform = [f"v-{index % 20}" for index in range(1_000)]
        skewed = ["hot"] * 900 + [f"cold-{index}" for index in range(100)]
        self.assertGreater(exact_second_moment(skewed), exact_second_moment(uniform))
        first, second = AMSSecondMoment(512, 5), AMSSecondMoment(512, 5)
        for value in uniform:
            first.add(value)
        for value in skewed:
            second.add(value)
        self.assertGreater(second.estimate(), first.estimate())

    def test_empty_estimate_is_zero(self):
        self.assertEqual(AMSSecondMoment().estimate(), 0.0)


class DGIMTests(unittest.TestCase):
    """DGIM keeps a logarithmic bucket summary of recent binary events."""

    def test_count_is_reasonable_and_bounded(self):
        bits = [index % 3 == 0 for index in range(1, 301)]
        sketch = DGIM(128)
        for bit in bits:
            sketch.add(bit)
        exact = exact_recent_ones(bits, 128)
        self.assertLessEqual(abs(sketch.estimate() - exact), exact / 2 + 2)
        self.assertLess(sketch.memory_bytes, 16 * 30)

    def test_nonbinary_input_fails(self):
        with self.assertRaises(ValueError):
            DGIM(10).add(2)


class GeneratorTests(unittest.TestCase):
    """Generated streams are repeatable and produced one event at a time."""

    def test_fixed_seed_repeats_and_sequence_is_contiguous(self):
        first = list(generate_events(3, 5, 5, 0.1, 8))
        second = list(generate_events(3, 5, 5, 0.1, 8))
        self.assertEqual(first, second)
        self.assertEqual([event["sequence"] for event in first], [1, 2, 3])


class HadoopFMTests(unittest.TestCase):
    """The map-side FM summaries merge exactly as the single-process registers do."""

    HADOOP = SCRIPTS / "hadoop"

    def test_mapper_computes_trailing_zeros_and_reducer_merges_registers(self):
        events = list(generate_events(12, 7, 3, 0.0, 22))
        payload = "".join(json.dumps(event) + "\n" for event in events)
        mapper = subprocess.run([sys.executable, str(self.HADOOP / "fm_mapper.py"), "16"],
                                input=payload, text=True, encoding="utf-8",
                                capture_output=True, check=True)
        reducer = subprocess.run([sys.executable, str(self.HADOOP / "fm_reducer.py")],
                                 input="".join(sorted(mapper.stdout.splitlines(True))), text=True,
                                 encoding="utf-8", capture_output=True, check=True)
        whole = FlajoletMartin(16)
        for event in events:
            whole.add(event["user_id"])
        reduced = {int(line.split("\t")[0]): int(line.split("\t")[1])
                   for line in reducer.stdout.splitlines()}
        self.assertEqual(reduced, dict(enumerate(whole.registers)))

    def test_reducer_only_takes_mapper_maxima(self):
        mapper_summaries = "0\t2\n0\t5\n1\t3\n1\t1\n"
        reducer = subprocess.run([sys.executable, str(self.HADOOP / "fm_reducer.py")],
                                 input=mapper_summaries, text=True, encoding="utf-8",
                                 capture_output=True, check=True)
        self.assertEqual(reducer.stdout, "0\t5\n1\t3\n")

    def test_hadoop_launcher_refuses_existing_output(self):
        launcher = (self.HADOOP / "run-fm-hadoop.sh").read_text(encoding="utf-8")
        self.assertIn("Refusing to overwrite existing HDFS output", launcher)
        self.assertIn("yarn.app.mapreduce.am.staging-dir", launcher)
        self.assertIn("HDFS_STAGING_DIR must be an absolute HDFS path", launcher)


class RepeatedBenchmarkTests(unittest.TestCase):
    """Repeated stream summaries retain fixed sketches while exact state grows."""

    def test_empty_stream_has_undefined_percentage_error(self):
        self.assertIsNone(run([], 16, 8, 4, 64, 2)["results"]["flajolet_martin"]["percent_error"])
        self.assertIsNone(summarize([run_once(0, 1)])[0]["median_fm_error_percent"])

    def test_summary_has_one_row_per_size_and_fixed_fm_memory(self):
        summary = summarize([run_once(100, 1, users=50), run_once(200, 2, users=200)])
        self.assertEqual([row["events"] for row in summary], [100, 200])
        self.assertLess(summary[0]["median_exact_set_bytes"], summary[1]["median_exact_set_bytes"])
        self.assertEqual([row["fm_bytes"] for row in summary], [128, 128])


class DocumentedStreamTests(unittest.TestCase):
    """The published eight-event example reproduces every documented result."""

    def test_all_four_sketches_on_documented_stream(self):
        users = ["alice", "bob", "alice", "carol", "bob", "alice", "dana", "alice"]
        errors = [0, 1, 0, 0, 1, 1, 0, 1]
        bloom = BloomFilter(256, 4)
        fm = FlajoletMartin(16)
        ams = AMSSecondMoment(64, 4099)
        dgim = DGIM(8)
        for user, error in zip(users, errors):
            bloom.add(user)
            fm.add(user)
            ams.add(user)
            dgim.add(error)

        self.assertTrue(all(user in bloom for user in set(users)))
        self.assertEqual(fm.registers, [2, 4, 3, 1, 1, 4, 1, 4,
                                        1, 1, 2, 2, 2, 2, 2, 1])
        self.assertAlmostEqual(fm.estimate(), 4.298167217845049)
        self.assertEqual(exact_second_moment(users), 22)
        self.assertEqual(ams.estimate(), 22.75)
        self.assertEqual(sum(errors), 4)
        # Book rule: the oldest in-range bucket (size 2) counts as half.
        self.assertEqual(dgim.estimate(), 3.0)
        self.assertEqual((bloom.memory_bytes, fm.memory_bytes,
                          ams.memory_bytes, dgim.memory_bytes), (32, 16, 1024, 48))


class DGIMEstimateRuleTests(unittest.TestCase):
    """DGIM counts half of the oldest in-range bucket, never an expired one."""

    def test_eight_ones_in_window_of_five(self):
        dgim = DGIM(5)
        for _ in range(8):
            dgim.add(1)
        # Buckets newest first: 1, 1, 2, 4.  All four end inside the window,
        # so the estimate is 1 + 1 + 2 + 4/2 = 6 against an exact count of 5.
        self.assertEqual([size for size, _ in dgim.buckets], [1, 1, 2, 4])
        self.assertEqual(dgim.estimate(), 6.0)

    def test_bucket_outside_the_range_is_not_counted(self):
        dgim = DGIM(8)
        for bit in [1, 1, 0, 0, 0, 0]:
            dgim.add(bit)
        # Both ones are older than the last 4 events, so nothing is in range.
        self.assertEqual(dgim.estimate(last=4), 0.0)


if __name__ == "__main__":
    unittest.main()
