"""Safety and evidence checks; never connect to the cluster."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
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


class ExperimentSafetyTests(unittest.TestCase):
    """Experiments reject unsafe paths/caps and validate complete register evidence."""

    def test_reject_other_users_and_traversal(self):
        for path in ('/user/bob/output', '/user/alice/../bob/output', '/tmp/output'):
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
            command = burst.command_for('/user/alice/input', '/user/alice/out', 'test', 'alice')
        self.assertIn('mapreduce.map.memory.mb=1024', command)
        self.assertIn('yarn.app.mapreduce.am.resource.mb=1024', command)
        self.assertIn('yarn.app.mapreduce.am.staging-dir=/user/alice/.staging', command)
        self.assertIn('/home/alice/project/week-07/scripts/hadoop/fm_mapper.py',
                      command[command.index('-files') + 1])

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

    def test_health_abort_kills_only_the_recorded_experiment_application(self):
        class Process:
            stdout = iter(['Submitted application application_1_1\n'])
            returncode = None
            def poll(self):
                return self.returncode
            def terminate(self):
                self.returncode = -15
            def wait(self, timeout=None):
                return self.returncode

        class ImmediateThread:
            def __init__(self, target, args, **kwargs):
                self.target, self.args = target, args
            def start(self):
                self.target(*self.args)
            def join(self, **kwargs):
                pass

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            expected = root / 'expected.json'
            expected.write_text(__import__('json').dumps({i: 0 for i in range(128)}))
            args = SimpleNamespace(hdfs_input='/user/alice/input', hdfs_output='/user/alice/out',
                                   stage='abort-test', start_at=None, expected=expected, jobs=1,
                                   execute=True, hosts='a,b,c,d', rm_url='unused', timeout=10,
                                   evidence=root / 'evidence')
            with patch.object(burst, 'TRANSPORT', None), \
                 patch.object(burst, 'identity', return_value='alice'), \
                 patch.object(burst, 'command_for', return_value=['fake-hadoop']), \
                 patch.object(burst, 'exists', return_value=False), \
                 patch.object(burst, 'run', return_value=''), \
                 patch.object(burst, 'health', side_effect=[{}, RuntimeError('unhealthy')]), \
                 patch.object(burst.subprocess, 'Popen', return_value=Process()), \
                 patch.object(burst.subprocess, 'run') as external, \
                 patch.object(burst.threading, 'Thread', ImmediateThread):
                self.assertEqual(burst.launch(args), 1)
            external.assert_called_once_with(['yarn', 'application', '-kill', 'application_1_1'],
                                              stdin=burst.subprocess.DEVNULL, timeout=30)


class SingleConnectionBatchTests(unittest.TestCase):
    """A remote batch of any size uses one SSH connection and keeps each job's result apart."""

    def test_script_starts_every_job_in_the_background_then_waits(self):
        script = burst.batch_script([['hadoop', 'jar', 'a b.jar'], ['hadoop', 'jar', 'c.jar']])
        self.assertEqual(script.count(' &'), 2)
        self.assertIn("'a b.jar'", script)
        self.assertIn("s/^/JOB1 /", script)
        self.assertTrue(script.endswith('\nwait'))

    @unittest.skipUnless(shutil.which('bash') and shutil.which('sed'), 'needs bash and sed')
    def test_real_shell_tags_lines_and_reports_each_exit_status(self):
        script = burst.batch_script([['sh', '-c', 'echo first; exit 0'],
                                     ['sh', '-c', 'echo second >&2; exit 3']])
        script = script.replace('source /etc/profile.d/hadoop.sh\n', '')
        output = subprocess.run(['bash', '-c', script], text=True, capture_output=True,
                                stdin=subprocess.DEVNULL, timeout=30).stdout
        self.assertEqual(sorted(output.splitlines()),
                         ['JOB0 BURST_EXIT 0', 'JOB0 first', 'JOB1 BURST_EXIT 3', 'JOB1 second'])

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

    def test_ten_remote_jobs_open_one_connection(self):
        class Connection:
            stdout = iter([f'JOB{i} Submitted application application_1_{i}\n' for i in range(10)]
                          + [f'JOB{i} BURST_EXIT 0\n' for i in range(10)])
            def poll(self):
                return 0
            def wait(self, timeout=None):
                return 0

        class ImmediateThread:
            def __init__(self, target, args, **kwargs):
                self.target, self.args = target, args
            def start(self):
                self.target(*self.args)
            def join(self, **kwargs):
                pass

        registers = ''.join(f'{i}\t0\n' for i in range(128))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            expected = root / 'expected.json'
            expected.write_text(json.dumps({i: 0 for i in range(128)}))
            args = SimpleNamespace(hdfs_input='/user/alice/input', hdfs_output='/user/alice/out',
                                   stage='ten', start_at=None, expected=expected, jobs=10,
                                   execute=True, hosts='a,b,c,d', rm_url='unused', timeout=10,
                                   evidence=root / 'evidence')
            finished = {'app': dict(state='FINISHED', finalStatus='SUCCEEDED')}
            with patch.object(burst, 'TRANSPORT', 'alice@controller'), \
                 patch.object(burst, 'identity', return_value='alice'), \
                 patch.object(burst, 'command_for', return_value=['fake-hadoop']), \
                 patch.object(burst, 'exists', return_value=False), \
                 patch.object(burst, 'run', side_effect=lambda command: registers if 'dfs' in command else '0'), \
                 patch.object(burst, 'health', return_value={}), \
                 patch.object(burst, 'api', side_effect=lambda base, endpoint: finished if '/' in endpoint else {}), \
                 patch.object(burst.subprocess, 'Popen', return_value=Connection()) as popen, \
                 patch.object(burst.threading, 'Thread', ImmediateThread):
                self.assertEqual(burst.launch(args), 0)
            self.assertEqual(popen.call_count, 1)
            manifest = json.loads((root / 'evidence' / 'manifest.json').read_text())
            self.assertEqual([job['application_id'] for job in manifest['jobs']],
                             [f'application_1_{i}' for i in range(10)])
            self.assertTrue(all(job['registers_match'] for job in manifest['jobs']))


if __name__ == '__main__':
    unittest.main()
