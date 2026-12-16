#!/usr/bin/env python3
"""Measure local commands on identical synthetic TSVs and emit portable evidence."""

import argparse
import json
from pathlib import Path
import sqlite3
import sys
import tempfile

from prepare_wikipedia import DIMENSION_HEADER, PAGE_HEADER, hash_file
from verify_results import verify

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS.parents[1] / "common/benchmark"))
from run_timed import timed_run


def measure(root):
    facts = root / "pages.tsv"
    dimensions = root / "namespaces.tsv"
    dimensions.write_text(DIMENSION_HEADER + "0\t(main)\n10\tTemplate\n", encoding="utf-8")
    rows = 20000
    body = '"Moon café ' * 10
    size = len(body.encode("utf-8"))
    with facts.open("w", encoding="utf-8", newline="") as target:
        target.write(PAGE_HEADER)
        for i in range(rows):
            target.write(f"{i}\t{i % 2 * 10}\t20\t{size}\t{body}\n")
    report = {
        "dataset_id": "synthetic-quoted-utf8-v1",
        "python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version,
        "page_rows": rows, "page_bytes": facts.stat().st_size,
        "pages_sha256": hash_file(facts), "namespaces_sha256": hash_file(dimensions),
        "pairs": [],
    }
    for attempt in range(1, 4):
        directory = root / str(attempt)
        directory.mkdir()
        sql = directory / "sqlite.tsv"
        stream = directory / "stream.tsv"
        phases = directory / "phases.json"
        pair = {}
        for engine, script, args in [
            ("sqlite", "sqlite_benchmark.py", [directory / "db", sql, "--phases", phases,
                                               "--expected-rows", rows]),
            ("local_streaming", "run_local_streaming.py", [stream]),
        ]:
            record = directory / f"{engine}.json"
            command = [sys.executable, SCRIPTS / script, facts, dimensions, *args]
            status = timed_run("tsv-to-aggregate", record, list(map(str, command)),
                               engine=engine, dataset_id=report["dataset_id"])
            if status:
                raise SystemExit(status)
            timing = json.loads(record.read_text())
            pair[engine] = {key: timing[key] for key in ("started_utc", "elapsed_seconds", "exit_status")}
        pair["sqlite"].update(json.loads(phases.read_text()))
        pair["matched_sha256"] = verify(sql, stream)
        report["pairs"].append(pair)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temporary:
        result = measure(Path(temporary))
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json.dumps(result, indent=2) + "\n")
