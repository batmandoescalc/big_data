#!/usr/bin/env python3
"""Run the whole Wikipedia pilot on the Hadoop controller, one step at a time.

Usage, from ~/week10 on the controller: python3 week-10/scripts/hadoop/assignment.py

Prints every command before it runs it and stops at the first failure. Run it
again to continue: finished copies are checked and kept, and each job writes to
a new HDFS folder. Nothing is overwritten or deleted.
"""

import glob
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time

DATASET = "enwiki-volcanoes-051d668567be"
REPO = Path(__file__).resolve().parents[3]
MANIFEST = REPO / "week-10" / "manifests" / (DATASET + ".json")
EXPECTED_PAIRS = REPO / "week-10" / "tests" / "fixtures" / "volcanoes-pairs.tsv"
LOCAL = REPO / "data" / "week-10" / DATASET
HDFS = "week-10/volcanoes"  # relative HDFS paths start at your own HDFS home
WEEK4 = REPO / "week-04" / "scripts"


def step(title):
    print("\n== " + title, flush=True)


def run(*command):
    print("$ " + " ".join(shlex.quote(str(part)) for part in command), flush=True)
    if subprocess.run([str(part) for part in command]).returncode:
        sys.exit("STOPPED: that command failed. Fix it, then run this script again.")


def read(*command):
    """Return a command's output, or None if it failed."""
    print("$ " + " ".join(shlex.quote(part) for part in command), flush=True)
    result = subprocess.run(command, stdout=subprocess.PIPE)
    return result.stdout if result.returncode == 0 else None


def require(ok, message):
    print(("PASS  " if ok else "FAIL  ") + message, flush=True)
    if not ok:
        sys.exit("STOPPED")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def require_free_cluster():
    applications = read("yarn", "application", "-list") or b""
    require(b"RUNNING] and tags: []):0" in applications, "the cluster answers and no other job is running")


def streaming_jar():
    home = os.environ.get("HADOOP_HOME")
    if not home:
        sys.exit("Set HADOOP_HOME by sourcing /etc/profile.d/hadoop.sh first.")
    jars = glob.glob(home + "/share/hadoop/tools/lib/hadoop-streaming-*.jar")
    if len(jars) != 1:
        sys.exit("Expected one Hadoop Streaming jar under HADOOP_HOME, found {}".format(len(jars)))
    return jars[0]


def hadoop_job(name, *arguments):
    """Run one Streaming job and return its output lines, sorted."""
    require_free_cluster()
    output = "week-10/{}-{}".format(name, time.strftime("%Y%m%d-%H%M%S"))
    jar = streaming_jar()
    # The shared staging folder is not writable by students, so stage at home.
    staging = "/user/{}/.staging".format(read("id", "-un").decode().strip())
    run("hadoop", "jar", jar, "-D", "yarn.app.mapreduce.am.staging-dir=" + staging, *arguments,
        "-input", HDFS + "/articles.jsonl", "-output", output)
    found = read("hdfs", "dfs", "-cat", output + "/part-*")
    require(found is not None, "read the job's output from " + output)
    return sorted(set(found.splitlines()))


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    streaming_jar()
    step("1 of 5: is the cluster free?")
    require_free_cluster()

    step("2 of 5: get the dataset (about 7 minutes the first time)")
    if not (LOCAL / "articles.jsonl").exists():
        run("python3", REPO / "week-10/scripts/wiki_topic_dataset.py", "rebuild",
            "--manifest", MANIFEST, "--out", LOCAL)
    local = (LOCAL / "articles.jsonl").read_bytes()
    require(sha256(local) == manifest["articles_sha256"], "the file matches its manifest")

    step("3 of 5: copy it to HDFS")
    run("hdfs", "dfs", "-mkdir", "-p", HDFS)
    for path in (LOCAL / "articles.jsonl", MANIFEST):
        name = HDFS + ("/manifest.json" if path == MANIFEST else "/articles.jsonl")
        if read("hdfs", "dfs", "-test", "-e", name) is None:
            run("hdfs", "dfs", "-put", path, name)
        copy = read("hdfs", "dfs", "-cat", name)
        require(copy == path.read_bytes(), name + " in HDFS matches")

    step("4 of 5: count the articles with Hadoop")
    lines = hadoop_job("line-count", "-D", "mapreduce.job.reduces=1", "-mapper", "cat", "-reducer", "wc -l")
    require([int(line) for line in lines] == [manifest["article_count"]],
            "Hadoop counted {} articles".format(manifest["article_count"]))

    step("5 of 5: find candidate pairs with MinHash and LSH")
    scripts = [REPO / "week-10/scripts/hadoop/article_mapper.py", WEEK4 / "shingle.py",
               WEEK4 / "minhash.py", WEEK4 / "lsh.py", WEEK4 / "hadoop/lsh_reducer.py"]
    # 3-word shingles, 25 bands of 4 rows, seed 4099: the Week 4 settings.
    pairs = hadoop_job("pairs", "-D", "mapreduce.job.reduces=3", "-files", ",".join(map(str, scripts)),
                       "-cmdenv", "PYTHONPATH=.", "-mapper", "python3 article_mapper.py 3 25 4 4099",
                       "-reducer", "python3 lsh_reducer.py")
    expected = sorted(EXPECTED_PAIRS.read_bytes().splitlines())
    require(pairs == expected, "Hadoop found {} pairs; the laptop found {}".format(len(pairs), len(expected)))
    print("\nALL 5 STEPS PASS")


if __name__ == "__main__":
    main()
