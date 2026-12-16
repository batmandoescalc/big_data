# Find the code and results for each week

[Course home](../README.md) · [Research wiki](https://github.com/batmandoescalc/big_data/wiki) · [Glossary](GLOSSARY.md)

Pick a week to see its commands, results and limits. Jump to [source files](#key-functions-and-scripts) or [findings](#key-results).

For the classroom exercise, [prepare a collection](instructor/README.md) or [start the student notebook](student/README.md).

## Study outline

| Week | Topic | Main question |
| --- | --- | --- |
| [1](../week-01/README.md) | Distributed storage and MapReduce | Why split storage and computation across machines? |
| [2](../week-02/README.md) | Hadoop and word count | Can the four-node cluster store data and run a verified distributed job? |
| [3](../week-03/README.md) | Relational operations | Can Hadoop reproduce SQL joins, grouping, and aggregation exactly? |
| [4](../week-04/README.md) | Similar-item search | Can minhash and LSH find replayed transcript passages without comparing every pair? |
| [5](../week-05/README.md) | Scaling and join design | When does Hadoop's fixed overhead become small relative to useful work? |
| [6](../week-06/README.md) | Midsemester checkpoint | Can a new reader find, run, and understand the accumulated work? |
| [7](../week-07/README.md) | Mining data streams | Can a small fixed-size summary answer questions about a stream too large to keep? |
| [8](../week-08/README.md) | Wikipedia pageviews | How much traffic can a distinct-count sketch save, and what error does it introduce? |
| [9](../week-09/README.md) | Memory capacity and shared jobs | How much state fits in memory, and what gives way first when two users submit many jobs at once? |
| [10](../week-10/README.md) | Topic datasets | Can we rebuild articles from a manifest and recover the same candidate pairs? |
| [11](../week-11/README.md) | Student exercise | How do we check a download and compare articles on a laptop? |

## Architecture and data flow

Hadoop has two jobs here. **HDFS** stores copies of file blocks on three
workers. **YARN** decides where to run each task. The controller keeps the
file index (NameNode) and allocates resources (ResourceManager). Each
worker stores blocks (DataNode) and runs tasks (NodeManager).

The classroom exercise runs on a laptop. Follow one article through it.

1. [The topic builder](../week-10/scripts/wiki_topic_dataset.py) records articles and the revisions used to obtain them. A manifest describes the files.
2. [The instructor command](../week-11/scripts/class_topic.py) checks the collection. On confirmation it stages both files and calls the [publisher](../week-10/scripts/hadoop/publish-to-shelf.sh). The students receive a path and fingerprint for that version.
3. [The loader](../week-11/scripts/notebook_support.py) checks the expected digest, bytes and record count. The offline exercise uses [four synthetic articles](../week-11/tests/fixtures/toy/articles.jsonl) in the same format.
4. [The student notebook](../week-11/notebooks/student.ipynb) turns each article into a set of adjacent word pairs and compares sets locally. The shared dataset option changes where the input comes from. The analysis stays on the laptop.

In the distributed experiments, we prepared one input, computed an independent
local answer and ran Hadoop on the same data. We compared the sorted outputs
before interpreting the timings. [Week 3](../week-03/README.md) shows how a
missing row exposed a mistake in a reducer.

## Key functions and scripts

| Area | Entry point | Responsibility |
| --- | --- | --- |
| Local checks | [run-tests.sh](../scripts/run-tests.sh) | Runs every week's unit tests and syntax-checks tracked shell scripts, then prints a plain-English GREEN/RED report ([check_report.py](../scripts/check_report.py)); also run by GitHub Actions on pushes and pull requests. |
| Cluster inspection | [preflight.sh](../scripts/preflight.sh) | Read-only inspection of OS, disks, Hadoop footprint, security services, DNS, and ports before installation work. |
| Cluster provisioning | [hadoop-poc-rhel9.sh](../week-02/hadoop-poc-rhel9.sh) | Guarded fresh-node Hadoop installation; not an upgrade or recovery script. |
| Cluster verification | [verify-cluster.sh](../week-02/scripts/verify-cluster.sh) | Checks three HDFS/YARN workers, replication, readback, and a MapReduce acceptance job. |
| Apollo acquisition | [fetch_apollo11.py](../week-02/scripts/fetch_apollo11.py) | Downloads pinned transcripts and produces a manifest without committing the dataset. |
| Word count | [mapper.py](../week-02/scripts/wordcount/mapper.py) and [reducer.py](../week-02/scripts/wordcount/reducer.py) | Tokenizes text, emits `(word, 1)`, then sums each grouped word. |
| Relational preparation | [prepare_relations.py](../week-03/scripts/prepare_relations.py) | Converts transcript headers and multiline speech into utterance and speaker relations. |
| SQL reference | [sqlite_baseline.py](../week-03/scripts/sqlite_baseline.py) | Loads the relations and performs the reference join and category aggregation. |
| Reduce-side join | [join_mapper.py](../week-03/scripts/mapreduce/join_mapper.py) and [join_reducer.py](../week-03/scripts/mapreduce/join_reducer.py) | Tags both relations by speaker key; the reducer buffers values because Hadoop does not guarantee value order. |
| Result verification | [verify_results.py](../week-03/scripts/verify_results.py) | Canonicalizes outputs and requires exact SQLite/Hadoop equality. |
| Shingling/minhash | [shingle.py](../week-04/scripts/shingle.py) and [minhash.py](../week-04/scripts/minhash.py) | Represents windows as shingle sets and estimates Jaccard similarity with signatures. |
| LSH | [lsh.py](../week-04/scripts/lsh.py) | Uses signature banding to generate a small candidate-pair set. |
| Hadoop LSH | [run-hadoop.sh](../week-04/scripts/hadoop/run-hadoop.sh) | Runs distributed banding and pair deduplication with immutable output paths. |
| Shared timer | [run_timed.py](../common/benchmark/run_timed.py) | Runs a command with a monotonic clock and writes versioned JSON metadata, IDs, counters, and status. |
| Map-side join | [map_join_aggregate.py](../week-05/scripts/mapreduce/map_join_aggregate.py) | Loads a tiny dimension table in each mapper, joins immediately, and fails on unknown keys. |
| Wikipedia preparation | [prepare_wikipedia.py](../week-05/scripts/prepare_wikipedia.py) | Streams compressed XML into nested, complete-record TSV samples while preserving Unicode. |
| Benchmark matrix | [run-benchmark-matrix.sh](../week-05/scripts/run-benchmark-matrix.sh) | Runs repeated SQLite/Hadoop measurements and exact comparisons at increasing sizes. |
| Runtime summary | [summarize_runs.py](../week-05/scripts/summarize_runs.py) | Summarizes successful JSON records, retaining first runs and reporting medians. |
| Streaming sketches | [streaming.py](../week-07/scripts/streaming.py) | Bloom filter, Flajolet-Martin, AMS, and DGIM, each processing one event at a time and checked against an exact answer. |
| Hadoop Flajolet-Martin | [fm_mapper.py](../week-07/scripts/hadoop/fm_mapper.py) and [fm_reducer.py](../week-07/scripts/hadoop/fm_reducer.py) | Mappers build per-partition registers; the reducer merges them with `max`. |
| Real traffic | [run_pageviews.py](../week-08/scripts/run_pageviews.py) | Feeds hourly pageviews into streaming summaries and reference counters. |
| Capped memory study | [run_memory_study.py](../week-09/scripts/run_memory_study.py) and [memory_probe.py](../week-09/scripts/memory_probe.py) | Runs one memory-capped process at a time on a worker and records where an exact set is killed and an FM sketch is not. |
| Job burst launcher | [hadoop_burst.py](../week-09/scripts/hadoop_burst.py) | Starts N identical Hadoop Streaming jobs at an agreed time over one SSH connection, watches cluster health, checks each output, and on abort stops its job clients and cancels its own applications. |
| Dataset recovery | [restore-datasets.sh](../week-10/scripts/restore-datasets.sh) | Rebuilds article files from saved manifests. |
| Notebook checks | [check_notebooks.py](../week-11/scripts/check_notebooks.py) | Runs the blank starter, key and completed exercise in fresh kernels. |

## Key results

| Capability | Evidence and takeaway |
| --- | --- |
| Four-node Hadoop cluster | One controller and three workers passed HDFS, YARN, replication, readback, and MapReduce acceptance checks. |
| Distributed word count | Hadoop counted 355,040 Apollo word occurrences and 8,184 distinct words; every count matched an independent local scan. |
| SQL-equivalent operations | SQLite and Hadoop produced the same 8,420 joined utterances and four category aggregates. Mission control used fewer utterances but more words than the crew, consistent with longer instructions and explanations. |
| Similar-item search | Word 3-shingles with 25 bands of four rows recovered 93% of true cross-file pairs before exact checking. Hadoop produced 8,842 deduplicated candidates identical to the local implementation. |
| Buffer-free join | The Week 5 one-job replicated join reproduced all Apollo category totals and reduced observed Hadoop time from about 95 seconds to about 47 seconds. |
| Local timing exercise | [Three paired comparisons](../week-05/results/local-fixture.json) on 20,000 synthetic rows matched. The median SQLite load and index took 0.056 s, compared with 0.0073 s for the query. |
| Scaling curve | Across authentic Wikipedia samples, every SQLite/Hadoop aggregate matched. SQLite included loading. Hadoop excluded HDFS staging. These measurements cannot establish a crossover. |
| Spark estimate | Spark would likely reduce repeated multi-stage overhead, but a cold Spark/YARN job would still have startup cost and is unlikely to beat SQLite on tiny input. |
| Streaming sketches | In one seeded run on a 10,000-event stream with 1,000 users, Flajolet-Martin estimated 1,015.6 distinct users (1.56% error) in 128 bytes and AMS estimated the second moment within 0.22% in 1,024 bytes. Across [20 other FM trials](../week-07/scripts/fm_bias.py), mean signed error was −5.33%. |
| Pageviews | On one day, the Hadoop sketch shuffled 0.95 MB versus 2.71 GB for exact counting. The estimate was 3.26% high. |
| Memory capacity | Under 128, 256, and 512 MiB caps an exact set was killed at about 1.1, 2.4, and 4.8 million keys. A 16-register FM sketch finished one million keys at about 15 MiB. |
| Shared job bursts | Two accounts ran 1, 2, and 4 jobs each and every output matched. At 10 each the SSH connection limit stopped every job. At 15 each controller memory pressure stopped the round: 16 completed, 14 cancelled. |
| Topic pilot | The volcanoes rebuild matched byte for byte. The 365 local and Hadoop candidates agreed. At the studied threshold precision was 54% and recall was 93%. |
| Notebook | A second student account verified 183 chess articles. The exercise compares at most 30 articles locally. |

## Where to go next

- [Design decisions](adr/) explain choices that span several weeks.
- [Contributing](../CONTRIBUTING.md) covers local tests and cluster safety.
- [Original cluster setup](../week-02/docs/cluster-setup.md) records the installation. Never rerun the fresh-node installer on an existing VM.
