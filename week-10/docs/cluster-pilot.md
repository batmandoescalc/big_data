# Cluster pilot: one dataset from manifest to Hadoop

One student, one dataset (volcanoes, 3,406 articles), one job at a time, typed by
hand on the Hadoop controller. The step names in brackets are from the student
workflow in pull request #31. In the real assignment students write the
shingling, MinHash and LSH functions; this pilot uses the Week 4 ones.

Everything is written under `~/week10` on the controller and `week-10/` in the
student's own HDFS home. Nothing is overwritten or deleted.

## Check the cluster [#31 step 1]

From a checkout on the laptop. This also puts the scripts in `~/week10`.

```bash
bash <(git show origin/max/week-10-cluster-pilot:week-10/scripts/hadoop/run-pilot.sh) 2
```

Then log in to the controller and run `cd ~/week10`.

## Rebuild the dataset [#31 step 2]

```bash
grep -E '"(article_count|articles_sha256)"' week-10/manifests/enwiki-volcanoes-051d668567be.json
mkdir my-dataset
cp week-10/manifests/enwiki-volcanoes-051d668567be.json my-dataset/
bash week-10/scripts/restore-datasets.sh my-dataset my-data
sha256sum my-data/enwiki-volcanoes-051d668567be/articles.jsonl
```

The rebuild takes about 7 minutes. If the connection drops, run it again.

## Copy it to HDFS

```bash
hdfs dfs -mkdir -p week-10/volcanoes
hdfs dfs -put my-data/enwiki-volcanoes-051d668567be/* week-10/volcanoes/
hdfs dfs -cat week-10/volcanoes/articles.jsonl | sha256sum
```

## Run the jobs [#31 step 6]

Check that nothing else is running with `yarn application -list`. Then count the
articles:

```bash
hadoop jar $HADOOP_HOME/share/hadoop/tools/lib/hadoop-streaming-*.jar \
  -D yarn.app.mapreduce.am.staging-dir=/user/$USER/.staging \
  -D mapreduce.job.reduces=1 \
  -input week-10/volcanoes/articles.jsonl \
  -output week-10/line-count \
  -mapper cat -reducer 'wc -l'
hdfs dfs -cat week-10/line-count/part-*
```

Find near-duplicate articles with 3-word shingles, 25 bands of 4 rows, and seed
4099:

```bash
hadoop jar $HADOOP_HOME/share/hadoop/tools/lib/hadoop-streaming-*.jar \
  -D yarn.app.mapreduce.am.staging-dir=/user/$USER/.staging \
  -D mapreduce.job.reduces=3 \
  -files week-10/scripts/hadoop/article_mapper.py,week-04/scripts/shingle.py,week-04/scripts/minhash.py,week-04/scripts/lsh.py,week-04/scripts/hadoop/lsh_reducer.py \
  -cmdenv PYTHONPATH=. \
  -input week-10/volcanoes/articles.jsonl \
  -output week-10/pairs \
  -mapper 'python3 article_mapper.py 3 25 4 4099' \
  -reducer 'python3 lsh_reducer.py'
```

A failed job leaves its output folder behind. Retry with a new name, such as
`week-10/pairs-2`.

## Compare with the laptop [#31 steps 7 and 9]

```bash
hdfs dfs -cat week-10/pairs/part-* | LC_ALL=C sort -u > my-pairs.tsv
cmp my-pairs.tsv week-10/tests/fixtures/volcanoes-pairs.tsv && echo SAME PAIRS
yarn application -list
```

## Grade a step

Run the same laptop command as above with `3`, `4`, `5` or `6` in place of `2`.
It reads the result, prints PASS or FAIL, and saves the log on the laptop.

## Results

| Step | Where it was measured | Result |
| --- | --- | --- |
| Preflight | Cluster controller, 2026-12-03 | 4 of 4 checks pass; trial SHA-256 `053c9da5a2ab` |
| Cluster check | Cluster, 2026-12-03 | Pass: 3 workers, 0 applications, 2.90 TB free, 0 missing, 0 corrupt, 80 under-replicated (same as #31 on Nov 30). `fsck` healthy on 2 folders; `/tmp` and `/user` hold private folders a student cannot read |
| Rebuild | Not run on the cluster yet | |
| HDFS copy | Not run on the cluster yet | |
| Line count | Not run on the cluster yet | Laptop: 3,406 |
| MinHash/LSH pairs | Not run on the cluster yet | Laptop: 365 |
