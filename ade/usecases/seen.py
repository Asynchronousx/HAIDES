"""«needs you» is what was not seen yet, and since when a row needs you. A
session that ends its turn with a question reads `blocked` with nothing in `waitingFor` until it is answered, whatever
the person does in the app; so the app marks when the person looked at it: the row's live terminal on a reported
screen for `model.settings.SEEN_AFTER_S`.

The mark is the conversation's turns (`Transcripts.turns`: its `user` and `assistant` lines), never its size: a file
also takes lines nobody answered. A row is seen while its turns equal its mark, and is then calm at once («your
turn», `model.session.group_of`): rows never move, so nothing waits for the selection to leave it.

A wait is the wall-clock instant (`clock.now()`) the app first saw a row orange in its present wait, or the earlier one
its CLI gives with the row, with the row's turns then: it ends when the row stops being orange, and starts again when
the turns change (the conversation went on). Turns that cannot be read (None) are no change: they neither start nor end
a wait. The marks and the waits are kept in `seen.json` (`adapters/seen_store`), written at a new mark and when a wait
starts or ends, never at every poll.

Every source's rows are kept together, under the app's keys; a read is of one source, and drops and looks at nothing of
another's.
"""
from __future__ import annotations

import asyncio                                                               # one write at a time
from dataclasses import replace                                              # a row, judged
from typing import Callable, Mapping, Sequence                               # the rows of a poll

from ade.adapters.clock import Clock                                         # when the look began; since when it waits
from ade.adapters.log import Log                                             # what could not be kept
from ade.adapters.seen_store import SeenStore, SeenStoreError, Wait          # `seen.json`
from ade.model.session import Row, answer_awaited, state_words               # a session; the one block a look calms
from ade.model.settings import SEEN_AFTER_S                                  # how long a look lasts
from ade.model.source import source_of, stays                                # whose row; what a whole read drops
from ade.usecases.terminal import Terminal                                   # whether a page shows its terminal
from ade.usecases.transcripts import Transcripts                             # a conversation's turns
from ade.usecases.view import ViewHub                                        # the selection, the pane as pushed


def _blocked(row: Row) -> bool:
    """A background row blocked on someone: the rows whose turns are read (a question, a pending dialog)."""
    return row.kind == "background" and row.state == "blocked"               # the only rows that may be orange


