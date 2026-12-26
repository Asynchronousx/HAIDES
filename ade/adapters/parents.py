"""Which processes started a program, read from the process list once per question: how HAIDES tells a command that a
session runs from one of the person's own terminal when the session's CLI sets no variable (`usecases/who_calls`). Only
numbers are read, never a command line.
"""
from __future__ import annotations

import os                                                                    # this process, where every line ends

from ade.adapters import _process                                            # bounded runs, always reaped
from ade.adapters.log import Log                                             # one line when `ps` fails

DEEPEST = 64                                                                 # steps up, at most


class Parents:
    """The processes above one."""

    def __init__(self, log: Log):
        """Nothing is read until asked; a failure is said once."""
        self._log, self._said = log, False

    async def of(self, pid: int) -> tuple[int, ...] | None:
        """The processes that started `pid`, the nearest first, up to this one: what is above HAIDES says nothing of who
        calls it. None: the list could not be read, or does not hold `pid`."""
        try:
            above = await self._read()
        except (OSError, ValueError) as error:                               # no `ps`, or a system that refuses
            above, why = None, type(error).__name__
        else:
            why = "the list did not come whole"
        if above is None and not self._said:                                 # once
            self._said = True
            self._log.event("parents.unread", error=why)
        return None if above is None or pid not in above else line_of(pid, above, os.getpid())

    async def _read(self) -> dict[int, int] | None:
        """Every process → the one that started it; None: not read whole."""
        return await _process.above()


def line_of(pid: int, above: dict[int, int], end: int) -> tuple[int, ...]:
    """The processes above `pid`, the nearest first, without `end` and what is above it."""
    line, start = [], pid
    while (pid := above.get(pid, 0)) not in (0, end, start, *line) and len(line) < DEEPEST:  # no end, or a number used again
        line.append(pid)
    return tuple(line)
