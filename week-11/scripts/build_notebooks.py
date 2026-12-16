"""Rebuild the paired notebooks and the small original teaching fixture."""

import hashlib
import json
from pathlib import Path


WEEK = Path(__file__).resolve().parents[1]


def cell(kind, source, **metadata):
    result = {"cell_type": kind, "metadata": metadata,
              "source": source.strip().splitlines(keepends=True)}
    if kind == "code":
        result.update(execution_count=None, outputs=[])
    return result


SETUP = '''from pathlib import Path
import os
import sys

# Open this notebook from anywhere inside the cloned repository.
ROOT = next((p for p in [Path.cwd(), *Path.cwd().parents]
             if (p / "week-11/scripts/notebook_support.py").is_file()), None)
if ROOT is None:
    raise RuntimeError("Open the notebook inside your cloned big_data repository")
sys.path.insert(0, str(ROOT / "week-11/scripts"))
from notebook_support import configured_dataset, exact_pairs, MAX_EXACT_ARTICLES
'''

DOWNLOAD = '''# This is the data-access cell. Analytics below run on this computer.
# Reads your private .local/notebook-access.json settings if present.
# With no settings, uses the four-record synthetic fixture (no connection needed).
# Environment variables override saved settings; see the README for one-time setup.
# Use the full fingerprint in your instructor's settings or the environment.
# Fixture mode does not require a trusted external hash; VM mode does.

# Forget the last collection first. If loading fails, no old results remain.
articles = manifest = sample = titles = pairs = scores = None
EXPECTED_SHA256 = os.environ.get("CSE4099_EXPECTED_SHA256")
manifest, articles = configured_dataset(ROOT, expected_sha256=EXPECTED_SHA256)
print("Dataset:", manifest["dataset_id"])
print("Verified articles:", len(articles))
print("Verified bytes:", manifest["actual_bytes"])
print("SHA-256:", manifest["articles_sha256"])
print("Synthetic teaching fixture:", manifest.get("fixture", False))
print("Source:", "bundled fixture" if manifest.get("fixture") else "VM dataset (verified local copy)")
print("SHA-256 checked; analytics will use the verified local copy.")
'''

STUDENT = '''def tokenize(text):
    # TODO: lowercase; extract runs of ASCII letters, ignoring punctuation/numbers.
    return None

def shingles(text, k=2):
    # TODO: return a SET of consecutive k-word tuples; reject k < 1.
    # If fewer than k words are present, return an empty set.
    return None

def jaccard(left, right):
    # TODO: |intersection| / |union|. For this exercise, two empty sets score 0.
    return None
'''

SOLUTION = '''import re

def tokenize(text):
    return re.findall(r"[a-z]+", text.lower())

def shingles(text, k=2):
    if k < 1:
        raise ValueError("k must be positive")
    tokens = tokenize(text)
    return {tuple(tokens[i:i+k]) for i in range(len(tokens) - k + 1)}

def jaccard(left, right):
    union = left | right
    return len(left & right) / len(union) if union else 0.0
'''

CHECKS = '''checks = [
    (tokenize, ("A red DOG, 12 balls!",), ["a", "red", "dog", "balls"]),
    (tokenize, ("Don't visit Café 24!",), ["don", "t", "visit", "caf"]),
    (shingles, ("A red DOG!",), {("a", "red"), ("red", "dog")}),
    (shingles, ("Don't visit Café 24!",), {("don", "t"), ("t", "visit"), ("visit", "caf")}),
    (shingles, ("A red DOG!", 3), {("a", "red", "dog")}),
    (shingles, ("red red red",), {("red", "red")}),
    (shingles, ("red",), set()),
    (jaccard, ({1, 2}, {2, 3}), 1 / 3),
    (jaccard, (set(), set()), 0.0),
]
IMPLEMENTED = False
for function, inputs, expected in checks:
    call = f"{function.__name__}({', '.join(map(repr, inputs))})"
    answer = function(*inputs)
    if answer is None:
        print(f"INCOMPLETE: {function.__name__} returned nothing yet. Finish it in section 3, then run all cells again.")
        break
    if answer != expected:
        print(f"INCOMPLETE: {function.__name__} needs a fix in section 3. Run all cells after editing.")
        print("  We ran     ", call)
        print("  Expected   ", expected)
        print("  Yours gave ", answer)
        break
else:
    for k in (0, -1):
        try:
            shingles("red dogs", k)
        except ValueError:
            continue
        print(f"INCOMPLETE: shingles must raise ValueError for k={k}.")
        break
    else:
        IMPLEMENTED = True
        print("PASS: small function checks. Now inspect the article results.")
'''

