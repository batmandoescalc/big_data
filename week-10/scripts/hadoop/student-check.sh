#!/usr/bin/env bash
# Check a published dataset as a made-up student who owns nothing and is in no group.
#
# Usage, on the Hadoop controller: bash student-check.sh DATASET_ID
# Works because this cluster trusts the user name a client gives
# (hadoop.security.authentication=simple). It reads the dataset, compares the
# fingerprint with the manifest, then tries to add, rename and append. Every
# write must be refused. It does not try to delete: delete needs the same
# WRITE permission on the folder that the add and rename attempts show is denied.
source /etc/profile.d/hadoop.sh
export HADOOP_USER_NAME=student_check
B="/datasets/wikipedia-topics/${1:?dataset id}"
echo "identity: $HADOOP_USER_NAME   groups: [$(hdfs groups | cut -d: -f2 | xargs)]"
hdfs dfs -ls "$B"
hdfs dfs -test -r "$B/articles.jsonl" && echo READ_OK
echo "sha256 as student: $(hdfs dfs -cat "$B/articles.jsonl" | sha256sum | cut -d' ' -f1)"
echo "manifest says:     $(hdfs dfs -cat "$B/manifest.json" | python3 -c 'import json,sys;print(json.load(sys.stdin)["articles_sha256"])')"
hdfs dfs -test -w "$B" || echo DIR_NOT_WRITABLE
hdfs dfs -test -w "$B/articles.jsonl" || echo FILE_NOT_WRITABLE
hdfs dfs -test -w /datasets/wikipedia-topics || echo PARENT_NOT_WRITABLE
echo "-- try to add a file in the dataset folder"
hdfs dfs -touchz "$B/student-was-here" 2>&1 | tail -1
echo "-- try to add a file next to it"
hdfs dfs -touchz /datasets/wikipedia-topics/student-was-here 2>&1 | tail -1
echo "-- try to rename the data file"
hdfs dfs -mv "$B/articles.jsonl" "$B/renamed.jsonl" 2>&1 | tail -1
echo "-- try to rename the dataset folder"
hdfs dfs -mv "$B" /datasets/wikipedia-topics/renamed 2>&1 | tail -1
echo "-- try to add text to the data file"
echo x | hdfs dfs -appendToFile - "$B/articles.jsonl" 2>&1 | tail -1
unset HADOOP_USER_NAME
echo "-- after: listing and fingerprint as me"
hdfs dfs -ls /datasets/wikipedia-topics "$B"
echo "sha256 after: $(hdfs dfs -cat "$B/articles.jsonl" | sha256sum | cut -d' ' -f1)"
