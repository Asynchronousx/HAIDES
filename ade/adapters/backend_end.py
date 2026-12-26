"""`haides --stop`: the app's own running backend ended by one SIGTERM, after two proofs, then waited for
(bounded) until its process is gone and its control file removed. No session is touched: the backend's own end
leaves every session running.

The two proofs, before any signal: the backend answers its control file's token (`proof`, asked by the
caller through the client: a pid reused by another program cannot hold the token), and the process's command line,
read from `/proc/<pid>/cmdline` split on NUL (the arguments' own boundaries, which `ps -o args=` loses), is a Python
interpreter running `-m ade`, or the console script `haides`, with nothing after but `--no-window` (`is_backend`). A
window's backend (`--shell`) is refused in words of its own (`refused`): the window would be left without one. The
process is held by a pidfd from before the proofs to the signal, so its number cannot pass to another process in
between; a system with no pidfd gets `os.kill`. `tests/unit/test_one_signal.py` pins both calls to this module.
"""
from __future__ import annotations

import asyncio                                                               # the bounded wait
import os                                                                    # the pidfd, the pids, `os.kill`
import re                                                                    # an interpreter's name
import select                                                                # whether a pidfd says the process ended
import signal                                                                # SIGTERM, the one signal
from pathlib import PurePosixPath                                            # a program named by a path
from typing import Callable, Sequence                                        # the proof; a command line

from ade.adapters.clock import Clock                                         # the bound (guard: the one clock)
from ade.adapters.control_file import ControlFile                            # whether its file was removed

PROGRAM = ("-m", "ade")                                                      # what the interpreter runs
SCRIPT = "haides"                                                            # or the console script, by its name
FLAGS = ("--no-window",)                                                     # all that may follow either
WINDOW = "--shell"                                                           # what follows a window's backend, packaged or not
END_S, PAUSE_S = 10.0, 0.05                                                  # the bound of the wait; a pause in it
MAX_BYTES = 64 * 1024                                                        # a command line, read whole
_PYTHON = re.compile(r"python[0-9.]*")                                       # `python`, `python3`, `python3.14`


def is_backend(argv: Sequence[str], program: Sequence[str] = PROGRAM) -> bool:
    """True when `argv` (a command line, one item per argument) is a Python interpreter running `program`, or, for
    the default program, the console script `haides`, with nothing after but `--no-window`. A test gives its own
    `program` (`-m tests.fakes.app --scene …`): the console script's form is then not accepted."""
    if len(argv) < 2 or not _PYTHON.fullmatch(PurePosixPath(argv[0]).name):  # not an interpreter running something
        return False                                                         # refused
    words = tuple(program)                                                   # what it must run
    if tuple(argv[1:1 + len(words)]) == words:                               # `python -m ade`
        rest = tuple(argv[1 + len(words):])                                  # what follows
    elif words == PROGRAM and PurePosixPath(argv[1]).name == SCRIPT:         # `python …/bin/haides`
        rest = tuple(argv[2:])                                               # what follows
    else:                                                                    # another program
        return False                                                         # refused
    return rest in ((), FLAGS)                                               # the backend alone, or with no window


def refused(pid: int, argv: Sequence[str]) -> str:
    """Why the process that holds the token gets no signal, for the person: it is the backend of a window, which ends
    with the app around it and not before, or it is no backend that runs by itself."""
    if argv and argv[-1] == WINDOW:                                          # whichever program it is: it answered the token
        return f"the backend runs in the app's window (process {pid}); quit the app to end it: nothing was sent"
    return f"process {pid} is not haides's backend: nothing was sent"        # an editor, a client, a number passed on