ANALYTICS = '''pairs = None
if articles is None:
    print("NO ARTICLES LOADED: Fix the error in section 2, then run all cells again.")
elif IMPLEMENTED:
    # All-pairs grows as n*(n-1)/2. Use only the first 30 records, at most 435 pairs.
    # This is a bounded prefix sample, NOT a random or representative sample.
    sample = articles[:MAX_EXACT_ARTICLES]
    pairs = exact_pairs(sample, shingles, jaccard)
    print("Articles compared:", len(sample), "Pairs:", len(pairs))
    titles = {row["article_id"]: row["title"] for row in sample}
    for a, b, score in sorted(pairs, key=lambda row: (-row[2], row[0], row[1]))[:10]:
        print(f"{score:.3f}  {titles[a]} / {titles[b]}")
    print("Pairs at Jaccard >= 0.5:", sum(score >= 0.5 for _, _, score in pairs))
else:
    print("INCOMPLETE: no similarity results have been calculated.")
'''

EXPECTED = '''if articles is None:
    print("NO ARTICLES LOADED: Fix the error in section 2, then run all cells again.")
elif pairs is not None and manifest.get("fixture"):
    scores = {(a, b): score for a, b, score in pairs}
    assert len(pairs) == 6
    assert scores[(1, 2)] == 1.0
    assert scores[(1, 3)] == scores[(2, 3)] == 0.75
    assert all(scores[pair] == 0.0 for pair in [(1, 4), (2, 4), (3, 4)])
    assert sum(score >= 0.5 for _, _, score in pairs) == 3
    print("PASS: all six toy comparisons match the hand-worked answer.")
elif pairs is not None:
    print("Real topic: results depend on the manifest and sample; toy answers do not apply.")
else:
    print("INCOMPLETE: no answer check has passed yet.")
'''


