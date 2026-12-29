import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import catalog
import live

PROGRAM = os.path.basename(os.path.realpath(sys.executable))
CHILD = """import signal, sys, time
if sys.argv[1] == 'handle':
    signal.signal(signal.SIGUSR2, lambda *_: print('reloaded', flush=True))
if sys.argv[1] == 'ignore':
    signal.signal(signal.SIGUSR2, signal.SIG_IGN)
print('ready', flush=True)
while True:
    time.sleep(.05)
"""


class LiveTests(unittest.TestCase):
    def setUp(self):
        # Only processes started here are visible, never the apps on this computer.
        self.proc = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(live, 'PROC', self.proc))

    def child(self, mode):
        process = subprocess.Popen([sys.executable, '-c', CHILD, mode], stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.assertEqual(process.stdout.readline(), 'ready\n')
        (self.proc / str(process.pid)).symlink_to(f'/proc/{process.pid}')
        return process

    def test_only_a_program_with_a_handler_is_signalled(self):
        handles, ignores, plain = (self.child(mode) for mode in ('handle', 'ignore', 'plain'))
        live.send(PROGRAM, signal.SIGUSR2)
        self.assertEqual(handles.stdout.readline(), 'reloaded\n')
        time.sleep(.2)
        self.assertEqual([p.poll() for p in (handles, ignores, plain)], [None] * 3)
        self.assertTrue(live.matches(handles.pid, PROGRAM, signal.SIGUSR2))
        self.assertFalse(live.matches(plain.pid, PROGRAM, signal.SIGUSR2))
        self.assertFalse(live.matches(handles.pid, PROGRAM, signal.SIGUSR1))

    def test_unclear_processes_are_left_alone(self):
        handles = self.child('handle')
        with patch('live.signal.pidfd_send_signal') as sent:
            live.send('ghostty', signal.SIGUSR2)  # other program
            with patch('live.os.getuid', return_value=os.getuid() + 1):
                live.send(PROGRAM, signal.SIGUSR2)  # other user
            with patch.object(live, 'matches', side_effect=[True, False]):
                live.send(PROGRAM, signal.SIGUSR2)  # changed right before sending
            (self.proc / str(handles.pid)).unlink()
            (self.proc / str(handles.pid)).mkdir()
            live.send(PROGRAM, signal.SIGUSR2)  # nothing to read
            sent.assert_not_called()

    def test_zathura_only_sends_colors_to_open_readers(self):
        output = self.proc / 'colors'
        output.write_text('set default-bg "#112233"\n')
        with patch('live.run') as run, patch('live.matches', return_value=True) as matches:
            live.reload('zathura', output)
            run.assert_not_called()
            for pid in ('41', '42'):
                (self.proc / pid).mkdir()
            live.reload('zathura', output)
            commands = run.call_args.args[0]
            self.assertEqual({cmd[4] for cmd in commands}, {'org.pwmt.zathura.PID-41', 'org.pwmt.zathura.PID-42'})
            for cmd in commands:
                self.assertIn('--auto-start=no', cmd)
                self.assertEqual(cmd[-3:], ['ExecuteCommand', 's', 'set default-bg "#112233"'])
            run.reset_mock()
            matches.return_value = False
            live.reload('zathura', output)
            matches.return_value = True
            for line in ('quit', 'set recolor false', 'set default-bg "#112233"; quit'):
                output.write_text('set default-bg "#112233"\n' + line)
                live.reload('zathura', output)
            run.assert_not_called()

    def test_zathura_stops_after_timeout(self):
        output = self.proc / 'colors'
        output.write_text('set default-bg "#112233"\nset default-fg "#abcdef"\n')
        (self.proc / '41').mkdir()
        with patch('live.matches', return_value=True), patch('live.subprocess.Popen') as start:
            start.return_value.wait.side_effect = subprocess.TimeoutExpired('busctl', live.TIMEOUT)
            live.reload('zathura', output)
            self.assertEqual(start.call_count, 1)

    def test_slow_or_missing_commands_do_not_block(self):
        start = time.monotonic()
        with patch.object(live, 'TIMEOUT', .1), patch.dict(live.COMMANDS, slow=['sleep', '20'], gone=['/no/such/app']):
            live.reload('slow', Path('/x'))
            live.reload('gone', Path('/x'))
        self.assertLess(time.monotonic() - start, 5)

    def test_tables_only_name_known_apps(self):
        apps = {folder.name for folder in (catalog.HERE / 'apps').iterdir()}
        self.assertLessEqual({*live.SIGNALS, *live.COMMANDS, *live.EDITORS}, apps)

    def test_editor_package_points_at_the_theme(self):
        output = self.proc / 'package.json'
        output.write_text(json.dumps(dict(
            name='kde-expressive', displayName='KDE Expressive', publisher='local', version='1.0.0', engines={},
            categories=[], contributes=dict(themes=[dict(label='KDE Expressive', path='./package.json')]), colors={})))

        def install(command, **kwargs):
            self.assertEqual(command[:2] + command[3:], ['codium', '--install-extension', '--force'])
            self.assertNotIn('VSCODE_IPC_HOOK_CLI', kwargs['env'])
            with zipfile.ZipFile(command[2]) as archive:
                self.assertEqual(archive.namelist(), ['extension/package.json'])
                manifest = json.loads(archive.read('extension/package.json'))
            self.assertNotIn('colors', manifest)
            theme = manifest['contributes']['themes'][0]['path']
            self.assertEqual(os.path.normpath(os.path.join('/a/b/c', theme)), str(output))
            return subprocess.CompletedProcess(command, 0)

        with patch('live.subprocess.run', side_effect=install), patch.dict(os.environ, VSCODE_IPC_HOOK_CLI='x'):
            self.assertTrue(live.register('codium', output))
        with patch('live.subprocess.run', side_effect=FileNotFoundError):
            self.assertFalse(live.register('codium', output))
