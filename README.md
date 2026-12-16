# Big data on four Hadoop machines

How do you find similar articles without comparing every possible pair?
Our CSE 4099 independent study follows that question through Apollo 11
transcripts, Wikipedia and a Hadoop cluster with one controller and three workers.

**Noah Steinberg and Maxwell Hawksby** · Supervised by Matthew Lamoureux

| I want to… | Start here |
| --- | --- |
| Teach a class | [Instructor guide](docs/instructor/README.md) · Choose a topic, verify the shared copy and send the assignment. |
| Do the exercise | [Student guide](docs/student/README.md) · Start with four articles on your computer. No university login needed. |
| Review the study | [Eleven weeks of findings](https://github.com/batmandoescalc/big_data/wiki) · [Code and results by week](docs/REPOSITORY_GUIDE.md) · [Glossary](docs/GLOSSARY.md) |

## Try the student exercise

How similar are these two sentences? Count the pairs of neighboring words
they share. Divide by the number of different pairs across both sentences.

![“Red dogs chase blue balls in the park” and the same sentence ending in “garden” share six word pairs. Only “the park” and “the garden” differ, so 6 of 8 match for a score of 0.75.](docs/student/images/word-pairs.svg)

[Open the starter](week-11/notebooks/student.ipynb) to see the questions.
[Run it on your computer](docs/student/README.md) to write the three functions.
Once it works, [load the collection your instructor assigned](docs/student/02-shared-data.md).
The analysis runs on your laptop. The instructor manages the shared articles.

## What we found

| Question | Result | What the result tells us |
| --- | --- | --- |
| Can we trust the distributed answers? | [355,040 words](week-02/README.md) and [8,420 joined rows](week-03/README.md) matched local checks. | Correctness held. The [timing study](week-05/README.md) included different preparation steps. |
| Can we send less data between machines? | [A compact summary](week-08/README.md) moved 0.95 MB instead of 2.71 GB. | The estimated count was 3.26% high on that day’s data. |
| Can two users submit 30 jobs? | [16 completed and 14 were cancelled](week-09/README.md). | The controller ran low on memory. We did not test 30 separate students. |
| How good was the article search? | [Both implementations proposed the same 365 pairs](week-10/README.md) among 3,406 volcano articles. Exact comparison confirmed 198 and found 15 more. | [163 of the 198 matches](week-10/docs/cluster-pilot.md#what-did-the-search-match) paired two list pages with at most 20 words each after cleaning. |

## Check the code

From the repository folder with Git, Bash and Python 3.9 or newer, run

```bash
bash scripts/run-tests.sh
```

Look for **GREEN**. The tests use small local inputs and never contact the
cluster. Four process checks need Linux tools and can skip on macOS.
[Contributing](CONTRIBUTING.md) covers notebook verification, reviews and
cluster safety. The university machines are already configured.
