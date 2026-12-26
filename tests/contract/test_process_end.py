"""The adapter that ends a session of another terminal (`adapters/process_end`): a hang-up (`SIGHUP`)
to one process, nothing else, after its refusals. Measured on 2026-11-24: a hang-up sent to the
listed `pid` ends an interactive Claude Code by itself, its conversation whole when it was idle.

Every refusal's test puts a recorder in the place of the module's `os` (its `kill`, `getpid`, `getppid`) and a
stand-in for `_process.run` (the process list): a refusal that is missing fails the test, it never hangs up the
test's own shell. One test alone sends a real signal: to a `sleep` the test started itself, with the adapter told
to look for `sleep` in place of `claude`.
"""
import asyncio                                                               # the adapter is async
import os                                                                    # the test's own pids
import signal                                                                # SIGHUP
import subprocess                                                            # the one child the test signals
import types                                                                 # the recorder in the place of `os`

import pytest                                                                # parametrised cases

from ade.adapters import process_end as module                               # under test
from ade.adapters._process import Ran                                        # what a run returns
from tests.fakes.log import FakeLog                                          # in memory

PID = 424242                                                                 # a made-up process


def recorder(monkeypatch, raises: "BaseException | None" = None) -> list:
    """The module's `os` replaced: `kill` records (pid, signal) and sends nothing (or raises `raises`); the
    backend's own pid and its parent's are made up. The record, for the test."""
    sent = []                                                                # every kill asked for

    def kill(pid, sig):
        """Recorded; nothing is sent."""
        sent.append((pid, sig))                                              # what would have been sent
        if raises is not None:                                               # the system's answer
            raise raises                                                     # as `os.kill` raises it
    monkeypatch.setattr(module, "os", types.SimpleNamespace(kill=kill, getpid=lambda: 7001, getppid=lambda: 7000))
    return sent                                                              # read by the test


def listing(monkeypatch, answer) -> list:
    """`_process.run` replaced: each call recorded; `answer` is a `Ran` to return or an error to raise."""
    asked = []                                                               # (argv, cwd, env, timeout, bytes)

    async def run(argv, cwd, env, timeout_s, max_bytes):
        """The stand-in: recorded, then answered."""
        asked.append((tuple(argv), cwd, env, timeout_s, max_bytes))          # what was asked
        if isinstance(answer, BaseException):                                # a `ps` that cannot start
            raise answer                                                     # as `_process.run` raises it
        return answer                                                        # as `_process.run` returns it
    monkeypatch.setattr(module._process, "run", run)                         # what the adapter calls
    return asked                                                             # read by the test


def hang_up(pid, log=None, name=None):
    """One call of the adapter, run to its end."""
    end = module.ProcessEnd(log or FakeLog()) if name is None else module.ProcessEnd(log or FakeLog(), name)
    return asyncio.run(end.hang_up(pid, "sid:made-up"))                      # the row's key, made up


@pytest.mark.parametrize("pid", [0, 1, -5, True, "4242", 4.0, None])
def test_a_pid_that_is_not_a_positive_integer_above_one_is_refused_before_anything(monkeypatch, pid):
    # Catches: `kill(0)` (the whole process group), `kill(-n)` (another group), `kill(1)` (init), or a string or a
    # boolean read as a number, ever reaching the system.
    sent, asked = recorder(monkeypatch), listing(monkeypatch, Ran(0, b"claude\n", b"", False))
    with pytest.raises(ValueError):                                          # refused
        hang_up(pid)
    assert sent == [] and asked == []                                        # nothing sent, nothing even read


@pytest.mark.parametrize("pid", [7001, 7000])
def test_the_backends_own_process_and_its_parent_are_refused(monkeypatch, pid):
    # Catches: the app hanging itself up, or the terminal (or session) it was started from.
    sent, asked = recorder(monkeypatch), listing(monkeypatch, Ran(0, b"claude\n", b"", False))
    with pytest.raises(ValueError):                                          # refused
        hang_up(pid)
    assert sent == [] and asked == []                                        # nothing sent


@pytest.mark.parametrize("args", [b"sleep 30\n", b"zsh -c claude stop x\n", b"node /made-up/cli.js\n",
                                  b"/usr/bin/claude-code\n", b"\n"])