class BackendEnd:
    """Ends the backend a control file names, after its two proofs."""

    def __init__(self, clock: Clock, program: Sequence[str] = PROGRAM, end_s: float = END_S):
        """`program` is what the backend's interpreter must run (a test gives the fake app's); `end_s` the bound."""
        self._clock, self._program, self._end_s = clock, tuple(program), end_s  # the clock; the rule; the bound

    async def end(self, pid: int, proof: Callable[[], bool], control: ControlFile) -> bool:
        """SIGTERM to `pid` once `proof()` is True and its command line is the backend's, then wait until it is gone
        and `control` no longer names it: True when both happened within the bound, False when it is still ending.
        Raises `ValueError` before anything is sent for a pid it refuses, and the system's `OSError` (a process of
        another user) when the system refuses."""
        _checked(pid)                                                        # one ordinary process, not this one
        held = self._hold(pid)                                               # held from here; None: no pidfd here
        try:
            if not proof():                                                  # the token unanswered
                raise ValueError("the backend did not answer its control file's token: nothing was sent")
            if not self._gone(pid, held):                                    # it has not ended by itself meanwhile
                argv = self._command_line(pid)                               # as it was started
                if not is_backend(argv, self._program):                      # a window's, or another program holds it
                    raise ValueError(refused(pid, argv))                     # which of the two
                self._term(pid, held)                                        # the one signal
            return await self._ended(pid, held, control)                     # bounded
        finally:
            self._release(held)                                              # whatever happened

    # ---- the host's own steps: the second host's half (`macos/backend_end`) gives its own for each ----------------------
    def _hold(self, pid: int) -> int | None:
        """The process held from before the proofs to the signal: a pidfd, or None (none here, or gone already)."""
        return _pidfd(pid)                                                   # Linux 5.3 and later

    def _gone(self, pid: int, held: int | None) -> bool:
        """True once the process has ended."""
        return _gone(pid, held)                                              # its pidfd, else `/proc`

    def _command_line(self, pid: int) -> list[str]:
        """The process's command line, one item per argument; empty when gone."""
        return _command_line(pid)                                            # `/proc/<pid>/cmdline`

    def _term(self, pid: int, held: int | None) -> None:
        """The one signal, SIGTERM; gone meanwhile is fine."""
        _term(pid, held)                                                     # through the pidfd, else by number

    def _release(self, held: int | None) -> None:
        """What `_hold` opened, closed."""
        if held is not None:                                                 # opened here
            os.close(held)                                                   # released

    async def _ended(self, pid: int, held: int | None, control: ControlFile) -> bool:
        """Wait, on the app's clock, until the process is gone and its control file removed (or naming another)."""
        deadline = self._clock.monotonic() + self._end_s                     # the bound
        while not (self._gone(pid, held) and _removed(control, pid)):        # still ending
            if self._clock.monotonic() >= deadline:                          # past the bound
                return False                                                 # said by the caller
            await asyncio.sleep(PAUSE_S)                                     # a pause
        return True                                                          # ended, its file gone


def _checked(pid: object) -> None:
    """Refuse a pid that is not a positive integer above 1 (0 and a negative one name a group, 1 is init; a boolean or
    a string is no pid), and this process or its parent (`ade --stop` itself, the shell that typed it)."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 1:        # not one ordinary process
        raise ValueError(f"not a backend's process: {pid!r}: nothing was sent")  # refused before anything
    if pid in (os.getpid(), os.getppid()):                                   # this process, or who started it
        raise ValueError(f"process {pid} is haides's own or its parent: nothing was sent")


def _pidfd(pid: int) -> int | None:
    """A pidfd of `pid`, or None on a system that has none, or when the process is already gone."""
    opener = getattr(os, "pidfd_open", None)                                 # Linux 5.3 and later
    if opener is None:                                                       # an older system
        return None                                                          # `os.kill` then
    try:
        return opener(pid)                                                   # held until `end` returns
    except ProcessLookupError:                                               # gone already
        return None                                                          # `_gone` says so
    except OSError:                                                          # a kernel without the call
        return None                                                          # `os.kill` then


def _gone(pid: int, held: int | None) -> bool:
    """True once the process has ended: its pidfd readable, or, with none, no `/proc/<pid>` or a zombie's state."""
    if held is not None:                                                     # the reliable way
        return bool(select.select([held], [], [], 0)[0])                     # readable: it has exited
    try:
        with open(f"/proc/{pid}/stat", "rb") as handle:                      # read only
            fields = handle.read(MAX_BYTES).rsplit(b")", 1)[-1].split()      # after the program's name
    except (FileNotFoundError, ProcessLookupError):                          # no such process
        return True                                                          # gone
    return not fields or fields[0] in (b"Z", b"X")                           # a zombie has ended


def _command_line(pid: int) -> list[str]:
    """`/proc/<pid>/cmdline` split on NUL: one item per argument, as the process was started; empty when gone."""
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as handle:                   # read only
            data = handle.read(MAX_BYTES)                                    # bounded
    except (FileNotFoundError, ProcessLookupError):                          # gone
        return []                                                            # refused by the rule
    return [arg.decode("utf-8", "surrogateescape") for arg in data.split(b"\0")[:-1]]  # each ends with NUL


def _term(pid: int, held: int | None) -> None:
    """SIGTERM to the process: through its pidfd when there is one, else by its number. Gone meanwhile is fine."""
    try:
        if held is not None:                                                 # the number cannot have passed on
            signal.pidfd_send_signal(held, signal.SIGTERM)                   # the backend's clean end
        else:                                                                # a system with no pidfd
            os.kill(pid, signal.SIGTERM)                                     # the backend's clean end
    except ProcessLookupError:                                               # it ended meanwhile
        pass                                                                 # what was wanted


def _removed(control: ControlFile, pid: int) -> bool:
    """True when the control file no longer names `pid` (removed by the backend, or written by a newer one)."""
    info = control.read()                                                    # None: no file
    return info is None or info.pid != pid                                   # not this backend's any more
