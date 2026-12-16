#!/usr/bin/env bash
# Rebuild every Week 10 dataset from its saved manifest after a VM reset.
#
# Usage: bash week-10/scripts/restore-datasets.sh [MANIFEST_DIR] [OUT_ROOT]
# Defaults: week-10/manifests and data/week-10/restored.
#
# Each manifest is rebuilt into OUT_ROOT/<dataset_id>/ and its SHA-256 checked.
# A dataset already restored with the right SHA-256 is skipped, so a rerun
# resumes after a failure. Any other existing output is refused. Needs only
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
  read -r dataset_id want_sha < <("$python" -c 'import json,sys; m=json.load(open(sys.argv[1])); print(m["dataset_id"], m["articles_sha256"])' "$manifest")
  out="$out_root/$dataset_id"
  if [ -e "$out/articles.jsonl" ]; then
    have_sha="$(sha256sum "$out/articles.jsonl" 2>/dev/null | cut -d' ' -f1)"
    if [ "$have_sha" = "$want_sha" ] && cmp -s "$manifest" "$out/manifest.json"; then
      echo "already restored $dataset_id"
      continue
    fi
    echo "refusing to overwrite $out: it exists and does not match the manifest" >&2
    exit 1
  fi
  echo "rebuilding $dataset_id"
  "$python" "$repo_root/week-10/scripts/wiki_topic_dataset.py" rebuild \
    --manifest "$manifest" --out "$out" "${@:3}"
done
