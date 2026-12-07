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

This is a draft teaching template. The bundled four-record fixture is original
synthetic text, not a Wikipedia dataset. The shared course path still needs to
be supplied; a successful private-account transfer is not proof of class access.

## Start without VM access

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

## VM access: configure once in your own terminal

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
$env:CSE4099_REMOTE_DATASET = '/approved/absolute/dataset/path'
$env:CSE4099_SOURCE_KIND = 'file'  # or 'hdfs'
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
The manifest establishes internal consistency; obtain its expected identity/hash
from the instructor rather than treating any server-supplied manifest as trusted.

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
manifest, articles = load_dataset(Path('YOUR_LOCAL_DATASET_FOLDER'))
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

## Checks and remaining integration

Run `python -m unittest discover -s week-11/tests -v` for helper behavior tests.
Run `bash scripts/run-tests.sh` for the full repository suite on Linux/WSL.
For real notebook execution, install `nbformat`, `nbclient` and `ipykernel`, then
run `python week-11/scripts/check_notebooks.py`. That command checks the blank
starter, instructor key and completed-student path with real notebook kernels.

Max's integration checklist:

- Provide an approved shared read-only location for both dataset files. A VM
  filesystem export is simplest for interactive downloads; HDFS also works with
  the helper when the student identity has read/traverse access.
- Record the source kind, versioned path, dataset ID, expected hash and byte size
  in the course catalog. Keep private endpoint/account details in private access
  instructions. Use a dataset below this notebook's size limit.
- Give a second ordinary student account access and test its download. Do not
  assume access to an owner's private home proves shared availability.
- Supply off-VM backup/recovery and the dataset attribution/license information.
- After that, rerun the same notebooks against the shared real topic. This work
  does not change permissions or choose a shared administrative location.

December 7 verification: all 169 repository tests and 14 shell checks passed
in WSL. The blank starter, instructor key and completed-student copy executed
in fresh Windows notebook kernels. The instructor notebook also downloaded the
synthetic fixture through live SSH; the HDFS download mode was checked separately.
The real shared-topic dataset remains pending. See the audit below for details.

For Wiki audit findings and verification scope, see
[documentation audit](docs/wiki-audit.md). Related issue:
[#34](https://github.com/batmandoescalc/big_data/issues/34).
