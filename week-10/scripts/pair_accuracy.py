#!/usr/bin/env python3
"""Check LSH candidate pairs against exact Jaccard similarity.

Usage: python3 pair_accuracy.py ARTICLES_JSONL PAIRS_TSV [K]

Prints JSON. For each threshold it gives precision (the share of candidates at
or above it) and recall (the share of all true pairs that are candidates).
Text rules are the pilot's: Week 4 words() and K-word shingles (default 3).
Comparing every pair is slow, so this is for datasets of a few thousand
articles, not for a full dump.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "week-04" / "scripts"))
import shingle  # noqa: E402

THRESHOLDS = (0.3, 0.4, 0.5, 0.6, 0.8)


def shingle_sets(lines, k):
    """Map article_id (as text) to its set of k-word shingles."""
    sets = {}
    for line in lines:
        article = json.loads(line)
        sets[str(article["article_id"])] = shingle.word_shingles(shingle.words(article["text"]), k)
    return sets


def jaccard(a, b):
    union = len(a | b)
    return len(a & b) / union if union else 0.0


def true_pairs(sets, floor):
    """Every pair with Jaccard >= floor. A pair cannot reach it unless the
    smaller set is at least floor times the larger, so sort by size and stop early."""
    ids = sorted(sets, key=lambda i: (len(sets[i]), i))
    found = {}
    for i, a in enumerate(ids):
        if not sets[a]:
            continue
        for b in ids[i + 1:]:
            if len(sets[a]) < floor * len(sets[b]):
                break
            value = jaccard(sets[a], sets[b])
            if value >= floor:
                found[tuple(sorted((a, b)))] = value
    return found


def report(sets, candidates, thresholds=THRESHOLDS):
    scores = {tuple(sorted(pair)): jaccard(sets[pair[0]], sets[pair[1]]) for pair in candidates}
    truth = true_pairs(sets, min(thresholds))
    rows = []
    for t in thresholds:
        true = {pair for pair, value in truth.items() if value >= t}
        hits = sum(1 for value in scores.values() if value >= t)
        rows.append({"threshold": t, "true_pairs": len(true), "candidates_at_or_above": hits,
                     "precision": round(hits / len(scores), 3) if scores else None,
                     "recall": round(len(true & set(scores)) / len(true), 3) if true else None})
    values = sorted(scores.values())
    return {"articles": len(sets), "candidates": len(scores),
            "candidate_jaccard_median": round(values[len(values) // 2], 3) if values else None,
            "by_threshold": rows}


def main():
    k = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    with open(sys.argv[1], encoding="utf-8") as handle:
        sets = shingle_sets(handle, k)
    pairs = [tuple(line.split("\t")) for line in Path(sys.argv[2]).read_text().splitlines() if line]
    print(json.dumps(report(sets, pairs), indent=1))


if __name__ == "__main__":
    main()
