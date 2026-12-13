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
The implementation uses the six-field record format below. Volcanoes and
machine learning are the agreed pilot topics; chess openings is a smaller
independent access example. Matt still decides the final classroom scope.

## Measured progress through December 13, 2026

- [#32](https://github.com/batmandoescalc/big_data/pull/32) builds category/depth-controlled article text and pinned manifests.
- [#33](https://github.com/batmandoescalc/big_data/pull/33) rebuilt volcanoes, verified its HDFS copy, counted 3,406 articles and reproduced all 365 local LSH candidates in Hadoop.
- Max published three read-only datasets at `/datasets/wikipedia-topics/<dataset-id>/` on December 10. A synthetic identity read the data and failed its write checks. Noah then downloaded shared chess openings through his own ordinary account and executed the notebook locally on December 13.
- [#35](https://github.com/batmandoescalc/big_data/pull/35) provides a student notebook, instructor key and a bounded exact-Jaccard baseline. It downloads VM data for local analytics; it does not submit Hadoop jobs.
- Volcano accuracy at Jaccard 0.5: 198 of 365 candidates true, 213 true pairs total (54.2% precision, 93.0% recall), measured by Max across all 5,798,715 pairs. The notebook's 30-record prefix is a different exercise and is not that full-corpus evaluation.

| Dataset | Records | JSONL bytes |
| --- | ---: | ---: |
| Volcanoes | 3,406 | 18,509,080 |
| Machine learning | 2,059 | 14,572,245 |
| Chess openings | 183 | 1,481,971 |

All four related PRs remain subject to review. Off-VM artifact backup, final
size/topic policy and required analytics mode are open supervisor decisions.
The previous 100-500-article / 25-100-MiB suggestion was a planning example,
not a condition these measurements met. Use the measured small datasets for
this pilot; no one-GiB topic build or classroom-sized run is claimed.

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
| `week-08/scripts/download_pageviews.py` | Resumable hourly downloads. A frozen size/hash manifest is still needed to reproduce a historical upstream publication. | Pageview rows contain hourly counts, not article text or topic membership. |
| Week 9 capacity/concurrency evidence | Conservative submission rules and a reason to avoid a class-sized controller burst. | It does not establish storage or runtime for individualized topic datasets. |

The new Week 10 builder in #32 answers the acquisition question for these small
pilots: select category articles to a bounded depth and stop before a normalized
JSONL byte ceiling. A ceiling is not a promise that a narrow topic reaches it.

The student-facing question is:

> Which articles in the assigned topic are near-duplicates under word
> k-shingle Jaccard similarity, and how well does LSH recover the exact pairs
> while avoiding an all-pairs comparison?

Students should be able to explain shingling, MinHash estimation, LSH banding,
candidate verification, and why an approximate method can miss a true pair.

## Proposed dataset contract

The implemented generator writes one UTF-8 JSON object per line to
`articles.jsonl`. JSON Lines preserves article text without making tabs or
embedded newlines ambiguous and works directly with Hadoop Streaming.

Required record fields:

| Field | Meaning |
| --- | --- |
| `article_id` | Stable Wikipedia page ID. |
| `revision_id` | Exact revision used to build this record. |
| `title` | Title captured at build time and saved in the manifest; text is pinned by revision ID. |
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
the revision-specific REST endpoint can return rendered HTML. The acquisition design calls for an informative `User-Agent`, `maxlag`, serialized requests, caching,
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

Generated data stays out of Git. The published HDFS layout is:

```text
/datasets/wikipedia-topics/<dataset-id>/articles.jsonl
/datasets/wikipedia-topics/<dataset-id>/manifest.json
/user/<student>/wikipedia-assignment/<unique-run-id>/...
```

The shared dataset path is owned by `hadoop`, with directories 755 and files
644. This prevents accidental edits under ordinary identities. The simple-auth
cluster trusts client usernames; these modes are not adversarial isolation.
The notebook only reads the input and runs analysis on the laptop. Each student writes only to
a unique output path under the student's existing private HDFS home. The restore script on #32 refetches pinned revisions and verifies SHA-256;
#33 publishes verified data through a side directory and one rename, refusing
an existing destination. Store the artifact off the VMs as well: a manifest
rebuild can fail if a revision is later hidden or deleted. That backup location
has not yet been selected.

Students should not each crawl Wikipedia during class. One controlled build
produces a catalog of immutable dataset IDs; students receive or select a
dataset from that catalog. This limits API load, gives every run auditable
inputs, and makes VM recovery a data-staging operation instead of a new crawl.

## Two analysis paths

The current notebook flow in #35 is **shared HDFS -> verified local copy ->
local exact analysis on up to 30 articles**. It has been tested with chess
openings from Noah's account. It is the starter baseline, with explicit
student-written functions and a separate answer key.

The richer MinHash/LSH workflow below remains the proposed extension. The
reference Hadoop pipeline ran on volcanoes; that does not mean a complete
student MinHash/LSH starter package or all classroom steps are implemented.
Matt should choose whether to require one mode or both.

## Proposed MinHash/LSH student workflow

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

## Acceptance evidence and remaining scope

The acquisition and Hadoop pilot, shared publication, and second-account
notebook download are complete at the measured sizes above. The six JSONL
fields match the proposal. The manifest additionally records per-page depth,
record hash and build statistics; these are useful acquisition provenance, not
additional required student article fields. Byte size means the complete
uncompressed UTF-8 JSONL, including record metadata.

Confirmed for the pilot:

- API category traversal with a visited set and fixed depth; redirects,
  disambiguation and empty normalized text excluded by the builder.
- Deterministic order, pinned text revisions, build-time titles and hashes.
- Same-file rebuild and HDFS readback; local/Hadoop LSH candidate agreement.
- Shared read-only publication and a real second-account chess download.
- Bounded synthetic fixture with hand-checked expected Jaccard answers.

Still open for the course:

- Final target size and who selects topics; no 1 GiB topic was built.
- Human topic-relevance/text-cleanup validation.
- A chosen off-VM artifact backup, beyond manifests and API rebuild.
- Whether the MinHash/LSH extension, streaming or ML is required.
- A second topic's full Hadoop run, if the final assignment requires it.
- Supervisor review and the reviewed integration of #31/#32/#33/#35.

Do not convert these remaining design questions into automatic downloads,
cluster reruns or an unreviewed change of permissions. The broader repository
closeout proposal is tracked separately in #36.
