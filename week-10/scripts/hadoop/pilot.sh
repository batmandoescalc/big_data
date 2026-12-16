#!/usr/bin/env bash
# Grader for the Week 10 cluster pilot. The student runs each step by hand on the
# Hadoop controller, then this checks the result. run-pilot.sh sends it there.
#
# Usage: bash pilot.sh STEP...   Stops at the first step that fails.
#   2  the cluster is healthy and idle
#   3  the rebuilt dataset has the manifest's SHA-256
#   4  the copy in HDFS has the same SHA-256
#   5  the Hadoop jobs counted every article and found the laptop's pairs
#   6  list what the pilot left behind
#
# Reads only: it writes no file, starts no job, and deletes nothing.
set -uo pipefail

dataset=enwiki-volcanoes-051d668567be
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
manifest="$repo/week-10/manifests/$dataset.json"
student="$HOME/week10"
articles="$student/data/week-10/$dataset/articles.jsonl"
expected_pairs="$repo/week-10/tests/fixtures/volcanoes-pairs.tsv"

step=""
failures=0
check() { # check NAME GOT COMMAND...: PASS when GOT was read and the command succeeds
  local name="$1" got="$2"
  shift 2
  if [ -n "$got" ] && "$@"; then
    echo "PASS  $name: $got"
  else
    echo "FAIL  $name: ${got:-could not read}"
    failures=$((failures + 1))
  fi
}

summary() {
  if [ "$failures" -eq 0 ]; then
    echo "SUMMARY: PASS step $step | $1"
  else
    echo "SUMMARY: FAIL step $step | $1"
    exit 1
  fi
}

# The values in brackets were read on 2026-11-30 (pull request #31).
look() {
  local report nodes apps workers running missing corrupt under free
  report="$(hdfs dfsadmin -report 2>&1)" || { echo "FAIL  hdfs dfsadmin -report"; exit 1; }
  nodes="$(yarn node -list 2>&1)" || { echo "FAIL  yarn node -list"; exit 1; }
  apps="$(yarn application -list 2>&1)" || { echo "FAIL  yarn application -list"; exit 1; }
  printf '%s\n' "$report" "$nodes" "$apps"
  echo

  # An ordinary account may read these totals but not the per-worker list,
  # so "workers" counts the YARN workers.
  block_count() { awk -F': *' -v name="$1" '{gsub(/^[ \t]+/, "", $1)} $1 == name {print $2; exit}' <<< "$report"; }
  workers="$(awk '$2 == "RUNNING" {n++} END {print n+0}' <<< "$nodes")"
  running="$(sed -n 's/^Total number of applications .*:\([0-9][0-9]*\)$/\1/p' <<< "$apps")"
  missing="$(block_count "Missing blocks")"
  corrupt="$(block_count "Blocks with corrupt replicas")"
  under="$(block_count "Under replicated blocks")"
  free="$(block_count "DFS Remaining")"

  check "Workers running [3]" "$workers" [ "$workers" = 3 ]
  check "Other applications running [0]" "$running" [ "$running" = 0 ]
  check "Missing blocks [0]" "$missing" [ "$missing" = 0 ]
  check "Corrupt blocks [0]" "$corrupt" [ "$corrupt" = 0 ]

  # The totals above can read 0 while a block is lost, so ask fsck too. It stops
  # at the first private folder, hence one run per top-level folder.
  local folders folder result status healthy=0 damaged=0 unreadable=0 datasets=no results=no
  folders="$(hdfs dfs -ls -C /)" || { echo "FAIL  cannot list HDFS root"; exit 1; }
  while IFS= read -r folder; do
    [[ -n "$folder" ]] || continue
    status=0
    result="$(hdfs fsck "$folder" 2>&1)" || status=$?
    if grep -qE ': (MISSING|CORRUPT) |is CORRUPT$' <<< "$result"; then
      damaged=$((damaged + 1))
      echo "fsck $folder: DAMAGED"
    elif [[ $status == 0 ]] && grep -q 'is HEALTHY$' <<< "$result"; then
      healthy=$((healthy + 1))
      case "$folder" in
        /datasets) datasets=yes ;;
        /results) results=yes ;;
      esac
      echo "fsck $folder: healthy"
    elif [[ "$folder" == /tmp || "$folder" == /user ]] &&
         grep -qiE 'Permission denied|AccessControlException' <<< "$result"; then
      unreadable=$((unreadable + 1))
      echo "fsck $folder: private paths excluded"
    else
      echo "FAIL  fsck $folder did not establish health"
      failures=$((failures + 1))
    fi
  done <<< "$folders"
  check "fsck covers /datasets and /results without damage" "$healthy healthy, $damaged damaged, $unreadable private" \
    [ "$damaged" = 0 -a "$datasets" = yes -a "$results" = yes ]
  check "HDFS free space [2.90 TiB]" "$free" [ "${free%% *}" -gt 1000000000 ]
  check "Your HDFS home exists" "$(hdfs dfs -test -d . && echo yes)" hdfs dfs -test -d .
  echo "INFO  Under-replicated blocks [80]: ${under:-could not read}"
  facts="${workers} workers | ${running:-?} apps | free ${free:-?} | missing ${missing:-?} | corrupt ${corrupt:-?} | fsck $healthy healthy $damaged damaged $unreadable unread | under-replicated ${under:-?}"
}

