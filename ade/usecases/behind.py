"""What comes behind a read of the list: the panels re-rooted when the selected row moved, and what its conversation has
added since (the strip, the artifacts). Split from `usecases/sessions`, which has published the rows by then.

Whoever read the list (the start of the app, a command, the poll) waits for it `SOON_S` at most, then goes on: a record
of a gigabyte takes seconds, and neither the window nor the pane waits for one. What is late goes on in the background
and is pushed when it is known; until then `panels.pending` says that it is being read.
"""
from __future__ import annotations

import asyncio                                                               # the reading, in a task of its own
from typing import Callable                                                  # what is asked

from ade.adapters.clock import Clock                                         # the bound
from ade.adapters.log import Log                                             # a reading that failed
from ade.model.row import Row                                                # a session
from ade.usecases.followers import Followers                                 # the panels
from ade.usecases.in_time import ended_within                                # a wait with a bound
from ade.usecases.transcripts import Transcripts                             # the selected row's conversation

SOON_S = 0.05                                                                # a small record is read by then


class Behind:
    """One per backend, over the panels and the conversations."""

    def __init__(self, followers: Followers, transcripts: Transcripts, clock: Clock, log: Log,
                 selected: Callable[[], Row | None], keep: Callable[[asyncio.Task], asyncio.Task]):
        """Nothing under way. `selected` gives the selected row now; `keep` holds a task until it ends (`Sessions`,
        which cancels it at its stop)."""
        self._followers, self._transcripts = followers, transcripts          # what is re-rooted; what is read on
        self._clock, self._log = clock, log                                  # the bound; events
        self._selected, self._keep = selected, keep                          # the row now; a task, held

    async def read(self, concerns: Callable[[], bool]) -> None:
        """The follow rule, then the selected conversation read on when `concerns()` says that the list just read is
        its own; back when it is done, or after `SOON_S`."""
        task = self._keep(asyncio.get_running_loop().create_task(self._all(concerns)))  # goes on by itself
        await ended_within(self._clock, task, SOON_S)                        # nobody waits for a long record

    async def _all(self, concerns: Callable[[], bool]) -> None:
        """Both, one after the other; an error is said in the log, for nobody may be there to hear it."""
        held = self._followers.held                                          # who the panels were rooted on
        try:
            await self._followers.follow()                                   # re-rooted when the row moved
            row = self._selected()                                           # as just read
            if concerns() and row is not None and self._followers.held == held:  # not re-rooted: that read it
                await self._transcripts.refresh(row)                         # what was added: strip, artifacts live
        except Exception as error:                                           # noqa: BLE001 — a task says, never raises
            self._log.event("follow.failed", name=type(self).__name__, error=f"{type(error).__name__}: {error}")
