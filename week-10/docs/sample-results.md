# Week 10: Topic Sample Results and Size Estimates

This note answers issue #30 box 3: "Produce a small topic-controlled sample
and document API/dump limits, topic coverage, and achievable dataset sizes."
Every number below was measured on 2026-12-02 from a laptop, unless it is
labelled an estimate. Estimates say what they were extrapolated from.

## How the samples were built

```bash
python3 week-10/scripts/wiki_topic_dataset.py build --topic machine-learning \
  --category "Machine learning" --target-bytes 26214400 --max-depth 4 \
  --out data/week-10/sample/machine-learning
python3 week-10/scripts/wiki_topic_dataset.py build --topic volcanoes \
  --category "Volcanoes" --target-bytes 26214400 --max-depth 2 \
  --out data/week-10/sample/volcanoes
```

Both asked for 25 MiB (26,214,400 bytes). The builder pauses 6 seconds
between requests, which keeps it at the 10 requests per minute that Wikimedia
allows a client without contact details in its User-Agent (see
[acquisition-options.md](acquisition-options.md)). The saved manifests are in
[`week-10/manifests/`](../manifests/).

## Measured samples

| | Machine learning | Volcanoes |
| --- | --- | --- |
| Deepest level walked | 4 (the limit) | 2 (the limit) |
| Categories listed | 72 | 301 |
| Articles kept | 2,059 | 3,406 |
| Redirects skipped | 40 | 83 |
| `articles.jsonl` bytes | 14,572,245 | 18,509,080 |
| Reached the 25 MiB target? | No, the depth limit stopped it | No, the depth limit stopped it |
| Articles per depth | 283, 1,181, 471, 78, 46 | 21, 786, 2,599 |
| Requests | 115 | 370 |
| Wall time | 685 s | not timed in one run (see below) |
| Average article | 7,077 bytes | 5,434 bytes |
| Requests per MB of output | 7.9 | 20.0 |
| `articles_sha256` | `f3d1fd60...` | `051d6685...` |

Volcanoes was first run with depth 4. It ran 46 minutes and was stopped.
By then it had made about 460 requests (counted from the cache files it
wrote): the 370 for depths 0 - 2, then about 90 listing depth-3 categories,
which still had no end in sight. The depth-2 run above reused that run's cached
responses, so its 370 requests are counted from the cache. At 6 seconds a
request they take about 37 minutes (estimate from the measured pace).

## Topic coverage by depth

Depth is how many category steps away from the seed category a page sits.
Volcanoes, from the survey command (wikitext bytes, before conversion to
text):

| Depth | Categories at this depth | Articles so far | Wikitext so far |
| --- | --- | --- | --- |
| 0 | 1 | 21 | 0.26 MB |
| 1 | 28 | 807 | 14.1 MB |
| 2 | 272 | 3,407 | 47.3 MB |

The survey counts 3,407 articles. The build kept 3,406 because one page had no
text after cleanup.

Depth 1 has 28 categories and depth 2 has 272, about ten times more. Each category
costs at least one request. Category trees also drift off topic as they go
deeper (acquisition-options.md shows PetScan returning "Gnutella" at depth 2
of "Hashing"). So depth, not the rate limit, is what bounds a topic.

## What it takes to reach 100 MB and 1 GiB per topic

Estimates, extrapolated from the two samples above (7.9 and 20.0 requests per
MB of output):

| Target | Requests | Time at 10/min | Time at 200/min |
| --- | --- | --- | --- |
| 25 MiB | 210 - 520 | 21 - 52 min | 1 - 3 min |
| 100 MB | 790 - 2,000 | 1.3 - 3.3 h | 4 - 10 min |
| 1 GiB | 8,500 - 21,500 | 14 - 36 h | 0.7 - 1.8 h |

200 per minute needs a User-Agent with real contact details (an instructor
address or course URL). Rate is not the only limit:

- Neither topic reached even 25 MiB inside the depth limits we set.
  Machine learning had only 14.6 MB within 4 levels, and its deepest levels
  added few articles (78 at depth 3, 46 at depth 4). We did not check
  below depth 4.
- A 1 GiB topic at these article sizes is 150,000 - 200,000 articles.
- One snapshot of the cleaned text of current English articles is about
  20.3 GB in 6.4 million articles (see the table below).

## Which Wikipedia size is which

"The size of Wikipedia" depends on three choices: current articles or every
past edit, cleaned text or raw XML, and compressed or not. These numbers are
for English Wikipedia and measure different things.

| What is counted | Size | Source |
| --- | --- | --- |
| Current articles, cleaned text, uncompressed | 20.3 GB | Hugging Face `wikimedia/wikipedia` 20231101.en, `num_bytes_memory` 20,254,034,191, read 2026-12-02 |
| Current pages, raw XML, bzip2 compressed | 24.96 GiB | The September 2026 `pages-articles-multistream` dump that Week 5 downloaded, 71 files |
| Every past edit, raw XML, uncompressed | about 31 TB | [Wikimedia, June 2025](https://meta.wikimedia.org/wiki/Data_dumps/Dumps_sizes_and_growth), read 2026-12-09 |

Our datasets hold cleaned text of current articles, so the first row is the
one to compare them with.

## Is about 100 one-GiB student datasets realistic?

Not shown, and not ruled out. We did not build a 1 GiB topic. 100 GiB is
about five times the 20.3 GB of cleaned current text, so 100 topics of 1 GiB
each would have to share articles. One 1 GiB topic is about 5% of that text,
which means a very broad seed (for example all of science) walked deep enough
that it drifts.

What the measurements support:

- Per-student datasets of roughly 1.5 - 20 MB on distinct, focused topics.
  Both samples landed at 14.6 and 18.5 MB within the depth limits we set. Whether every
  article is on topic was not checked.
- Larger sets by giving several students the same broad topic, or by
  building one large shared dataset from the XML dump and the
  `categorylinks` tables (see acquisition-options.md) instead of the API.

These are recommendations from the measurements above, for the joint pilot
decision in #30.
