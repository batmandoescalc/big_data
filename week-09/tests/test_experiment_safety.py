"""Safety and evidence checks; never connect to the cluster."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def module(name):
    path = Path(__file__).resolve().parents[1] / 'scripts' / (name + '.py')
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


burst = module('hadoop_burst')
probe = module('memory_probe')


class EvidenceTests(unittest.TestCase):
    """Public table rows agree with historical evidence and new probes supply their own metadata."""

    def test_public_table_rows(self):
        readme = (Path(__file__).resolve().parents[1] / 'README.md').read_text()
        rows = list(module('result_tables').rows())
        self.assertEqual(len(rows), 11)
        for row in rows:
            self.assertIn(row, readme)

    def test_probe_version_and_interval_come_from_log(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sample = dict(MemAvailable=5 * 1024**3, SwapTotal=0, SwapFree=0)
            case = dict(mode='exact-set', cap_mib=128, service_properties='Result=oom-kill',
                        host_samples=[sample])
            (root / 'study.json').write_text(json.dumps(dict(cases=[case], before=sample)))
            record = dict(kind='checkpoint', python='3.12.1', checkpoint=10000, records=20000,
                          peak_rss_kib=42, memory_peak_bytes=42, elapsed_seconds=1,
                          input_payload_bytes=640000, memory_current_bytes=42)
            (root / '0-exact-set-128.log').write_text(json.dumps(record))
            script = Path(burst.__file__).with_name('summarize_memory.py')
            subprocess.run([os.sys.executable, str(script), directory, '--output', str(root / 'report.json')],
                           capture_output=True, check=True)
            summary = json.loads((root / 'report.json').read_text())
            self.assertEqual(summary['python'], '3.12.1')
            self.assertEqual(summary['cases'][0]['next_checkpoint_records'], 30000)


class ExperimentSafetyTests(unittest.TestCase):
    """Experiments reject unsafe paths/caps and validate complete register evidence."""

    def test_reject_other_users_and_traversal(self):
        for path in ('/user/bob/output', '/user/alice/../bob/output', '/tmp/output', '/user/alice/', '/user/alice/*', '/user/alice/.'):
            with self.assertRaises(ValueError):
                burst.owned_path(path, 'alice')
        self.assertEqual(burst.owned_path('/user/alice/week09/', 'alice'),
                         '/user/alice/week09')

    def test_register_equality_is_independent_of_output_order(self):
        left = burst.canonical_registers('1\t5\n0\t3\n')
        right = burst.canonical_registers('0\t3\n1\t5\n')
        self.assertEqual(burst.checksum(left), burst.checksum(right))

    def test_duplicate_registers_are_rejected(self):
        with self.assertRaises(ValueError):
            burst.canonical_registers('0\t3\n0\t3\n')

    def test_scheduled_time_requires_explicit_timezone(self):
        with self.assertRaises(ValueError):
            burst.start_epoch('2026-11-11T12:05:00')
        self.assertEqual(burst.start_epoch('2026-11-11T12:05:00-05:00'),
                         burst.start_epoch('2026-11-11T17:05:00Z'))

    def test_probe_refuses_unlimited_or_wrong_memory_and_swap(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for maximum, swap in [('max', '0'), (str(256 * 1024**2), '0'),
                                  (str(128 * 1024**2), 'max')]:
                (folder / 'memory.max').write_text(maximum)
                (folder / 'memory.swap.max').write_text(swap)
                with self.assertRaises(RuntimeError):
                    probe.validate_limits(folder, 128)
            (folder / 'memory.max').write_text(str(128 * 1024**2))
            (folder / 'memory.swap.max').write_text('0')
            probe.validate_limits(folder, 128)

    def test_remote_command_uses_posix_paths_and_bounded_resources(self):
        with patch.object(burst, 'TRANSPORT', 'alice@controller'), \
             patch.object(burst, 'REMOTE_ROOT', '/home/alice/project'), \
             patch.object(burst, 'HADOOP_HOME', '/opt/hadoop'), \
             patch.object(burst, 'run', return_value='/opt/hadoop/streaming.jar\n'):
            command = burst.command_for('/user/alice/input', '/user/alice/out', 'test', 'alice', burst.streaming_jar())
        self.assertIn('mapreduce.map.memory.mb=1024', command)
        self.assertIn('yarn.app.mapreduce.am.resource.mb=1024', command)
        self.assertIn('yarn.app.mapreduce.am.staging-dir=/user/alice/.staging', command)
        self.assertIn('/home/alice/project/week-07/scripts/hadoop/fm_mapper.py',
                      command[command.index('-files') + 1])

    def test_worker_first_or_repeated_hosts_are_rejected_before_submission(self):
        with tempfile.TemporaryDirectory() as directory:
            args = launch_args(Path(directory), 'guard', 1)
            for hosts in ('worker,alice@controller,c,d', 'alice@controller,b,c,alice@b'):
                args.hosts = hosts
                with patch.object(burst, 'identity', return_value='alice'), \
                     patch.object(burst, 'streaming_jar', return_value='jar'), \
                     patch.object(burst, 'health') as health, self.assertRaises(ValueError):
                    burst.launch(args)
                health.assert_not_called()

    def test_generated_input_matches_public_manifest_without_hdfs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'input'
            with patch.object(burst, 'run', side_effect=AssertionError):
                burst.generate_input(SimpleNamespace(evidence=root))
            public = Path(__file__).resolve().parents[1] / 'results/input-manifest.json'
            self.assertEqual(json.loads((root / 'input-manifest.json').read_text()),
                             json.loads(public.read_text()))

    def test_remote_plan_needs_no_ssh_hadoop_or_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            args = launch_args(Path(directory), 'offline', 2)
            args.execute = False
            with patch.object(burst, 'TRANSPORT', 'alice@controller'), \
                 patch.object(burst, 'run', side_effect=AssertionError), \
                 patch.object(burst, 'streaming_jar', side_effect=AssertionError):
                self.assertEqual(burst.launch(args), 0)
            self.assertFalse(args.evidence.exists())

    def test_missing_swap_or_disk_evidence_and_any_used_swap_fail_closed(self):
        for sample in ('42% /', 'SwapTotal: 0\nSwapFree: 0', 'SwapTotal: 1\nSwapFree: 0\n 40% /'):
            with patch.object(burst, 'api', return_value={'clusterMetrics':
                              dict(activeNodes=3, unhealthyNodes=0, lostNodes=0)}), \
                 patch.object(burst, 'host_snapshot', return_value='MemAvailable: 5000000\n' + sample), \
                 self.assertRaises(RuntimeError):
                burst.health('unused', ['host'])

    def test_unhealthy_cluster_rejects_submission(self):
        with patch.object(burst, 'api', return_value={'clusterMetrics':
                          dict(activeNodes=2, unhealthyNodes=1, lostNodes=0)}):
            with self.assertRaises(RuntimeError):
                burst.health('unused', [])

    def test_low_available_vm_memory_rejects_submission(self):
        output = SimpleNamespace(stdout='MemAvailable: 1024 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n')
        with patch.object(burst, 'api', return_value={'clusterMetrics':
                          dict(activeNodes=3, unhealthyNodes=0, lostNodes=0)}), \
             patch.object(burst.subprocess, 'run', return_value=output):
            with self.assertRaises(RuntimeError):
                burst.health('unused', ['alice@worker'])

    def test_one_ssh_timeout_is_retried(self):
        timeout = burst.subprocess.TimeoutExpired('ssh', 20)
        with patch.object(burst.subprocess, 'run', side_effect=[timeout,
                          SimpleNamespace(stdout='healthy snapshot')]) as external:
            self.assertEqual(burst.host_snapshot('worker'), 'healthy snapshot')
            self.assertEqual(external.call_count, 2)
            self.assertEqual(external.call_args.kwargs['stdin'], burst.subprocess.DEVNULL)

    def test_background_ssh_does_not_read_the_interactive_console(self):
        command = burst.ssh_prefix()
        self.assertIn('-n', command)
        self.assertIn('-T', command)
        with patch.object(burst.subprocess, 'run', return_value=SimpleNamespace(stdout='ok')) as external:
            self.assertEqual(burst.run(['true']), 'ok')
            self.assertEqual(external.call_args.kwargs['stdin'], burst.subprocess.DEVNULL)

    def test_repeated_ssh_timeouts_still_fail_closed(self):
        timeout = burst.subprocess.TimeoutExpired('ssh', 20)
        with patch.object(burst.subprocess, 'run', side_effect=timeout) as external:
            with self.assertRaises(burst.subprocess.TimeoutExpired):
                burst.host_snapshot('worker')
            self.assertEqual(external.call_count, 2)

    def failed_launch(self, root, error, remote=False, late=False):
        args = launch_args(root, 'repeat', 1)
        now = [99]
        if late:
            args.start_at = '1970-01-01T00:01:40Z'

        def output_exists(path):
            if late:
                now[0] = 130
            return False

        old = dict(name='week09-repeat-alice-0', user='alice', id='application_1_8', state='RUNNING')
        with (patch.object(burst, 'TRANSPORT', args.controller if remote else None),
              patch.object(burst, 'identity', return_value='alice'),
              patch.object(burst, 'streaming_jar', return_value='jar'),
              patch.object(burst, 'run', return_value='99'),
              patch.object(burst, 'exists', side_effect=output_exists),
              patch.object(burst, 'health', return_value={}),
              patch.object(burst, 'api', return_value={'apps': {'app': [old]}}),
              patch.object(burst.time, 'time', side_effect=lambda: now[0]),
              patch.object(burst.time, 'sleep'),
              patch.object(burst.subprocess, 'Popen', side_effect=error) as start,
              patch.object(burst.subprocess, 'run') as cancel):
            self.assertEqual(burst.launch(args), 1)
        return start, cancel, json.loads((args.evidence / 'manifest.json').read_text())

    def test_interrupted_retry_never_cancels_previous_launch(self):
        names = set()
        for remote in (False, True):
            with tempfile.TemporaryDirectory() as directory:
                start, cancel, manifest = self.failed_launch(Path(directory), KeyboardInterrupt(), remote)
                start.assert_called_once()
                cancel.assert_not_called()
                name = manifest['jobs'][0]['name']
                self.assertIn(manifest['launch_id'], name)
                names.add(name)
        self.assertEqual(len(names), 2)

    def test_hdfs_checks_can_miss_scheduled_start(self):
        for remote in (False, True):
            with self.subTest(remote=remote), tempfile.TemporaryDirectory() as directory:
                start, cancel, manifest = self.failed_launch(Path(directory), OSError(), remote, late=True)
                start.assert_not_called()
                cancel.assert_not_called()
                self.assertIn('scheduled start', manifest['abort_reason'])
                self.assertNotIn('submitted_epoch', manifest['jobs'][0])

    def test_failed_spawn_has_no_submission_time(self):
        for remote in (False, True):
            with self.subTest(remote=remote), tempfile.TemporaryDirectory() as directory:
                start, _, manifest = self.failed_launch(Path(directory), OSError(), remote)
                start.assert_called_once()
                self.assertNotIn('submitted_epoch', manifest['jobs'][0])

    def test_health_abort_kills_only_the_recorded_experiment_application(self):
        events = []

        class Process:
            stdout = iter(['Submitted application application_1_1\n', 'unrelated application_1_2\n'])
            returncode = None
            def poll(self):
                return self.returncode
            def terminate(self):
                events.append('client stopped')
                self.returncode = -15
            def wait(self, timeout=None):
                return self.returncode

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = launch_args(root, 'abort-test', 1)
            with patch.object(burst, 'TRANSPORT', None), \
                 patch.object(burst, 'identity', return_value='alice'), \
                 patch.object(burst, 'streaming_jar', return_value='streaming.jar'), \
                 patch.object(burst, 'command_for', return_value=['fake-hadoop']), \
                 patch.object(burst, 'exists', return_value=False), \
                 patch.object(burst, 'run', return_value=''), \
                 patch.object(burst, 'health', side_effect=[{}, RuntimeError('unhealthy')]), \
                 patch.object(burst, 'api', return_value={}), \
                 patch.object(burst.time, 'sleep'), \
                 patch.object(burst.subprocess, 'Popen', return_value=Process()), \
                 patch.object(burst.subprocess, 'run', side_effect=lambda *a, **k: (
                     events.append('application cancelled'),
                     SimpleNamespace(returncode=0))[1]) as external, \
                 patch.object(burst.threading, 'Thread', ImmediateThread):
                self.assertEqual(burst.launch(args), 1)
            external.assert_called_once_with(['yarn', 'application', '-kill', 'application_1_1'],
                                              stdin=burst.subprocess.DEVNULL, timeout=30)
            self.assertEqual(events, ['client stopped', 'application cancelled'])
            manifest = json.loads((root / 'evidence' / 'manifest.json').read_text())
            self.assertEqual(manifest['cancelled_application_ids'], ['application_1_1'])
            self.assertEqual(manifest['cancel_failed_application_ids'], [])


class ClientBudgetTests(unittest.TestCase):
    """A stage is refused when its job clients would not fit in the controller's memory, and health is checked more often while jobs launch."""

    def check(self, available_mib, clients):
        output = SimpleNamespace(stdout=f'MemAvailable: {available_mib * 1024} kB\nSwapTotal: 0\nSwapFree: 0\n 42% /\n')
        with patch.object(burst, 'api', return_value={'clusterMetrics':
                          dict(activeNodes=3, unhealthyNodes=0, lostNodes=0)}), \
             patch.object(burst.subprocess, 'run', return_value=output):
            return burst.health('unused', ['alice@controller', 'alice@worker'], clients)

    def test_clients_that_fit_are_counted_above_the_guard(self):
        allowance = burst.CLIENT_ALLOWANCE_KB
        self.assertEqual(burst.clients_that_fit(burst.MIN_AVAILABLE_KB + 3 * allowance), 3)
        self.assertEqual(burst.clients_that_fit(burst.MIN_AVAILABLE_KB + 3 * allowance - 1), 2)
        self.assertEqual(burst.clients_that_fit(burst.MIN_AVAILABLE_KB - 1), 0)

    def test_stage_that_fits_is_allowed(self):
        self.check(2048 + 4 * 256, 4)

    def test_stage_that_does_not_fit_is_refused_and_says_how_many_would(self):
        # The idle controller measured before the 15-each round had 5,655 MiB.
        with self.assertRaisesRegex(RuntimeError, 'only 14 would fit'):
            self.check(5655, 15)

    def test_running_stage_is_held_to_the_guard_alone(self):
        self.check(2048, 0)

    def test_health_is_checked_more_often_until_every_job_has_reached_yarn(self):
        launching = [dict(application_id='application_1_1'), dict()]
        launched = [dict(application_id='application_1_1'), dict(application_id='application_1_2')]
        self.assertLess(burst.health_interval(launching), burst.health_interval(launched))


