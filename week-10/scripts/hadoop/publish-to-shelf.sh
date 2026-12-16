#!/usr/bin/env bash
# Publish one Week 10 dataset to the shared read-only folder in HDFS.
#
# On the controller, an authorized instructor or operator runs:
#   bash publish-to-shelf.sh HDFS_SOURCE DATASET_ID ARTICLES_SHA256 ARTICLES_BYTES [MANIFEST_SHA256]
# HDFS_SOURCE is a folder under your own HDFS home that holds articles.jsonl
# and manifest.json, for example week-10/volcanoes.
#
# The result is /datasets/wikipedia-topics/DATASET_ID/, owned by hadoop and
# read-only to students. The script only adds files. It stops on a failed
# health check, a fingerprint mismatch, or a target that already exists. It
# copies into a side folder, checks the copy, then publishes with one rename,
# so a reader sees both files or neither.
set -euo pipefail
if [ "$#" -lt 4 ] || [ "$#" -gt 5 ]; then
  echo "Usage: $0 HDFS_SOURCE DATASET_ID ARTICLES_SHA256 ARTICLES_BYTES [MANIFEST_SHA256]" >&2
  exit 2
fi
REL="$1"; ID="$2"; WANT="$3"; BYTES="$4"
sudo -n -u hadoop bash -l -s -- "$(whoami)" "$REL" "$ID" "$WANT" "$BYTES" "${5:-}" <<'EOF'
set -euo pipefail
source /etc/profile.d/hadoop.sh
NETID="$1"; SRC="/user/$NETID/$2"; ID="$3"; WANT="$4"; BYTES="$5"; RECIPE="$6"
PARENT="/datasets/wikipedia-topics"
B="$PARENT/$ID"
STAGE="$PARENT/_incoming-$ID-$(python3 -c 'import uuid; print(uuid.uuid4().hex)')"
step() { echo "== $*"; }
exists() {
  local message status
  message=$(hdfs dfs -test -e "$1" 2>&1) && return 0
  status=$?
  if [[ "$status" == 1 && -z "$message" ]]; then return 1; fi
  echo "Cannot check $1: $message" >&2
  exit 1
}

step "identity"
[ "$(whoami)" = hadoop ] || { echo "NOT hadoop"; exit 1; }
echo "running as hadoop"
[ "${ID##*-}" = "${WANT:0:12}" ] || { echo "REFUSE: $ID does not end with the first 12 characters of the SHA-256"; exit 1; }
step "health"
hdfs dfsadmin -safemode get
REPORT=$(hdfs dfsadmin -report 2>/dev/null)
echo "$REPORT" | grep -E '^[[:space:]]*(Live datanodes|Under replicated blocks|Blocks with corrupt replicas|Missing blocks:)' | sed 's/^[[:space:]]*//'
hdfs dfsadmin -safemode get | grep -q 'OFF'
[ "$(echo "$REPORT" | grep -E '^[[:space:]]*Missing blocks:' | head -1 | grep -oE '[0-9]+$')" = 0 ] || { echo "HEALTH: missing blocks"; exit 1; }
[ "$(echo "$REPORT" | grep -E '^[[:space:]]*Blocks with corrupt replicas:' | head -1 | grep -oE '[0-9]+$')" = 0 ] || { echo "HEALTH: corrupt blocks"; exit 1; }
[ "$(echo "$REPORT" | grep -oE '^Live datanodes \(([0-9]+)\)' | grep -oE '[0-9]+')" = 3 ] || { echo "HEALTH: not 3 live datanodes"; exit 1; }
step "settings"
echo "umask $(hdfs getconf -confKey fs.permissions.umask-mode)"
echo "replication $(hdfs getconf -confKey dfs.replication)"
echo "auth $(hdfs getconf -confKey hadoop.security.authentication)"
for d in /datasets "$PARENT"; do
  if exists "$d"; then
    acl=$(hdfs dfs -getfacl "$d")
    if grep -q '^default:' <<<"$acl"; then echo "REFUSE: default ACL on $d"; exit 1; fi
  fi
done
echo "no default ACL on /datasets or $PARENT"

