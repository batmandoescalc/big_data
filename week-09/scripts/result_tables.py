"""Rebuild numeric rows of the three Week 9 tables from public evidence."""
from collections import Counter
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / 'results'


def read(name):
    return json.loads((RESULTS / name).read_text())


def rows():
    repeat = read('memory-repeat-summary.json')['cases']
    for index, case in enumerate(read('memory-summary.json')['cases']):
        if case['mode'] != 'exact-set':
            continue
        fields = ('cap_mib', 'last_logged_records', 'next_checkpoint_records', 'outcome')
        if any(case[key] != repeat[index][key] for key in fields) or case['outcome'] != 'cgroup-oom-kill':
            raise ValueError('memory repetitions disagree or did not confirm OOM')
        yield (f"| {case['cap_mib']} MiB | {case['last_logged_records']:,} keys | "
               f"{case['next_checkpoint_records']:,} keys | cgroup OOM kill |")

    expected = read('input-manifest.json')['expected_sha256']
    for stage in read('hadoop-summary.json')['stages']:
        jobs = stage['jobs']
        matches = sum(app['final_status'] == 'SUCCEEDED' and app['registers_match']
                      and app['output_sha256'] == expected for app in stage['applications'])
        yield (f"| {jobs} | {stage['total_stage_seconds']:.1f} s | "
               f"{stage['median_client_turnaround_seconds']:.1f} s | "
               f"{stage['max_observed_running']} | {matches}/{jobs} |")

    joint = read('joint-session-summary.json')
    for name in ('one_job_each_round', 'two_jobs_each_round'):
        stage = joint[name]
        if stage['submitted'] != stage['succeeded']:
            raise ValueError('early round needs cancellation evidence')
        yield f"| {stage['submitted'] // 2} | {stage['submitted']} | {stage['succeeded']} | 0 |"
    eight = joint['eight_job_round']['applications']
    counts = Counter(app['final_status'] for app in eight)
    yield f"| 4 | {len(eight)} | {counts['SUCCEEDED']} | {counts['KILLED']} |"
    if joint['twenty_job_attempt']['reached_yarn'] != 0:
        raise ValueError('missing twenty-job application outcomes')
    yield '| 10 | 0 | 0 | 0 |'
    applications = read('fifteen-each-applications.json')['applications']
    counts = Counter(app['final'] for app in applications)
    yield f"| 15 | {len(applications)} | {counts['SUCCEEDED']} | {counts['KILLED']} |"


if __name__ == '__main__':
    print(*rows(), sep='\n')
