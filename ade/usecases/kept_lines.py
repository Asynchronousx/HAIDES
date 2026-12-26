"""The lines beside a session's terminal that stay until its person presses them away (`Terminal.keep_note`): that it
stands in another permission mode with the account it went to, that a conversation has two versions. One is for all the
panes there are, for a session may go out into a window of its own.

A line that nobody has seen yet is on the disk as well (`adapters/lines_file`): the app may be closed while another
session is in front, and what it says would be said by nobody any more. Once it was on the screen it is this run's alone.
One that is found anew at each start (`lasts` False) is never written.
"""
from __future__ import annotations

import asyncio                                                               # a write that nobody waits for

from ade.adapters.lines_file import LinesFile                                # the file
from ade.adapters.log import Log                                             # a disk that refuses

MOST = 50                                                                    # lines on the disk: the newest


class KeptLines(dict[str, str]):
    """A session's key → its line."""

    def __init__(self, store: LinesFile | None = None, log: Log | None = None):
        """None is known before `load`; no `store`: this run's alone."""
        super().__init__()
        self._store, self._log = store, log
        self._unseen: dict[str, str] = {}                                    # those that belong on the disk
        self._written: dict[str, str] = {}                                   # what is there
        self._task: asyncio.Task | None = None                               # the write under way: one at a time

    async def load(self) -> None:
        """What an earlier run said and nobody saw."""
        if self._store is not None:
            self._written = await self._store.read()
            self._unseen = {**self._written, **self._unseen}                 # one said just now is newer
            self.update({session: text for session, text in self._written.items() if session not in self})

    def keep(self, session: str, text: str, lasts: bool = True) -> None:
        """`text` for `session`, in place of an earlier one."""
        self[session] = text
        self._unseen.pop(session, None)
        if lasts:
            self._unseen[session] = text                                     # the newest is the last
        self._write()

    def drop(self, session: str | None, text: str | None = None) -> bool:
        """No more of that, with `text` only when it is this one still; whether there was one."""
        if session not in self or text not in (None, self[session]):
            return False
        del self[session]
        self.seen(session)
        return True

    def seen(self, session: str | None) -> None:
        """The line of `session` is on the screen, or went: the disk may let go of it."""
        if self._unseen.pop(session, None) is not None:
            self._write()

    def _write(self) -> None:
        """What the disk is to hold, soon."""
        if self._store is not None and (self._task is None or self._task.done()):
            self._task = asyncio.get_running_loop().create_task(self._writes())

    async def _writes(self) -> None:
        """Until the disk holds what is to be there; one that refuses is said: this run knows them all the same."""
        while (now := dict(list(self._unseen.items())[-MOST:])) != self._written:
            try:
                await self._store.write(now)
            except OSError as error:
                return self._log.event("lines.unwritten", error=str(error))
            self._written = now

    async def flushed(self) -> None:
        """The app ends: once the write under way is done."""
        if self._task is not None:
            await self._task
