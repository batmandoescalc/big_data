"""Offline coverage of the Hadoop job summary saved by the Week 8 runner."""

from pathlib import Path
import subprocess
import sys
import unittest

WEEK = Path(__file__).resolve().parents[1]
COMMAND = [sys.executable, str(WEEK / "scripts/hadoop/job_summary.py")]


class JobSummaryTests(unittest.TestCase):
    """Hadoop counters reproduce the published TSV schema without leaking log lines."""

    def test_fm_summary(self):
        expected = (WEEK / "results/cluster-distinct-run-1.tsv").read_text().splitlines()
        header = subprocess.check_output([*COMMAND, "--header"], text=True)
        self.assertEqual(header.strip(), expected[0])
        sample = """Job Counters
            Launched map tasks=24
            Data-local map tasks=21
        Map-Reduce Framework
            Map input records=135421176
            Reduce input records=98304
            Reduce shuffle bytes=949696
            Spilled Records=196608
            CPU time spent (ms)=466030
            Peak Reduce Physical memory (bytes)=281468928
        """
        args = [*COMMAND, "fm", "3", "143", '{"registers":4096, "estimate":51087463.24846185}']
        row = subprocess.check_output(args, input=sample, text=True)
        self.assertEqual(row.strip(), expected[1])
        exact = subprocess.check_output([*COMMAND, "exact", "3", "231", "49476423"],
                                        input=sample, text=True)
        self.assertEqual(exact.strip().split("\t")[-1], "49476423")
        refused = subprocess.run(args, input="", capture_output=True, text=True)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("Reduce shuffle bytes", refused.stderr)
        self.assertFalse(refused.stdout)
