#!/usr/bin/env bash
# Run pilot steps on the Hadoop controller, from a laptop. See pilot.sh.
#
# Usage, inside any checkout of this repository:
#   bash <(git show origin/BRANCH:week-10/scripts/hadoop/run-pilot.sh) STEP...
#
# Sends the committed scripts over one SSH connection, runs the steps, and saves
# everything printed to the ignored .local/week-10/runs/ folder.
# PILOT_HOST is the SSH name of the controller, PILOT_REF the code to send.
set -uo pipefail

host="${PILOT_HOST:-hadoop-ctl}"
ref="${PILOT_REF:-origin/max/week-10-cluster-pilot}"
steps="$*"
[[ "$steps" =~ ^[2-6](\ [2-6])*$ ]] || { echo "give one or more steps from 2 to 6, for example: 2" >&2; exit 2; }

repo="$(git rev-parse --show-toplevel)" || exit 1
runs="$repo/.local/week-10/runs"
log="$runs/pilot-step-${steps// /-}-$(date +%Y%m%d-%H%M%S).txt"
mkdir -p "$runs"

git -C "$repo" archive "$ref" week-10/scripts week-10/manifests week-10/tests/fixtures week-04/scripts |
  ssh -o ServerAliveInterval=30 "$host" "mkdir -p ~/week10-pilot &&
    code=\$(mktemp -d ~/week10-pilot/code.XXXXXX) &&
    tar -xf - -C \"\$code\" &&
    bash \"\$code/week-10/scripts/hadoop/pilot.sh\" $steps" 2>&1 | tee "$log"
status=${PIPESTATUS[1]}
echo "Saved to $log"
exit "$status"
