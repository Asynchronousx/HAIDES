"""How the last turn of a described CLI's session ended, for a CLI that says `idle` also when it failed: its own record
has it (`[answer]`, the rule `failed` of `model/cli_answer`). It is asked once at each end of a turn. Until it answers
the session counts as at work, so that nobody is told «ready» of a turn that failed; an answer that does not come in
`MOST_S` counts as none, and the CLI's word stands.
"""
from __future__ import annotations

import asyncio                                                               # the record is read beside everything else
from dataclasses import replace                                              # another word in its place
from typing import Awaitable, Callable                                       # the read; who is told

from ade.model.held.entry import Entry                                       # a session
from ade.model.terminal.program_status import DONE, ERROR, IDLE, WORKING     # what a program says
from ade.model.turns import Record                                           # what the record says

MOST_S = 3.0                                                                 # the longest a row waits for it
LOOK_S = 0.3                                                                 # until a record that lags is read again


class HeldOutcome:
    """The ends of the turns of one CLI's sessions on one account."""

    def __init__(self, read: Callable[[Entry], Awaitable[Record | None]] | None, again: Callable[[str], None]):
        """`read` gives a session's last turns, None for a CLI whose record tells no failure: its word is taken as it
        is. `again` is called with a row's key once its answer is there."""
        self._read, self._again = read, again
        self._asked: dict[str, asyncio.Task[None]] = {}                      # a row's key → the read under way
        self._failed: dict[str, bool] = {}                                   # → how its last turn ended, until the next

    def of(self, before: Entry, entry: Entry) -> Entry:
        """`entry`, what its program says now, with what the record says of the turn that ended; `before` is the session
        until now."""
        if entry.state not in (IDLE, DONE):                                  # a turn goes on, or it asks, or it says
            self.forget(entry.key)                                           # itself that it failed
            return entry
        if entry.key in self._failed:                                        # known
            at = before.at if before.state == ERROR else entry.at            # the hour of its end stays
            return replace(entry, state=ERROR, at=at) if self._failed[entry.key] else entry
        if self._read is None or entry.id is None or before.state != WORKING:  # nobody to ask, or no turn was seen
            return entry
        if entry.key not in self._asked:                                     # once for each end
            self._asked[entry.key] = asyncio.get_running_loop().create_task(self._ask(entry))
        return replace(entry, state=WORKING, at=before.at)                   # for this moment

    def last(self, before: Entry, entry: Entry) -> Entry:
        """The same once its program has ended or its terminal is closed: nothing is asked any more."""
        known, asked = self._failed.get(entry.key, False), entry.key in self._asked
        self.forget(entry.key)
        if known and entry.state in (IDLE, DONE):                            # the word that its terminal said last
            return replace(entry, state=ERROR, at=before.at)
        return replace(entry, state=IDLE) if asked and entry.state == WORKING else entry  # its turn was over

    def forget(self, key: str) -> None:
        """Another turn began, or the session is gone."""
        self._failed.pop(key, None)
        if (asked := self._asked.pop(key, None)) is not None:
            asked.cancel()

    def close(self) -> None:
        """The app ends: nothing is asked any more. Where a record was being read its CLI's word stands, and is told: a
        session that rested would be kept as one at work."""
        self._read = None                                                    # `of` takes every word as it is from now on
        for key in tuple(self._asked):
            self.forget(key)
            self._again(key)

    async def _ask(self, entry: Entry) -> None:
        """Read until the turn is over there too, and say so."""
        try:
            failed = await asyncio.wait_for(self._ended(entry), MOST_S)
        except asyncio.TimeoutError:                                         # its word stands
            failed = False
        self._asked.pop(entry.key, None)                                     # before anybody looks again
        self._failed[entry.key] = failed
        self._again(entry.key)

    async def _ended(self, entry: Entry) -> bool:
        """Whether its last turn failed, once the record has its end."""
        while (record := await self._read(entry)) is not None and record.last is not None and record.last.open:
            await asyncio.sleep(LOOK_S)                                      # the record comes after the word
        return record is not None and record.last is not None and record.last.failed
