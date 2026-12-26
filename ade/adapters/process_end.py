"""Ending a session of another terminal: a hang-up (`SIGHUP`) to one process, and nothing else. The one
place of the app that signals a process it did not start; the program may refuse a hang-up, and an interactive
Claude Code ends by itself on it (measured on 2026-11-24: in 1.1 to 1.4 s, its conversation whole
when it was idle). Nothing stronger is ever sent: `tests/unit/test_one_signal.py` pins it.

Before anything is sent it refuses (`ValueError`): a `pid` that is not a positive integer above 1; the backend's own
process and its parent; a process whose command line does not name `claude` (read from the process list, bounded,
as `adapters/attach_clients` reads it: whether Claude Code can list a stale entry after a crash was not measured, so
the list's word alone is not enough). A process already gone is not an error (it ended); a process of another user
is one, in the system's words. Each hang-up sent is one line of the log: the row's key and the pid, never a command
line (it may hold a prompt).
"""
from __future__ import annotations

import os                                                                    # the hang-up; the backend's own pids
import signal                                                                # SIGHUP, the one signal
from pathlib import PurePosixPath                                            # an executable named by a path

from ade.adapters import _process                                            # bounded runs, always reaped
from ade.adapters.claude.cli import EXECUTABLE                               # `claude`, named in its one home (guard)
from ade.adapters.log import Log                                             # one line per hang-up sent

PS_ONE = ("ps", "-ww", "-o", "args=", "-p")                                  # one process's whole line, by its pid
TIMEOUT_S, MAX_BYTES = 1.0, 64 * 1024                                        # the bounds of one read
GONE_CODE = 1                                                                # `ps -p` of no such process


class ProcessEnd:
    """Hangs up one process of `claude`, after its refusals."""

    def __init__(self, log: Log, name: str = EXECUTABLE):
        """`name` is the program a process's command line must name (`claude`; a test gives its own child's)."""
        self._log, self._name = log, name                                    # the log; the program looked for

    async def hang_up(self, pid: int, key: str) -> bool:
        """Send `SIGHUP` to `pid` (the list's, for the row `key`): True when it was sent, False when the process was
        already gone. Raises `ValueError` before anything is sent for a pid it refuses, and the system's `OSError`
        (a process of another user) when the system refuses."""
        _checked_pid(pid)                                                    # a number the system reads as one process
        if pid in (os.getpid(), os.getppid()):                               # the backend itself, or who started it
            raise ValueError(f"process {pid} is haides's own or its parent: nothing was sent")
        args = await self._command_line(pid)                                 # read from the system now
        if args is None:                                                     # no such process
            return False                                                     # it ended: what was wanted
        if not _names(args, self._name):                                     # another program holds the pid
            raise ValueError(f"process {pid} does not run {self._name}: nothing was sent")
        try:
            os.kill(pid, signal.SIGHUP)                                      # the hang-up, and nothing else
        except ProcessLookupError:                                           # it ended between the read and now
            return False                                                     # gone: no error
        self._log.event("hang_up", session=key, pid=pid)                     # the key and the pid, nothing else
        return True                                                          # sent

    async def _command_line(self, pid: int) -> str | None:
        """The command line of `pid` as `ps` prints it, or None when there is no such process. A list that cannot be
        read refuses (`ValueError`): nothing is sent on a guess."""
        try:
            ran = await _process.run((*PS_ONE, str(pid)), None, None, TIMEOUT_S, MAX_BYTES)  # inherited folder, env
        except OSError as error:                                             # `ps` is not there, or cannot run
            raise ValueError(f"the process list could not be read ({error.strerror or error}): nothing was sent") from None
        text = ran.stdout.decode("utf-8", "replace").strip()                 # one line, or nothing
        if ran.code == GONE_CODE and not text:                               # no such process
            return None                                                      # gone
        if ran.code != 0:                                                    # failed, or killed at the deadline
            raise ValueError(f"the process list could not be read (exit code {ran.code}): nothing was sent")
        return text                                                          # its command line


def _checked_pid(pid: object) -> None:
    """Refuse a pid that is not a positive integer above 1 (0 and a negative one name a group, 1 is init; a boolean or
    a string is no pid)."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 1:        # not one ordinary process
        raise ValueError(f"not a process to hang up: {pid!r}: nothing was sent")  # refused before anything


def _names(args: str, name: str) -> bool:
    """True when the command line's program is `name`, by its name or by a path to it (as `model.clients` reads an
    attach client): a shell that only mentions it, or a program named like it, is not it."""
    words = args.split()                                                     # the program first
    return bool(words) and PurePosixPath(words[0]).name == name              # by its name or a path to it