class ImmediateThread:
    """Runs the reader inline, so a fake client's output is read before launch polls."""

    def __init__(self, target, args, **kwargs):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)

    def join(self, **kwargs):
        pass


def launch_args(root, stage, jobs):
    expected = root / 'expected.json'
    expected.write_text(json.dumps({i: 0 for i in range(128)}))
    return SimpleNamespace(hdfs_input='/user/alice/input', hdfs_output='/user/alice/out',
                           stage=stage, start_at=None, expected=expected, jobs=jobs,
                           execute=True, hosts='alice@controller,b,c,d', controller='alice@controller', rm_url='unused', timeout=10,
                           evidence=root / 'evidence')


def gone(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


class SingleConnectionBatchTests(unittest.TestCase):
    """A remote batch uses one SSH connection, keeps each job's result apart, and stops every client with it."""

    def test_script_starts_every_job_in_the_background_and_watches_stdin(self):
        command = burst.batch_command([['hadoop', 'jar', 'a b.jar'], ['hadoop', 'jar', 'c.jar']])
        self.assertEqual(command[:4], ['setsid', '-w', 'bash', '-c'])
        script = command[4]
        self.assertEqual(script.count("/' &"), 2)
        self.assertIn("'a b.jar'", script)
        self.assertIn('s/^/JOB1 /', script)
        self.assertIn('<&0 &', script)

    def test_batch_connection_keeps_stdin_and_other_ssh_calls_do_not(self):
        with patch.object(burst, 'TRANSPORT', 'alice@controller'):
            self.assertNotIn('-n', burst.execution(['true'], stdin=True))
            self.assertIn('-n', burst.execution(['true']))

    def test_lines_and_exit_codes_reach_the_right_job(self):
        clients = [burst.BatchClient(None) for _ in range(2)]
        seen, stray = [], []
        burst.route_batch_output(iter(['Authorized uses only.\n',
                                       'JOB1 Submitted application application_1_7\n',
                                       'JOB0 BURST_EXIT 0\n', 'JOB1 BURST_EXIT 2\n']),
                                 clients, lambda index, line: seen.append((index, line)), stray.append)
        self.assertEqual(seen, [(1, 'Submitted application application_1_7\n')])
        self.assertEqual(stray, ['Authorized uses only.\n'])
        self.assertEqual([client.poll() for client in clients], [0, 2])

    def test_dropped_connection_fails_every_unfinished_job(self):
        clients = [burst.BatchClient(None) for _ in range(3)]
        burst.route_batch_output(iter(['JOB0 BURST_EXIT 0\n']), clients,
                                 lambda index, line: None, lambda line: None)
        self.assertEqual([client.poll() for client in clients], [0, 255, 255])

    def remote_launch(self, root, jobs, lines, health, registers=None):
        events = []

        class Connection:
            stdout = iter(lines)
            stdin = SimpleNamespace(close=lambda: events.append('stdin closed'))
            def wait(self, timeout=None):
                return 0

        if registers is None:
            registers = ''.join(f'{i}\t0\n' for i in range(128))
        finished = {'app': dict(state='FINISHED', finalStatus='SUCCEEDED')}
        with patch.object(burst, 'TRANSPORT', 'alice@controller'), \
             patch.object(burst, 'identity', return_value='alice'), \
             patch.object(burst, 'streaming_jar', return_value='streaming.jar'), \
             patch.object(burst, 'command_for', return_value=['fake-hadoop']), \
             patch.object(burst, 'exists', return_value=False), \
             patch.object(burst, 'run', side_effect=lambda command: registers if 'dfs' in command else str(time.time())), \
             patch.object(burst, 'health', side_effect=health), \
             patch.object(burst, 'api', side_effect=lambda base, endpoint: finished if '/' in endpoint else {}), \
             patch.object(burst.time, 'sleep'), \
             patch.object(burst.subprocess, 'Popen', return_value=Connection()) as popen, \
             patch.object(burst.subprocess, 'run', side_effect=lambda *a, **k: (
                 events.append('application cancelled'), SimpleNamespace(returncode=0))[1]), \
             patch.object(burst.threading, 'Thread', ImmediateThread):
            code = burst.launch(launch_args(root, 'remote', jobs))
        return code, popen, events, json.loads((root / 'evidence' / 'manifest.json').read_text())

    def test_ten_remote_jobs_open_one_connection_with_stdin_held(self):
        lines = ([f'JOB{i} Submitted application application_1_{i}\n' for i in range(10)]
                 + [f'JOB{i} BURST_EXIT 0\n' for i in range(10)])
        with tempfile.TemporaryDirectory() as directory:
            code, popen, _, manifest = self.remote_launch(Path(directory), 10, lines, lambda *a: {})
        self.assertEqual(code, 0)
        self.assertEqual(popen.call_count, 1)
        self.assertEqual(popen.call_args.kwargs['stdin'], burst.subprocess.PIPE)
        self.assertNotIn('-n', popen.call_args.args[0])
        self.assertEqual([job['application_id'] for job in manifest['jobs']],
                         [f'application_1_{i}' for i in range(10)])
        self.assertTrue(all(job['registers_match'] for job in manifest['jobs']))

    def test_dropped_connection_triggers_cleanup_even_if_all_clients_exited(self):
        with tempfile.TemporaryDirectory() as directory:
            code, _, events, manifest = self.remote_launch(
                Path(directory), 1, ['JOB0 Submitted application application_1_2\n'], lambda *a: {})
        self.assertEqual(code, 1)
        self.assertIn('application cancelled', events)
        self.assertEqual(manifest['cancelled_application_ids'], ['application_1_2'])

    def test_wrong_or_missing_register_fails_validation(self):
        for count, last in [(127, 0), (128, 1)]:
            with tempfile.TemporaryDirectory() as directory:
                registers = ''.join(f'{i}\t{last if i == 127 else 0}\n' for i in range(count))
                code, _, _, manifest = self.remote_launch(
                    Path(directory), 1, ['JOB0 BURST_EXIT 0\n'], lambda *a: {}, registers)
                self.assertEqual(code, 1)
                self.assertFalse(manifest['jobs'][0]['registers_match'])

    def summarize(self, root):
        script = Path(burst.__file__).with_name('summarize_hadoop.py')
        result = subprocess.run([os.sys.executable, str(script), str(root / 'evidence'),
                                 '--output', str(root / 'report.json')], check=True, text=True, capture_output=True)
        return json.loads(result.stdout)['stages'][0]

    def test_remote_shell_cannot_start_client(self):
        for status in (126, 127):
            lines = ['JOB0 BURST_START 101.0\n', 'JOB0 BURST_END 101.1\n',
                     f'JOB0 BURST_EXIT {status}\n']
            with tempfile.TemporaryDirectory() as directory:
                code, _, _, manifest = self.remote_launch(Path(directory), 1, lines, lambda *a: {})
            self.assertEqual(code, 1)
            self.assertNotIn('submitted_epoch', manifest['jobs'][0])
            self.assertNotIn('client_finished_epoch', manifest['jobs'][0])

    def test_peaks_use_whole_polls(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / 'evidence'
            folder.mkdir()
            jobs = [dict(index=i, application_id=name) for i, name in enumerate('ABC')]
            (folder / 'manifest.json').write_text(json.dumps(dict(jobs=jobs)))
            observations = [(1, 'A', 'RUNNING'), (1, 'B', 'ACCEPTED'),
                            (2, 'C', 'ACCEPTED'), (2, 'B', 'RUNNING'), (2, 'A', 'FINISHED')]
            (folder / 'observations.jsonl').write_text('\n'.join(
                json.dumps(dict(time=t, app=dict(id=name, state=state)))
                for t, name, state in observations))
            stage = self.summarize(root)
            self.assertEqual(stage['max_observed_running'], 1)
            self.assertEqual(stage['max_observed_accepted'], 1)

    def test_per_client_controller_times_survive_summary(self):
        lines = ['JOB1 BURST_START 101.25\n', 'JOB0 BURST_START 101.0\n',
                 'JOB0 BURST_END 104.0\n', 'JOB0 BURST_EXIT 0\n',
                 'JOB1 BURST_END 106.25\n', 'JOB1 BURST_EXIT 0\n']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.remote_launch(root, 2, lines, lambda *a: {})
            stage = self.summarize(root)
        self.assertEqual(stage['submitted_spread_seconds'], .25)
        self.assertEqual(stage['median_client_turnaround_seconds'], 4)
        self.assertEqual(stage['total_stage_seconds'], 5.25)

    def test_legacy_and_aborted_manifests_leave_unmeasured_times_null(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'evidence').mkdir()
            jobs = [dict(index=i, submitted_epoch=100, turnaround_seconds=5) for i in range(2)]
            for aborted in (False, True):
                manifest = dict(jobs=jobs)
                if aborted:
                    jobs[1] = dict(index=1)
                    manifest['abort_reason'] = 'private cause'
                (root / 'evidence/manifest.json').write_text(json.dumps(manifest))
                stage = self.summarize(root)
                self.assertEqual(stage['aborted'], aborted)
                self.assertEqual(stage['missing_application_ids'], 2)
                self.assertNotIn('private cause', json.dumps(stage))
                for field in ('submitted_spread_seconds', 'total_stage_seconds',
                              'median_client_turnaround_seconds', 'max_observed_running'):
                    self.assertIsNone(stage[field])

    def test_remote_abort_closes_stdin_before_cancelling(self):
        class Unfinished:
            # The clients are still running: the stream stays open until stdin closes.
            def __iter__(self):
                return iter(['JOB0 Submitted application application_1_1\n'])

        outcomes = iter([{}, RuntimeError('unhealthy')])

        def health(*args):
            outcome = next(outcomes)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(burst, 'route_batch_output',
                              side_effect=lambda stream, clients, on_line, stray:
                              [on_line(0, line[5:]) for line in stream]):
                code, _, events, manifest = self.remote_launch(Path(directory), 1, Unfinished(), health)
        self.assertEqual(code, 1)
        self.assertEqual(events[:2], ['stdin closed', 'application cancelled'])
        self.assertEqual(manifest['cancelled_application_ids'], ['application_1_1'])


@unittest.skipUnless(os.name == 'posix' and all(map(shutil.which, ('bash', 'sed', 'setsid'))),
                     'needs bash, sed and setsid')
class BatchScriptProcessTests(unittest.TestCase):
    """The generated batch script, run by a real shell with stand-in clients, leaves no client alive once stopped."""

    def start(self, commands):
        process = subprocess.Popen(burst.batch_command(commands), text=True,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(process.kill)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.stdin.close)
        return process

    def client_pids(self, process, count):
        pids = []
        while len(pids) < count:
            line = process.stdout.readline()
            self.assertTrue(line)
            if 'BURST_START' not in line:
                pids.append(int(line.split()[1]))
        return pids

    def assert_all_gone(self, process, pids):
        process.wait(timeout=20)
        deadline = time.monotonic() + 5
        while not all(map(gone, pids)) and time.monotonic() < deadline:
            time.sleep(.05)
        self.assertEqual([pid for pid in pids if not gone(pid)], [])

    def test_lines_are_tagged_and_each_exit_status_is_reported(self):
        process = self.start([['sh', '-c', 'echo first; exit 0'],
                              ['sh', '-c', 'echo second >&2; exit 3']])
        # stdin stays open: the script ends by itself once every client has.
        lines = process.stdout.read().splitlines()
        for index in range(2):
            tagged = [line.split() for line in lines if line.startswith(f'JOB{index} ')]
            self.assertEqual([tagged[0][1], tagged[-2][1]], ['BURST_START', 'BURST_END'])
            self.assertLessEqual(float(tagged[0][2]), float(tagged[-2][2]))
        self.assertEqual(sorted(line for line in lines if 'BURST_START' not in line and 'BURST_END' not in line),
                         ['JOB0 BURST_EXIT 0', 'JOB0 first', 'JOB1 BURST_EXIT 3', 'JOB1 second'])
        process.wait(timeout=20)

    def test_closing_stdin_stops_every_client(self):
        process = self.start([['sh', '-c', 'echo $$; exec sleep 300']] * 3)
        pids = self.client_pids(process, 3)
        self.assertFalse(any(map(gone, pids)))
        process.stdin.close()
        self.assert_all_gone(process, pids)

    def test_a_signal_stops_every_client(self):
        process = self.start([['sh', '-c', 'echo $$; exec sleep 300']] * 3)
        pids = self.client_pids(process, 3)
        process.terminate()
        self.assert_all_gone(process, pids)

    def test_client_that_ignores_the_stop_signal_is_killed(self):
        stubborn = ['bash', '-c', 'trap "" TERM; echo $$; while :; do sleep 1; done']
        with patch.object(burst, 'STOP_GRACE_SECONDS', 1):
            process = self.start([stubborn])
        pids = self.client_pids(process, 1)
        process.stdin.close()
        # SIGKILL takes the script too, so only the client's absence is checked.
        process.wait(timeout=20)
        deadline = time.monotonic() + 5
        while not gone(pids[0]) and time.monotonic() < deadline:
            time.sleep(.05)
        self.assertTrue(gone(pids[0]))


def listing(*apps):
    return {'apps': {'app': [dict(id=i, name=n, user=u, state=s) for i, n, u, s in apps]}}


class AbortCleanupTests(unittest.TestCase):
    """An aborted stage cancels every application it owns, including late ones, and no one else's."""

    def cancel(self, listings, known=(), results=None):
        results = results or SimpleNamespace(returncode=0)
        with patch.object(burst, 'TRANSPORT', None), \
             patch.object(burst, 'api', side_effect=listings), \
             patch.object(burst.time, 'sleep'), \
             patch.object(burst.subprocess, 'run', **(
                 dict(side_effect=results) if isinstance(results, list)
                 else dict(return_value=results))) as external:
            outcome = burst.cancel_stage_applications('unused', {'week09-s-alice-0', 'week09-s-alice-1'},
                                                      'alice', set(known))
        return outcome, [call.args[0][-1] for call in external.call_args_list]

    def test_application_that_appears_after_the_abort_is_still_cancelled(self):
        late = listing(('application_1_2', 'week09-s-alice-1', 'alice', 'ACCEPTED'))
        (cancelled, failed), killed = self.cancel([{}, late] + [late] * burst.CLEANUP_POLLS,
                                                  known=['application_1_1'])
        self.assertEqual(killed, ['application_1_1', 'application_1_2'])
        self.assertEqual((cancelled, failed), (['application_1_1', 'application_1_2'], []))

    def test_same_name_from_another_user_and_other_names_are_never_cancelled(self):
        apps = listing(('application_1_5', 'week09-s-alice-0', 'bob', 'RUNNING'),
                       ('application_1_6', 'week09-s-alice-00', 'alice', 'RUNNING'),
                       ('application_1_7', 'week09-s-alice-0', 'alice', 'RUNNING'))
        _, killed = self.cancel([apps] * burst.CLEANUP_POLLS)
        self.assertEqual(killed, ['application_1_7'])

    def test_finished_application_is_left_alone(self):
        apps = listing(('application_1_1', 'week09-s-alice-0', 'alice', 'FINISHED'))
        _, killed = self.cancel([apps] * burst.CLEANUP_POLLS, known=['application_1_1'])
        self.assertEqual(killed, [])

    def test_one_timed_out_cancel_does_not_skip_the_rest_and_is_reported(self):
        timeout = burst.subprocess.TimeoutExpired('yarn', 30)
        done = SimpleNamespace(returncode=0)
        results = [timeout, done] + [timeout] * (burst.CLEANUP_POLLS - 1)
        (cancelled, failed), killed = self.cancel([{}] * burst.CLEANUP_POLLS,
                                                  known=['application_1_1', 'application_1_2'],
                                                  results=results)
        self.assertEqual(killed[:2], ['application_1_1', 'application_1_2'])
        self.assertEqual((cancelled, failed), (['application_1_2'], ['application_1_1']))

    def test_unreachable_resourcemanager_still_cancels_known_applications(self):
        (cancelled, failed), killed = self.cancel(OSError('no route'), known=['application_1_1'])
        self.assertEqual((cancelled, failed, killed),
                         (['application_1_1'], [], ['application_1_1']))


if __name__ == '__main__':
    unittest.main()
