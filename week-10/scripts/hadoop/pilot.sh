#!/usr/bin/env bash
# Cluster pilot for one Week 10 dataset. Runs on the Hadoop controller as a
# student account; run-pilot.sh sends it there.
#
# Usage: bash pilot.sh STEP...   Stops at the first step that fails.
#   2  look at the cluster (read only)
#
# Uses no sudo, changes no settings, and deletes nothing.
set -uo pipefail

step=""
failures=0
check() { # check NAME GOT COMMAND...: PASS when the command succeeds
  local name="$1" got="$2"
  shift 2
  if "$@"; then
    echo "PASS  $name: ${got:-could not read}"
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

# The values in brackets are the ones Noah read on 2026-11-30.
look() {
  local report nodes apps workers running missing corrupt under free
  report="$(hdfs dfsadmin -report 2>&1)"
  nodes="$(yarn node -list 2>&1)"
  apps="$(yarn application -list 2>&1)"
  printf '%s\n' "$report" "$nodes" "$apps"
  echo

  # An ordinary account may read these totals but not the per-worker list,
  # so "workers" counts the YARN workers.
  block_count() { awk -F': *' -v name="$1" '{gsub(/^[ \t]+/, "", $1)} $1 == name {print $2; exit}' <<< "$report"; }
  workers="$(awk '$2 == "RUNNING"' <<< "$nodes" | wc -l)"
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
  local folder result healthy=0 damaged=0 unreadable=0
  for folder in $(hdfs dfs -ls -C / 2>/dev/null); do
    result="$(hdfs fsck "$folder" 2>&1)"
    if grep -qE ': (MISSING|CORRUPT) |is CORRUPT$' <<< "$result"; then
      damaged=$((damaged + 1))
      echo "fsck $folder: DAMAGED"
      grep -E ': (MISSING|CORRUPT) ' <<< "$result" | head -n 20
    elif grep -q 'is HEALTHY$' <<< "$result"; then
      healthy=$((healthy + 1))
      echo "fsck $folder: healthy"
    else
      unreadable=$((unreadable + 1))
      echo "fsck $folder: could not read all of it"
    fi
  done
  check "fsck finds no damaged folder" "$healthy healthy, $damaged damaged, $unreadable not fully readable" \
    [ "$damaged" = 0 -a "$healthy" -gt 0 ]
  check "HDFS free space [2.90 TB]" "$free" [ "${free%% *}" -gt 1000000000 ]
  check "Your HDFS home exists" "$(hdfs dfs -test -d "/user/$(id -un)" && echo yes)" hdfs dfs -test -d "/user/$(id -un)"
  echo "INFO  Under-replicated blocks [80]: ${under:-could not read}"
  facts="${workers} workers | ${running:-?} apps | free ${free:-?} | missing ${missing:-?} | corrupt ${corrupt:-?} | fsck $healthy healthy $damaged damaged $unreadable unread | under-replicated ${under:-?}"
}

# shellcheck disable=SC1091
source /etc/profile.d/hadoop.sh || { echo "SUMMARY: FAIL no Hadoop on this machine"; exit 1; }

for step in "$@"; do
  echo "== Step $step of 6"
  case "$step" in
    2) look; summary "$facts" ;;
    *) failures=1; summary "no such step" ;;
  esac
done
