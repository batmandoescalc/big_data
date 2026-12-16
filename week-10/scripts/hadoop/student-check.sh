#!/usr/bin/env bash
# Operator check on the controller. This simulates a student under simple
# authentication. It never writes and cannot prove that a real login works.
set -euo pipefail
if [[ $# != 1 || ! $1 =~ ^enwiki-[a-z0-9-]+-[0-9a-f]{12}$ ]]; then
  echo "Usage: bash student-check.sh DATASET_ID" >&2
  exit 2
fi
source /etc/profile.d/hadoop.sh
[[ $(hdfs getconf -confKey hadoop.security.authentication) == simple ]] || {
  echo "This simulated check requires simple authentication." >&2
  exit 1
}
export HADOOP_USER_NAME=student_check
B="/datasets/wikipedia-topics/$1"
hdfs dfs -ls "$B"
got=$(hdfs dfs -cat "$B/articles.jsonl" | sha256sum | cut -d' ' -f1)
expected=$(hdfs dfs -cat "$B/manifest.json" | python3 -c 'import json,sys; m=json.load(sys.stdin); print(m["dataset_id"], m["articles_sha256"])')
[[ "$expected" == "$1 $got" && "${1##*-}" == "${got:0:12}" ]] || {
  echo "FAIL: dataset ID or article fingerprint mismatch." >&2
  exit 1
}
echo "READ_OK $1 $got"
for path in "$B" "$B/articles.jsonl" "$B/manifest.json" /datasets/wikipedia-topics; do
  status=0
  message=$(hdfs dfs -test -w "$path" 2>&1) || status=$?
  if [[ "$status" == 0 ]]; then
    echo "FAIL: $path is writable by the simulated student." >&2
    exit 1
  fi
  if [[ "$status" != 1 || -n "$message" ]]; then
    echo "FAIL: cannot check write access to $path. $message" >&2
    exit 1
  fi
  echo "NOT_WRITABLE $path"
done
