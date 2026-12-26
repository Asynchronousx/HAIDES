"""The Diff numbers once seen, applied to the rows (`model/diff_seen`): each row as pushed carries `counts_seen`, True
while its sums equal the sums the person last had in view on its Diff tab; both pages then draw no `+n,-n`.

The marks follow the selected row's sums while its Diff tab is in view in a visible window (the pages' own report,
`Terminal`'s `on_visible`); `Sessions` applies them at every push of the rows, and the `tab` and `select` commands
push the rows again at once. They live in memory while the tab is in view and are kept in `diff_seen.json`
(`adapters/diff_seen_store`), written when the tab stops being in view (a tab switch, another row, the window hidden),
at the backend's end (`flush`), and at most once every `WRITE_EVERY_S` while in view: an agent editing files while
the person watches the tab never writes at every poll. Marks of rows a whole read of their source no longer lists are
dropped at the next write. A file that cannot be read is said once in the log; every sum then counts as unseen.
"""
from __future__ import annotations

import asyncio                                                               # writes off the push, one at a time
from dataclasses import replace                                              # a row, with whether its sums were seen
from typing import Sequence                                                  # the rows of a push

from ade.adapters.clock import Clock                                         # when the marks were last written
from ade.adapters.diff_seen_store import DiffSeenStore, DiffSeenStoreError   # `diff_seen.json`
from ade.adapters.log import Log                                             # what could not be kept
from ade.model import diff_seen as rules                                     # seen, in view, the marks after a push
from ade.model.session import Row                                            # a session as listed
from ade.model.source import source_of, stays                                # whose row; what a whole read drops
from ade.usecases.view import ViewHub                                        # the shared view


class DiffSeen:
    """The marks (row key → the sums last in view), whether a window is visible, and when they were last written."""

    def __init__(self, store: DiffSeenStore | None, hub: ViewHub, clock: Clock, log: Log):
        """Nothing kept until `load`, no window visible until a page says so; with no `store` the marks live as long as
        the backend."""
        self._store, self._hub, self._clock, self._log = store, hub, clock, log  # the file; the view; instants; events
        self._marks: dict[str, rules.Mark] = {}                              # row key → its sums when last in view
        self._visible = False                                                # a page's window is visible
        self._in_view: str | None = None                                     # the row whose tab was in view, last push
        self._dirty = False                                                  # marks changed since the last write
        self._written_at: float | None = None                                # monotonic: the last write; None: never
        self._listed: dict[str, frozenset[str]] = {}                         # source id → its last whole read's rows
        self._writing = asyncio.Lock()                                       # one write at a time
        self._tasks: set[asyncio.Task] = set()                               # writes under way, kept until they end

    async def load(self) -> None:
        """The marks the last run kept, read once at start; a file that cannot be read is said once in the log."""
        if self._store is None:                                              # nothing kept
            return                                                           # no mark
        try:
            self._marks = dict(await self._store.read())                     # `diff_seen.json`, in a worker thread
        except (OSError, DiffSeenStoreError) as error:                       # damaged, unreadable
            self._log.event("diff_seen.unreadable", error=f"{type(error).__name__}: {error}")  # said once

    def visible(self, shown: bool) -> None:
        """A page reported whether any window is visible: no mark moves while none is."""
        self._visible = shown                                                # read at the next push

    def moved(self, old: str | None, new: str) -> None:
        """The selection followed its conversation from `old` to `new`: its mark goes with it."""
        marks = rules.moved(self._marks, old, new)                           # under the new key
        self._dirty |= marks != self._marks                                  # written with the next write
        self._marks = marks                                                  # from now on

    def apply(self, rows: Sequence[Row], read: str | None) -> list[Row]:
        """`rows` as pushed, every source's, each with `counts_seen`: first the mark of the row in view follows its
        sums, then a write when the tab stopped being in view or one is due while in view. `read` is the source this
        push follows a whole read of, or None (a read that failed or misshaped, no read at all): each source's last
        whole read is kept, and no mark of a row it says nothing of is dropped."""
        key = rules.in_view(self._hub.view, self._visible)                  # the row whose tab is in view, or None
        row = next((r for r in rows if r.key == key), None)                  # listed, with its sums
        if row is not None:                                                  # in view and listed
            marks = rules.after_push(self._marks, key, row.counts)           # its mark follows its sums
            self._dirty |= marks != self._marks                              # changed: to be written
            self._marks = marks                                              # from now on
        if read is not None:                                                 # every entry of it was read
            self._listed[read] = frozenset(r.key for r in rows if source_of(r.key) == read)  # its others go
        left, self._in_view = self._in_view is not None and key != self._in_view, key  # out of view since last push
        if self._dirty and (left or (key is not None and self._due())):      # leaving the tab, or due while in it
            self._write_soon()                                               # off the push
        return [replace(r, counts_seen=rules.seen(r.counts, self._marks.get(r.key))) for r in rows]  # in order

    async def flush(self) -> None:
        """The backend's end: the writes under way finished, then the marks not written yet written."""
        for task in list(self._tasks):                                       # writes under way
            await task                                                       # finished
        if self._dirty:                                                      # changed since the last write
            self._dirty = False                                              # written now
            await self._save()                                               # whole

    def _due(self) -> bool:
        """True when no write was made for `WRITE_EVERY_S` (or none at all)."""
        last = self._written_at                                              # the last write's instant
        return last is None or self._clock.monotonic() - last >= rules.WRITE_EVERY_S  # due

    def _write_soon(self) -> None:
        """Write the marks in a task of their own (the push never waits for the disk), kept until it ends."""
        self._dirty, self._written_at = False, self._clock.monotonic()       # written from now on
        task = asyncio.get_running_loop().create_task(self._save())          # in the background
        self._tasks.add(task)                                                # kept: not collected mid-way
        task.add_done_callback(self._tasks.discard)                          # forgotten once it ended

    async def _save(self) -> None:
        """Write every mark whole, those of rows their source's last whole read did not list dropped first. A write that
        fails is logged; the marks stay in memory and are written at the next occasion."""
        known = {key for key in self._marks if stays(key, self._listed)}     # listed, or of a source not read whole
        self._marks = rules.kept(self._marks, known)                         # rows no longer listed
        if self._store is None:                                              # nothing kept
            return                                                           # in memory only
        async with self._writing:                                            # one write at a time
            try:
                await self._store.write(dict(self._marks))                   # whole, in a worker thread
            except (OSError, ValueError) as error:                           # the disk refused
                self._dirty = True                                           # written again at the next occasion
                self._log.event("diff_seen.unwritten", error=f"{type(error).__name__}: {error}")  # said
