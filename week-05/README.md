# Week 5: Scaling, Join Design, and Runtime Investigation

## What was measured

Week 5 turns the small Week 3 correctness experiment into a scaling study. It
asks why SQLite completed the Apollo query in a fraction of a second while the
original two-job Hadoop pipeline took about 95 seconds, whether that gap changes
as input grows, and whether Spark is likely to help.

The historical report describes 12 exact Wikipedia comparisons (24 outputs).
[Noah recovered the 24 original timing records](https://github.com/batmandoescalc/big_data/issues/36)
and checked all eight medians. Those private files, source and sample
manifests, and cluster logs are absent from this checkout. The tables below preserve those observations. They cannot
establish a query speed ratio because SQLite loaded the data inside its timer
while Hadoop read pre-staged inputs. The largest sample was 2 GiB, short of
[issue #6](https://github.com/batmandoescalc/big_data/issues/6)'s goal of
“a few hundred GB.”

## Reproduce a local comparison

From the repository root, choose a new output filename and run

```bash
python3 week-05/scripts/measure_fixture.py local-fixture-replay.json
```

[Saved measurements](results/local-fixture.json) cover three pairs on the
same 20,000 synthetic rows (2,718,941 fact bytes, two categories, quoted
Unicode text). Each timer starts before launching Python and ends after
writing the aggregate. All three result hashes matched. The tests regenerate
the inputs and check the saved and replayed hashes against known totals.

| Local operation | Median seconds |
| --- | ---: |
| SQLite full command | 0.093089 |
| SQLite database creation, load, index and commit | 0.055992 |
| SQLite SELECT through fetching all rows | 0.007291 |
| Local mapper, in-memory sort and reducer command | 0.110919 |

The two SQLite phases sit inside the full command, which also includes
startup and file output. Local streaming runs Python subprocesses without
HDFS, YARN or distributed shuffle. This fixture checks the timing boundaries
and output equality. It cannot reproduce the cluster measurements.

## What changed from Week 3

### Why the first reducer needed a buffer

MMDS Section 2.3.7 describes a reduce-side natural join: both relations are
keyed by their shared attribute, and a reducer receives all records for one
key. Hadoop sorts **keys**, but it does not promise that the dimension record
will arrive before the fact records within that key group.

The first Week 3 reducer processed utterances before it had seen their speaker
metadata, so it emitted only 4,705 joined rows. The corrected reducer buffered
the utterances until it found the metadata. That correction was logically
successful: it produced all 8,420 matched rows, and both joined rows and final
aggregates matched SQLite exactly.

The remaining design problem is scale. If millions of fact rows share one
popular key, buffering the whole key group can exhaust one reducer's memory.
This is consistent with the reducer-size and communication-cost concerns in
MMDS Section 2.6.

### New map-side replicated join

The Week 5 pipeline uses the pattern appropriate for a tiny dimension table:

1. Hadoop's distributed cache places the dimension TSV beside every mapper.
2. Each mapper loads that small lookup table into memory once.
3. Each fact row is joined immediately, then emitted as category plus numeric
   measures.
4. A combiner and reducer sum page/utterance count, words, and text bytes.

This removes the unbounded fact-row buffer, the separate join reducer, and the
intermediate HDFS dataset. It is not a universal replacement: a large-to-large
join still needs partitioning or a reduce-side strategy because a large
dimension cannot safely be copied into every mapper.

Unknown dimension keys fail the mapper instead of disappearing silently.
During Apollo adaptation, the previously documented 10 unmatched input rows
are counted and reported before the strict join input is written.

## Historical Apollo validation

The authentic Week 3 relations were converted to the generic Week 5 schema.
The adapter reported 8,430 source utterances, 8,420 matched records, and 10
unmatched records using `CDF`, `CMP/LMP`, `PRESIDENT`, or `SWIM`.

The local map-side pipeline processed the 8,420 matched records in 0.243
seconds. This is a development-machine validation time, not a Hadoop result.
The live cluster then executed the one-job design through YARN. Its output
matched SQLite byte-for-byte after canonical sorting:

| Category | Records | Words | Text bytes |
| --- | ---: | ---: | ---: |
| crew | 4,490 | 53,303 | 296,357 |
| mission-control | 3,884 | 61,246 | 352,411 |
| recovery | 11 | 66 | 424 |
| remote-site | 35 | 233 | 1,350 |

This reproduces the four Week 3 count/word totals while removing the reducer
buffer and one distributed job.

| Apollo operation | Wall-clock time |
| --- | ---: |
| SQLite generic load, index and query | 0.105507 seconds |
| One-job Hadoop command on staged input | 46.585714 seconds |
| Historical two-job Week 3 Hadoop pipeline | 95.340955 seconds |

The new live job used two mappers, one reducer, and a combiner. Its 8,420 map
outputs were combined into only seven reducer input records across four groups.
The observed wall time is about 51% lower than the earlier two-job run, which
is consistent with removing a YARN submission and intermediate HDFS I/O.
Because these runs occurred at different times, the difference is useful
evidence for the redesign but not a controlled universal speedup claim.

## Wikipedia data and provenance

The source is the completed English Wikipedia `pages-articles-multistream`
split dump dated September 1, 2026. The machine-readable source is:

`https://dumps.wikimedia.org/enwiki/20260901/dumpstatus.json`

It identifies 71 split article archives totaling 26,797,538,304 compressed
bytes (24.96 GiB), with source URLs and SHA-1 values. The downloader verifies
size and SHA-1 before accepting each file. The preparation program also
records a local SHA-256 for every source part used.

The experiment initially captured the in-progress October 1 dump, but
Wikimedia reset that run on October 6: its status returned to `waiting` and its
temporary article objects returned HTTP 404. Rather than mix snapshots or use
unverifiable files, the run moved to the latest directory explicitly marked
`Dump complete`, September 1. A new capture pins the selection for future use. The historical
selection cannot be verified against the status URL alone.

The parser reads bzip2 streams directly instead of materializing a giant XML
file. It creates two generic relations:

| Relation | Columns |
| --- | --- |
| `pages.tsv` | record ID, namespace ID, word count, UTF-8 text bytes, text |
| `namespaces.tsv` | namespace ID, namespace name |

Tabs and line breaks are normalized, Unicode is preserved, malformed XML stops
the run, and incomplete page records are counted. Each larger sample begins
with every complete record in each smaller sample; records are never repeated
to manufacture scale.

Reported samples:

| Target | Actual input bytes | Input rows | SQLite runs | Hadoop runs | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| 2 MiB | 2,107,798 | 95 | 3 | 3 | 3/3 exact matches |
| 128 MiB | 134,224,341 | 3,235 | 3 | 3 | 3/3 exact matches |
| 1 GiB | 1,073,788,188 | 27,016 | 3 | 3 | 3/3 exact matches |
| 2 GiB | 2,147,506,425 | 73,557 | 3 | 3 | 3/3 exact matches |

The historical table excludes source download and preparation. No elapsed
records for those steps were recovered.

## Identical query in both engines

SQLite and Hadoop both perform an equality join from each fact's namespace ID
to the namespace table, group by namespace name, and compute:

- page count;
- total word count;
- total UTF-8 text bytes.

SQLite uses Python's built-in `sqlite3`. Hadoop Streaming uses the replicated
map-side join plus one aggregation job. Outputs are normalized and must match
exactly for every size where both engines run.

## Timing method

[`common/benchmark/run_timed.py`](../common/benchmark/run_timed.py) is the one
versioned timing recorder used by the Week 3 launcher, the Week 4 launcher, and
the Week 5 benchmark commands. It uses Python's monotonic performance clock and writes
JSON containing engine, dataset ID, input rows/bytes, UTC start, elapsed time,
exit status, output rows, application/job IDs, and selected Hadoop counters.

The first run is retained explicitly because it includes cold-start effects.
Three attempts are made per engine/size, and
[`summarize_runs.py`](scripts/summarize_runs.py) reports the median of successful
runs. Operating-system caches are not cleared. The comparison therefore shows
observed first/repeated behavior, not an artificial cold-cache laboratory test.

The original approximately 95-second Week 3 Hadoop result is explained by two
YARN submissions, container/JVM/Python startup, two shuffle/sort phases, an
intermediate HDFS write/read, and only one reducer per job. About 1 MB of relational input from the 837,054-byte air-to-ground transcript
contains too little work to amortize those fixed costs. The Week 5 curve is
designed to separate that startup floor from throughput at larger sizes.

### Historical command times

All values are seconds. SQLite includes TSV parsing, insertion, indexing,
query execution and output. Hadoop includes job submission, startup, the
join and aggregation, and HDFS output. Its input upload falls outside the
timer. Both exclude download, checksum verification and XML normalization.
The ratios compare those different command scopes.

| Target | SQLite first | SQLite median | Hadoop first | Hadoop median | Hadoop / SQLite median |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2 MiB | 0.109 | 0.109 | 47.535 | 45.846 | 419.7x |
| 128 MiB | 3.192 | 3.335 | 58.052 | 48.885 | 14.7x |
| 1 GiB | 23.747 | 24.368 | 54.312 | 47.122 | 1.93x |
| 2 GiB | 56.385 | 56.298 | 54.142 | 61.219 | 1.09x |

The 2 GiB command medians differ by about 9%. The historical records
cannot separate SQLite ingestion from query execution or recover Hadoop
staging costs. Neither query-only nor end-to-end crossover can be inferred.

For scale context, the 1 GiB Hadoop attempt read 1,074,219,660 HDFS bytes,
launched eight map tasks and one reducer, processed 27,017 input records
(including the header), and emitted five namespace groups. The map-side join
and combiner reduced the amount of reducer work substantially, but YARN
scheduling and process startup still remain visible in the runtime.

## Cluster safety and reproduction

The benchmark does not provision machines or change Hadoop configuration.
Sample preparation records SHA-256 hashes of both TSV files. The matrix
verifies both hashes before staging. For an older manifest without hashes,
preserve the original and prepare a new sample in a fresh directory.

Before staging data, [`preflight-cluster.sh`](scripts/preflight-cluster.sh)
requires three live HDFS workers, three live YARN workers, a healthy filesystem,
replication factor two, and 25% capacity headroom above two replicas of the
planned logical input. The matrix totals both TSVs across all samples,
checks manifest sizes and row counts, and requires four times that total
free on the runtime filesystem for three SQLite databases plus margin.

Once connected to the approved network, download and normalize on the mounted
data drive rather than the small root filesystem:

```bash
timer=common/benchmark/run_timed.py
python3 "$timer" --engine python --dataset-id enwiki-20260901 \
  --label download --manifest /data/week-05/download.json -- \
  python3 week-05/scripts/fetch_wikipedia.py \
  --status-url https://dumps.wikimedia.org/enwiki/20260901/dumpstatus.json \
  --output-dir /data/week-05/wikipedia-source \
  --max-compressed 30GiB

python3 "$timer" --engine python --dataset-id enwiki-20260901 \
  --label normalize --manifest /data/week-05/normalize.json -- \
  python3 week-05/scripts/prepare_wikipedia.py \
  --source-manifest /data/week-05/wikipedia-source/source-manifest.json \
  --output-root /data/week-05/samples \
  --snapshot 20260901 \
  --target 2MiB --target 128MiB --target 1GiB --target 2GiB
```

Use fresh paths for each capture. Resume downloads with `--source-manifest`
pointing at the full manifest in the output directory. Sharded downloads
write distinct manifests. Prepare from the full selection with all parts
present so every checksum can be checked.

Use a fresh run ID for both HDFS roots and the local runtime directory:

```bash
bash week-05/scripts/run-benchmark-matrix.sh \
  /data/week-05/samples \
  /datasets/wikipedia/20260901/week05-UNIQUE-RUN-ID \
  /results/wikipedia/week05-UNIQUE-RUN-ID \
  /data/week-05/runtime/UNIQUE-RUN-ID
```

Each sample gets one timed HDFS upload (`stage.json`) and three paired
attempts. Each attempt writes `sqlite.json` for the complete command,
`phases.json` for SQLite load/index and SELECT, and a nested `hadoop.json`
for the staged job. The runner verifies each pair and writes first and
median command times to `runtime-summary.csv`. For a single fresh Hadoop
run, add the upload to the first job. Repeated jobs reuse that upload.

The team reduced its internal target from 100 to 20 to 2 GiB, citing
single-core XML normalization. No original normalization timing survives
here. The reported matrix covers a 1,024-fold range.

## Spark estimate

Spark is not installed this week. It would probably reduce the current
two-job Hadoop time for a multi-stage pipeline because executors can be reused,
the tiny namespace table can be broadcast, and an intermediate result need not
be written to HDFS. The new one-job Hadoop design already removes much of that
avoidable work, so Spark's advantage must be measured rather than assumed.

A cold Spark-on-YARN job still starts a driver and executors and is unlikely to
beat SQLite on 2 MiB. A later experiment should use Spark 3.5.7, which can run
on the existing YARN/Java 11 environment and distribute a cached Spark archive
from HDFS. Another VM is not required.

- [Wikimedia dump index](https://dumps.wikimedia.org/enwiki/latest/)
- [Wikimedia dump size guidance](https://meta.wikimedia.org/wiki/Data_dumps/Dumps_sizes_and_growth)
- [Spark 3.5.7 on YARN](https://spark.apache.org/docs/3.5.7/running-on-yarn.html)

## Tests

Week 5 tests cover XML/bzip2 streaming, Unicode, malformed records, immutable
outputs, deterministic nested samples, dump-part selection, Apollo adaptation,
strict unknown-key behavior, aggregation, SQL/streaming equality, successful
and failed timer records, and Hadoop-counter parsing.

```bash
python3 -m unittest discover -s week-05/tests -v
```

The offline suite also exercises failed first attempts, median calculation,
preflight with local stubs, literal quotes, empty inputs and fixture replay.

Generated dumps, TSVs, SQLite databases, private timing logs, private access details,
and cluster identifiers remain ignored by Git.
