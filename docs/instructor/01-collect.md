# Part 1. Collect and publish a topic

[Instructor guide](README.md) · [Next, verify student access](02-verify.md)

Reuse a published version if it already fits your lesson. For a new topic,
run these commands in the `big_data` folder on the
[controller](README.md#connect-to-the-controller). Stop at any error.

**Someone else publishes?** You can do Steps 2 and 3 on your own computer
without a VM account. Open [a local copy](../student/README.md#step-1-get-a-fresh-copy)
in Bash (on Windows, use WSL). You need Git, Python 3.9 or newer and internet access.

## Step 1. Check access

The controller needs HTTPS access to English Wikipedia. Only an authorized
publisher should run these checks. The last line tests whether the
[publisher's shell](../../week-10/scripts/hadoop/publish-to-shelf.sh)
can run as `hadoop` without a password prompt.

```bash
yarn node -list
hdfs dfs -ls -d "/user/$(whoami)"
hdfs dfs -test -w "/user/$(whoami)" && echo "Home is writable"
sudo -n -u hadoop bash -l -s <<<'whoami'
```

Expect three `RUNNING` workers, your HDFS home, `Home is writable` and
`hadoop`. If a check fails, stop and contact the VM administrator.

## Step 2. Choose a category

Try **Sorting algorithms**. To use another subject, change `--category` to
the English Wikipedia category name and `--topic` to a short label such as
`graph-theory`. Use lowercase letters, digits and single hyphens.

```bash
mkdir -p data/week-10
out=$(mktemp -d data/week-10/topic.XXXXXXXX)
python3 week-10/scripts/wiki_topic_dataset.py build \
  --topic sorting-algorithms --category 'Sorting algorithms' \
  --max-depth 0 --target-bytes 4194304 --cache "$out-cache" --out "$out"
```

![The sorting command and its first output line showing 48 articles, 325714 bytes and two requests.](images/week-10-sorting-build.png)

One run collected **48 articles in 325,714 bytes**. Two lines of JSON follow
the summary with the version, fingerprint and build details. Wikipedia
changes, so use the numbers from your own run.

- Depth `0` visits this category. Depth `1` includes its immediate subcategories.
- `4194304` gives the article file up to 4 MiB. The notebook accepts up to
  64 MiB and compares only the first 30 articles.
- `$out` names your new folder. Run `echo "$out"` and save the printed path.
  If you reconnect, restore it with `out='YOUR_SAVED_PATH'` in the repository root.

**If you see `SIZE LIMIT`**, the next article did not fit. We tried the same
pages with a 256 KiB limit and saved 34 of 48. The candidate count covers
pages found so far, including any that have no usable text. Review what
you have or repeat Step 2 in a new folder with a larger `--target-bytes`,
such as `8388608` (8 MiB).

## Step 3. Review what the class will read

```bash
python3 week-11/scripts/class_topic.py review "$out"
```

Look for a dataset ID, article count, actual bytes, a SHA-256 fingerprint
and up to 30 titles. These are the articles the notebook will compare.
The [review command](../../week-11/scripts/class_topic.py) runs the same
file checks as the student notebook. It makes no cluster changes.

Open `less "$out/articles.jsonl"` to sample the text. Press **q** to exit.
Removing tables and formulas can leave gaps in sentences. Check that the
remaining text still works for your question.
If the results miss the lesson, adjust the category, depth or size and
repeat Step 2 in a fresh folder. You need at least two articles.

Keep both files together in approved backup storage outside the VMs.
`articles.jsonl` has one article per line. `manifest.json` records the
revisions, counts and fingerprint. Retain titles, revision links and CC BY-SA
attribution. A [rebuild](../../week-10/README.md#optional-instructor-runs)
depends on the original revisions still being available.

**If someone else publishes**, transfer both files together through an
approved private channel. Have the operator use their own account, check
Step 1, set `out` to the folder containing both files and repeat Step 3.
Compare the ID, count, bytes and full fingerprint with yours before they
run Step 4. Never share keys or passwords.

## Step 4. Publish the reviewed version

```bash
python3 week-11/scripts/class_topic.py publish "$out"
```

Check the ID and destination. Press **Enter** to cancel or type `publish`
and press **Enter** to continue. The command copies both files into your
HDFS home. The publisher checks cluster health, both fingerprints, the
owner and the permissions before making the version visible in one rename.

Look for `Status: HEALTHY`, the same full SHA-256 as Step 3 and
`PUBLISHED /datasets/wikipedia-topics/<dataset-id>`. A shared version
must never be overwritten.

**If publication stops**, keep the output and the folder names for the
operator. A `topic-…` folder is your upload. An `_incoming-…` folder is
an unfinished copy in the library. Leave both alone.

- **Version already exists** or the final check failed after the rename.
  [Verify the shared version](02-verify.md) with the operator before use.
- **Version missing.** After the operator resolves the error, repeat Step 4
  with the same `$out`. It checks the library and stages a fresh copy.
  If you hit a storage quota, ask the operator for help before retrying.
  Never remove an earlier upload or change permissions to force a retry.

[Next, check the files and verify student access](02-verify.md)
