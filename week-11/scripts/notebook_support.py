"""Read-only SSH dataset access and validation for the local student notebook.

Python 3.9+, standard library only. No Hadoop submission or remote write occurs.
Connection details belong in environment variables or a private SSH config.
"""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import subprocess
import tempfile


MAX_DATA_BYTES = 64 * 1024 * 1024
MAX_MANIFEST_BYTES = 8 * 1024 * 1024
MAX_EXACT_ARTICLES = 30
FIELDS = {"article_id", "revision_id", "title", "topic", "source_url", "text"}


def verify_expected_hash(manifest, expected_sha256):
    """Compare with an instructor-provided fingerprint, not only the fetched recipe."""
    if expected_sha256 is not None:
        if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
            raise ValueError("Expected SHA-256 must be 64 lowercase hexadecimal characters")
        if manifest.get("articles_sha256") != expected_sha256:
            raise ValueError("Dataset differs from the instructor's expected SHA-256")


def _read_manifest(path, *, downloading=False):
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        manifest = None
    if isinstance(manifest, dict):
        return manifest
    if downloading:
        raise ValueError("Cannot read the downloaded manifest. Run all cells again. "
                         "If it happens again, repeat the whoami check in Part 2, Step 1.")
    raise ValueError("Cannot read local manifest.json. Check the saved copy.")


def load_dataset(directory, max_bytes=MAX_DATA_BYTES, expected_sha256=None):
    """Verify size, hash, schema, unique IDs and count before returning records."""
    directory = Path(directory)
    manifest_path = directory / "manifest.json"
    articles_path = directory / "articles.jsonl"
    if manifest_path.stat().st_size > MAX_MANIFEST_BYTES:
        raise ValueError("Manifest exceeds the notebook limit")
    manifest = _read_manifest(manifest_path)
    verify_expected_hash(manifest, expected_sha256)
    if manifest.get("schema_version") != 1:
        raise ValueError("Unsupported manifest schema_version")
    dataset_id = manifest.get("dataset_id")
    if not isinstance(dataset_id, str) or not dataset_id.strip():
        raise ValueError("Missing or invalid dataset ID in the manifest")
    expected_bytes = manifest.get("actual_bytes")
    expected_count = manifest.get("article_count")
    digest = manifest.get("articles_sha256", "")
    if (type(expected_bytes) is not int or not 0 < expected_bytes <= max_bytes
            or type(expected_count) is not int or expected_count < 1
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
        raise ValueError("Invalid manifest size, article count or SHA-256")
    if articles_path.stat().st_size != expected_bytes:
        raise ValueError("Article file size differs from the manifest")
    raw = articles_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Article SHA-256 differs from the manifest")
    articles, seen = [], set()
    for line_number, line in enumerate(raw.splitlines(), 1):
        record = json.loads(line.decode("utf-8"))
        if not isinstance(record, dict) or not FIELDS <= record.keys():
            raise ValueError("Missing article fields at line {}".format(line_number))
        if (type(record["article_id"]) is not int or record["article_id"] < 1
                or type(record["revision_id"]) is not int or record["revision_id"] < 1
                or any(not isinstance(record[key], str) or not record[key].strip()
                       for key in ("title", "topic", "source_url", "text"))):
            raise ValueError("Invalid article values at line {}".format(line_number))
        if record["article_id"] in seen:
            raise ValueError("Duplicate article ID")
        seen.add(record["article_id"])
        articles.append(record)
    if len(articles) != expected_count:
        raise ValueError("Article count differs from the manifest")
    return manifest, articles


def ssh_command(target, remote_root, filename, source_kind="file", identity=None):
    """Build a fixed read-only command; quote paths rather than interpolating code."""
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.@-]*", target or ""):
        raise ValueError("Use a simple SSH config alias or user@host target")
    root = PurePosixPath(remote_root)
    if (not remote_root.startswith("/") or ".." in root.parts
            or any(ord(c) < 32 for c in remote_root)):
        raise ValueError("Dataset root must be an absolute VM or HDFS path")
    if filename not in ("manifest.json", "articles.jsonl"):
        raise ValueError("Only the two dataset files may be read")
    path = shlex.quote(str(root / filename))
    if source_kind == "file":
        remote = "exec cat -- " + path
    elif source_kind == "hdfs":
        remote = "source /etc/profile.d/hadoop.sh && exec hdfs dfs -cat " + path
    else:
        raise ValueError("source_kind must be file or hdfs")
    command = ["ssh", "-n", "-T", "-o", "BatchMode=yes", "-o",
               "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=10",
               "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=2"]
    if identity:
        command += ["-i", str(Path(identity).expanduser())]
    return command + [target, remote]


def _fetch_file(command, destination, limit, timeout):
    """Drain binary stdout with a hard byte limit; timeout also covers stalled reads."""
    import threading

    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors)
        expired = threading.Event()

        def stop():
            expired.set()
            process.kill()

        timer = threading.Timer(timeout, stop)
        timer.daemon = True
        timer.start()
        try:
            total = 0
            with Path(destination).open("xb") as output:
                while True:
                    chunk = process.stdout.read(65536)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > limit:
                        raise ValueError("Download exceeded its byte limit. Repeat the whoami check "
                                         "in Part 2, Step 1. Extra login text can cause this.")
                    output.write(chunk)
            code = process.wait()
            if expired.is_set():
                raise TimeoutError("SSH transfer timed out; check network/access and retry")
            if code:
                # Do not copy private authentication output into notebook results.
                raise RuntimeError("SSH read failed (exit {}). Test login without a prompt "
                                   "in a terminal, then check the dataset path and read access."
                                   .format(code))
        finally:
            timer.cancel()
            if process.poll() is None:
                process.kill()
            process.wait()
            process.stdout.close()