def test_a_process_whose_command_line_does_not_name_claude_is_refused(monkeypatch, args):
    # Catches: a hang-up sent on the list's word alone to a pid now held by another program (a stale entry after a
    # crash: not measured), a shell that only mentions `claude`, or a program merely named like it.
    sent, asked = recorder(monkeypatch), listing(monkeypatch, Ran(0, args, b"", False))
    with pytest.raises(ValueError, match="nothing was sent"):                # refused, said
        hang_up(PID)
    assert sent == [] and asked == [(("ps", "-ww", "-o", "args=", "-p", str(PID)), None, None, 1.0, 64 * 1024)]  # one read


@pytest.mark.parametrize("answer", [OSError(2, "No such file or directory"), Ran(2, b"", b"made-up\n", False),
                                    Ran(None, b"", b"", False)], ids=["no-ps", "ps-failed", "ps-timed-out"])
def test_a_process_list_that_cannot_be_read_is_refused(monkeypatch, answer):
    # Catches: a hang-up sent with nothing read of the process (the check skipped when `ps` fails).
    sent = recorder(monkeypatch)                                             # nothing may be sent
    listing(monkeypatch, answer)                                             # a `ps` that cannot answer
    with pytest.raises(ValueError, match="nothing was sent"):                # refused, said
        hang_up(PID)
    assert sent == []                                                        # nothing sent


@pytest.mark.parametrize("args", [b"claude\n", b"/home/user/.local/bin/claude --resume x\n", b"claude --bg\n"])
def test_a_claude_process_gets_one_hang_up_and_one_log_line(monkeypatch, args):
    # Catches: another signal than the hang-up (one that cannot be refused), a second signal, a command line logged
    # (it may hold a prompt), or a hang-up that leaves no trace in the log.
    sent, log = recorder(monkeypatch), FakeLog()                             # the record; the log
    listing(monkeypatch, Ran(0, args, b"", False))                           # `claude`, by its name or a path
    assert hang_up(PID, log) is True                                         # sent
    assert sent == [(PID, signal.SIGHUP)]                                    # one hang-up, nothing else
    assert log.events == [("hang_up", {"session": "sid:made-up", "pid": PID})]  # the row's key and the pid only


def test_a_process_already_gone_is_not_an_error(monkeypatch):
    # Catches: a bring that fails because the process ended by itself a moment before (it ended: what was wanted).
    sent = recorder(monkeypatch)                                             # nothing may be sent
    listing(monkeypatch, Ran(1, b"", b"", False))                            # `ps -p` of no such process
    assert hang_up(PID) is False and sent == []                              # gone: nothing sent, no error
    sent = recorder(monkeypatch, ProcessLookupError(3, "No such process"))   # gone between the read and the signal
    listing(monkeypatch, Ran(0, b"claude\n", b"", False))                    # still there when read
    assert hang_up(PID) is False and sent == [(PID, signal.SIGHUP)]          # asked once; gone: no error


def test_a_process_of_another_user_is_an_error_in_the_systems_words(monkeypatch):
    # Catches: a refusal of the system turned into «ended» (the bring would wait and resume a live session).
    recorder(monkeypatch, PermissionError(1, "Operation not permitted"))     # the system refuses
    listing(monkeypatch, Ran(0, b"claude\n", b"", False))                    # it reads as claude
    with pytest.raises(PermissionError, match="Operation not permitted"):    # in the system's words
        hang_up(PID)


def test_the_one_real_signal_ends_a_child_the_test_started_itself(tmp_path):
    # Catches: a hang-up that is not sent at all, or sent to another process than the one named (the real `ps` and
    # the real `os.kill`, on a `sleep` this test started; the adapter told to look for `sleep`).
    child = subprocess.Popen(["sleep", "30"], stdin=subprocess.DEVNULL)      # the test's own child
    try:
        assert hang_up(child.pid, name="sleep") is True                      # sent
        assert child.wait(timeout=10) == -signal.SIGHUP                      # it ended by the hang-up
    finally:
        if child.poll() is None:                                             # still there: the adapter failed
            child.kill()                                                     # the test's own child only
            child.wait()                                                     # reaped
    assert os.getpid() != child.pid                                          # never the test itself
