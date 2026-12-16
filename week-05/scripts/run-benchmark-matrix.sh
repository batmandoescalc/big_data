#!/usr/bin/env bash
# Stage immutable samples and run three SQLite/Hadoop attempts per eligible size.
set -euo pipefail

if [[ $# -ne 4 ]]; then
  echo "Usage: bash $0 LOCAL_SAMPLE_ROOT HDFS_INPUT_ROOT HDFS_OUTPUT_ROOT LOCAL_RUNTIME_ROOT" >&2
  exit 2
fi
local_root=$1
hdfs_input_root=$2
hdfs_output_root=$3
runtime_root=$4
[[ "$hdfs_input_root" == /* && "$hdfs_output_root" == /* ]] || {
  echo "HDFS roots must be absolute" >&2
  exit 2
}

# shellcheck disable=SC1091
source /etc/profile.d/hadoop.sh
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
week_dir="$(cd -- "$script_dir/.." && pwd)"
repo_root="$(cd -- "$week_dir/.." && pwd)"
[[ ! -e "$runtime_root" ]] || { echo "Immutable runtime root already exists: $runtime_root" >&2; exit 1; }
logical_bytes=$(python3 "$script_dir/plan_samples.py" "$local_root")
mkdir -p "$(dirname "$runtime_root")"
mkdir "$runtime_root"
available_local=$(df -B1 --output=avail "$runtime_root" | awk 'NR==2 {print $1}')
if (( available_local < logical_bytes * 4 )); then
  echo "Insufficient local workspace for three SQLite databases per sample" >&2
  exit 1
fi
bash "$script_dir/preflight-cluster.sh" "$logical_bytes"

mapfile -t samples < <(printf '%s\n' "$local_root"/sample-* | sort -V)
for sample in "${samples[@]}"; do
  [[ -d "$sample" ]] || continue
  sample_name=$(basename "$sample")
  facts="$sample/pages.tsv"
  dimensions="$sample/namespaces.tsv"
  manifest="$sample/manifest.json"
  read -r dataset_id rows bytes output_rows < <(
    python3 -c 'import json,sys; d=json.load(open(sys.argv[1], encoding="utf-8")); print(d["dataset_id"], d["page_rows"], d["actual_bytes"], d["output_rows"])' "$manifest"
  )
  hdfs_input="$hdfs_input_root/$sample_name"
  if hdfs dfs -test -e "$hdfs_input"; then
    echo "Immutable HDFS input already exists: $hdfs_input" >&2
    exit 1
  fi
  hdfs dfs -mkdir -p "$hdfs_input"
  python3 "$repo_root/common/benchmark/run_timed.py" \
    --label stage --engine hdfs --dataset-id "$dataset_id" \
    --manifest "$runtime_root/$sample_name/stage.json" \
    --input-bytes "$((bytes + $(stat -c %s "$dimensions")))" -- \
    hdfs dfs -D dfs.replication=2 -put "$facts" "$dimensions" "$hdfs_input/"
  hdfs fsck "$hdfs_input" -files -blocks -locations >"$runtime_root/$sample_name-fsck.txt" 2>&1
  grep -q 'is HEALTHY' "$runtime_root/$sample_name-fsck.txt"

  for run in 1 2 3; do
    run_dir="$runtime_root/$sample_name/run-$run"
    mkdir -p "$run_dir"
    python3 "$repo_root/common/benchmark/run_timed.py" \
        --label load-index-query --engine sqlite --dataset-id "$dataset_id" \
        --manifest "$run_dir/sqlite.json" --input-rows "$rows" \
        --input-bytes "$bytes" --output-rows "$output_rows" -- \
        python3 "$script_dir/sqlite_benchmark.py" "$facts" "$dimensions" \
          "$run_dir/sqlite.db" "$run_dir/sqlite.tsv" \
          --phases "$run_dir/phases.json" --expected-rows "$rows"

    hdfs_output="$hdfs_output_root/$sample_name-run-$run"
    WEEK05_RUNTIME_ROOT="$run_dir" bash "$script_dir/mapreduce/run-hadoop.sh" \
      "$hdfs_input/pages.tsv" "$hdfs_input/namespaces.tsv" "$hdfs_output" \
      "$dataset_id" "$rows" "$bytes" "$output_rows"
    hdfs dfs -cat "$hdfs_output/part-*" >"$run_dir/hadoop.tsv"
    python3 "$script_dir/verify_results.py" "$run_dir/sqlite.tsv" "$run_dir/hadoop.tsv"
  done
done

python3 "$script_dir/summarize_runs.py" "$runtime_root" "$runtime_root/runtime-summary.csv"
