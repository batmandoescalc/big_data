# Week 10: Wikipedia topics and article similarity

Can we rebuild a topic dataset and get the same candidate pairs locally and
on Hadoop? **Yes for volcanoes.** Both runs found the same 365 MinHash/LSH
candidates. Checking the 3,406 articles with exact Jaccard similarity showed
why a candidate still needs verification.

## Start offline

From the repository root on Linux or WSL, use Python 3.9+ and Bash.

```bash
python3 -m unittest discover -b -s week-10/tests
wc -l week-10/tests/fixtures/volcanoes-pairs.tsv
```

The tests use a [tiny simulated Wikipedia](tests/fixtures/tiny_wiki.json)
to exercise selection and byte-for-byte rebuilds. They also check the saved
manifests and run the article mapper and Week 4 reducer locally. The second
command counts 365 saved candidate pairs. Neither command needs the articles,
a network connection or Hadoop.

**Try it.** At a Jaccard threshold of 0.5, 198 candidates were true matches.
There were 213 true matches among all 5,798,715 possible pairs. How many
false positives and missed matches were there? Which denominator gives
precision and which gives recall?

**Check your reasoning.** The candidate list contains 167 false positives
and misses 15 matches. Precision is 198/365 (54.2%) and recall is 198/213
(93.0%). The [threshold table](docs/cluster-pilot.md#how-accurate-are-the-365-pairs)
shows how the result changes. Try implementing exact Jaccard in the
[Week 11 notebook](../week-11/README.md). It uses two-word shingles on a
small sample. This pilot uses three-word shingles, 25 bands of four rows
and seed 4099 on the full volcanoes dataset.

## What the instructor can distribute

Start with the [instructor guide](../docs/instructor/README.md) to collect a category, stage the files in HDFS and check student access.

| Pinned dataset | Articles | Uncompressed JSONL bytes |
| --- | ---: | ---: |
| [Volcanoes](manifests/enwiki-volcanoes-051d668567be.json) | 3,406 | 18,509,080 |
| [Machine learning](manifests/enwiki-machine-learning-f3d1fd600c62.json) | 2,059 | 14,572,245 |
| [Chess openings](manifests/enwiki-chess-openings-9f1e378bd7db.json) | 183 | 1,481,971 |

The [builder](scripts/wiki_topic_dataset.py) walks a category tree by depth,
then page ID. It stops before a complete record would exceed the byte limit.
Neither of the two larger topics reached its 25 MiB ceiling. Topic relevance
has not been checked by hand. These runs establish neither a 1 GiB topic
nor classroom concurrency.

Each UTF-8 line of `articles.jsonl` has six fields. The page and revision
IDs (`article_id`, `revision_id`) identify the source. Keep `title` and
`source_url` together for CC BY-SA attribution. The assigned label is
`topic` and the normalized article content is `text`. The companion
`manifest.json` records the selection rules, revision list, count, bytes
and SHA-256. The dataset ID ends with the first 12 hex digits of the hash.

## Optional instructor runs

- **Shared input.** Verify the shared version and send its [settings and fingerprint](../docs/instructor/02-verify.md).
  The [Week 11 access guide](../week-11/README.md) reads the two published
  files under `/datasets/wikipedia-topics/<dataset-id>/` over SSH.
- **Local recovery.** [Recover the three collections](#recover-the-three-collections)
  on your laptop. This leaves the shared library unchanged.
- **Hadoop extension.** The [cluster pilot](docs/cluster-pilot.md) runs
  reference code with private HDFS input and fresh job outputs. Only
  volcanoes went through the full comparison. For graded work, assign
  separate questions or inputs since the implementations and answers are public.

### Recover the three collections

Download the [spare copy (8.7 MB)](https://github.com/batmandoescalc/big_data/releases/download/week-10-collections-v1/week-10-collections.tar.xz).
From the repository root on Linux or WSL, set `archive` to the downloaded file.
On WSL, a Windows browser usually saves it in `/mnt/c/Users/YOUR_NAME/Downloads/`.
These commands check its SHA-256 and extract only into a new folder.

```bash
archive="$HOME/Downloads/week-10-collections.tar.xz"
printf '%s  %s\n' 'f09e5db31db136003c90c988c50515dfe77367ef30fc074f4a5eac5ac1b17980' "$archive" | sha256sum -c - &&
  mkdir -p data/week-10 &&
  mkdir data/week-10/restored &&
  tar -xJf "$archive" -C data/week-10/restored
```

Look for `OK` and three `enwiki-…` folders in `data/week-10/restored/`.
Each contains `articles.jsonl` and `manifest.json`. Keep the article titles
and revision links for credit under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

- **`No such file` for the archive?** Check the path in `archive` first.
- **`File exists` for `restored`?** Keep that folder. To check a collection,
  run `python3 week-11/scripts/class_topic.py review` followed by its folder path.
  For a fresh copy, change `restored` to `spare` in both lines above and
  use that folder for the accuracy check below.

**If the download fails or the checksum differs**, leave the archive unopened.
Rebuild from Wikipedia with Bash, Python 3.9+ and internet access.

```bash
bash week-10/scripts/restore-datasets.sh
```

During a long rebuild, `Read 50 of 183 revisions` shows progress. Look for
`"match": true` or `already restored` for each dataset. A repeat skips a copy
only when both the article file and the saved manifest match.

**If a collection fails**, the script still tries the others. It lists
the failures after `NOT RESTORED` and exits with status 1.

- After a network error, rerun the same command. Keep the completed folders.
- If an existing copy is incomplete or different, keep it for inspection.
  To rebuild in a fresh folder, run
  `bash week-10/scripts/restore-datasets.sh week-10/manifests data/week-10/retry`.
- If a saved Wikipedia reply is damaged or says a revision is missing, run
  `bash week-10/scripts/restore-datasets.sh --cache ''` to check Wikipedia
  directly. This still skips completed collections.
- If a revision is still unavailable, recover `articles.jsonl` and
  `manifest.json` together from a backup. A new category crawl can give
  different articles. For new topics, arrange separate backup storage
  outside the VMs with the administrator.

### Check the volcanoes result

Once the files are available, run the local accuracy check.

```bash
python3 week-10/scripts/pair_accuracy.py \
  data/week-10/restored/enwiki-volcanoes-051d668567be/articles.jsonl \
  week-10/tests/fixtures/volcanoes-pairs.tsv
```

For new topics, see [build commands and size estimates](docs/sample-results.md),
[recovery evidence](docs/question-1-answer.md), [source options](docs/acquisition-options.md)
and the [connector comparison](docs/connector-check.md).
