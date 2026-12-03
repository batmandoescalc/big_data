#!/usr/bin/env bash
# Check that the Week 10 dataset builder runs on this machine and rebuilds the
# 40-article trial with the same SHA-256 as the laptop.
#
# Usage: bash week-10/scripts/vm-preflight.sh [MANIFEST]
#
# Writes only inside a new ~/week10-preflight.* folder (under 1 MB), which it
# leaves in place: this script deletes nothing.
# Uses no HDFS, YARN, sudo, or installs. Sends two requests to en.wikipedia.org.
# Exits non-zero if any check fails. The output names no host, user, or path.
set -uo pipefail

scripts="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
manifest="${1:-$scripts/../tests/fixtures/trial-manifest.json}"
python="${PYTHON:-python3}"
unset WIKI_USER_AGENT
export PYTHONDONTWRITEBYTECODE=1

work="$(mktemp -d "$HOME/week10-preflight.XXXXXX")" || { echo "SUMMARY: FAIL could not create a folder in home"; exit 1; }
export TMPDIR="$work"

failures=0
report() {
  echo "$1  $2: $3"
  [ "$1" = PASS ] || failures=$((failures + 1))
}

version="$("$python" -c 'import platform; print(platform.python_version())' 2>/dev/null)"
if "$python" -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then
  report PASS "Python 3.9 or newer" "$version"
else
  report FAIL "Python 3.9 or newer" "${version:-not found}"
fi

https="$("$python" -c '
import sys, urllib.request
sys.path.insert(0, sys.argv[1])
import wiki_topic_dataset as builder
url = builder.API + "?action=query&meta=siteinfo&format=json"
request = urllib.request.Request(url, headers={"User-Agent": builder.USER_AGENT})
try:
    print("HTTP", urllib.request.urlopen(request, timeout=20).status)
except Exception as error:
    print(type(error).__name__, error)
' "$scripts" 2>&1 | tail -n 1)"
if [ "$https" = "HTTP 200" ]; then
  report PASS "HTTPS to en.wikipedia.org" "$https"
else
  report FAIL "HTTPS to en.wikipedia.org" "${https:-no answer}"
fi

free_mb="$(df -Pm "$HOME" | awk 'NR == 2 {print $4}')"
if [ "${free_mb:-0}" -ge 200 ]; then
  report PASS "Free disk in home (needs 200 MB)" "$free_mb MB"
else
  report FAIL "Free disk in home (needs 200 MB)" "${free_mb:-unknown} MB"
fi

want="$("$python" -c 'import json, sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["articles_sha256"])' "$manifest" 2>/dev/null)"
got="not built"
if [ "$failures" -eq 0 ]; then
  sleep 6  # keep to 10 requests a minute
  if "$python" "$scripts/wiki_topic_dataset.py" rebuild --manifest "$manifest" \
      --out "$work/trial" --cache "" --requests-per-minute 10 > "$work/rebuild.log" 2>&1; then
    got="$(sha256sum "$work/trial/articles.jsonl" | cut -d' ' -f1)"
  else
    got="$(tail -n 1 "$work/rebuild.log" | sed "s|$HOME|~|g")"
  fi
fi
if [ -n "$want" ] && [ "$got" = "$want" ]; then
  report PASS "Trial SHA-256 matches the laptop" "$got"
else
  report FAIL "Trial SHA-256 matches the laptop" "got $got, want ${want:-no manifest}"
fi

if [ "$failures" -eq 0 ]; then
  echo "SUMMARY: PASS 4 of 4 | Python $version | $https | $free_mb MB free | sha256 ${got:0:12}"
else
  echo "SUMMARY: FAIL $failures of 4 | Python ${version:-none} | ${https:-no answer} | ${free_mb:-?} MB free | trial: ${got:0:60}"
  exit 1
fi
