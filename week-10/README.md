# Week 10: Wikipedia Dataset and Assignment Pilot

## Goal

Issue [#30](https://github.com/batmandoescalc/big_data/issues/30) asks whether
next semester's students can receive topic-controlled Wikipedia datasets and
use them for a Hadoop assignment. This week starts with a small, repeatable
pilot. It does not assume that one hundred 1 GiB topic datasets are practical
before the acquisition method, storage layout, and assignment have been tested
together.

The supervisor's priorities are:

1. establish whether topic and size can be controlled repeatably, including
   recovery after the university VMs are reset; and
2. only then choose the student algorithm and consider larger datasets or an
   optional machine-learning extension.

Max owns the acquisition experiment. Noah owns the assignment design below.
Together they will agree on the record format, run one small end-to-end
example, and post the measured findings to issue #30 for review.

## Environment readiness on November 30, 2026

A read-only controller audit confirmed three running YARN workers, no active
applications, an existing private student HDFS home, and 2.90 TiB of HDFS
space remaining. HDFS reported no missing blocks and no corrupt replicas. It
also reported 80 under-replicated blocks, so the cluster is usable for a small
bounded pilot but the warning must be recorded and checked again before a live
job; this work does not change replication or cluster configuration.

The controller's Python 3.9.25 ran all 83 unit tests for Weeks 2--7
successfully, and Bash syntax checks passed for all 12 tracked shell scripts.
The local Windows run also exposed and fixed a report-only UTF-8 console issue;
its two remaining failures require Unix account and symlink behavior and pass
on the controller.

## Recommended first assignment

The first pilot should use **article similarity with MinHash and LSH**. It
matches the supervisor's suggested direction and extends the verified Week 4
pipeline. Word count is useful as a ten-line smoke test, but by itself it does
not test whether a topic dataset contains meaningfully related articles.
Streaming sketches answer different questions about ordered pageview events;
they should remain an optional extension rather than be mixed into the first
article-text exercise.

## Existing work to reuse

| Existing material | Reuse in this pilot | Gap that remains |
| --- | --- | --- |
| `week-04/scripts/{shingle,minhash,lsh}.py` and Hadoop banding | Instructor reference, deterministic hashes, toy expected results, and candidate canonicalization. | The Week 4 loader assumes three Apollo files and fixed word windows, not one record per Wikipedia article. |
| `week-05/scripts/fetch_wikipedia.py` | Pinned dump-status metadata, checksums, bounded part selection, retryable downloads, and manifests. | It selects sequential article-dump parts, not pages belonging to a topic. |
| `week-05/scripts/prepare_wikipedia.py` | Streaming bzip2/XML parsing, complete-record size targets, Unicode handling, and SHA-256 evidence. | Its TSV records omit title and revision ID and group by namespace rather than topic. |
| `week-08/scripts/download_pageviews.py` | Polite resumable downloads and per-file hashes. | Pageview rows contain hourly counts, not article text or topic membership. |
| Week 9 capacity/concurrency evidence | Conservative submission rules and a reason to avoid a class-sized controller burst. | It does not establish storage or runtime for individualized topic datasets. |

No existing script answers the key Week 10 question: reproducibly selecting
article text by topic while controlling the resulting normalized byte size.
That is the acquisition pilot's new technical contribution.

The student-facing question is:

> Which articles in the assigned topic are near-duplicates under word
> k-shingle Jaccard similarity, and how well does LSH recover the exact pairs
> while avoiding an all-pairs comparison?

Students should be able to explain shingling, MinHash estimation, LSH banding,
candidate verification, and why an approximate method can miss a true pair.

## Proposed dataset contract

The generator should write one UTF-8 JSON object per line to
`articles.jsonl`. JSON Lines preserves article text without making tabs or
embedded newlines ambiguous and works directly with Hadoop Streaming.

Required record fields:

| Field | Meaning |
| --- | --- |
| `article_id` | Stable Wikipedia page ID. |
| `revision_id` | Exact revision used to build this record. |
| `title` | Article title at that revision. |
| `topic` | Approved topic identifier assigned to the dataset. |
| `source_url` | Human-readable revision URL for attribution and inspection. |
| `text` | Normalized article text used by the algorithms. |

Each dataset also needs a `manifest.json` containing:

- schema version and unique dataset ID;
- category seed, category traversal rule and depth, and any exclusions;
- generator version or Git commit;
- selection rule and deterministic ordering;
- requested and actual uncompressed bytes;
- article count, generation time, and source endpoint or dump snapshot;
- every selected page ID and revision ID, or a separate checksummed index;
- SHA-256 and byte count for `articles.jsonl`; and
- content-license and attribution notes.

Revision IDs are essential. A category name and crawl date alone cannot
recreate the same text after Wikipedia changes. MediaWiki's APIs can enumerate
category members with continuation and retrieve a specific revision, while
the revision-specific REST endpoint can return rendered HTML. The generator
must use an informative `User-Agent`, `maxlag`, serialized requests, caching,
retry/backoff, and `Retry-After` when using the live API:

- [Category and category-member APIs](https://www.mediawiki.org/wiki/Manual:Categories)
- [API continuation](https://www.mediawiki.org/wiki/API:Continue)
- [Revision API](https://www.mediawiki.org/wiki/API:Revisions)
- [Revision-specific REST content](https://www.mediawiki.org/wiki/API:REST_API/Reference)
- [Wikimedia API etiquette](https://www.mediawiki.org/wiki/API:Etiquette)
- [Wikimedia API rate limits](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits)

For a small pilot, the API is the simpler discovery path. For many large
datasets, the existing Week 5 dump downloader is the better foundation:
Wikimedia documents bulk XML article text plus SQL `categorylinks` and `page`
tables in its [research data guide](https://meta.wikimedia.org/wiki/Research:Data).
The pilot must measure where the API approach stops being reasonable rather
than extrapolating from a tiny sample.

## Repeatable storage and recovery

Generated data stays out of Git. The proposed HDFS layout is:

```text
/datasets/cse4099/wikipedia/v1/<dataset-id>/articles.jsonl
/datasets/cse4099/wikipedia/v1/<dataset-id>/manifest.json
/user/<student>/wikipedia-assignment/<unique-run-id>/...
```

The shared dataset path is read-only to students. Each student writes only to
a unique output path under the student's existing private HDFS home. A restore
script should be able to read the saved manifest/index, download the pinned
revisions or restore a locally archived artifact, verify SHA-256, upload both
files, and verify the HDFS copy. It must refuse to overwrite an existing path.

Students should not each crawl Wikipedia during class. One controlled build
produces a catalog of immutable dataset IDs; students receive or select a
dataset from that catalog. This limits API load, gives every run auditable
inputs, and makes VM recovery a data-staging operation instead of a new crawl.

## Student workflow

1. Connect to the controller through the approved university network and run
   the read-only worker, application, HDFS, and quota checks.
2. Select an approved dataset ID and verify its manifest and SHA-256.
3. Run the supplied toy fixture locally. It contains hand-checked duplicate,
   near-duplicate, and unrelated articles.
4. Implement the assigned shingling, MinHash, and LSH functions and pass the
   local unit tests.
5. Produce a local exact-Jaccard reference on the small fixture.
6. Submit the Hadoop Streaming job against the shared read-only input and a
   new output path under the student's HDFS home.
7. Canonicalize the candidate pairs and compare them with the local reference.
8. Report candidate count, verified pairs, precision, recall, runtime, Hadoop
   counters, chosen parameters, and one false positive or false negative.
9. Confirm that the application finished and that no unintended job remains.

The first pilot uses a bounded sample and one job at a time. Week 9 showed that
simultaneous client processes on the controller, not the YARN workers, become
the first memory limit when a class-sized burst is submitted.

## Instructor-provided and student-written work

To keep the exercise focused, the instructor should provide:

- the immutable dataset and manifest, the toy fixture, and expected toy
  results;
- JSON parsing, stable hashing, argument parsing, and safe HDFS launchers;
- a canonical result comparer and exact evaluator for the bounded fixture;
- starter function signatures and tests; and
- unique-output and read-only preflight guards.

Students should implement and explain:

- text normalization and word k-shingling;
- MinHash signature construction from supplied deterministic hash parameters;
- LSH band keys and candidate-pair emission;
- exact Jaccard verification for candidates; and
- a short analysis of the accuracy, memory, shuffle, and parameter tradeoffs.

The starter should not contain completed versions of the functions students
are graded on. Week 4 remains the instructor's reference implementation, so
the student repository should expose only the selected interfaces and tests.

## Correctness checks

The exercise is complete only when:

- the same manifest/index rebuilds the same `articles.jsonl` SHA-256;
- every input record has a unique page ID and a pinned revision ID;
- the toy fixture's exact Jaccard values and expected candidate pairs pass;
- local and Hadoop candidate outputs match after canonicalization;
- every reported near-duplicate is checked with exact Jaccard;
- repeated runs with the same seed have identical signatures and candidates;
- an invalid record or unknown schema fails loudly instead of disappearing;
  and
- the launcher refuses an existing HDFS output path.

LSH output is not expected to equal the complete exact near-duplicate set.
Students measure recall and precision against that set and explain the
approximation. Hadoop and local implementations of the *same LSH pipeline*
are expected to match exactly.

## Student submission

Each student submits:

1. source code and unit tests;
2. a README with exact local and Hadoop commands;
3. the small manifest and result summaries, but not the Wikipedia dataset;
4. canonical candidate and verified-pair outputs small enough for Git;
5. a short results table with runtime, counters, precision, and recall;
6. a diagram or paragraph explaining the data flow and shuffle boundary;
7. limitations, including category bias and LSH false positives/negatives;
8. the application ID and input/output HDFS paths with private identifiers
   removed; and
9. an AI-use statement identifying generated material the student kept and
   how it was tested and understood.

## Pilot acceptance criteria

Before proposing 1 GiB per student, run one end-to-end pilot with two topics:

- target 100--500 articles or 25--100 MiB per topic;
- record category breadth, traversal depth, redirects, duplicates, excluded
  namespaces, actual bytes, requests, retries, and elapsed time;
- rebuild from the pinned index and require the same data SHA-256;
- stage one dataset in shared HDFS and restore it from scratch once;
- run the toy and topic LSH jobs through real HDFS/YARN;
- compare local and Hadoop candidates exactly; and
- estimate storage and rebuild time for 30 and 100 students from measured
  results, including HDFS replication.

The pilot should stop and redesign if topic selection cannot reach the target
without uncontrolled category expansion, two topics have extreme size skew,
API limits make recovery impractical, or the assignment cannot finish inside
the available class and cluster budget.

## Open decisions for the joint test

Max's acquisition sample should answer these before the interface is frozen:

- API category crawl for the pilot, bulk-dump filtering, or both?
- direct members only, or bounded subcategory traversal?
- size target by normalized JSON bytes, source bytes, or article count?
- how are redirects, lists, disambiguation pages, and repeated membership
  handled?
- where is the rebuild artifact stored outside the reset-prone VMs?
- which two categories are neither tiny nor unmanageably broad?

Once those answers are measured, update this README's dataset contract, add a
small public fixture and manifest, and summarize the decision on issue #30.
