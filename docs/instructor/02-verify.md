# Part 2. Verify and assign the collection

[Instructor guide](README.md) · [Back to collection](01-collect.md)

Start in the [controller terminal](README.md#connect-to-the-controller).
Use one version throughout. These checks never try to write to the library.

## Step 1. Get the settings for this version

For **chess openings**, use the saved manifest. For another existing topic,
replace the filename with the [version you chose](README.md#choose-a-collection)
followed by `.json`.

```bash
python3 week-11/scripts/class_topic.py settings week-10/manifests/enwiki-chess-openings-9f1e378bd7db.json
```

For **your own new topic**, use this command instead, after `PUBLISHED`.

```bash
python3 week-11/scripts/class_topic.py settings "$out"
```

Save the first line with the ID, article count and bytes. Copy the JSON
block separately, including both braces. It contains the shared path
(`REMOTE_DATASET`) and the trusted fingerprint (`EXPECTED_SHA256`).
It leaves `YOUR_SSH_ALIAS` for each student to fill in. Generating settings
reads your manifest. It cannot confirm that anyone can reach the files.

## Step 2. Check the shared folder

Set `folder` to the exact `REMOTE_DATASET` you just printed.
The example below is for **chess openings**.

```bash
folder=/datasets/wikipedia-topics/enwiki-chess-openings-9f1e378bd7db
hdfs dfs -ls -d /datasets/wikipedia-topics "$folder" "$folder/articles.jsonl" "$folder/manifest.json"
```

Check all four lines. The first column shows permissions. Only the owner,
`hadoop`, should have a `w` for write access.

| Path | Expected first column | Owner |
| --- | --- | --- |
| Library and topic directories | `drwxr-xr-x` | `hadoop` |
| Both files | `-rw-r--r--` | `hadoop` |

Stop if a path is missing, if you see extra permissions such as a `+`,
or if any value differs. Have the operator check access. These permissions
guard against accidental edits on this [shared cluster](../../week-10/docs/cluster-pilot.md).

## Step 3. Test a real student download

On a **laptop**, use an authorized student test account or have a student
tester use their own account. Never share credentials. Use a new clone so
a previous download cannot hide a connection problem.

1. Follow [Student Part 1](../student/README.md) through the first run.
   The three functions can stay blank for this check.
2. Follow [Student Part 2](../student/02-shared-data.md) with the JSON
   from Step 1. Use the tester's own connection name.
3. In notebook section 2, look for `VM dataset (verified local copy)`.
   Match the full ID, count, bytes and SHA-256 against your trusted manifest.
   For a new topic use your [review output](01-collect.md#step-3-review-what-the-class-will-read).

For [chess openings](../../week-11/README.md#shared-chess-openings-example),
expect **183 articles and 1,481,971 bytes**. The four practice records mean
the assignment has not loaded. `INCOMPLETE` means a function is blank or needs a fix.

Run the [worked example](../../week-11/notebooks/instructor-key.ipynb)
yourself with those settings and your own login. Check which pairs fit your
question. Chess gives 435 comparisons among the first 30 articles. Even its
highest score is only 0.134. Similar subjects can use different words.

## Step 4. Send the assignment

Once the checks pass, fill in this message and send it through the trusted
course channel. Leave `YOUR_SSH_ALIAS` in the JSON for students to replace.

```text
Start here: https://github.com/batmandoescalc/big_data/tree/main/docs/student
Network, controller, host fingerprint and login steps: [private instructions]
Settings: [paste the JSON block from Step 1]
Expected ID: [dataset ID]
Articles: [count]     Bytes: [actual bytes]
SHA-256: [all 64 characters from EXPECTED_SHA256]

Task: [question and how many scores to explain in section 7]
Assessment: [which parts are graded and whether the worked example is allowed]
Submit: [file, location and deadline]
For access problems, contact: [private course contact]
```

One possible question is “Pick two pairs with different scores. Which words
do the articles in the higher-scoring pair have in common? Use two short
phrases to explain the difference.”

Keep the private connection details, article files and executed notebooks
out of Git. Students need the settings and their own accounts.

[Return to the instructor guide](README.md)
