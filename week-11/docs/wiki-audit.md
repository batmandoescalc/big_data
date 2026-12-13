# Wiki audit and notebook verification

Reviewed December 7, 2026 against the fetched Wiki, repository results/code,
issues #24/#30/#34, and PRs #31/#32/#33. This is a documentation and access audit,
not a new performance experiment or a fresh review of every historical test.

## Corrections and presentation changes

| Area | Finding and correction |
| --- | --- |
| Home/sidebar | Lead with measured findings and practical limits, then link weekly explanations and the student access guide. Separate current draft work from historical results. |
| Weekly pages | Preserve detailed methods/results, add immediate finding/limit summaries, and label historical access/health claims. |
| Old links | Replace obsolete historical code-branch links with `dev` where work is merged. Label review-branch links where content is still unmerged. |
| Week 1 | Installation-not-started statements described Week 1, not today's existing cluster. |
| Week 3 | Use the measured 0.197-second full SQLite command consistently, separate from load/query-only timing. |
| Week 4 | Clarify the independence/ideal-MinHash assumption behind the variance formula. Preserve measured precision and recall. |
| Week 7 | Correct the current DGIM answer to 38 versus 35 exact; retain 46 only as the historical buggy answer. Point restored live-run evidence to the unmerged #31 branch. |
| Week 8 | Add the measured per-algorithm time/RSS table, remove the claim that shuffle is the entire cost, and distinguish the exact reducer's constant Python state from Hadoop/JVM resources. |
| Week 9 | Distinguish controller pressure/safety abort from an actual VM crash. Record 30 submitted, 16 succeeded, 14 cancelled. Distinguish two user accounts from 30 real students, and client-budget tests from live abort validation. |
| Year-scale work | Remove “planned next” statements. #24 explicitly records the year-data task as unfinished and superseded. |
| Wikipedia size | Remove the generic 20–30 GB ceiling and the inference that 100 overlapping topic datasets cannot total more than one unique corpus. Separate cleaned text, compressed exports and full revision history. |
| Week 10 | Preserve the 365 local/Hadoop candidate agreement, but do not call those candidates verified near-duplicates. Preserve untested topic quality, precision/recall, shared storage and second-topic integration limits. |
| New student guide | Explain VM filesystem versus HDFS, access configuration, offline expected answers, password-only fallback, and the pending shared path. |

Wikimedia documents an English full-revision-history export of about 31 TB
uncompressed in June 2025. That is not the same product as a compressed
current-only article dump or a cleaned text snapshot. The size of one old
snapshot does not establish a universal Wikipedia size or topic-size limit.
Sources: [dump sizes and definitions](https://meta.wikimedia.org/wiki/Data_dumps/Dumps_sizes_and_growth),
[current/history exports](https://wikitech.wikimedia.org/wiki/MediaWiki_Content_File_Exports).

## What the access checks establish

Noah's authorized SSH key was tested successfully on December 7. A deliberately
small synthetic fixture was placed in a new private directory in Noah's account
and a new private HDFS location. Both read-only download modes retrieved and
validated it locally. No Hadoop job, permission change, provisioning action,
deletion of an existing dataset, or Wikipedia crawl was needed.

At the December 7 audit, the topic data was private. That historical boundary
was expected. Max published shared HDFS datasets on December 10; Noah verified
shared chess openings through his own account on December 13. The old private
homes did not need broader permissions.

## Notebook verification

- Blank student notebook: executed in a fresh kernel; unimplemented functions
  report INCOMPLETE and no answer checks falsely report PASS.
- Instructor key: executed in a fresh kernel; all six hand-checked fixture
  comparisons match, with three pairs at the 0.5 threshold.
- Completed student path: a private test copy of the starter with the key's
  solution cell executes and passes the same checks; solutions are absent from
  the distributed starter.
- VM file mode: the full instructor notebook downloaded the synthetic fixture
  through live SSH and passed the same answer checks.
- HDFS mode: live read-only download of that fixture passed hash/schema/count
  verification through the ordinary student identity.
- Helper checks cover damaged files, duplicate/missing fields, byte caps,
  timeouts, failed-transfer cleanup, quoting and bounded exact analysis.
- Full Linux/WSL repository check: **169/169 tests and 14/14 shell syntax
  checks passed** on Python 3.12.3. Notebook kernels ran on Windows Python 3.13.

Executed outputs and private connection values stay in ignored local paths.
The December 13 update executed both the key and completed-student notebook on
the shared real chess dataset: 183 articles, 1,481,971 bytes, expected SHA-256
`9f1e378bd7dbf5be2f7e981567479a672b249e6e13337d9259aa227453d71141`.
The analysis used a 30-record prefix (435 comparisons), not the full-corpus
volcano accuracy experiment. The trusted expected hash is now required in VM
mode, including when reusing a cache. Password-only authentication remains
untested. Off-VM artifact backup and course-scope decisions remain open.
