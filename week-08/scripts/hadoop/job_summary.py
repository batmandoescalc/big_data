"""Turn Hadoop's final job counters on stdin into a sanitized Week 8 TSV row."""

import json
import sys

COUNTERS = {
    "map_tasks": "Launched map tasks",
    "data_local_map_tasks": "Data-local map tasks",
    "map_input_records": "Map input records",
    "shuffle_records": "Reduce input records",
    "shuffle_bytes": "Reduce shuffle bytes",
    "spilled_records": "Spilled Records",
    "cpu_ms": "CPU time spent (ms)",
    "peak_reduce_bytes": "Peak Reduce Physical memory (bytes)",
}


def main(args):
    if args == ["--header"]:
        print("job", "reducers", "wall_seconds", *COUNTERS, "answer", sep="\t")
        return
    job, reducers, seconds, answer = args
    if job == "fm":
        answer = json.loads(answer)["estimate"]
    values = {}
    for line in sys.stdin:
        key, _, value = line.strip().partition("=")
        if key in COUNTERS.values() and value.isdecimal():
            values[key] = value
    missing = [key for key in COUNTERS.values() if key not in values]
    if missing:
        sys.exit("Missing Hadoop counters: " + ", ".join(missing))
    print(job, reducers, seconds, *(values[key] for key in COUNTERS.values()), answer, sep="\t")


if __name__ == "__main__":
    main(sys.argv[1:])
