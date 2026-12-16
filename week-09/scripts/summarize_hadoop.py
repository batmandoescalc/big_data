#!/usr/bin/env python3
"""Summarize private stage manifests without usernames, hosts or HDFS paths."""
import argparse
import json
from pathlib import Path
import re
import statistics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stages', type=Path, nargs='+')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = dict(accounts=1, records_per_job=10_000, registers=128,
                  note='Same-account applications; not a multi-user scheduling experiment. '
                       'Each entry is one stage; repeated counts are separate repetitions. '
                       'Polling/SSH overhead affects observed times.', stages=[])
    for folder in args.stages:
        manifest = json.loads((folder / 'manifest.json').read_text())
        rows = []
        ids = {r['application_id'] for r in manifest['jobs'] if r.get('application_id')}
        states = {}
        max_running = max_accepted = 0
        snapshots = folder / 'observations.jsonl'
        observations = [json.loads(line) for line in snapshots.read_text().splitlines()] if snapshots.exists() else []
        for observation in observations:
            app = observation.get('app', {})
            if app.get('id') in ids:
                states[app['id']] = app['state']
                max_running = max(max_running, sum(v == 'RUNNING' for v in states.values()))
                max_accepted = max(max_accepted, sum(v == 'ACCEPTED' for v in states.values()))
        for row in manifest['jobs']:
            path = folder / f'job-{row["index"]}.log'
            log = path.read_text() if path.exists() else ''
            counters = {}
            for label in ('Map input records', 'Map output records', 'Reduce output records',
                          'Launched map tasks', 'Launched reduce tasks'):
                match = re.search(re.escape(label) + r'=(\d+)', log)
                if match:
                    counters[label] = int(match[1])
            rows.append(dict(application_id=row.get('application_id'),
                             client_turnaround_seconds=row.get('turnaround_seconds'),
                             observed_am_wait_seconds=row.get('observed_am_wait_seconds'),
                             final_status=row.get('final_status'),
                             registers_match=row.get('registers_match'),
                             output_sha256=row.get('output_sha256'), counters=counters))
        submissions = [r['submitted_epoch'] for r in manifest['jobs'] if r.get('submitted_epoch') is not None]
        finishes = [r['client_finished_epoch'] for r in manifest['jobs'] if r.get('client_finished_epoch') is not None]
        durations = [r['client_turnaround_seconds'] for r in rows if r['client_turnaround_seconds'] is not None]
        # Older batches copied the same launch timestamp to every job.
        legacy_batch = 'timing_source' not in manifest and len(rows) > 1 and len(set(submissions)) == 1
        if legacy_batch:
            for row in rows:
                row.update(client_turnaround_seconds=None, observed_am_wait_seconds=None)
        complete = bool(rows) and len(submissions) == len(rows) and not legacy_batch
        report['stages'].append(dict(
            jobs=len(rows), aborted=bool(manifest.get('abort_reason')),
            missing_application_ids=sum(r['application_id'] is None for r in rows),
            timing_source=manifest.get('timing_source', 'legacy'),
            submitted_spread_seconds=max(submissions) - min(submissions) if complete else None,
            total_stage_seconds=max(finishes) - min(submissions) if complete and len(finishes) == len(rows) else None,
            median_client_turnaround_seconds=statistics.median(durations) if complete and len(durations) == len(rows) else None,
            max_observed_running=max_running if states else None,
            max_observed_accepted=max_accepted if states else None,
            successful_outputs=sum(r['registers_match'] is True for r in rows), applications=rows))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
