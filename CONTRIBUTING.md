# Contributing

This repository records an independent study, so a contribution should be
both technically correct and explainable by the student who submits it.

## Find the right file

The [study map](docs/REPOSITORY_GUIDE.md) links the experiments to their
source, tests and results. Each week keeps its own scripts and evidence.
[Design records](docs/adr/) explain decisions that affect several weeks.

- Change the [notebook generator](week-11/scripts/build_notebooks.py) before
  regenerating the starter and key. Save student edits elsewhere first.
- Keep the [instructor steps](docs/instructor/README.md) and
  [student steps](docs/student/README.md) aligned with the commands they run.
- Keep research interpretation in the [wiki](https://github.com/batmandoescalc/big_data/wiki).
  Link to source on `main` once a change lands. Preserve historical commit links.

## Workflow

1. Start a short-lived branch from an up-to-date `main`.
2. Keep one topic per commit. Document inputs, observed results and limitations.
3. Run `bash scripts/run-tests.sh` before pushing. Add a one-line description
   to each new test class so the report explains what it proves.
4. Open a pull request into `main`. Request review and wait for reviewers
   to examine it. Merge only once the checks pass. Retire the branch after merge.

## Reproducibility expectations

- Record data provenance and checksums where available.
- Keep preparation time separate from query/runtime measurements.
- Preserve failed experimental evidence when it explains a design change.
- Compare distributed output with an independent implementation when possible.
- Avoid performance claims that extend beyond the measured machines and data.

## Safety and privacy

Never commit passwords, authentication prompts, SSH private keys, personal
identifiers, internal hostnames or IP addresses, large datasets, generated
databases, or private logs.

## Before a live run

The existing VMs already hold course data. Never run the fresh-node
installer there, format a disk or NameNode, or change Hadoop configuration,
firewall rules or SELinux. Only use the approved university network and
your authorized account. SSH access and HDFS write access are separate.

Run a live job only when explicitly requested. First check registered workers,
HDFS health, capacity and other applications. Coordinate with other users.
Write to a new HDFS path on each run. Never overwrite or delete an existing
path. Keep hostnames, identifiers, fingerprints, local access settings, data
and private notebook output outside Git. Publish only sanitized evidence.

## Local verification

Keep core scripts compatible with Python 3.9 on the cluster. CI also checks
Python 3.12. Test the offline exercise in a Python 3.12 virtual environment
from the repository root with the following commands.

```bash
python -m pip install nbformat nbclient ipykernel
python week-11/scripts/check_notebooks.py
```

This runs the blank starter, worked example and a completed student copy in
fresh kernels. Executed copies stay in the ignored runtime directory. The blank starter reports `INCOMPLETE`. Both completed runs check all six pairs.
