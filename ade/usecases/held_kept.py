"""What the app keeps of the sessions of a described CLI, which lists none itself: in memory, and in its source's file
(`adapters/held_store`), read once at the start and written soon after a change.

A session that is being started is in no list and in no file until its program has shown that it runs: a start that
fails leaves nothing behind. One whose program runs when the app ends is written all the same: its prompt is not lost.
"""
from __future__ import annotations

import asyncio                                                               # one write at a time
from dataclasses import replace                                              # an entry with one more word
from typing import Callable, Iterable                                        # who knows the terminals; the entries

from ade.adapters.clock import Clock, Timer                                  # a write soon
from ade.adapters.held_store import HeldStore                                # the file
from ade.adapters.log import Log                                             # events, never a name
from ade.model.held.entry import Entry, lasts, unbegun                       # a session; what a restart leaves

SAVE_S = 0.5                                                                 # the changes of one moment are one write
KEPT_MAX = 1000                                                              # sessions: more than a list can show


class HeldKept:
    """The sessions of one source, in the order they were started."""

    def __init__(self, source: str, store: HeldStore, clock: Clock, log: Log, is_open: Callable[[str], bool]):
        """Nothing is read. `is_open` says whether a session has a terminal now, by its row's own key."""
        self._source, self._store, self._clock, self._log = source, store, clock, log  # whose; the outside world
        self._is_open = is_open                                              # asked at each write
        self.entries: dict[str, Entry] = {}                                  # a row's own key → its session
        self.starting: set[str] = set()                                      # those that have not shown that they run
        self._written: tuple[Entry, ...] = ()                                # what the file holds
        self._writing = asyncio.Lock()                                       # the last one last
        self._soon: Timer | None = None                                      # the write to come
        self.unread: str | None = None                                       # why the file could not be read: what it
                                                                             # holds is not here, and it stays as it is
        self._closed = False                                                 # nothing is written any more

    def listed(self) -> tuple[Entry, ...]:
        """Those that are there for everybody."""
        return tuple(one for key, one in self.entries.items() if key not in self.starting)

    async def load(self) -> None:
        """What was kept the last time. A file that cannot be used is set aside, and said."""
        try:
            read = await self._store.read(self._source)
        except OSError as error:                                             # nor can it be moved: never written over
            self.unread = f"what it kept of its sessions could not be read: {error.strerror or error}"
            return self._log.event("held.store", name=self._source, outcome="refused", error=str(error))
        if read.set_aside:
            self._log.event("held.store", name=self._source, outcome="set aside", error=read.set_aside)
        self._written = read.entries                                         # what the file holds now
        self.entries.update({one.key: one for one in read.entries if lasts(one)})  # the others left nothing

    def last(self) -> tuple[tuple[str, str], ...]:
        """The own key and the last state of each session that can be opened by its id and whose terminal was open when
        the app ended. One a person had closed, or hidden, stays closed; one that has not begun waits for a press, for
        it would send its first prompt."""
        return tuple((one.key, one.state) for one in self.entries.values()
                     if one.id is not None and one.open and not unbegun(one))

    def save_soon(self) -> None:
        """Something is to be written, in a moment."""
        if self._soon is None and not self._closed:                          # once, however often it is asked for
            self._soon = self._clock.call_later(SAVE_S, self._due)

    async def close(self) -> None:
        """The app ends: what each session said last is written now, and nothing after it."""
        if self._soon is not None:                                           # this is that write
            self._soon.cancel()
        self.starting = {key for key in self.starting if not self._is_open(key)}  # those that run are there after all
        await self._save()
        self._closed = True                                                  # what they say while they end is not kept

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _due(self):
        """The moment is there: from here on it can be asked for again."""
        self._soon = None
        return self._save()                                                  # the clock waits for it

    async def _save(self) -> None:
        """Write what is kept, when it is not what the file holds."""
        async with self._writing:                                            # the later one writes the later state
            kept = self._newest(replace(one, open=self._is_open(one.key)) for one in self.listed())
            if self.unread is not None or kept == self._written:
                return
            try:
                await self._store.write(self._source, kept)
                self._written = kept
            except OSError as error:                                         # a full disk: tried again at the next word
                self._log.event("held.store", name=self._source, outcome="not written", error=str(error))

    @staticmethod
    def _newest(kept: Iterable[Entry]) -> tuple[Entry, ...]:
        """At most `KEPT_MAX` of them, those that said something last."""
        kept = tuple(kept)
        last = set(sorted((one.at, one.key) for one in kept)[-KEPT_MAX:])    # nearly always all of them
        return tuple(one for one in kept if (one.at, one.key) in last)       # in their own order
