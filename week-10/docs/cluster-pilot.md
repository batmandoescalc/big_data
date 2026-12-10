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

## The shared folder

On 2026-12-10 the three datasets were published to a shared, read-only folder
in HDFS. Any account on the cluster can read them. Only `hadoop` can change them.

```text
/datasets/wikipedia-topics/
  enwiki-volcanoes-051d668567be/         3,406 articles  18,509,080 bytes
  enwiki-machine-learning-f3d1fd600c62/  2,059 articles  14,572,245 bytes
  enwiki-chess-openings-9f1e378bd7db/      183 articles   1,481,971 bytes
```

Each folder holds `articles.jsonl` and `manifest.json`. The folder name ends
with the first 12 characters of the SHA-256 of `articles.jsonl`.

| Check | Result |
| --- | --- |
| Each folder is owned by `hadoop`, mode 755, files 644 | Pass, all three |
| SHA-256 read back from the shelf equals the manifest | Pass, all three |
| A made-up student in no group reads volcanoes and gets the same SHA-256 | Pass |
| That student tries to add a file, rename, and append | Pass. All five attempts: permission denied |
| An independent checker repeated the read and the fingerprints with its own made-up name | Pass |
| The Week 11 notebook loader (#35) downloads volcanoes and accepts it | Pass, 4.4 s |
| Machine learning rebuilt on the controller from its manifest | Pass. 42 requests, 251 s |
| Chess openings rebuilt from its manifest in Git | Pass. 4 requests, 22 s |
| Chess openings read by a second real account | Not done. Left for a teammate |

How it was done: `publish-to-shelf.sh` runs a health check, refuses a target
that exists, copies into a side folder, checks the SHA-256 and size there, and
publishes with one rename. A reader sees both files or neither.
`student-check.sh` is the made-up student. The full output is in
[shelf-run-log.txt](shelf-run-log.txt).

Decisions:

- **Path.** `/datasets/wikipedia-topics/<dataset-id>/` matches the folders
  already in `/datasets`. The dataset ID carries the version, so no `v1` level.
- **Copy, do not share a private folder.** A copy has one owner that no student
  can change, and it stays when a student account ends.
- **Made-up student.** The cluster trusts the user name a client gives
  (`hadoop.security.authentication=simple`), so a name in no group tests the
  permissions. It also means read-only stops accidents, not a determined user.
- **No delete attempt.** Delete needs the same WRITE permission that the add
  and rename attempts show is denied.

Left behind, on purpose: the source copies in the student's HDFS home
(`week-10/machine-learning`, `week-10/chess-openings`, `week-10/volcanoes`) and
51 MB in the controller home. Nothing was deleted or overwritten.

## How accurate are the 365 pairs?

`pair_accuracy.py` compared the 365 candidates with exact Jaccard similarity on
3-word shingles, and then checked every pair of the 3,406 articles (5.8
million), skipping pairs whose sizes alone rule out Jaccard 0.3.

| A true pair means Jaccard at least | True pairs | Candidates that are true (precision) | True pairs found (recall) |
| --- | --- | --- | --- |
| 0.3 | 704 | 318 of 365, 87% | 45% |
| 0.4 | 374 | 259 of 365, 71% | 69% |
| 0.5 | 213 | 198 of 365, 54% | 93% |
| 0.6 | 127 | 126 of 365, 35% | 99% |
| 0.8 | 2 | 2 of 365, under 1% | 100% |

The LSH settings (25 bands of 4 rows) put the S-curve threshold, (1/25)^(1/4), near
0.45. The result fits: almost every pair above 0.6 is found, and about half of
the candidates are above 0.5. The median candidate has Jaccard 0.53. The 365
candidates involve only 143 articles, with a median of 49 shingles against 330
for all articles: mostly short stubs, such as "Ridge Cone" and "Moraine Cone"
(0.96). Only 2 pairs reach 0.8, and one of them is two short lists with 7 and
8 shingles.

## Left on the cluster

The pilot and the shared-folder run left about 36 MB in the student's HDFS
home `week-10/` and 34.1 MB in `/datasets/wikipedia-topics/` (68.1 MB with
replication), plus the controller-home files named above and about 68 MB from
the pilot. Nothing was deleted.

## Not covered

- The toy fixture and the student starter code proposed in #31.
- A read of the shared folder by a second real account, and several students at once.
- Pair accuracy on the other two topics.
