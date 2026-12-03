#!/usr/bin/env bash
# Grade pilot steps on the Hadoop controller, from a laptop. See pilot.sh.
#
# Usage, inside any checkout of this repository:
#   bash week-10/scripts/hadoop/run-pilot.sh STEP...
#
# Puts the committed scripts in ~/week10-grader on the controller, copies any the
# student lacks to ~/week10 without replacing their edits, runs the checks, and saves
# everything printed to the ignored .local/week-10/runs/ folder.
# PILOT_HOST is the SSH name of the controller, PILOT_REF the code to send.
set -uo pipefail

host="${PILOT_HOST:-hadoop-ctl}"
ref="${PILOT_REF:-HEAD}"
steps="$*"
[[ "$steps" =~ ^[2-6](\ [2-6])*$ ]] || { echo "give one or more steps from 2 to 6, for example: 2" >&2; exit 2; }

repo="$(git rev-parse --show-toplevel)" || exit 1
runs="$repo/.local/week-10/runs"
log="$runs/pilot-step-${steps// /-}-$(date +%Y%m%d-%H%M%S).txt"
mkdir -p "$runs"

git -C "$repo" archive "$ref" week-10/scripts week-10/manifests week-10/tests/fixtures week-04/scripts |
  ssh -o ServerAliveInterval=30 "$host" "mkdir -p ~/week10-grader && tar -xf - -C ~/week10-grader &&
    mkdir -p ~/week10 && cp -rn ~/week10-grader/. ~/week10/ &&
    bash ~/week10-grader/week-10/scripts/hadoop/pilot.sh $steps" 2>&1 | tee "$log"
status=${PIPESTATUS[1]}
echo "Saved to $log"
exit "$status"
