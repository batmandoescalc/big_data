#!/usr/bin/env bash
# Rebuild every Week 10 dataset from its saved manifest after a VM reset.
#
# Usage: bash week-10/scripts/restore-datasets.sh [MANIFEST_DIR] [OUT_ROOT]
# Defaults: week-10/manifests and data/week-10/restored.
#
# Each manifest is rebuilt into OUT_ROOT/<dataset_id>/ and its SHA-256 checked.
# Matching copies are skipped and other existing copies are left alone.
# A failed collection does not stop the others. The final status is 1 if
# any failed. Extra arguments set --cache or --requests-per-minute.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
manifest_dir="${1:-$repo_root/week-10/manifests}"
out_root="${2:-$repo_root/data/week-10/restored}"

exec "${PYTHON:-python3}" "$repo_root/week-10/scripts/wiki_topic_dataset.py" restore \
  --manifests "$manifest_dir" --out "$out_root" "${@:3}"
