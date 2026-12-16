# Week 11: Article similarity on your computer

Write three functions and explain which articles share the most word pairs.
The exercise starts with four synthetic articles and runs on your own
computer. It never submits a Hadoop job.

## Choose a guide

| You want to | Open |
| --- | --- |
| Start the exercise offline | [Student Part 1](../docs/student/README.md) |
| Verify the articles your instructor assigned | [Student Part 2](../docs/student/02-shared-data.md) |
| Prepare a topic for a class | [Instructor guide](../docs/instructor/README.md) |

This page keeps the reference values, the other ways to connect, the limits
and the maintenance commands.

The [student notebook](notebooks/student.ipynb) is the starter. The
[instructor key](notebooks/instructor-key.ipynb) is a **public worked
example**. For graded use, prepare separate questions and expected results.
For example, ask students to predict and explain the effect of changing the
shingle length on a new pair of articles.

The analysis uses Python 3.9 or newer and the
[local helper](scripts/notebook_support.py). An existing Jupyter or VS Code
Python kernel also works. With uv, run this from the repository root.

```bash
uv run --no-project --with notebook --with ipykernel python -m notebook
```

## Expected answers

| Synthetic pair | Exact word-2-shingle Jaccard |
| --- | ---: |
| Park / Park copy | 1.00 |
| Park / Garden | 0.75 |
| Park copy / Garden | 0.75 |
| Each of those / Night sky | 0.00 |

Four records give six comparisons and three pairs at the 0.5 threshold. Park
and Garden each contain seven shingles. Six overlap and eight occur in their
union. Real topics will score differently.

We define two empty sets to have similarity zero. The notebook compares at
most 30 articles locally. [Week 10](../week-10/README.md) used three-word
shingles and evaluated LSH candidates against the entire volcanoes dataset.

## Shared chess-openings example

Use these values only when chess openings is the assigned topic.

| Check | Expected value |
| --- | --- |
| Dataset ID | `enwiki-chess-openings-9f1e378bd7db` |
| Source | HDFS shared read-only topic folder |
| Records | 183 |
| `articles.jsonl` bytes | 1,481,971 |
| SHA-256 | `9f1e378bd7dbf5be2f7e981567479a672b249e6e13337d9259aa227453d71141` |

The notebook downloads and verifies all 183 records. Its exact analytics uses
only the first **30**, producing **435** comparisons. Both the helper default
and the notebook use `MAX_EXACT_ARTICLES = 30`. This prefix is not a random
sample or an accuracy evaluation of the full topic's LSH candidates.

In that sample, the highest score was **0.134** for *French Defence* and
*Sicilian Defence*. None reached 0.5. Articles about the same game can use
very different wording. The 0.75 practice score comes from two sentences
that differ by just one word.

On December 13, 2026 a second student account verified the shared chess files
and ran the key and completed starter locally. Earlier SSH tests used synthetic
data on the VM filesystem and in HDFS. These checks used keys. Ordinary HDFS
permissions guard against accidental edits, while the cluster's simple
authentication trusts client usernames.

## Configure SSH and choose one settings method

[Student Part 2](../docs/student/02-shared-data.md) walks through the first
login and the saved settings file. Students use the JSON issued for their
assignment and change only their connection details.

**Saved settings.** The notebook reads `.local/notebook-access.json` at the
repository root, which Git ignores. The
[example file](docs/notebook-access.example.json) holds the chess settings.
Without this file or any overrides, the notebook uses the offline articles.

**Environment variables.** These override saved settings. Set them **before
starting Jupyter**. Restarting only the kernel keeps the old values. This
PowerShell block is for chess openings. For another assignment, replace the
path, source kind and hash with the issued values.

```powershell
$env:CSE4099_DATA_MODE = 'vm'
$env:CSE4099_SSH_TARGET = 'YOUR_SSH_ALIAS'
$env:CSE4099_REMOTE_DATASET = '/datasets/wikipedia-topics/enwiki-chess-openings-9f1e378bd7db'
$env:CSE4099_SOURCE_KIND = 'hdfs'
$env:CSE4099_EXPECTED_SHA256 = '9f1e378bd7dbf5be2f7e981567479a672b249e6e13337d9259aa227453d71141'
# Optional when your SSH config/agent does not select the right key:
$env:CSE4099_SSH_KEY = "$env:USERPROFILE/.ssh/YOUR_KEY_FILENAME"
.venv\Scripts\python.exe -m notebook week-11/notebooks/student.ipynb
```

In Bash or zsh, use `export NAME='value'` for the same variables. Close the
terminal when you finish so the overrides do not reach your next session. To
force the offline articles, set `CSE4099_DATA_MODE` to `fixture`.

### What the connection does

The helper accepts a simple SSH alias or `user@host`. Custom ports belong in
your SSH config. It uses strict host-key checking and batch authentication, so
a hidden password prompt cannot stall a cell.

HDFS is separate from the VM filesystem. Ordinary `scp` cannot copy a file
stored only in HDFS. With source kind `file` the helper reads with `cat`. With
`hdfs` it runs `hdfs dfs -cat` through SSH. Neither writes to the VM or HDFS.

### What the download checks

