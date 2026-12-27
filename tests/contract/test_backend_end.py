"""The adapter that ends the app's own backend (`adapters/backend_end`): its command-line rule written out
case by case, and its signal on processes this test started itself (a Python child that sleeps, the
adapter told to expect its command line): through a pidfd, through `os.kill` on a system without one, a process that
does not end within the bound, and every refusal before anything is sent. The processes are real, so the half asked is
the one of the host that runs the suite; `test_second_host.py` puts the second host's in its place.
"""
import asyncio                                                               # the adapter is async
import os                                                                    # the test's own pids; no pidfd
import signal                                                                # SIGTERM
import subprocess                                                            # the children the test signals
import sys                                                                   # this interpreter
import time                                                                  # a moment
from pathlib import Path                                                     # what the system says of a process

import pytest                                                                # the cases

from ade.adapters import backend_end as module                               # under test: the rule, the first host's half
from ade.adapters import hosted                                              # this host's half
from ade.adapters.clock import Clock                                         # the real clock: the bound is short
from tests.desktop_rig import child_env, own_folders                         # the test's own folders
from tests.fakes.control_file import FakeControlFile                         # a control file in memory

SLEEP = ("-c", "import time; time.sleep(60)")                                # a child that waits to be ended
DEAF = ("-c", "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready', flush=True); "
              "time.sleep(60)")                                              # one that does not end on SIGTERM


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder."""
    return own_folders(monkeypatch, tmp_path)                                # never the person's


@pytest.mark.parametrize("argv", [
    ["/x/.venv/bin/python", "-m", "ade"],                                    # `ade` alone, as `python -m ade`
    ["/x/.venv/bin/python3", "-m", "ade", "--no-window"],                    # the autostart entry's line
    ["python3.14", "-m", "ade"],                                             # an interpreter by its versioned name
    ["/x/.venv/bin/python3", "/x/.venv/bin/haides"],                          # the console script
    ["/x/.venv/bin/python3", "/x/.venv/bin/haides", "--no-window"],           # the console script, no window
])
def test_the_rule_accepts_the_apps_own_backend(argv):
    # Catches: a check by the first word alone, which refuses every real backend (`python` is not `ade`).
    assert module.is_backend(argv) is True


@pytest.mark.parametrize("argv", [
    ["/x/.venv/bin/python", "-m", "ade", "state"],                           # a client of the table
    ["/x/.venv/bin/python", "-m", "ade", "--stop"],                          # `ade --stop` itself
    ["/x/.venv/bin/python", "-m", "ade", "--no-window", "--no-window"],      # more than the one flag
    ["/x/.venv/bin/python3", "/x/.venv/bin/haides", "stop", "abc"],           # a client, by the console script
    ["/x/ade-worktrees/desktop/.venv/bin/python", "-c", "pass"],             # a path that merely contains `ade`
    ["vim", "ade/launcher.py"],                                              # an editor on the app's code
    ["/usr/bin/haides", "-m", "ade"],                                        # not an interpreter
    ["bash", "-c", "python -m ade"],                                         # a shell that mentions it
    ["python", "-m", "adelaide"],                                            # another module
    ["python", "-m", "tests.fakes.app"],                                     # the fake app, unless expected
    ["python"],                                                              # an interpreter alone
    ["pythonista", "-m", "ade"],                                             # a program named like one
    [],                                                                      # a process that has ended (zombie)
])
def test_the_rule_refuses_everything_else(argv):
    # Catches: a looser «names ade» check that accepts an editor, a client, the worktree's interpreter
    # or a reused pid.
    assert module.is_backend(argv) is False


def test_an_injected_program_replaces_the_module_and_the_console_script():
    # Catches: a test seam that also lets the console script through (only the real program has one).
    program = ("-m", "tests.fakes.app", "--scene", "control")                # what a test expects
    assert module.is_backend(["python", *program], program) is True          # the fake app
    assert module.is_backend(["python", *program, "--no-window"], program) is True  # with the one flag
    assert module.is_backend(["python", "/x/bin/haides"], program) is False   # not the console script
    assert module.is_backend(["python", "-m", "ade"], program) is False      # nor the real app


def child(own, program=SLEEP) -> subprocess.Popen:
    """A Python child of this test, with an explicit environment; given back once the system has its command line, by which the
    adapter knows it: Linux writes that down a moment after the start."""
    proc = subprocess.Popen([sys.executable, *program], env=child_env(own), stdout=subprocess.PIPE,
                            stdin=subprocess.DEVNULL)                        # its output read when asked
    line, until = Path(f"/proc/{proc.pid}/cmdline"), time.monotonic() + 5    # no such file on another system
    while line.exists() and not line.read_bytes() and time.monotonic() < until:  # still empty
        time.sleep(0.001)                                                    # a moment
    return proc


def end(pid, program=SLEEP, proof=lambda: True, control=None, end_s=module.END_S):
    """One call of the adapter, run to its end."""
    ender = hosted.half("backend_end")(Clock(), program, end_s)              # this host's; the real clock
    return asyncio.run(ender.end(pid, proof, control or FakeControlFile()))  # no file: nothing to wait for


def test_a_term_through_a_pidfd_ends_the_process(own):
    # Catches: a signal that is not sent, or a return before the process has ended.
    proc = child(own)                                                        # this test's own
    try:
        assert end(proc.pid) is True and proc.wait(5) == -signal.SIGTERM    # ended by the SIGTERM
    finally:
        proc.kill() if proc.poll() is None else None                         # never left behind
        proc.wait()                                                          # reaped


def test_a_system_with_no_pidfd_gets_os_kill(own, monkeypatch):
    # Catches: a `--stop` that cannot end anything where `pidfd_open` is missing.
    monkeypatch.delattr(os, "pidfd_open", raising=False)                     # an older system
    proc = child(own)                                                        # this test's own
    try:
        assert end(proc.pid) is True and proc.wait(5) == -signal.SIGTERM    # ended by `os.kill`
    finally:
        proc.kill() if proc.poll() is None else None                         # never left behind
        proc.wait()                                                          # reaped


def test_a_process_still_there_after_the_bound_is_said(own):
    # Catches: a `--stop` that waits forever, or that says «ended» of a backend still running.
    proc = child(own, DEAF)                                                  # ignores SIGTERM
    try:
        assert proc.stdout.readline() == b"ready\n"                          # its handler is set
        assert end(proc.pid, DEAF, end_s=0.5) is False and proc.poll() is None  # still there after the bound
    finally:
        proc.kill()                                                          # this test's own
        proc.wait()                                                          # reaped


def test_a_control_file_still_naming_the_process_is_waited_for(own):
    # Catches: «ended» said while the control file still names the backend (the next `ade` would follow it).
    proc = child(own)                                                        # this test's own
    stale = FakeControlFile(pid=proc.pid)                                    # a file naming it …
    stale.write("http://127.0.0.1:4321", "made-up-token")                    # … that nobody removes
    try:
        assert end(proc.pid, control=stale, end_s=0.5) is False              # the process ended; the file did not go
        assert proc.wait(5) == -signal.SIGTERM                               # it was sent
    finally:
        proc.kill() if proc.poll() is None else None                         # never left behind
        proc.wait()                                                          # reaped


@pytest.mark.parametrize("pid", [0, 1, -5, True, "4242", None])
def test_a_pid_that_is_not_one_process_is_refused_before_anything(pid):
    # Catches: a signal to a group (0, a negative pid), to init, or to a value that is no pid.
    with pytest.raises(ValueError, match="nothing was sent"):                # refused
        end(pid, proof=lambda: pytest.fail("the proof was asked"))           # before the proof


def test_the_backends_own_process_and_its_parent_are_refused():
    # Catches: `ade --stop` ending itself, or the shell that typed it.
    for pid in (os.getpid(), os.getppid()):                                  # this process; its parent
        with pytest.raises(ValueError, match="is haides's own or its parent: nothing was sent"):
            end(pid, proof=lambda: pytest.fail("the proof was asked"))       # before the proof


def test_an_unanswered_token_or_another_program_is_refused_and_nothing_is_sent(own):
    # Catches: a signal sent on the file's word alone, or to a process running another program.
    proc = child(own)                                                        # this test's own
    try:
        with pytest.raises(ValueError, match="did not answer its control file's token: nothing was sent"):
            end(proc.pid, proof=lambda: False)                               # the token unanswered
        with pytest.raises(ValueError, match=f"process {proc.pid} is not haides's backend: nothing was sent"):
            end(proc.pid, program=("-m", "ade"))                             # another program
        assert proc.poll() is None                                           # still running: nothing was sent
    finally:
        proc.kill()                                                          # this test's own
        proc.wait()                                                          # reaped


@pytest.mark.parametrize("argv", [
    ["/x/.venv/bin/python", "-m", "ade", "--shell"],                         # a window's, from source
    ["/tmp/.mount_x/resources/backend/ade", "--shell"],                      # the packaged one's
    ["/x/My", "Apps/x.app/Contents/Resources/backend/ade", "--shell"],       # as a list that loses the boundaries has it
])
def test_the_backend_of_a_window_is_refused_in_words_that_say_what_ends_it(argv):
    # Catches: «is not haides's backend» said of the very backend of the app that is open: a person with the packaged app
    # and a run from source types `haides --stop` and reads that their app is somebody else's.
    assert module.is_backend(argv) is False                                  # it ends with its window, never before it
    assert module.refused(4242, argv) == ("the backend runs in the app's window (process 4242); quit the app to end it: "
                                          "nothing was sent")
    assert module.refused(4242, argv[:-1]) == "process 4242 is not haides's backend: nothing was sent"  # by that word alone
    assert "is not haides's backend" in module.refused(4242, [])             # nothing to read


def test_the_backend_of_a_window_gets_no_signal(own):
    # Catches: the words changed and the refusal lost with them.
    proc = child(own, (*SLEEP, "--shell"))                                   # this test's own, started as a window starts its own
    try:
        with pytest.raises(ValueError, match="quit the app to end it: nothing was sent"):  # each half that reads the line
            end(proc.pid, program=("-m", "ade"))                             # what a backend by itself runs
        assert proc.poll() is None                                           # still running
    finally:
        proc.kill()                                                          # this test's own
        proc.wait()                                                          # reaped
