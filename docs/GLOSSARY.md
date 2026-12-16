# Glossary

[Course home](../README.md) · [Code and results](REPOSITORY_GUIDE.md)

[Cluster](#cluster-and-hadoop) · [MapReduce](#mapreduce) · [Similarity](#similar-items) · [Evidence](#evidence-and-comparison) · [Streams and data](#streams-and-datasets)

## Classroom terms

| Term | Meaning in the exercise |
| --- | --- |
| Library | The read-only HDFS directory where the instructor publishes collections. Each version has its own folder. |
| Dataset ID | A label for one version. The end of the ID is the first 12 characters of the article file's SHA-256. Use the full fingerprint to check the file. |
| JSONL | JSON Lines. Each line in `articles.jsonl` holds one article, including its title, source link and text. |
| Staging | Copying both files to the instructor's HDFS home so the publisher can check them before sharing. |
| SSH | Secure Shell, the encrypted connection to the university machine. A saved SSH alias is a short name for that connection. |
| Kernel | The Python process that runs a notebook's code. Restarting it clears your Python variables. The Jupyter server can still pass on its original environment. |
| Cache | A saved local copy. The notebook checks the copy each time and downloads only when it has no saved copy for that source. |

## Cluster and Hadoop

| Term | Meaning in this repository | Week |
| --- | --- | --- |
| Hadoop | Software that lets several computers store files and share the work of processing them. | 1 |
| Virtual machine (VM) | A computer running in software on a physical host. Four VMs form this cluster. | 1 |
| Controller | The VM that coordinates the cluster. It runs the NameNode, ResourceManager and job clients. Workers run the map and reduce tasks. | 1-2 |
| Worker | One of the three VMs that store data and run tasks. Each runs a DataNode and a NodeManager. | 1-2 |
| HDFS | Hadoop Distributed File System. Splits files into large blocks and stores them across the workers. | 1-2 |
| Block | The unit HDFS stores and replicates. A mapper usually processes one block's worth of input. | 1-2 |
| NameNode | Controller service that records which blocks make up each file and which workers hold them. It stores metadata, not file contents. | 2 |
| DataNode | Worker service that stores the actual blocks and serves them to tasks. | 2 |
| Replication factor | How many copies HDFS keeps of each block. The installer sets this cluster to 2, so one worker can fail without losing data. | 2 |
| YARN | Yet Another Resource Negotiator. Decides which worker gets how much CPU and memory for each job. | 2 |
| ResourceManager | Controller service that accepts jobs and allocates containers across the workers. | 2 |
| NodeManager | Worker service that launches and monitors containers on its machine. | 2 |
| Container | A bounded slice of a worker's CPU and memory in which one map or reduce task runs. | 2-4 |
| ApplicationMaster | The first container of every YARN application. It requests the job's other containers and tracks its tasks. The queue limits how much memory all ApplicationMasters may use, which caps how many applications run at once. | 9 |
| Job client | The process that submits a job and waits for it, here the `hadoop jar` JVM. It runs on the machine that submitted the job (the controller), outside YARN's memory limits. | 9 |
| Simultaneous-connection limit | The SSH server's cap on connections that have not finished signing in (`MaxStartups`). Connections over the cap are reset. | 9 |
| RAM guard | The Week 9 launcher's rule that stops a stage when any VM has under 2 GiB of memory available. | 9 |
| Client budget | The launcher's check, before submitting, that the controller has room for one job client per job and still stays above the RAM guard. | 9 |

## MapReduce

| Term | Meaning in this repository | Week |
| --- | --- | --- |
| MapReduce | A way to split a calculation across machines. Mappers produce partial answers and reducers combine answers with the same key. | 1–2 |
| Mapper | Reads input records and emits key-value pairs, for example `(word, 1)`. | 2 |
| Shuffle and sort | The framework step that moves every pair with the same key to the same reducer, sorted by key. Usually the most expensive network step. | 1-2 |
| Reducer | Receives one key with all of its values and produces the final output for that key, for example a sum. | 2 |
| Combiner | Optional local reducer run on mapper output before the shuffle to shrink network traffic. Not used in the first word count; Week 5's one-job join uses one to pre-sum counts. | 1-2, 5 |
| Hadoop Streaming | Lets mappers and reducers be any program that reads stdin and writes stdout, which is how this study uses Python. | 2 |
| Reduce-side join | Both relations are tagged and shuffled by the join key; the reducer matches them. Needs buffering because value order is not guaranteed. | 3 |
| Map-side (replicated) join | A small table is copied to every mapper and joined in memory, so no reducer buffer or extra shuffle is needed. | 5 |
| Fixed overhead | Work such as starting a job and scheduling tasks that even a tiny input requires. The amount of data shuffled can grow with the input. | 3-5 |

## Similar items

| Term | Meaning in this repository | Week |
| --- | --- | --- |
| Jaccard similarity | Shared items divided by all distinct items across both sets. [Park and Garden](student/README.md#step-5-write-three-functions) share six of eight word pairs, so they score 0.75. | 4 |
| Shingle | A run of k consecutive words (or characters) from a document. A document becomes its set of shingles. | 4 |
| Shingle hash | Each shingle mapped to a stable 32-bit integer with crc32, never Python's salted `hash()`. Saves memory and keeps Hadoop tasks consistent. | 4 |
| Minhash signature | A short list of n minimum hash values per document. The fraction of matching positions estimates Jaccard similarity, so the full shingle set can be dropped. | 4 |
| Locality-sensitive hashing (LSH) | Groups similar signatures into the same buckets to narrow the search. It can miss matches or suggest false ones. | 4, 10 |
| Band and row | LSH splits each signature into b bands of r rows. Two documents become candidates if any whole band matches. | 4 |
| Candidate pair | A pair LSH proposes for checking. The pilot also compared all pairs separately to measure misses. | 4 |
| S-curve and threshold | The probability that a pair becomes a candidate, `1 - (1 - s^r)^b`, rises sharply near `(1/b)^(1/r)`. Choosing b and r trades false positives against false negatives. | 4 |
| Ground truth | The exact answer computed independently, used to measure what LSH found and missed. | 4 |

## Evidence and comparison

| Term | Meaning in this repository | Week |
| --- | --- | --- |
| Local reference | An independent non-Hadoop implementation (local scan or SQLite) whose output Hadoop must match exactly. | 2-5 |
| Canonicalized output | Results sorted and normalized so two implementations can be compared for exact equality. | 3, 5 |
| Median ratio | Median Hadoop runtime divided by median SQLite runtime at one input size; a value of 1 means equal elapsed times for the timed steps. The two commands include different preparation work. | 5 |
| Spark | A newer engine that keeps intermediate data in memory between steps and usually runs on HDFS and YARN. Discussed as an estimate. We did not measure Spark. | 3, 5 |

## Streams and datasets

| Term | Meaning in this repository | Week |
| --- | --- | --- |
| Sketch | A compact summary updated as events arrive. It trades some accuracy for bounded storage. | 7–9 |
| Bloom filter | A bit array used to test membership. A positive answer can be wrong. | 7–8 |
| Flajolet–Martin (FM) | Estimates how many different keys appeared by tracking unusually long runs of zero bits in hashed keys. Workers combine registers by taking maxima. | 7–9 |
| AMS | A sampling method for estimating the sum of squared frequencies. Frequent keys contribute disproportionately. | 7–8 |
| DGIM | Approximates the number of ones in a recent window of bits using buckets of increasing size. | 7–8 |
| Pageview | A request counted by Wikimedia. One hourly record can represent many views of one page. | 8 |
| Manifest | A file describing a dataset. A topic manifest records the article revisions needed for a rebuild. | 8, 10–11 |
| SHA-256 | A digest of file contents. Compare it with a trusted value to detect changed bytes. | 8, 10–11 |
| Precision | The fraction of proposed pairs that meet the threshold. The volcano search found 198 true matches in 365 proposals. | 4, 10 |
| Recall | The fraction of all qualifying pairs that the search found. It recovered 198 of 213 true matches. | 4, 10 |
| Fixture | A small, fixed input with known answers. The notebook includes four synthetic articles. | 11 |
