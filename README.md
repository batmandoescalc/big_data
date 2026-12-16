# Big Data Hadoop Cluster Study

This repository supports a CSE 4099 independent study focused on deploying,
observing, and testing a small Hadoop cluster for large-scale data processing.
The initial work connects the distributed-file-system and MapReduce concepts in
*Mining of Massive Datasets* to a four-node RHEL 9 environment.

## Current phase

The current draft adds a [student notebook](week-11/README.md): download a
verified dataset from a VM, then analyze it on the student's own computer.
It includes an offline fixture, unfinished student functions and a separate
instructor key. Shared chess-openings access was verified from a second real
student account on December 13; see the Week 11 instructions for settings.
The Week 10 acquisition/Hadoop pilot remains under review in
[#31](https://github.com/batmandoescalc/big_data/pull/31),
[#32](https://github.com/batmandoescalc/big_data/pull/32) and
[#33](https://github.com/batmandoescalc/big_data/pull/33).
Start with the [Wiki findings](https://github.com/batmandoescalc/big_data/wiki)
or [repository guide](docs/REPOSITORY_GUIDE.md) for the earlier experiments.

## Getting started

You do not need cluster access to read the study or run its unit tests.

1. Install Git and Python 3. No third-party Python packages are required for
   the core test suites.
2. Clone the repository and enter its directory.
3. Read the [repository guide](docs/REPOSITORY_GUIDE.md) to choose a topic.
   Unfamiliar terms are defined in the [glossary](docs/GLOSSARY.md).
4. Run every local check from the repository root:

   ```bash
   bash scripts/run-tests.sh
   ```

   This discovers each `week-*/tests` suite, syntax-checks the tracked shell
   scripts, and prints a plain-English GREEN or RED report of what each group
   of tests checks and what, if anything, failed. To run one week alone, use
   `python3 -m unittest discover -s week-04/tests -v`.

The tests use small fixtures and do not contact the university machines. The
same checks run automatically on GitHub for every push and pull request to
`dev` and `main`, under Python 3.9 (the cluster's version) and 3.12. Run
the full suite on Linux, macOS, or WSL because the installer-guard tests use
Unix account and filesystem features that native Windows Python does not have.
Cluster commands require authorized university access and an already
provisioned environment. Do not run the provisioning script on the existing
cluster. Do not commit datasets, credentials, SSH keys, internal hostnames,
authentication output, or private run logs.

For contributors, [CONTRIBUTING.md](CONTRIBUTING.md) explains the branch,
testing, review, and data-safety workflow.

## Intended architecture

| Role        | Hadoop services                         |
| ---         | ---                                     |
| Controller  | HDFS NameNode and YARN ResourceManager  |
| Worker 1    | HDFS DataNode and YARN NodeManager      |
| Worker 2    | HDFS DataNode and YARN NodeManager      |
| Worker 3    | HDFS DataNode and YARN NodeManager      |

The installer now keeps controller and worker services separate. Software is
installed on all four VMs, and the distributed storage and MapReduce acceptance
test passed.
See [the cluster setup notes](week-02/docs/cluster-setup.md).

## Coursework by week

- [Week 1](week-01/README.md): distributed-system foundations and
  [SSH access](week-01/docs/ssh-access.md).
- [Week 2](week-02/README.md): Hadoop setup, Apollo 11 transcripts, our
  word-count program, tests, and supporting documentation.
- [Week 3](week-03/README.md): relational data preparation, natural join,
  grouping and aggregation, SQL comparison, runtime evidence, and Spark research.
- [Week 4](week-04/README.md): shingling, minhash, LSH, and finding replayed
  passages in the Apollo 11 transcripts, locally and on Hadoop.
- [Week 5](week-05/README.md): join redesign, shared timing evidence,
  Wikipedia scaling, SQLite/Hadoop comparison, and a Spark estimate.
- [Week 6](week-06/README.md): midsemester organization, branch reconciliation,
  newcomer documentation, and the `dev`-to-`main` checkpoint.
- [Week 7](week-07/README.md): Bloom filters, Flajolet--Martin, AMS, DGIM,
  bounded-stream verification, Hadoop merge design, and cluster safety. FM was
  chosen for Hadoop because partition-local trailing-zero registers merge
  exactly with a small, associative `max` operation; AMS and DGIM require
  global sampling or ordering that basic MapReduce does not preserve.
- [Week 8](week-08/README.md): sketch/exact comparisons on real Wikipedia
  pageviews, runtime/memory evidence and the DGIM boundary correction.
- [Week 9](week-09/README.md): capped exact-state memory failures, bounded FM
  memory, verified Hadoop bursts, and a synchronized two-user experiment launcher.
- Week 10: topic-based article acquisition and a Hadoop pilot, currently in
  the linked review PRs above.
- [Week 11](week-11/README.md): student VM-download/local-analysis notebooks,
  instructor key, verified access helper and documentation audit.

Each week's overview is its `README.md`; supporting material lives under that
week's `docs/`, `scripts/`, and `tests/` directories as needed. Ignored `data/`
and `.local/` directories remain at the repository root for local datasets and
private access configuration.

## Provisioning safety

Run `sudo bash week-02/hadoop-poc-rhel9.sh --check` to validate settings without installation.
The installer is for fresh nodes only. Before installing, establish:

- The actual controller and worker hostnames.
- Student `sudo` permissions.
- The filesystem and mount point intended for the separate data disk.
- Whether Hadoop or HDFS data already exists.
- The planned dedicated controller and three worker roles.
- The narrow firewall rules needed between the four nodes.

The installer requires a separately mounted data filesystem, rejects existing
Hadoop data and installations, and does not force NameNode formatting. It does
not disable the firewall, change SELinux, or configure SSH trust. A partially
completed installation requires inspection before continuing; rerunning this
fresh-node installer is not an upgrade or recovery procedure.

## Weekly workflow

Work should be developed on a named branch, reviewed through a pull request,
and accompanied by a concise wiki entry. Secrets, credentials, SSH keys,
authentication output, internal IP addresses, and personal identifiers must not
be committed.
