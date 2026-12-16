# Teaching with a shared Wikipedia dataset

**For a first class, use chess openings.** Students can start with four
offline articles, then download the same 183 articles from university
storage. They write three functions to compare texts on their own computers.
No student needs to submit a Hadoop job.

**For a new topic, build once and publish one checked copy.** The controller
is the VM you log into. HDFS is the distributed filesystem behind it.
A file in your VM home directory is still invisible to the shared notebook.

```text
Wikipedia category
  → controller VM files        review the articles and save the recipe
  → your HDFS home             stage both files together
  → shared HDFS directory      publish one read-only version
  → student laptop             verify the download and compare articles
```

## 1. Try the existing class exercise

Start with the [offline notebook](../README.md#try-the-student-exercise).
Students turn adjacent words into pairs and compute Jaccard similarity,
the number of shared pairs divided by the number of distinct pairs in
either article. The four practice articles give six comparisons.
The [worked example](../week-11/notebooks/instructor-key.ipynb) is public.
Use a different prompt for graded work.

For shared practice, skip to [the student check](#5-check-from-a-student-account)
with the [chess settings](../week-11/docs/notebook-access.example.json).
Expect 183 records and 1,481,971 bytes. The notebook checks the whole file,
then compares the first 30 articles, giving 435 pairs. The first 30 are a
prefix, so check that their titles fit the lesson.

[Week 10](../week-10/README.md) explains the separate research experiment.
It used Hadoop to find likely matches among 3,406 volcano articles. The
[study guide](REPOSITORY_GUIDE.md) connects the other experiments to their
code and measurements.

## 2. Collect a new topic on the controller

Use the approved university network or VPN and your own SSH account.
You need a writable HDFS home, Bash, Git, Python 3.9 or newer, the configured
Hadoop client and outbound HTTPS access to English Wikipedia. Confirm who
can publish before class. The [publisher](../week-10/scripts/hadoop/publish-to-shelf.sh)
requires existing permission to run a noninteractive command as the
`hadoop` service account. If you lack it, arrange for an authorized operator
to perform the staging and publication under their own account. Share the
verified files and digest with them. Never share credentials.

Use a checkout containing this guide. For a first setup, clone the
[course repository](https://github.com/batmandoescalc/big_data) and select
the course version containing both `week-10/` and `week-11/`. Run the blocks from the
repository root in **one Bash session on the controller**. Stop at any
error. The cluster is already provisioned. Do not run the installer.

```bash
source /etc/profile.d/hadoop.sh
yarn node -list
hdfs dfs -ls -d "/user/$(whoami)"
hdfs dfs -ls /datasets/wikipedia-topics
```

Check for three running workers, your home and the shared directory.
If the topic version is already available, verify and reuse it.

```bash
mkdir -p data/week-10
out=$(mktemp -d data/week-10/topic.XXXXXXXX)
python3 week-10/scripts/wiki_topic_dataset.py build \
  --topic sorting-algorithms --category 'Sorting algorithms' \
  --max-depth 0 --target-bytes 262144 --cache "$out-cache" --out "$out"
```

Change the category to the English Wikipedia category name and use a short
lowercase topic label with letters, digits and hyphens. Depth 0 collects
direct members. Depth 1 also visits immediate subcategories. Start small
and inspect the results before increasing depth. The 256 KiB ceiling
allows only whole articles. One run collected 34 articles in 249,025 bytes.
Wikipedia changes, so use the numbers from your own run.

## 3. Check the two files before sharing

`articles.jsonl` holds one article per line. `manifest.json` records the
revisions, sizes and SHA-256 digest, a fingerprint of the article file.
Run the same loader students use. It checks record structure, unique IDs,
counts, file sizes and the digest. Its default limits are 64 MiB of articles
and 8 MiB of manifest.

```bash
PYTHONPATH=week-11/scripts python3 - "$out" <<'PY'
import sys
from notebook_support import load_dataset

m, articles = load_dataset(sys.argv[1])
print(m["dataset_id"], len(articles), m["actual_bytes"], m["articles_sha256"])
for article in articles[:30]:
    print(article["title"])
PY
```

Check the topic, titles and a few texts. If fewer than two articles fit,
increase the cap or choose another category and build in a fresh directory.
Keep both files together in approved storage outside the VMs. Retain the
titles, revision links and CC BY-SA attribution. A [rebuild](../week-10/README.md#optional-instructor-runs)
depends on Wikipedia still serving the pinned revisions.

## 4. Stage and publish the approved version

Run this only for an approved new dataset. If an operator takes over,
they should set `out` to their local directory containing both files, repeat
step 3 and compare the full digest with yours before proceeding.

The source passed to the
publisher is **relative to the publisher's HDFS home**. The first command
reads the actual byte count from the manifest. The requested cap would
fail the size check.

```bash
read -r id sha bytes < <(python3 - "$out/manifest.json" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as source:
    m = json.load(source)
print(m["dataset_id"], m["articles_sha256"], m["actual_bytes"])
PY
) &&
stage="topic-$id" &&
hdfs dfs -mkdir "$stage" &&
hdfs dfs -put "$out/articles.jsonl" "$out/manifest.json" "$stage/" &&
bash week-10/scripts/hadoop/publish-to-shelf.sh "$stage" "$id" "$sha" "$bytes"
```

The publisher checks HDFS health, copies both files into a temporary
directory, verifies the copy and renames it into place. Expect
`PUBLISHED /datasets/wikipedia-topics/<dataset-id>`. Compare the printed
article digest with step 3. Check for a healthy filesystem, owner `hadoop`,
directory mode 755 and file mode 644. Students should be able to read the
files without writing to them.

If the stage or destination exists, stop and compare the existing files.
Never overwrite a version. On a failed health check, unexpected permissions
or a leftover `_incoming-` directory, preserve the output for the operator.
Do not change access controls or delete anything to retry.

## 5. Check from a student account

For a new topic, run this on the controller after successful publication.
For chess, use the existing settings in step 1 instead.

```bash
python3 - "$out/manifest.json" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as source:
    m = json.load(source)
print(json.dumps({
    "DATA_MODE": "vm",
    "SSH_TARGET": "YOUR_SSH_ALIAS",
    "SOURCE_KIND": "hdfs",
    "REMOTE_DATASET": "/datasets/wikipedia-topics/" + m["dataset_id"],
    "EXPECTED_SHA256": m["articles_sha256"]
}, indent=2))
PY
```

Give students that JSON, the expected ID, count and byte size, and approved
network instructions through a trusted course channel. Each student supplies
their **own** SSH alias. Always change the path and full hash together.

1. Test with an authorized student account and a fresh checkout so an old
   download cannot hide an access problem. Follow the [SSH setup](../week-11/README.md#configure-ssh-and-choose-one-settings-method).
2. Save the JSON as `.local/notebook-access.json` at the repository root.
   Stop any Jupyter server launched in fixture mode. Start a fresh terminal
   without `CSE4099_*` overrides. With the README environment installed, run
   `.venv/bin/python -m notebook week-11/notebooks/student.ipynb` locally.
3. Restart the kernel and run all cells. Check for **VM dataset (verified
   local copy)** and compare the ID, count, bytes and full hash with step 3.
   **INCOMPLETE** is expected for the blank functions.

If four synthetic records load, check the settings path and environment.
If the digest differs, stop and verify the assigned version. If SSH works
but the data read fails, check the HDFS path and the student's read access.
The [student guide](../week-11/README.md) also covers password-only accounts.
