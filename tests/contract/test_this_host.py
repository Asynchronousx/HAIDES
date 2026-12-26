"""The halves that serve this machine, for real: what `adapters/hosted` gives with no host named, asked of the system the
suite runs on. Only processes that the test starts, in folders of its own: no start file of a person is read and no
`claude` is run. The same file holds on every host that has these halves: it is how they are tried on a machine of its
kind. The pty's own cases run there as they are (`test_pty_bridge`), the hang-up's too (`test_process_end`)."""
import asyncio                                                               # the ports' coroutines
import os                                                                    # what may be run here
import re                                                                    # a number in what a program printed
import signal                                                                # how a process ended
import subprocess                                                            # the processes the test starts
import sys                                                                   # this interpreter

import pytest                                                                # one case a shell

from ade.adapters import hosted                                              # the table, no host named
from ade.adapters.clock import Clock                                         # the bound of an end
from tests.contract.standins import gone, wait_until                         # a process's end; a bounded wait
from tests.contract.test_pty_bridge import Seen                              # what a pty handed on
from tests.desktop_rig import child_env, own_folders                         # a process on the test's own folders
from tests.fakes.control_file import FakeControlFile                         # a control file in memory
from tests.fakes.log import FakeLog                                          # in memory

STARTS = {"/bin/sh": (".profile",), "/bin/bash": (".bash_profile",), "/bin/zsh": (".zprofile", ".zshrc")}  # what a login,
SHELLS = [shell for shell in STARTS if os.access(shell, os.X_OK)]            # interactive shell reads; those of this machine
WAITS = 'echo "ready-$$"; exec sleep 60'                                     # a program that says it runs, then waits


def home_of(shell: str, folder) -> dict[str, str]:
    """A made-up environment whose home, in `folder`, holds the start files of `shell`: each exports a name of its own
    and puts a made-up folder first on the PATH."""
    for name in STARTS[shell]:                                               # each file
        (folder / name).write_text(f'export MADE_UP{name.replace(".", "_")}=read PATH="/made-up{name}:$PATH"\n')
    return {"HOME": str(folder), "SHELL": shell, "PATH": "/usr/bin:/bin", "LANG": "C"}  # nothing of the person's


def test_the_home_and_the_shell_of_this_account_are_there():
    # Catches: a home or a shell made up from another system's rules, where every session would fail to start.
    env = hosted.env()                                                       # over this process's own
    assert env.home().is_dir() and os.access(env.shell_program(), os.X_OK)   # a folder; a program that runs


@pytest.mark.parametrize("shell", SHELLS)
def test_a_login_shell_of_this_system_gives_what_its_start_files_set(shell, tmp_path):
    # Catches: a shell of this system started neither as a login nor as an interactive one by the app's line, or an
    # `env` that prints another form: the PATH a person sets there would never reach `claude`.
    own, log = home_of(shell, tmp_path), FakeLog()                           # made up; what is said
    got = asyncio.run(hosted.login_environment(hosted.env(own).shell_program(), own, log))  # the real shell, once
    assert [fields["state"] for _, fields in log.events] == ["read"], log.events  # a block, whole
    for name in STARTS[shell]:                                               # each start file was read
        assert got[f"MADE_UP{name.replace('.', '_')}"] == "read" and f"/made-up{name}" in got["PATH"].split(os.pathsep)


@pytest.mark.parametrize("shell", SHELLS)
def test_a_sessions_shell_runs_in_a_terminal_of_this_system(shell, tmp_path):
    # Catches: a child with no controlling terminal (Ctrl+C would end nothing), a size that never reaches it, a shell
    # that does not take its login flag, or an end that is not seen.
    env = hosted.env(home_of(shell, tmp_path))                               # the start files in the test's folder

    async def run():
        """One shell, as a pane opens it, to its end."""
        pty = hosted.new_pty()()                                             # as a use case makes it
        seen = Seen(pty)                                                     # its output and its end
        await pty.open(env.shell_line(), str(tmp_path), env.pty_environment(), 90, 30)  # the line and what it gets
        pty.feed_pty(b"stty size\n")                                         # the size, asked by a program in it
        await seen.until(lambda: b"30 90" in seen.output)                    # as given
        pty.feed_pty(f"sh -c '{WAITS}'\n".encode())                          # a program in the foreground
        await seen.until(lambda: re.search(rb"ready-\d+", seen.output))      # it runs
        pty.feed_pty(b"\x03")                                                # Ctrl+C
        pty.feed_pty(b'echo "after-$?-$MADE_UP' + STARTS[shell][0].replace(".", "_").encode() + b'"\n')  # the shell again
        await seen.until(lambda: b"after-130-read" in seen.output)           # ended by SIGINT; a login shell answers
        pty.feed_pty(b"exit 7\n")                                            # its end
        await seen.until(lambda: any(kind == "exit" for kind, _ in seen.events))  # seen
        return seen.events[-1], pty.pid                                      # the last thing it said
    last, pid = asyncio.run(run())                                           # its loop is closed here
    assert last == ("exit", 7) and gone(pid)                                 # its code; nothing left behind


def test_another_client_is_found_in_the_process_list_of_this_system(tmp_path, monkeypatch):
    # Catches: a process list that this system prints in another form than the rule reads (a header, one column, a line
    # cut to a width), or the pane's own client counted as another.
    monkeypatch.setenv("COLUMNS", "40")                                      # exported by a person's start files: a width
    (tmp_path / "attach").write_text("read made_up\n")                       # waits until its input ends
    name, log = f"made-up-{os.getpid()}-{'x' * 90}", FakeLog()               # nobody else's, and a long one
    ours, other = (subprocess.Popen(["claude", "attach", name], executable="/bin/sh", cwd=tmp_path,
                                    stdin=subprocess.PIPE) for _ in range(2))  # two command lines of a client
    try:
        found = lambda: asyncio.run(hosted.clients(log).others(name, None, ours.pid))  # the real list, once
        assert wait_until(lambda: found() == [other.pid]), found()           # the other one alone
        assert log.events == []                                              # nothing failed
    finally:
        for proc in (ours, other):                                           # the test's own
            proc.stdin.close(), proc.wait(10)                                # ended, reaped


def test_a_backend_of_this_system_is_known_by_its_line_and_ended(tmp_path, monkeypatch):
    # Catches: the words this system prints for a backend read as another program's (`haides --stop` would refuse every
    # one), or an end said while it still runs.
    own = own_folders(monkeypatch, tmp_path)                                 # never the person's, whatever the line runs
    package = tmp_path / "ade"                                               # a stand-in for the package, whole: found first
    package.mkdir(), (package / "__init__.py").write_text("")                # (without this file the real one would run)
    (package / "__main__.py").write_text("import time\nprint('ready', flush=True)\ntime.sleep(60)\n")
    proc = subprocess.Popen([sys.executable, "-m", "ade", "--no-window"], cwd=tmp_path, env=child_env(own),
                            stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)  # the line of a backend with no window
    try:
        assert proc.stdout.readline() == b"ready\n" and hosted.alive(proc.pid)  # the stand-in runs
        assert asyncio.run(hosted.backend_end(Clock()).end(proc.pid, lambda: True, FakeControlFile())) is True  # ended
        assert proc.wait(5) == -signal.SIGTERM and not hosted.alive(proc.pid)  # by the one signal; reaped
    finally:
        if proc.poll() is None:                                              # still there: the adapter failed
            proc.kill(), proc.wait()                                         # the test's own child only
        proc.stdout.close()                                                  # no descriptor left
