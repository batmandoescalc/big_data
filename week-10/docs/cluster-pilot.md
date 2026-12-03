# Cluster pilot: one dataset from manifest to Hadoop

One student, one dataset (volcanoes, 3,406 articles), one job at a time, on the
Hadoop controller. In the real assignment students write the shingling, MinHash
and LSH functions; this pilot uses the Week 4 ones.

## Run it

From a checkout on the laptop, check the cluster. This also puts the scripts in
`~/week10` on the controller.

```bash
bash week-10/scripts/hadoop/run-pilot.sh 2
```

Then log in to the controller and run the pilot:

```bash
cd ~/week10
python3 week-10/scripts/hadoop/assignment.py
```

| Step | What it does | Passes when |
| --- | --- | --- |
| 1 | Checks that no other job is running | None is |
| 2 | Rebuilds the dataset from its manifest, about 7 minutes | SHA-256 equals the manifest's |
| 3 | Copies it to your own HDFS home | The copy read back is identical |
| 4 | Counts the articles with Hadoop | 3,406 |
| 5 | Finds near-duplicate articles with MinHash and LSH | The same 365 pairs as the laptop |

It prints each command before running it and stops at the first failure. Run it
again to continue. It never overwrites or deletes anything.

## Grade it

`run-pilot.sh` with `3`, `4`, `5` or `6` checks a step's result from the laptop,
read only, and saves the log there.

## Results

| Step | Where it was measured | Result |
| --- | --- | --- |
| Preflight | Cluster controller, 2026-12-03 | 4 of 4 checks pass; trial SHA-256 `053c9da5a2ab` |
| Cluster check | Cluster, 2026-12-03 | Pass: 3 workers, 0 applications, 2.90 TB free, 0 missing, 0 corrupt, 80 under-replicated (same as #31 on Nov 30). `fsck` healthy on 2 folders; `/tmp` and `/user` hold private folders a student cannot read |
| Rebuild | Cluster controller, 2026-12-03 | Pass: SHA-256 `051d668567be`, the same as the laptop; 69 requests, 416 s |
| HDFS copy | Not run on the cluster yet | |
| Line count | Not run on the cluster yet | Laptop: 3,406 |
| MinHash/LSH pairs | Not run on the cluster yet | Laptop: 365 |
