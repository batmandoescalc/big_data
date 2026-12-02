#!/usr/bin/env bash
# Rebuild every Week 10 dataset from its saved manifest after a VM reset.
#
# Usage: bash week-10/scripts/restore-datasets.sh [MANIFEST_DIR] [OUT_ROOT]
# Defaults: week-10/manifests and data/week-10/restored.
#
# Each manifest is rebuilt into OUT_ROOT/<dataset_id>/ and its SHA-256 checked.
# An existing output directory is refused, never overwritten. Needs only
# Python 3.9 and HTTPS access to en.wikipedia.org; no cluster access.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
manifest_dir="${1:-$repo_root/week-10/manifests}"
out_root="${2:-$repo_root/data/week-10/restored}"
python="${PYTHON:-python3}"

shopt -s nullglob
manifests=("$manifest_dir"/*.json)
if [ "${#manifests[@]}" -eq 0 ]; then
  echo "no manifests in $manifest_dir" >&2
  exit 1
fi

for manifest in "${manifests[@]}"; do
  dataset_id="$("$python" -c 'import json,sys; print(json.load(open(sys.argv[1]))["dataset_id"])' "$manifest")"
  out="$out_root/$dataset_id"
  if [ -e "$out" ]; then
    echo "refusing to overwrite existing $out" >&2
    exit 1
  fi
  echo "rebuilding $dataset_id"
  "$python" "$repo_root/week-10/scripts/wiki_topic_dataset.py" rebuild \
    --manifest "$manifest" --out "$out" "${@:3}"
done