The notebook saves a local copy under the ignored `data/week-11/` folder. It
verifies bytes, SHA-256, schema, IDs and count. Later runs check and reuse that
copy without contacting the VM. A changed or partial copy fails and is never
overwritten. For a changed dataset, publish a new versioned path and dataset
ID.

The default data limit is 64 MiB and each file has 180 seconds to transfer. VM
mode requires the expected hash, from the settings or from `EXPECTED_SHA256`
in the data-access cell. Get it from the instructor. A manifest from the
server cannot vouch for itself.

Keep passwords, private keys and connection details out of notebook source,
outputs and Git.

## Password-only accounts

Do not type the password into a notebook cell or share it with an assistant.
A successful password login does not give the notebook a way to log in by
itself.

If authorized key or agent access is unavailable and the files are on the VM
filesystem, download both in a terminal.

```text
mkdir LOCAL_NEW_FOLDER
scp YOUR_SSH_ALIAS:/approved/path/articles.jsonl LOCAL_NEW_FOLDER/
scp YOUR_SSH_ALIAS:/approved/path/manifest.json LOCAL_NEW_FOLDER/
```

In a private copy of the notebook, find the line in the data-access cell that
starts with `manifest, articles =`. Replace that line with the code below.
Use the full path to your folder and keep the `print` lines.

```python
from notebook_support import load_dataset
manifest, articles = load_dataset(Path('YOUR_LOCAL_DATASET_FOLDER'),
                                  expected_sha256='INSTRUCTOR_PROVIDED_SHA256')
```

For HDFS-only data, ask for an approved VM export path or authorized key or
agent access. We have not tested a password-only university account.

## Optional online topic demo

**This demo is outside the assignment.** Students do not need it to finish
Part 1 or Part 2. It collects live articles from Wikipedia.

Open the [topic notebook](notebooks/choose-a-wikipedia-topic.ipynb) in
Jupyter. Try `Dog breeds` first, then change `CATEGORY` and run all cells
again. You need internet access, Python 3.9 or newer and Git. The notebook
downloads and checks the fingerprint of
[the Week 10 builder](https://github.com/batmandoescalc/big_data/blob/9d09d0bdf7394efbe36cfcbf189509fa6782946d/week-10/scripts/wiki_topic_dataset.py)
before running it.

To find a topic, look for **Categories** at the bottom of an English Wikipedia
article. Choose a category that lists articles directly. The demo skips
subcategories, so even a correctly spelled name can yield no usable articles.

`MAX_KIB` sets the article file limit in kibibytes. It starts at 4096
(4 MiB), the largest value for this demo. If you see **SIZE LIMIT**, the
next article did not fit. Some candidate pages have no usable text, so
the number saved can also be smaller without a warning.

If collection stops after four minutes, Wikipedia may be slow or limiting
requests. Wait and retry, or try a smaller category. After any failed run,
ignore earlier results still on screen. Run **Collect the articles** again
and check the category and article count before continuing.

Each run creates a folder under `data/` in the kernel working directory.
The ZIP contains the article text, revision links and manifest. If you try
the notebook in Colab, download the ZIP before closing the hosted runtime.

| Category | Limit | Articles | Article file | Collection time | Pairs compared |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dog breeds | 256 KiB | 5 | 35,445 bytes | 6.6 s | 10 |
| Dog breeds | 4 MiB | 5 | 35,445 bytes | 9.3 s | 10 |
| Sorting algorithms | 256 KiB | 34 | 249,025 bytes | 6.9 s | 435 |
| Sorting algorithms | 4 MiB | 48 | 325,714 bytes | 9.5 s | 435 |

We ran the 256 KiB examples on December 14, 2026 and the 4 MiB examples on
December 16 in local Jupyter with live Wikipedia and an empty cache.
Repeating the smaller sorting run on December 16 showed why it stopped.
Only 34 of 48 candidate pages fit. The times cover collection only.
Wikipedia content and response times change.

Why do both sorting runs show 435 comparisons? The demo finds the longest
article in the full collection, then compares only the first 30 articles.
Each article has 29 possible partners. Counting each pair once gives
30 × 29 ÷ 2 = 435.

The demo ranks pairs by cosine similarity, which compares the proportions
of words in two articles. *Dog breed* and *Hypoallergenic dog breed* scored
0.867 on a 0 to 1 scale. Common words count too. These runs did not test
classroom-scale downloads or a 1 GiB collection.

## Instructor verification

Run these commands from the repository root. The checker uses three fresh
kernels and writes executed copies under `runtime/week-11/notebooks/`.

```bash
python3 -m unittest discover -s week-11/tests
uv run --no-project --with nbformat --with nbclient --with ipykernel python week-11/scripts/check_notebooks.py
```

The blank starter must report INCOMPLETE without any passing checks. The key
and a temporary completed starter must pass all six fixture comparisons. Append
`--vm` only with approved shared settings to exercise both completed paths on
the verified dataset. The checker never runs the online demo.

Edit [the generator](scripts/build_notebooks.py) and run
`python3 week-11/scripts/build_notebooks.py` to regenerate the paired notebooks
and fixture. Save student work separately before regenerating.
