# Teach with a shared Wikipedia collection

[Course home](../../README.md) · [Student guide](../student/README.md) · [Worked example](../../week-11/notebooks/instructor-key.ipynb)

You choose the articles. Everyone in class downloads the same version and
compares the text on their own computer. Students never need to collect
articles, publish files or submit a Hadoop job.

![An article travels from Wikipedia to the instructor’s collection, then to the read-only university library. Students compare articles on their own laptops.](images/article-journey.svg)

| What you want to do | Start here |
| --- | --- |
| Teach without university access | [Run the four practice articles](../student/README.md). Compare *Park* and *Garden* by hand. |
| Use an existing topic | [Connect below](#connect-to-the-controller), then [verify the collection](02-verify.md). Try chess openings first. |
| Add a new topic | [Connect below](#connect-to-the-controller), then [collect and publish](01-collect.md). |

## What students learn

Two articles can share most of their wording without being identical.
Students write three functions to split text into words, group neighboring
words and compare the groups. Six shared word pairs out of eight distinct
pairs give a **Jaccard similarity** of 0.75.

The [worked example](../../week-11/notebooks/instructor-key.ipynb) is public.
For graded work, give a fresh question and keep the answers private.

For a first lesson, ask students to finish [installation](../student/README.md#step-2-install-jupyter-once)
before class. Start with the two sentences by hand, then run the notebook.
Ask for one identical pair, one partial match and one pair with no overlap.
Students keep their practice answers for the next lesson.

## Before a class uses the library

- **Arrange access.** Ask the course supervisor who administers the VMs.
  Confirm when accounts will be ready, the approved network, controller
  address, host fingerprint and key setup instructions. [UConn ITS](https://its.uconn.edu/)
  can help with NetID and VPN issues. The VM administrator handles cluster access.
- **Agree on responsibilities.** You select and approve the collection.
  Confirm who can publish it as `hadoop`, the account that owns the shared files.
  Ask the administrator about resets and where to back up the two files off the VM.
- **Rehearse.** Have every student [test login without a prompt](../student/02-shared-data.md#step-1-test-your-connection-before-class).
  Stagger the first downloads. We have not tested a whole class at once.
  Keep the four practice articles ready if access fails. If the university
  approves a separate file transfer, rehearse the [local folder steps](../../week-11/README.md#password-only-accounts)
  with both files and the same trusted fingerprint.

## Connect to the controller

The **controller** is the university virtual machine (VM) you sign into.
**HDFS** is the shared filesystem behind it. Think of your VM folder as
your desk and HDFS as the library. A file on your desk is still private.

1. Join the approved university network or VPN. Open a terminal on your
   computer. Replace `YOUR_SSH_ALIAS` with your SSH connection name or
   `YOUR_NETID@CONTROLLER_HOST` using the address your administrator gave you.

   ```text
   ssh YOUR_SSH_ALIAS
   ```

   Check any new host fingerprint against the university's instructions.
   If you need a key, follow [SSH setup](../../week-01/docs/ssh-access.md).

2. In the **controller terminal**, get the course files once.

   ```bash
   git clone https://github.com/batmandoescalc/big_data.git
   cd big_data
   ```

   If you already have the current copy, use `cd big_data`. Keep this
   terminal open. Run the remaining commands here until the student check.

3. Load Hadoop and list the library.

   ```bash
   source /etc/profile.d/hadoop.sh
   python3 --version
   hdfs dfs -ls /datasets/wikipedia-topics
   ```

   Expect Python 3.9 or newer and an `enwiki-…` folder for each published
   version. Ignore unfinished `_incoming-…` folders.
   Stop on a connection or permission error. The cluster is already installed.

   **No such file or directory?** Ask the operator whether this is a first
   setup or a reset. If a reset lost the library, locate the approved backups.
   For the three collections below, [recover the saved files](../../week-10/README.md#recover-the-three-collections).
   Have the operator [check access](01-collect.md#step-1-check-access), set
   `out` to each recovered folder on the controller and
   [review and publish it](01-collect.md#step-3-review-what-the-class-will-read).

   For a confirmed first setup, [publish the first topic](01-collect.md).
   The publisher creates the shared folder.

## Choose a collection

| Topic | Articles | Version on the shelf |
| --- | ---: | --- |
| Chess openings | 183 | [enwiki-chess-openings-9f1e378bd7db](../../week-10/manifests/enwiki-chess-openings-9f1e378bd7db.json) |
| Machine learning | 2,059 | [enwiki-machine-learning-f3d1fd600c62](../../week-10/manifests/enwiki-machine-learning-f3d1fd600c62.json) |
| Volcanoes | 3,406 | [enwiki-volcanoes-051d668567be](../../week-10/manifests/enwiki-volcanoes-051d668567be.json) |

**Already listed?** Open the version link above. Its manifest is the recipe
for that collection. Preview the first 30 titles under `pages`, then
[verify and assign it](02-verify.md). You can skip collection entirely.

**New subject?** [Collect and publish a topic](01-collect.md).