step "refuse if target exists"
if exists "$B"; then echo "REFUSE: $B exists"; exit 1; fi
echo "target is free"

step "source fingerprint"
got=$(hdfs dfs -cat "$SRC/articles.jsonl" | sha256sum | cut -d' ' -f1)
[ "$got" = "$WANT" ] || { echo "SOURCE HASH MISMATCH $got"; exit 1; }
echo "source articles sha256 $got"
msrc=$(hdfs dfs -cat "$SRC/manifest.json" | sha256sum | cut -d' ' -f1)
if [[ -n "$RECIPE" && "$msrc" != "$RECIPE" ]]; then echo "SOURCE MANIFEST MISMATCH"; exit 1; fi
echo "source manifest sha256 $msrc"
mid=$(hdfs dfs -cat "$SRC/manifest.json" | python3 -c 'import json,sys; m=json.load(sys.stdin); print(m["dataset_id"], m["articles_sha256"])')
[ "$mid" = "$ID $WANT" ] || { echo "MANIFEST DOES NOT NAME THIS DATASET: $mid"; exit 1; }
echo "manifest names $ID and the same fingerprint"

step "stage"
hdfs dfs -mkdir -p "$PARENT"
hdfs dfs -mkdir "$STAGE"
trap 'echo "Check $B and $STAGE with the operator. Keep any remaining copies." >&2' EXIT
hdfs dfs -cp "$SRC/articles.jsonl" "$SRC/manifest.json" "$STAGE/"
got=$(hdfs dfs -cat "$STAGE/articles.jsonl" | sha256sum | cut -d' ' -f1)
[ "$got" = "$WANT" ] || { echo "STAGED HASH MISMATCH $got"; exit 1; }
m=$(hdfs dfs -cat "$STAGE/manifest.json" | sha256sum | cut -d' ' -f1)
[ "$m" = "$msrc" ] || { echo "STAGED MANIFEST MISMATCH"; exit 1; }
[ "$(hdfs dfs -stat %b "$STAGE/articles.jsonl")" = "$BYTES" ] || { echo "SIZE MISMATCH"; exit 1; }
access=$(hdfs dfs -stat '%a %u' "$PARENT" "$STAGE" "$STAGE/articles.jsonl" "$STAGE/manifest.json")
if [[ "$access" != $'755 hadoop\n755 hadoop\n644 hadoop\n644 hadoop' ]]; then
  echo "REFUSE: expected hadoop ownership, directories 755 and files 644. Ask the operator to check permissions."
  exit 1
fi
echo "staged copy matches: sha256 $got, $BYTES bytes"

step "publish with one rename"
# On this controller only one publisher may check and rename at a time.
# Otherwise Hadoop mv can nest the new copy inside another publisher's directory.
exec 9>>"$HOME/.wikipedia-topics.lock"
flock -n 9 || { echo "REFUSE: another publication is finishing"; exit 1; }
if exists "$B"; then echo "REFUSE: $B appeared"; exit 1; fi
hdfs dfs -mv "$STAGE" "$B"
trap - EXIT
if exists "$B/${STAGE##*/}"; then echo "REFUSE: unexpected nested copy in $B. Notify the operator."; exit 1; fi
exec 9>&-

step "proof"
hdfs dfs -stat "%F %A %u:%g r=%r %b %n" "$PARENT" "$B" "$B/articles.jsonl" "$B/manifest.json"
status=0
proof=$(hdfs fsck "$B" -files -blocks 2>/dev/null) || status=$?
grep -E 'Status|Total size|Missing blocks|Corrupt blocks|Under-replicated' <<<"$proof" | grep -v 'Connecting' || true
if [[ "$status" != 0 ]] || ! grep -qE '^Status: HEALTHY[[:space:]]*$' <<<"$proof"; then
  echo "CHECK HEALTH: $B is already on the shelf. Do not assign it until the operator verifies it." >&2
  exit 1
fi
got=$(hdfs dfs -cat "$B/articles.jsonl" | sha256sum | cut -d' ' -f1)
[ "$got" = "$WANT" ] || { echo "SHARED HASH MISMATCH"; exit 1; }
echo "shelf articles sha256 $got"
echo "PUBLISHED $B"
EOF
