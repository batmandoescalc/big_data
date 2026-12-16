# Big data on four Hadoop machines

How much work can a small cluster handle, and how do we know its answers
are right? This CSE 4099 independent study follows Apollo 11 transcripts
and Wikipedia data from local reference calculations to distributed jobs.
The [study guide](docs/REPOSITORY_GUIDE.md) maps all eleven weeks to code
and results. The [wiki](https://github.com/batmandoescalc/big_data/wiki)
explains the experiments and their limits.

**Teaching this course?** [Set up a shared Wikipedia topic](docs/INSTRUCTOR_GUIDE.md).
Use the existing chess dataset or collect a category once and publish it
for the class. Students download a verified copy and do the analysis locally.

## Try the student exercise

Start with the [student notebook](week-11/notebooks/student.ipynb).
The repository includes four short synthetic articles. Once Jupyter is
installed, the exercise works offline with no university account.

1. Clone the repository and open a terminal at its root. With Python 3.12
   on macOS, Linux or WSL, run the following commands.

   ```bash
   python3 -m venv .venv
   .venv/bin/python -m pip install notebook
   CSE4099_DATA_MODE=fixture .venv/bin/python -m notebook week-11/notebooks/student.ipynb
   ```

2. Restart the kernel and run all cells. Check that four articles load.
   **INCOMPLETE** marks functions for you to write.
3. Compare *Park* with *Park copy*. Every adjacent pair of words matches,
   so their Jaccard similarity is 1. In *Garden*, the last word changes.
   Six pairs still match out of eight distinct pairs, giving 0.75.
   Use the [worked example](week-11/notebooks/instructor-key.ipynb) to
   check all six article comparisons.

The [notebook guide](week-11/README.md) also covers two optional paths.
Authorized students can download a verified dataset from university
storage and analyze it locally. The [topic demo](week-11/notebooks/choose-a-wikipedia-topic.ipynb)
collects new articles from Wikipedia over the internet. Neither submits a
Hadoop job. The public solutions make these practice materials. Use fresh
questions for graded work.

## What the experiments showed

| Question | Observation | Limit |
| --- | --- | --- |
| Did distributed processing change the answer? | The [word count](week-02/README.md) matched every local count across 355,040 words. The [relational join](week-03/README.md) matched SQLite on 8,420 utterances. | Agreement checks correctness. The [scaling study](week-05/README.md) timed different work in the two engines. |
| Can an estimate save network traffic? | On [one day of pageviews](week-08/README.md), the distinct-count sketch shuffled about 0.95 MB versus 2.71 GB for exact counting, with 3.26% error. | The error depends on the input and sketch. Upstream files have changed since the run. |
| What limited simultaneous jobs? | At [30 submissions](week-09/README.md), the controller ran low on memory. Sixteen jobs completed and fourteen were cancelled. | Two people launched the jobs. This does not measure a class of 30 students. |
| Can we rebuild a topic dataset? | [Volcanoes](week-10/README.md) rebuilt byte for byte. Local and Hadoop runs produced the same 365 candidate pairs. | Candidate pairs still need similarity checks. Other topics may behave differently. |

## Check the code

Run `bash scripts/run-tests.sh` from the repository root with Git, Bash
and Python 3.9 or newer. Four process-control checks require Linux tools
including `setsid` and are marked skipped on a stock Mac. The core tests use the standard library and small inputs.
They do not contact the cluster. [Contributing](CONTRIBUTING.md) covers
notebook checks, reviews and cluster safety. The existing VMs are already
provisioned. Never run the fresh-node installer on them.