def main():
    fixture = WEEK / "tests/fixtures/toy"
    fixture.mkdir(parents=True, exist_ok=True)
    texts = ["red dogs chase blue balls in the park",
             "red dogs chase blue balls in the park",
             "red dogs chase blue balls in the garden",
             "bright stars shine above silent hills at night"]
    titles = ["Park", "Park copy", "Garden", "Night sky"]
    records = [{"article_id": i + 1, "revision_id": 1, "title": titles[i],
                "topic": "synthetic-demo", "source_url": "https://example.org/toy/" + str(i+1),
                "text": text} for i, text in enumerate(texts)]
    raw = ("\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in records) + "\n").encode()
    (fixture / "articles.jsonl").write_bytes(raw)
    manifest = {"schema_version": 1, "dataset_id": "synthetic-dogs-v1", "fixture": True,
                "topic": "synthetic-demo", "actual_bytes": len(raw), "article_count": 4,
                "articles_sha256": hashlib.sha256(raw).hexdigest(),
                "license": "CC0-1.0; original synthetic teaching sentences, not Wikipedia content",
                "note": "IDs and example.org URLs are teaching labels, not real Wikipedia revisions"}
    (fixture / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    for instructor in (False, True):
        title = "Instructor key" if instructor else "Student starter"
        cells = [cell("markdown", f'''# Wikipedia data on your computer: {title}

Calculate exact article similarity locally. Start offline using the bundled data.
The default four-record fixture is original synthetic text, not Wikipedia data.
No Hadoop job is submitted. Python 3.9+ is sufficient for the analysis code.

Start with **Restart Kernel and Run All Cells**. See the [student guide](https://github.com/batmandoescalc/big_data/blob/main/docs/student/README.md).
Do not save connection details or authentication output in a shared notebook.
''' if not instructor else f'''# Wikipedia data on your computer: {title}

This public worked example uses four synthetic articles by default.
For graded work, prepare separate questions and expected answers.
See the [instructor guide](https://github.com/batmandoescalc/big_data/blob/main/docs/instructor/README.md) and [tested limits](https://github.com/batmandoescalc/big_data/blob/main/week-11/README.md).
'''), cell("markdown", "## 1. Find the helper code"), cell("code", SETUP),
                 cell("markdown", '''## 2. Load and check the data

In fixture mode this reads the bundled example. In VM mode this downloads
`manifest.json` and `articles.jsonl` using your existing SSH authentication.
It checks the SHA-256, bytes, unique article IDs, required fields and record count.
Only an instructor-approved readable path will work. A private dataset in another
student's home is not a shared course dataset. The default limit is 64 MiB.
'''), cell("code", DOWNLOAD),
                 cell("markdown", '''## 3. Your functions

Implement `tokenize`, `shingles` and `jaccard`. For this exercise, lowercase
the text and keep runs of the letters a through z. A digit, apostrophe or
accented letter ends a word. For example, `Café` becomes `caf`.

Use those same words for shingles. With k = 2, `red dogs chase` gives
`(red, dogs)` and `(dogs, chase)`. Jaccard divides the number of shared
shingles by the number of distinct shingles in either article. Two empty
sets score zero in this exercise.
'''), cell("code", SOLUTION if instructor else STUDENT, tags=["solution" if instructor else "exercise"]),
                 cell("markdown", "## 4. Check the small cases"), cell("code", CHECKS),
                 cell("markdown", '''## 5. Compare a bounded local sample

Each article pairs with every other article once. Four articles give six pairs.
For larger collections, we compare only the first 30 articles, giving 435 pairs.
The first 30 may tell a different story from the full collection.

Here we calculate every score in that sample. [Week 10](https://github.com/batmandoescalc/big_data/blob/main/week-10/README.md)
tested a shortcut on all 3,406 volcano articles. MinHash summarizes each article
with a short signature. Locality-sensitive hashing (LSH) groups similar signatures
to suggest which pairs deserve a closer look. We need a full reference with the
same word groups to count the pairs that shortcut missed.
'''), cell("code", ANALYTICS), cell("markdown", "## 6. Expected fixture results"), cell("code", EXPECTED),
                 cell("markdown", '''## 7. Explain what happened

- Which dataset ID, count and byte size did you verify? Was this synthetic or real data?
- Which steps, if any, ran on a VM? Which ran on your computer?
- For practice, explain why Park and Garden score 0.75. List shared and different word pairs.
- What does changing k do? Try `shingles("red dogs chase blue balls", 3)` in a new cell
  after section 3. Keep the default at 2 for the exercise. What do the word rules discard?
- Why do comparisons grow so quickly? Where could MinHash and LSH help?
- For a real topic, inspect a few titles. Do they fit the topic? Explain the limits of your sample.

### Practice

_Write your explanation and three example scores here._

### Assigned collection

_If assigned, replace this heading with the dataset ID. Add your answer and
the requested scores here. Keep your practice answers above._

Save your functions, explanation and small results in the notebook. Clear cell
outputs before sharing it. Keep connection settings and downloaded data private.
''')]
        if instructor:
            cells.append(cell("markdown", '''## Instructor notes

There are 7 unique 2-shingles in Park and Garden, 6 shared and 8 in their union:
6/8 = 0.75. Park and its copy score 1. Night sky shares none, so scores 0.
The 4 articles produce 4*3/2 = 6 pairs, of which 3 meet the 0.5 threshold.
The fixture tests algorithm correctness; it says nothing about Wikipedia coverage
or performance. The access test is separate from exact similarity evaluation.
'''))
        notebook = {"nbformat": 4, "nbformat_minor": 5, "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.9"}}, "cells": cells}
        for i, c in enumerate(cells):
            c["id"] = ("instructor" if instructor else "student") + "-" + str(i)
        folder = WEEK / "notebooks"
        folder.mkdir(exist_ok=True)
        (folder / ("instructor-key.ipynb" if instructor else "student.ipynb")).write_text(
            json.dumps(notebook, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