manifest_value() { python3 -c 'import json, sys; print(json.load(open(sys.argv[1], encoding="utf-8"))[sys.argv[2]])' "$manifest" "$1"; }
sha() { sha256sum | cut -d' ' -f1; }

rebuilt() {
  local want got=""
  want="$(manifest_value articles_sha256)"
  [ -f "$articles" ] && got="$(sha < "$articles")"
  check "Rebuilt articles.jsonl has the manifest's SHA-256" "$got" [ "$got" = "$want" ]
  facts="sha256 ${got:0:12} | $(du -sh "$student" | cut -f1) used in home"
}

uploaded() {
  local got want
  want="$(manifest_value articles_sha256)"
  got="$(hdfs dfs -cat week-10/volcanoes/articles.jsonl | sha)"
  check "articles.jsonl in HDFS matches the manifest" "$got" [ "$got" = "$want" ]
  facts="sha256 ${got:0:12}"
  want="$(sha < "$manifest")"
  got="$(hdfs dfs -cat week-10/volcanoes/manifest.json | sha)"
  check "manifest.json in HDFS matches the one in Git" "$got" [ "$got" = "$want" ]
}

# A retried job needs a new output name, so take the last one that finished.
finished() { hdfs dfs -ls -C "week-10/$1*/_SUCCESS" 2>/dev/null | sed 's|/_SUCCESS$||' | sort -V | tail -n 1; }

jobs_done() {
  local count_dir pairs_dir lines pairs want
  count_dir="$(finished line-count)"
  lines="$([ -n "$count_dir" ] && hdfs dfs -cat "$count_dir/part-*" | tr -d '[:space:]')"
  want="$(manifest_value article_count)"
  check "Hadoop counted $want articles" "$lines" [ "$lines" = "$want" ]

  pairs_dir="$(finished pairs)"
  pairs="$([ -n "$pairs_dir" ] && hdfs dfs -cat "$pairs_dir/part-*" | LC_ALL=C sort -u)"
  check "Hadoop found the laptop's $(wc -l < "$expected_pairs") pairs" "$(grep -c . <<< "$pairs") pairs" \
    [ "$pairs" = "$(cat "$expected_pairs")" ]
  facts="${lines:-?} articles | $(grep -c . <<< "$pairs") pairs"
}

leftovers() {
  local size
  hdfs dfs -ls -R week-10
  size="$(hdfs dfs -du -s week-10 | awk '{print $1}')"
  check "Bytes left on HDFS" "$size" [ "${size:-0}" -gt 0 ]
  facts="${size:-?} bytes on HDFS before replication | $(du -sh "$student" | cut -f1) in home | nothing deleted"
}

# shellcheck disable=SC1091
source /etc/profile.d/hadoop.sh || { echo "SUMMARY: FAIL no Hadoop on this machine"; exit 1; }

for file in "$manifest" "$expected_pairs"; do
  [ -s "$file" ] || { echo "SUMMARY: FAIL the grader's own files are missing"; exit 1; }
done

for step in "$@"; do
  echo "== Step $step of 6"
  case "$step" in
    2) look ;;
    3) rebuilt ;;
    4) uploaded ;;
    5) jobs_done ;;
    6) leftovers ;;
    *) echo "no such step"; exit 2 ;;
  esac
  summary "$facts"
done
