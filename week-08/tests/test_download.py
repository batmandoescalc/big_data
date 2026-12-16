"""Offline checks for the pageviews downloader."""

from contextlib import redirect_stderr, redirect_stdout
from http.client import IncompleteRead
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import download_pageviews as dl  # noqa: E402


def response(body, status=200):
    stream = io.BytesIO(body)
    stream.status = status
    return stream


class DownloadTests(unittest.TestCase):
    """Interrupted downloads resume and independent checks detect changed local bytes."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / dl.file_name("20261027", 0)

    def test_recorded_reports_match_all_original_inputs(self):
        results = Path(__file__).resolve().parents[1] / "results"
        saved = json.loads((results / "pageviews-manifest.json").read_text())
        hashes = {entry["file"]: entry["sha256"] for entry in saved["files"]}
        self.assertEqual(list(hashes), [dl.file_name("20261027", hour) for hour in range(24)])
        self.assertEqual(sum(entry["bytes"] for entry in saved["files"]), saved["total_bytes"])
        for name in ("desktop-full-day.json", "cluster-full-day.json"):
            dataset = json.loads((results / name).read_text())["dataset"]
            self.assertEqual(dataset["sha256"], hashes)
            self.assertEqual(dataset["bytes_gz"], saved["total_bytes"])

    def test_server_size_change_preserves_existing_copy(self):
        self.path.write_bytes(b"original")
        with patch.object(dl, "remote_size", return_value=4), redirect_stdout(io.StringIO()), \
                redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            dl.main(["--out-dir", str(self.folder), "--hours", "00"])
        self.assertEqual(self.path.read_bytes(), b"original")
        self.assertFalse((self.folder / "manifest.json").exists())

    def test_range_or_full_restart(self):
        for status, body in [(206, b"cd"), (200, b"abcd")]:
            self.path.write_bytes(b"ab")
            with patch.object(dl, "_request", return_value=response(body, status)) as request:
                dl.download("url", self.path, 4)
            request.assert_called_once_with("url", headers={"Range": "bytes=2-"})
            self.assertEqual(self.path.read_bytes(), b"abcd")

    def test_oversize_short_read_and_interrupted_body(self):
        self.path.write_bytes(b"oversize")
        broken = response(b"")
        broken.read = Mock(side_effect=IncompleteRead(b""))
        with patch.object(dl, "_request", side_effect=[broken, response(b"ab"), response(b"cd", 206)]), \
                patch.object(dl.time, "sleep"), redirect_stderr(io.StringIO()):
            dl.download("url", self.path, 4)
        self.assertEqual(self.path.read_bytes(), b"abcd")

    def test_verify_rehashes_and_lists_all_failures_offline(self):
        args = ["--out-dir", str(self.folder)]
        manifest = self.folder / "manifest.json"
        errors = io.StringIO()
        with patch.object(dl, "remote_size", return_value=4), \
                patch.object(dl, "_request", side_effect=[response(b"abcd"), response(b"efgh")]), \
                redirect_stdout(io.StringIO()), redirect_stderr(errors):
            for hour in ("00", "01"):
                self.assertEqual(dl.main(args + ["--hours", hour]), 0)
        self.assertIn("differs from the published", errors.getvalue())
        original = manifest.read_bytes()
        self.assertEqual(json.loads(original)["total_bytes"], 8)
        verify = args + ["--verify", str(manifest)]
        with patch.object(dl, "_request", side_effect=AssertionError), \
                redirect_stdout(io.StringIO()), redirect_stderr(errors):
            self.assertEqual(dl.main(verify + ["--hours", "0-1"]), 0)
            self.path.write_bytes(b"xxxx")
            second = self.folder / dl.file_name("20261027", 1)
            second.write_bytes(b"x")
            self.assertEqual(dl.main(verify + ["--hours", "0-2"]), 1)
            second.unlink()
            self.assertEqual(dl.main(verify + ["--hours", "1"]), 1)
        for message in ("SHA-256 mismatch", "size mismatch", "missing from reference",
                        "missing local file"):
            self.assertIn(message, errors.getvalue())
        self.assertEqual(manifest.read_bytes(), original)
        self.assertEqual(self.path.read_bytes(), b"xxxx")
