# Week 11: VM data, local notebook analysis

## What this adds

Students download a selected, verified dataset from a university VM and then
analyze the local copy on their own computer. The VM stores/serves the files;
this notebook does not submit a Hadoop job. It builds on the Week 10 article
format while leaving the existing Hadoop experiment intact.

- [Student notebook](notebooks/student.ipynb): working access cell, small checks,
  and unfinished analytics functions with prompts.
- [Instructor key](notebooks/instructor-key.ipynb): completed functions and
  hand-worked expected results. Omit this file from the student distribution.
- [Access helper](scripts/notebook_support.py): read-only SSH file/HDFS reads,
  bounded downloads and manifest validation; Python standard library only.

The bundled four-record fixture is original synthetic text, not Wikipedia data.
Real topic datasets are now on shared HDFS under
`/datasets/wikipedia-topics/<dataset-id>/`. The second-real-account test used
chess openings; its settings and verification are below. Course policy and
off-VM artifact backup remain supervisor decisions.

## Start without VM access

### Pick your own Wikipedia topic (meeting demo)

Open the [topic notebook](notebooks/choose-a-wikipedia-topic.ipynb), edit
`CATEGORY` and `MAX_KIB` in the first code cell, then run all cells. This
standalone example needs internet access and Python with Git installed. It
downloads a pinned, hash-checked copy of [Max's builder from PR #32](https://github.com/batmandoescalc/big_data/pull/32)
and collects English Wikipedia articles directly in the selected category.
Run locally in Jupyter, or upload the notebook file to Colab to try it there.
The timed runs below used local Jupyter. The ZIP includes the article text,
revision links and manifest. Download the ZIP before closing a hosted runtime.

| Category (256 KiB cap) | Articles | Article file | Collection time | Pairs compared |
| --- | ---: | ---: | ---: | ---: |
| Dog breeds | 5 | 35,445 bytes | 6.6 s | 10 |
| Sorting algorithms | 34 | 249,025 bytes | 6.9 s | 435 |

These December 14 runs used live Wikipedia and an empty cache. The cap is a
maximum, and the demo searches only the named category. The analysis finds
the longest article by word count and ranks pairs from the first 30 articles
by similarity of word frequencies. For example, *Dog breed* and
*Hypoallergenic dog breed* scored 0.867 on a 0 to 1 scale. Shared common words
also affect the score. The timings apply to collection for these two small
samples. Classroom-scale downloads and a target of 1 GiB still need testing.

### Run the student assignment with practice data

Clone this PR branch (or its merged successor), keep the repository structure,
and install a notebook frontend in a virtual environment. For example:

```bash
python -m venv .venv
# Activate .venv using the command for your OS, then:
python -m pip install notebook
python -m notebook
```

Alternatively open the notebook in an existing Jupyter/VS Code environment.
Choose that environment's Python kernel. Open `student.ipynb` and use **Restart
Kernel and Run All**. Its data cell should report four verified synthetic
articles. Unfinished functions deliberately report **INCOMPLETE**; they are
not counted as passing work. The instructor key should pass all six pair checks.

The analytics uses word 2-shingles and exact Jaccard on at most 30 articles.
This is a checkable baseline for a later MinHash/LSH exercise, not an all-pairs
analysis of a full dump or a recreation of the Week 10 365-candidate experiment.
Two empty shingle sets score zero by this exercise's explicit convention.

## VM access: one-time setup, then Run All

To avoid configuring every terminal session, copy
[`notebook-access.example.json`](docs/notebook-access.example.json) to
`.local/notebook-access.json` at the repository root. Replace `YOUR_SSH_ALIAS`
with your private connection alias. If needed, add `SSH_KEY` with your local
key filename (use forward slashes on Windows). Do not add a password.
The `.local/` directory is ignored by Git.

After this one-time setup, restart the notebook kernel and click **Run All**.
It selects VM mode automatically and shows the real dataset ID, verified count,
hash and source. Correct downloaded data is reused from the verified local
cache; it does not contact the VM on every rerun. An unconfigured student's
copy still starts with the offline fixture.

The environment settings below remain supported and override the saved values.
Use `CSE4099_DATA_MODE=fixture` to select the offline example explicitly.

The instructor must give you:

1. the approved network/access instructions and SSH host/account or config alias;
2. an absolute readable dataset directory containing `articles.jsonl` and
   `manifest.json`, and whether it is on the VM filesystem or in HDFS; and
3. the expected dataset ID/hash through a trusted course source.

HDFS is different from the VM filesystem. A file stored only in HDFS cannot be
downloaded with ordinary `scp` from a Linux path. The helper supports both:
`file` reads with `cat`, and `hdfs` uses `hdfs dfs -cat` through SSH.
Neither mode writes to the VM or HDFS.

First run `ssh YOUR_SSH_ALIAS` in a terminal. Check a new host fingerprint
against the university's trusted instructions before accepting it. Authenticate
using your authorized key/agent. Then exit the remote shell. The notebook uses
strict host-key checking and batch authentication so a hidden password prompt
cannot stall a cell.

Set the following **before starting Jupyter**, replacing the placeholders. In
PowerShell:

```powershell
$env:CSE4099_DATA_MODE = 'vm'
$env:CSE4099_SSH_TARGET = 'YOUR_SSH_ALIAS'
$env:CSE4099_REMOTE_DATASET = '/datasets/wikipedia-topics/enwiki-chess-openings-9f1e378bd7db'
$env:CSE4099_SOURCE_KIND = 'hdfs'
$env:CSE4099_EXPECTED_SHA256 = '9f1e378bd7dbf5be2f7e981567479a672b249e6e13337d9259aa227453d71141'
# Optional when your SSH config/agent does not select the right key:
$env:CSE4099_SSH_KEY = "$env:USERPROFILE/.ssh/YOUR_KEY_FILENAME"
python -m notebook
```

In Bash/zsh use `export NAME='value'` for the same variables. An SSH config
alias can carry your private host/account/port settings. Do not put those
values, a password, or a private key into notebook source, outputs or Git.
The published helper accepts a simple alias or `user@host`; custom ports belong
in your SSH config. Restore fixture mode with `CSE4099_DATA_MODE=fixture`.

The data-access cell downloads a local copy under ignored `data/week-11/`.
It verifies bytes, SHA-256, schema, IDs and count. Correct cached data is reused;
changed/partial caches fail rather than being overwritten. For a changed dataset
at the same source, use a new versioned source path and dataset ID.
The default data limit is 64 MiB and transfer timeout is 180 seconds per file.
VM mode requires the trusted expected hash, either through the environment
variable above or `EXPECTED_SHA256` in the data-access cell. It is checked
against the downloaded manifest and bytes, including on cache reuse. Obtain it
from the instructor rather than trusting a server-supplied manifest alone.

## If your university account uses a password

Do not type the password into a notebook cell or share it with an assistant.
Use the normal interactive terminal login. A successful password login does
not automatically give a notebook noninteractive authentication.

If authorized key/agent authentication is unavailable, download the two files
interactively in a terminal, for example `scp YOUR_SSH_ALIAS:/approved/path/articles.jsonl
LOCAL_NEW_FOLDER/` and the corresponding manifest (VM files only). Then load
that directory in the data cell with:

```python
from notebook_support import load_dataset
manifest, articles = load_dataset(Path('YOUR_LOCAL_DATASET_FOLDER'),
                                  expected_sha256='INSTRUCTOR_PROVIDED_SHA256')
```

For HDFS-only data, ask for an approved VM export/download path or authorized
key/agent access. We have not tested a password-only university account. SSH
key authentication should be sufficient for Noah's prototype; password testing
requires the account holder to enter their own credentials interactively.

## Expected answers

| Synthetic pair | Exact word-2-shingle Jaccard |
| --- | ---: |
| Park / Park copy | 1.00 |
| Park / Garden | 0.75 |
| Park copy / Garden | 0.75 |
| Each of those / Night sky | 0.00 |

Four records give six comparisons and three pairs at the 0.5 threshold.
Park and Garden each contain seven shingles: six overlap and eight occur in
their union. These are fixture-specific answers, not expected real-topic scores.

## Shared chess-openings example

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

## Checks and remaining integration

Run `python -m unittest discover -s week-11/tests -v` for helper behavior tests.
Run `bash scripts/run-tests.sh` for the full repository suite on Linux/WSL.
For real notebook execution, install `nbformat`, `nbclient` and `ipykernel`, then
run `python week-11/scripts/check_notebooks.py`. That command checks the blank
starter, instructor key and completed-student path with real notebook kernels.

Max published the three topic datasets and tested ordinary-client read/write
permissions in #33. Noah then ran the notebook through his own account against
shared chess openings on December 13: the expected identity/hash/count/bytes
matched, and the completed analysis executed locally. No new Hadoop job,
permission change or Wikipedia download was needed.

The blank starter, key and completed-student copy also execute in fresh fixture
kernels. For the real-data check run `check_notebooks.py --vm` with the settings
above; it exercises both the instructor and completed-student paths.

Remaining course decisions: off-VM artifact backup, final assignment size and
topic policy, and whether MinHash/LSH is a required extension. Password-only
authentication is documented but has not been tested; key authentication works.
The read-only HDFS permissions prevent accidental writes under ordinary client
identities; this simple-auth cluster does not provide adversarial identity
isolation. See #33 for that limitation.

For Wiki audit findings and verification scope, see
[documentation audit](docs/wiki-audit.md). Related issue:
[#34](https://github.com/batmandoescalc/big_data/issues/34).
