#!/usr/bin/env python3
"""Validate every prepared sample before staging and total both TSVs."""

import json
from pathlib import Path
import sys


def plan(root):
    samples = sorted(path for path in root.glob("sample-*") if path.is_dir())
    if not samples:
        raise ValueError("no prepared samples")
    total = 0
    for sample in samples:
        manifest = json.loads((sample / "manifest.json").read_text(encoding="utf-8"))
        if not (manifest["complete"] or manifest.get("source_exhausted")):
            raise ValueError(f"incomplete sample: {sample}")
        facts = sample / "pages.tsv"
        dimensions = sample / "namespaces.tsv"
        if facts.stat().st_size != manifest["actual_bytes"]:
            raise ValueError(f"unexpected input size: {sample}")
        for path, key in [(facts, "page_rows"), (dimensions, "dimension_rows")]:
            with path.open("rb") as source:
                if sum(1 for _ in source) != manifest[key] + 1:
                    raise ValueError(f"unexpected {key}: {sample}")
        total += facts.stat().st_size + dimensions.stat().st_size
    return total


if __name__ == "__main__":
    print(plan(Path(sys.argv[1])))
