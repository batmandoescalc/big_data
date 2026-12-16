# Contributing

This repository records an independent study, so a contribution should be
both technically correct and explainable by the student who submits it.

## Workflow

1. Start from the current `dev` branch and create a descriptively named branch.
2. Keep one topic per commit where practical.
3. Run `bash scripts/run-tests.sh` before pushing. GitHub runs the same
   checks on every pull request; do not merge while they fail. Its summary
   page shows the same plain-English report. Give each new test class a
   one-line docstring saying what it proves, because the report uses it.
4. Document inputs, outputs, limitations, and observed results.
5. Open a pull request into `dev` for weekly work. Periodic reviewed
   checkpoints merge `dev` into `main`.
6. Request review and leave the final checkpoint unmerged until reviewers have
   examined it.

## Reproducibility expectations

- Record data provenance and checksums where available.
- Keep preparation time separate from query/runtime measurements.
- Preserve failed experimental evidence when it explains a design change.
- Compare distributed output with an independent implementation when possible.
- Avoid performance claims that extend beyond the measured machines and data.

## Safety and privacy

Never commit passwords, authentication prompts, SSH private keys, personal
identifiers, internal hostnames or IP addresses, large datasets, generated
databases, or private logs. The existing Hadoop cluster is already provisioned;
do not rerun the fresh-node installer or reformat storage.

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
fresh kernels. Executed copies stay in the ignored runtime directory. Use
the [design records](docs/adr/) for the reasons behind the implementation.
