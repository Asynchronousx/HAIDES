"""Who else attaches to a session: the process list read once, a line at a time, each handed to the rule
(`model.clients`) as it comes and dropped. The list has no bound in bytes: the newest processes are at its end, and a
list read up to a size would leave out the client that has just attached. It has one in time, five seconds: `ps` takes
about 60 µs a process (measured), so about two seconds for 32,768 of them.

A list that did not come whole, or a `ps` that fails or cannot start, is not «nobody»: the answer is None, not known,
and the log says why, once. Nothing of a command line is ever logged or handed on: only pids leave this module.
"""
from __future__ import annotations

from ade.adapters import _process                                            # bounded runs, always reaped
from ade.adapters.claude.cli import EXECUTABLE                               # `claude`, named in its one home (guard)
from ade.adapters.log import Log                                             # one line when `ps` fails
from ade.adapters.refusal import refused                                     # a host with no list to read
from ade.model.clients import attach_clients                                 # the rule

PS = ("ps", "-ww", "-eo", "pid=,args=")                                      # every process: its pid, its command line,
                                                                             # whole even where `COLUMNS` is exported
TIMEOUT_S, MAX_BYTES = 5.0, 64 * 1024                                        # the whole list's time; one line's bytes


class AttachClients:
    """The other `claude attach` clients of a session, read from the process list."""

    def __init__(self, log: Log):
        """Nothing is read until asked; `ps`'s failure is said once."""
        self._log, self._said = log, False                                   # the log; whether it was said

    async def others(self, session_id: str, name: str | None, own_pid: int | None) -> list[int] | None:
        """The pids of the processes that run `claude attach <session_id>` or `claude attach <name>` (the whole
        name, whatever the case), other than `own_pid`; empty when nobody else does. None when that is not known: `ps`
        failed, or its list did not come whole and nobody was seen in the part that did."""
        found: list[int] = []                                                # in the list's order

        def each(line: bytes) -> None:
            """One process: its pid is kept when it is such a client, its command line never."""
            found.extend(attach_clients(line.decode("utf-8", "replace"), EXECUTABLE, own_pid, session_id, name))
        try:
            ran = await _process.run_by_line(PS, each, TIMEOUT_S, MAX_BYTES)  # every process, the newest included
        except OSError as error:                                             # `ps` is not there, or cannot run
            return self._failed(type(error).__name__)                        # not known, said once
        if ran.cut:                                                          # stopped at the deadline, or not read whole
            return found or self._failed("the list did not come whole")      # who was seen is there; nobody is no answer
        if ran.code != 0:                                                    # it failed: its lines are no list
            return self._failed(f"exit code {ran.code}")                     # not known, said once
        return found                                                         # pids only

    def _failed(self, why: str) -> None:
        """Say once that the process list could not be read; not known."""
        self._unread(error=why)                                              # never a command line

    def _unread(self, **why: str) -> None:
        """One line in the log, the first time only; not known."""
        if not self._said:                                                   # not said yet
            self._said = True                                                # never again
            self._log.event("clients.unread", **why)                         # an error, or a reason


class NoProcessList(AttachClients):
    """For a host whose process list cannot be read yet: not known, and said once: the reason, no error."""

    async def others(self, session_id: str, name: str | None, own_pid: int | None) -> list[int] | None:
        """Not known, and why, once."""
        return self._unread(reason=refused("the process list"))              # nothing read, nothing run
