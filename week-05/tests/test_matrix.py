"""Offline checks for the matrix's staging boundary."""

from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

from test_week05 import SCRIPTS, XML, prepare


class MatrixTests(unittest.TestCase):
    """Capacity checks cover all staged files and the database filesystem."""

    def test_preflight_arguments_and_local_guard(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.xml"
            source.write_text(XML)
            samples = root / "samples"
            prepare.prepare([source], samples, [1, 1000])
            total = sum(p.stat().st_size for p in samples.glob("*/*.tsv"))
            scripts = root / "week-05/scripts"
            scripts.mkdir(parents=True)
            shutil.copy(SCRIPTS / "plan_samples.py", scripts)
            matrix = scripts / "run-benchmark-matrix.sh"
            matrix.write_text((SCRIPTS / matrix.name).read_text().replace(
                "source /etc/profile.d/hadoop.sh", ":"
            ))
            (scripts / "preflight-cluster.sh").write_text('echo "planned=$1"; exit 42\n')
            df = root / "df"
            df.write_text('#!/bin/bash\necho "$3" >&2\necho Avail\necho "$FREE"\n')
            df.chmod(0o755)

            def run(free):
                runtime = root / f"runtime-{free}"
                result = subprocess.run(
                    ["bash", matrix, samples, "/input", "/output", runtime],
                    env=dict(os.environ, PATH=f"{root}:{os.environ['PATH']}", FREE=str(free)),
                    text=True, capture_output=True,
                )
                self.assertIn(str(runtime), result.stderr)
                return result

            low = run(4 * total - 1)
            self.assertEqual(low.returncode, 1)
            self.assertIn("Insufficient local workspace", low.stderr)
            enough = run(4 * total)
            self.assertEqual(enough.returncode, 42)
            self.assertEqual(enough.stdout.strip(), f"planned={total}")
            next(samples.glob("*/pages.tsv")).write_text("truncated")
            result = subprocess.run(["python3", scripts / "plan_samples.py", samples],
                                    text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unexpected input size", result.stderr)

    def test_rejects_same_length_edits_before_staging(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.xml"
            source.write_text(XML)
            sample, = prepare.prepare([source], root / "samples", [1000])
            for name, old, new in (("pages.tsv", b"\t3\t", b"\t9\t"),
                                   ("namespaces.tsv", b"Template", b"Tamplate")):
                path = sample / name
                original = path.read_bytes()
                self.assertIn(old, original)
                path.write_bytes(original.replace(old, new, 1))
                result = subprocess.run(
                    ["python3", SCRIPTS / "plan_samples.py", sample.parent],
                    text=True, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("SHA-256", result.stderr)
                path.write_bytes(original)
