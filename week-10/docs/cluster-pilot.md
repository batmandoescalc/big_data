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

Measured on the university cluster on 2026-12-03, one run each.

| Step | Result |
| --- | --- |
| Preflight | 4 of 4 checks pass: Python 3.9.25, HTTPS to Wikipedia, free disk, trial SHA-256 |
| Cluster check | 3 workers, no other job, 2.90 TB free, 0 missing and 0 corrupt blocks, 80 under-replicated |
| Rebuild | SHA-256 `051d668567be`, the same as the laptop; 69 requests, 416 s |
| HDFS copy | Read back identical to the manifest |
| Line count | 3,406 articles; 2 map tasks, 1 reduce task |
| MinHash/LSH | 365 pairs, identical to the laptop; 2 map tasks, 3 reduce tasks, 85,150 band keys shuffled |

Steps 1 to 5 of `assignment.py` took 127 s in total, because the dataset was
already rebuilt. At 18.5 MB that is mostly Hadoop start-up, so it says nothing
about speed on large data.

`hdfs dfsadmin -report` can show 0 missing blocks while a block is lost, so the
check also runs `fsck`. A student account cannot read private folders, so `fsck`
covers `/datasets` and `/results` fully, and only part of `/tmp` and `/user`.

## Left on the cluster

The pilot left 19.2 MB in the student's HDFS home (before replication) and about
68 MB in the controller home. Nothing was deleted.

## Not covered

- Exact Jaccard checks of the 365 pairs, and recall and precision.
- The toy fixture and the student starter code proposed in #31.
- A second topic, a shared `/datasets` copy, and several students at once.
