"""Refresh open apps. These tables are fixed, app folders cannot add a signal or command."""
import os
import signal
import subprocess
from pathlib import Path

PROC = Path('/proc')
RUNTIME = Path(os.getenv('XDG_RUNTIME_DIR') or f'/run/user/{os.getuid()}')
# Program name and the signal its own docs or source give for reloading colors.
SIGNALS = {
    'ghostty': ('ghostty', signal.SIGUSR2),
    'opencode': ('opencode', signal.SIGUSR2),
}
# None of these can start the app or its daemon.
COMMANDS = {
    'mako': ['busctl', '--user', '--auto-start=no', 'call', 'org.freedesktop.Notifications',
             '/fr/emersion/Mako', 'fr.emersion.Mako', 'Reload'],
    'tmux': ['tmux', '-N', 'source-file', '{output}'],
}
NEOVIM = "nvim_exec2(\"if get(g:, 'colors_name', '') ==# 'kde-expressive' | colorscheme kde-expressive | mode | endif\", {})"
TIMEOUT = 2


def matches(pid, program, number=None):
    """True only for this user's own copy of the program, and only if it handles the signal."""
    try:
        if os.path.basename(os.readlink(PROC / str(pid) / 'exe')) != program:
            return False
        lines = (PROC / str(pid) / 'status').read_text().splitlines()
        status = dict(line.split(':', 1) for line in lines if ':' in line)
        return (status['Uid'].split() == [str(os.getuid())] * 4 and
                (number is None or bool(int(status['SigCgt'], 16) >> (number - 1) & 1)))
    except (OSError, KeyError, ValueError):
        return False


def send(program, number):
    for proc in PROC.glob('[0-9]*'):
        pid = int(proc.name)
        if not matches(pid, program, number):
            continue
        try:
            fd = os.pidfd_open(pid)  # stays with this process even if its number is reused
        except OSError:
            continue
        try:
            if matches(pid, program, number):
                signal.pidfd_send_signal(fd, number)
        except OSError:
            pass
        finally:
            os.close(fd)


def run(commands):
    """Run together, quietly, and stop whatever is still going after the timeout."""
    running = [subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL) for command in commands]
    try:
        for process in running:
            process.wait(TIMEOUT)
    except subprocess.TimeoutExpired:
        pass
    finally:
        for process in running:
            if process.poll() is None:
                process.kill()
                process.wait()


def reload(name, output):
    """Best effort. An app that misses this shows the new colors when it is reopened."""
    try:
        if name in SIGNALS:
            send(*SIGNALS[name])
        elif name in COMMANDS:
            run([[part.replace('{output}', str(output)) for part in COMMANDS[name]]])
        elif name == 'neovim':
            run([['nvim', '--server', str(socket), '--remote-expr', NEOVIM]
                 for socket in RUNTIME.glob('nvim.[0-9]*.[0-9]*')
                 if socket.is_socket() and matches(socket.name.split('.')[1], 'nvim')])
    except (OSError, subprocess.SubprocessError):
        pass
