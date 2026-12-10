# Week 10: Answer to Question 1

> 1. (higher priority) Feasibility of having individualized Wikipedia dumps for students, where we can control the size and general topic. Either the students would run code to generate this, or they can tap into the VMs to read the data. If we are storing on the VMs, we need to make sure the process is repeatable (in case the VMs are reset by the university, which is always a risk).

## Short answer

Yes, at pilot size. One standard-library Python 3.9 script picks articles by
topic, caps the size, and records each article's exact revision ID. A saved
manifest rebuilds the same file, checked by SHA-256. Measured on 2026-12-02.

## How

1. A topic is a Wikipedia category plus a depth limit. The builder walks the
   category and its subcategories, breadth first, down to that depth.
2. It pins each article's current revision ID and fetches that exact
   revision through the MediaWiki Action API, 50 per request.
3. It writes `articles.jsonl`, one JSON object per article, and
   `manifest.json`, the recipe with every revision ID and the SHA-256.

We recommend one shared build that students read by dataset ID, not every
student crawling. That answers "students run code or read from the VMs":
read from the VMs, built once by the instructor. Each crawl pays Wikipedia's rate limit. That limit is 10
requests/min without contact details in the User-Agent and 200/min with
them. Noah's #31 proposes the same split.

## Size and topic control

- The build stops before the first article that would pass the target, so it
  never goes over. A test checks this and fails when the rule is broken.
- The target is a ceiling, not a promise. "Machine learning" at 25 MiB and
  depth 4 gave 2,059 articles and 14,572,245 bytes. It stopped at its depth
  limit; depth 4 added only 46 articles. "Volcanoes" at depth 2 gave 3,406 articles and 18,509,080
  bytes, also stopped by its depth limit.
- Depth sets how wide the topic gets, and coverage grows unevenly. Volcanoes
  reaches 21 articles at depth 0, 807 at depth 1, and 3,407 at depth 2 (the survey count; the build kept
  3,406 because one page had no text after cleanup). A depth-4 build ran 46
  minutes, about 460 requests, while still listing depth-3 categories, and we
  stopped it.

## Repeatability after a VM reset

Data stays out of Git. Manifests go in `week-10/manifests/`.
Three are saved there: volcanoes, machine learning, and chess openings (added
2026-12-10; its uncached rebuild took 4 requests and 22 s and matched).
`restore-datasets.sh` rebuilds every dataset from its manifest and checks the
SHA-256. It needs Python 3.9 and HTTPS to en.wikipedia.org, not the cluster.
On a 40-article smoke sample, build, cached rebuild and uncached rebuild gave
the same SHA-256. That run's manifest was not kept;
`tests/fixtures/trial-manifest.json` is a later 40-article build of the same
topic. For the two real datasets we deleted all
local output and the cache on a laptop, then ran `restore-datasets.sh`: both
came back byte for byte (machine learning 42 requests in 264.5 s, volcanoes 69 requests
in 421.6 s). After the review fixes the same restore was rechecked from the
cache. A rerun skips finished datasets and refuses a changed one. On
2026-12-03 the Hadoop controller reached Wikipedia and rebuilt volcanoes byte
for byte (69 requests in 415.7 s).

## Limits

- A deleted or hidden revision stops the whole rebuild, which names the
  revision. A stored copy of `articles.jsonl` is the safer
  fallback. Where to keep it off the VMs is still open in #31.
- The plain text comes from our own lossy wikitext conversion. Bulk sets fit
  dumps plus SQL category tables better. We did not build that.

## Measured vs estimated

Every number above was measured or read from official pages on 2026-12-02,
except the Hadoop controller rebuild (2026-12-03). The size estimates are in
[sample-results.md](sample-results.md), extrapolated from the two samples:
100 MB per topic takes 1.3 - 3.3 h at 10 requests/min; 1 GiB takes 14 - 36 h
at 10/min or 0.7 - 1.8 h at 200/min. Focused topics measured so far: 14.6 MB and
18.5 MB here, and 1.5 MB for chess openings (laptop, 2026-12-09).

We did not build a 1 GiB topic, so about 100 one-GiB datasets are neither
shown nor ruled out. One snapshot of the cleaned text of current articles is
about 20.3 GB, so 100 GiB of topics would have to share articles. That number
is not the size of "all of Wikipedia": see
[which size is which](sample-results.md#which-wikipedia-size-is-which).

Details: [acquisition-options.md](acquisition-options.md), [sample-results.md](sample-results.md), [connector-check.md](connector-check.md), [wiki_topic_dataset.py](../scripts/wiki_topic_dataset.py), [restore-datasets.sh](../scripts/restore-datasets.sh).
