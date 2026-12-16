#!/usr/bin/env python3
"""Validate every prepared sample before staging and total both TSVs."""

import hashlib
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
            digest = hashlib.sha256()
            lines = 0
            with path.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(chunk)
                    lines += chunk.count(b"\n")
            if digest.hexdigest() != manifest.get(f"{path.stem}_sha256"):
                raise ValueError(f"missing or mismatched SHA-256 for {path}. Prepare a fresh sample.")
            if lines != manifest[key] + 1:
                raise ValueError(f"unexpected {key}: {sample}")
        total += facts.stat().st_size + dimensions.stat().st_size
    return total


if __name__ == "__main__":
    print(plan(Path(sys.argv[1])))
