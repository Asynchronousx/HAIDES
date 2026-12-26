"""Turns that ended with their program. A session that is stopped, killed or moved to another account in the middle of a
turn leaves that turn open in its CLI's record, for good: nothing writes an end there. Such a turn is over once the
session's next program is at rest and has written nothing more of it.

Told by the rows: where a session has another process than before, or one again, its record is read at that moment, and
what stands there open from before was the last program's.
"""
from __future__ import annotations

import asyncio                                                               # a record is read behind the list
from typing import Iterable

from ade.adapters.log import Log                                             # a fault of a read, without its words
from ade.model.row import Row                                                # a session
from ade.model.source import own_row                                         # as its source knows it
from ade.usecases.sources import Sources                                     # the CLIs


class BrokenTurns:
    """One per backend."""

    def __init__(self, sources: Sources, log: Log):
        """No session is known yet."""
        self._sources, self._log = sources, log
        self._pids: dict[str, int | None] = {}                               # each session's process, as last read
        self._moved: set[str] = set()                                        # came from another account, not read yet
        self._marks: dict[str, asyncio.Task] = {}                            # → where its record stood when it came back

    def seen(self, rows: Iterable[Row]) -> None:
        """The rows were read. One seen for the first time tells nothing: its program may be in the middle of a turn."""
        for row in rows:
            before = self._pids.get(row.key, row.pid)
            if row.pid is not None and (row.key in self._moved or before != row.pid):
                self._moved.discard(row.key)
                self._marks[row.key] = asyncio.get_running_loop().create_task(self._mark(row))
            self._pids[row.key] = row.pid                                    # one that is not listed keeps its last one

    def moved(self, to: str) -> None:
        """A session goes on with another account, where its row is `to`: its last program was ended for that."""
        self._moved.add(to)
        self._pids.pop(to, None)

    async def over(self, row: Row) -> bool:
        """Whether the open turn that stands last in the record of `row`, which is at rest, ended with its program."""
        if row.pid is None:                                                  # nothing runs that could go on with it
            return True
        if (task := self._marks.get(row.key)) is None:                       # the same program since it was first seen
            return False
        mark = await asyncio.shield(task)
        found = None if mark is None else await self._sources.of(row.key).turns.read(own_row(row), mark)
        return found is not None and found.last is not None and found.last.open and not found.last.went_on

    async def _mark(self, row: Row) -> object:
        """Where its record ends now; None: there is none, or it cannot be read."""
        try:
            turns = self._sources.of(row.key).turns
            found = None if turns is None else await turns.read(own_row(row))
        except Exception as error:                                           # noqa: BLE001 — its account left, a file is gone
            self._log.event("turns.fault", session=row.key, error=type(error).__name__)
            return None
        return None if found is None else found.mark