def download_dataset(target, remote_root, destination, source_kind="file",
                     identity=None, timeout=180, max_bytes=MAX_DATA_BYTES,
                     expected_sha256=None):
    """Download to a new directory, validate, and retain only a verified result.

    A complete existing destination is checked and reused. A partial/different
    destination is never overwritten. Temporary files are private to this call.
    """
    destination = Path(destination)
    if destination.exists():
        try:
            return load_dataset(destination, max_bytes, expected_sha256)
        except (FileNotFoundError, NotADirectoryError):
            raise ValueError(f"Incomplete local copy in {destination.name}. Wait for any other "
                             "download to finish, then run all cells again. If this repeats, "
                             "move only this folder to a private location and retry.") from None
        except ValueError as error:
            raise ValueError(f"{error} (saved folder {destination.name})") from None
    if shutil.which("ssh") is None:
        raise RuntimeError("Install the OpenSSH client before using VM mode")
    # Validate all configuration before opening an SSH connection.
    commands = {name: ssh_command(target, remote_root, name, source_kind, identity)
                for name in ("manifest.json", "articles.jsonl")}
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".dataset-", dir=str(destination.parent)))
    try:
        _fetch_file(commands["manifest.json"], staging / "manifest.json",
                    MAX_MANIFEST_BYTES, timeout)
        manifest = _read_manifest(staging / "manifest.json", downloading=True)
        verify_expected_hash(manifest, expected_sha256)
        size = manifest.get("actual_bytes")
        if type(size) is not int or not 0 < size <= max_bytes:
            raise ValueError("Remote dataset is too large or has an invalid size")
        _fetch_file(commands["articles.jsonl"], staging / "articles.jsonl", size, timeout)
        if (staging / "articles.jsonl").stat().st_size < size:
            raise ValueError("The download stopped early. Run all cells again.")
        try:
            result = load_dataset(staging, max_bytes, expected_sha256)
        except ValueError:
            raise ValueError("Download failed verification. No copy was saved. "
                             "Run all cells again. If it happens again, tell your instructor.") from None
        # mkdir is exclusive on all supported platforms; never replace another run.
        try:
            destination.mkdir()
        except FileExistsError:
            raise ValueError("A copy appeared during the download. Wait for the other "
                             "notebook to finish, then run all cells again.") from None
        for name in commands:
            shutil.move(str(staging / name), str(destination / name))
        return result
    finally:
        shutil.rmtree(staging)


def configured_dataset(repo_root, expected_sha256=None):
    """Use private saved settings or environment overrides; otherwise use a fixture."""
    repo_root = Path(repo_root)
    fixture = repo_root / "week-11/tests/fixtures/toy"
    # An explicit return to practice must work even with a broken settings file.
    if os.environ.get("CSE4099_DATA_MODE") == "fixture":
        return load_dataset(fixture)

    settings_path = repo_root / ".local/notebook-access.json"
    settings = {}
    if settings_path.exists():
        if settings_path.stat().st_size > 16384:
            raise ValueError("Private notebook settings file is too large")
        text = settings_path.read_text(encoding="utf-8-sig")
        try:
            settings = json.loads(text)
        except json.JSONDecodeError as error:
            hint = ("Replace curly quotes with straight double quotes."
                    if any(quote in text for quote in "“”‘’")
                    else "Check the commas, double quotes and braces.")
            raise ValueError(f"Invalid JSON in .local/notebook-access.json near line "
                             f"{error.lineno}. {hint} Then run all cells again.") from None
        allowed = {"DATA_MODE", "SSH_TARGET", "REMOTE_DATASET", "SOURCE_KIND",
                   "SSH_KEY", "EXPECTED_SHA256"}
        if (not isinstance(settings, dict) or not set(settings) <= allowed
                or any(not isinstance(v, str) for v in settings.values())):
            raise ValueError("Private notebook settings must contain supported string values")

    def setting(name, default=None):
        return os.environ.get("CSE4099_" + name, settings.get(name, default))

    mode = setting("DATA_MODE", "fixture")
    if mode == "fixture":
        return load_dataset(fixture)
    if mode != "vm":
        raise ValueError("CSE4099_DATA_MODE must be fixture or vm")
    target = setting("SSH_TARGET", "")
    if target == "YOUR_SSH_ALIAS":
        raise ValueError("Replace YOUR_SSH_ALIAS in your SSH_TARGET setting with the "
                         "connection name you tested in Part 2, Step 1. Then run all cells again.")
    remote = setting("REMOTE_DATASET", "")
    kind = setting("SOURCE_KIND", "file")
    identity = setting("SSH_KEY")
    expected_sha256 = expected_sha256 or setting("EXPECTED_SHA256")
    if not expected_sha256:
        raise ValueError("VM mode needs the instructor's CSE4099_EXPECTED_SHA256")
    # Each remote source has its own cache; never silently reuse another topic.
    source_id = hashlib.sha256((target + "\n" + kind + "\n" + remote).encode()).hexdigest()[:16]
    destination = repo_root / "data/week-11" / source_id
    return download_dataset(target, remote, destination, kind, identity,
                            expected_sha256=expected_sha256)


def exact_pairs(articles, shingle_function, jaccard_function, limit=MAX_EXACT_ARTICLES):
    """Bound the all-pairs reference explicitly; never run it over a full dump."""
    from itertools import combinations

    if len(articles) > limit:
        raise ValueError("Exact reference is limited to {} articles".format(limit))
    sets = {row["article_id"]: shingle_function(row["text"], 2) for row in articles}
    return [(a, b, jaccard_function(sets[a], sets[b]))
            for a, b in combinations(sorted(sets), 2)]