class Seen:
    """The marks (row key → turns), the waits (row key → since, turns) and the look under way."""

    def __init__(self, store: SeenStore | None, transcripts: Transcripts, terminal: Terminal, hub: ViewHub,
                 clock: Clock, log: Log):
        """Nothing kept until `load`; with no `store` the marks and the waits live as long as the backend."""
        self._store, self._transcripts, self._terminal = store, transcripts, terminal  # the file; turns; the pages
        self._hub, self._clock, self._log = hub, clock, log                  # the view; the instants; events
        self._marks: dict[str, int] = {}                                     # row key → its turns when looked at
        self._waits: dict[str, Wait] = {}                                    # row key → (since, its turns then)
        self._looking: dict[str, tuple[int, float]] = {}                     # row key → (turns, since): on a screen
        self._apart: Callable[[], frozenset[str]] = frozenset                # those in sight in windows of their own
        self._listed: dict[str, frozenset[str]] = {}                         # source id → its last whole read's keys
        self._writing = asyncio.Lock()                                       # one write at a time

    def use_apart(self, looked: Callable[[], frozenset[str]]) -> None:
        """Ask `looked` which sessions are on a screen in windows of their own: such a look counts as one here."""
        self._apart = looked                                                 # at every poll

    async def load(self) -> None:
        """The marks and the waits the last run kept, read once at start. A file that cannot be read reads as nothing
        kept, said once in the log; a file written before the waits gives its marks and no wait."""
        if self._store is None:                                              # nothing kept
            return                                                           # no mark
        try:
            kept = await self._store.read()                                  # `seen.json`, in a worker thread
        except (OSError, SeenStoreError) as error:                           # damaged, unreadable
            self._log.event("seen.unreadable", error=f"{type(error).__name__}: {error}")  # said once
            return                                                           # no mark, no wait
        self._marks, self._waits = dict(kept.marks), dict(kept.waits)        # as kept

    async def judge(self, rows: Sequence[Row], whole: bool, source: str) -> list[Row]:
        """At every poll of `source`, over its rows just read and enriched: the look at the rows in sight (marked once
        its question was on a reported screen for `SEEN_AFTER_S`; one at another source's is left as it is), each row with its
        `seen`, then the waits, each row with its `waiting_since`. `whole` False (a read with misshapen entries) keeps the last whole read's list: no mark and no wait is dropped after such a read.
        Written once at most, when a mark is new or a wait starts or ends."""
        if whole:                                                            # every entry was read
            self._listed[source] = frozenset(row.key for row in rows)        # its others are dropped
        turns = {row.key: await self._transcripts.turns(row) for row in rows if _blocked(row)}  # questions, dialogs
        marked = self._look(rows, turns, source)                             # the person's looks, at rows of this one
        judged = [self._judged(row, turns.get(row.key)) for row in rows]     # in the order given
        if self._waited(judged, turns, whole, source) or marked:             # a wait started or ended, a new mark
            await self._save()                                               # kept
        return [replace(row, waiting_since=self._waits[row.key][0]) if row.key in self._waits else row
                for row in judged]                                           # with since when it waits

    def _judged(self, row: Row, turns: int | None) -> Row:
        """`row` with `seen`: a question whose turns equal its mark."""
        seen = answer_awaited(row) and turns is not None and self._marks.get(row.key) == turns  # nothing said since
        return replace(row, seen=seen)                                       # judged

    def _waited(self, rows: Sequence[Row], turns: Mapping[str, int | None], whole: bool, source: str) -> bool:
        """The waits after this poll: one begins (now, or when its CLI says; its turns) for a row orange with none, or
        orange with other known turns than its wait's; one ends for a row that is not orange, and for a row of `source`
        a whole read no longer lists. Turns not known (None) change nothing; a wait whose turns were not known takes
        them when they are. True when a wait started or ended."""
        now, changed = self._clock.now(), False                              # the wall clock; nothing yet
        for row in rows:                                                     # each row read
            kept, count = self._waits.get(row.key), turns.get(row.key)      # its wait; its turns now
            if not state_words(row).orange:                                  # calm: no wait
                changed |= self._waits.pop(row.key, None) is not None        # ended, if there was one
            elif kept is None or (count is not None and kept[1] is not None and count != kept[1]):  # a new wait
                since = now if row.waiting_since is None else min(now, row.waiting_since)  # its CLI may know it
                self._waits[row.key], changed = (since, count), True         # at these turns
            elif kept[1] is None and count is not None:                      # its turns known at last
                self._waits[row.key] = (kept[0], count)                      # the same wait
        if whole:                                                            # a row no longer listed waits no more
            listed = {source: {row.key for row in rows}}                     # this read's rows, of this source
            self._waits = {k: w for k, w in self._waits.items() if stays(k, listed)}  # in memory; written next time
        return changed                                                       # whether to write

    def _look(self, rows: Sequence[Row], turns: Mapping[str, int | None], source: str) -> bool:
        """The questions of `source`'s rows on a screen: since when (`clock.monotonic()`), and a mark once one was there
        for `SEEN_AFTER_S`. The main pane, or a window of its own, must be a live attach of that row, and a visible page
        must report it on screen; a card, no page, another turn starts the look again. True when a mark was made."""
        now, marked = self._clock.monotonic(), False                         # the instant of this poll
        others = {key: look for key, look in self._looking.items() if source_of(key) != source}  # not read now
        asked = {row.key: turns.get(row.key) for row in rows if answer_awaited(row)}  # each question's turns
        looks = {key: count for key, count in asked.items() if count is not None and self._live(key)}  # in sight
        for key, count in looks.items():                                     # each of them
            kept = self._looking.get(key)                                    # the look under way
            since = kept[1] if kept is not None and kept[0] == count else now  # a new one from now
            others[key] = (count, since)                                     # goes on
            if kept is not None and now - since >= SEEN_AFTER_S and self._marks.get(key) != count:  # long enough
                self._marks[key], marked = count, True                       # seen at these turns
        self._looking = others                                               # every other look is over
        return marked                                                        # to be kept

    def _live(self, key: str) -> bool:
        """True when the row `key` is on a screen: in the main pane, a live attach of the selected row that a visible
        page reports in sight, or in a window of its own."""
        pane = self._hub.state()["terminal"]                                 # as pushed by `Terminal`
        attached = pane["kind"] == "attach" and pane["alive"] and pane["session"] == key  # no card: a live pty
        here = attached and self._hub.view.selected == key and self._terminal.on_screen  # and a page shows it
        return here or key in self._apart()                                  # or its own window does

    async def _save(self) -> None:
        """Write every mark and every wait whole, those of rows their source's last whole read did not list dropped
        first (never after a read that failed or misshaped). A write that fails is logged; both stay in memory."""
        self._marks = {k: t for k, t in self._marks.items() if stays(k, self._listed)}  # rows no longer listed
        self._waits = {k: w for k, w in self._waits.items() if stays(k, self._listed)}  # dropped with their marks
        if self._store is None:                                              # nothing kept
            return                                                           # in memory only
        async with self._writing:                                            # one write at a time
            try:
                await self._store.write(dict(self._marks), dict(self._waits))  # whole, in a worker thread
            except (OSError, ValueError) as error:                           # the disk refused
                self._log.event("seen.unwritten", error=f"{type(error).__name__}: {error}")  # said
