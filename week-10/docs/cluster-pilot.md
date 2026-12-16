# Cluster pilot: one dataset from manifest to Hadoop

One student, one dataset (volcanoes, 3,406 articles), one job at a time, on the
Hadoop controller. This optional instructor run uses Week 4 reference code.

## Run it

Use an authorized account on the university network. From the laptop checkout,
replace the placeholder with your controller SSH alias. The wrapper refreshes
`~/week10-grader` and copies missing files into `~/week10`. If the latter
already exists, check for older scripts before continuing. The wrapper keeps
existing student edits.

```bash
export PILOT_HOST=YOUR_CONTROLLER_ALIAS
bash week-10/scripts/hadoop/run-pilot.sh 2
```

Proceed only on a passing health check. Review any replication warnings.
The controller needs HTTPS access to Wikipedia for the first rebuild.

```bash
ssh "$PILOT_HOST"
source /etc/profile.d/hadoop.sh
cd ~/week10
python3 week-10/scripts/hadoop/assignment.py
```

| Assignment step | Grader argument | Expected result |
| --- | --- | --- |
| 1. Check availability | 2 | Three workers, idle YARN and passing HDFS checks |
| 2. Rebuild locally on the controller | 3 | SHA-256 matches the Git manifest |
| 3. Copy to private HDFS home | 4 | Both files match after readback |
| 4. Count articles | 5 | 3,406 lines |
| 5. Generate LSH candidates | 5 | Same 365 distinct pairs as the laptop |
| Inspect files after the run | 6 | HDFS and home usage listed |

The assignment verifies existing input copies and uses fresh job paths.
It stores local data in `~/week10/data/week-10/` and HDFS input in
`week-10/volcanoes` relative to your HDFS home. After the run, exit SSH and
check the results from the same laptop shell. The grader reads the latest
successful job outputs and saves a log under `.local/week-10/runs/`.

```bash
bash week-10/scripts/hadoop/run-pilot.sh 3 4 5 6
```

## Results

Measured on the university cluster on 2026-12-03, one run each.

| Step | Result |
| --- | --- |
| Preflight | 4 of 4 checks pass: Python 3.9.25, HTTPS to Wikipedia, free disk, trial SHA-256 |
| Cluster check | 3 workers, no other job, 2.90 TiB free, 0 missing and 0 corrupt blocks, 80 under-replicated |
| Rebuild | SHA-256 prefix `051d668567be`, the same as the laptop; 69 requests, 416 s |
| HDFS copy | Read back identical to the manifest |
| Line count | 3,406 articles; 2 map tasks, 1 reduce task |
| MinHash/LSH | 365 pairs, identical to the laptop; 2 map tasks, 3 reduce tasks, 85,150 band keys shuffled |

Steps 1 to 5 of `assignment.py` took 127 s in total, because the dataset was
already rebuilt. At 18.5 MB that is mostly Hadoop start-up, so it says nothing
about speed on large data.

`hdfs dfsadmin -report` can show 0 missing blocks while a block is lost, so the
check also runs `fsck`. A student account cannot read private folders, so `fsck`
must confirm both `/datasets` and `/results` are healthy. The grader allows
explicit permission restrictions under `/tmp` and `/user`. It stops on a
connection error or a missing public folder.

## The shared folder

On 2026-12-10 the three datasets were published to a shared, read-only folder
in HDFS. Ordinary accounts have read access. The owner is `hadoop`.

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
| The Week 11 notebook loader downloads volcanoes and accepts it | Pass, 4.4 s |
| Machine learning rebuilt on the controller from its manifest | Pass. 42 requests, 251 s |
| Chess openings rebuilt from its manifest in Git | Pass. 4 requests, 22 s |
| Chess openings read by a second real account | [Pass on December 13](../../week-11/README.md#shared-chess-openings-example) |

How it was done: `publish-to-shelf.sh` runs a health check, refuses a target
that exists, copies into a side folder, checks the SHA-256 and size there, and
publishes with one rename. A reader sees both files or neither.
The [original student check](https://github.com/batmandoescalc/big_data/blob/74de4b895c904ff4710d56b2b597b0c9ff8d842e/week-10/scripts/hadoop/student-check.sh)
attempted writes as a simulated student. The [run log](shelf-run-log.txt)
preserves those refusals. The [current check](../scripts/hadoop/student-check.sh)
only reads the files and asks HDFS about write permissions. For a class,
[verify the download with a real student account](../../docs/instructor/02-verify.md#step-3-test-a-real-student-download).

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

## What did the search match?

The search often found the same introductory sentence on two different
lists. At 0.5, **172 of the 198 confirmed pairs** have two titles starting
with “List of”. In **163 pairs**, both pages are lists with at most 20
words each after cleaning. Just 27 pages account for those 163 pairs.

For example, the lists for Cambodia and South Africa describe different
places. The [text cleaner](../scripts/wiki_topic_dataset.py) removes the
tables. The two remaining introductions have 12 and 14 words. They share
9 of 13 distinct three-word groups, giving a score of **9 / 13 ≈ 0.69**.
The wording explains the match. The score tells us little about how
similar the volcanoes themselves are.

To check the counts, start with the [saved candidates](../tests/fixtures/volcanoes-pairs.tsv)
and the [pinned volcanoes file](../README.md#optional-instructor-runs).
Keep pairs scoring at least 0.5 under the [pilot rules](../scripts/pair_accuracy.py).
Check both titles and count words in each cleaned text with the
[Week 4 tokenizer](../../week-04/scripts/shingle.py).

## Storage and limits

The six shared files in the [publication log](shelf-run-log.txt) total
35,705,919 bytes including manifests, or 35.7 MB (34.1 MiB).
Replication factor two gives 71.4 MB (68.1 MiB) of file data.
Private source copies and job outputs are separate. The pilot did not
measure several simultaneous students or pair accuracy on the other topics.
