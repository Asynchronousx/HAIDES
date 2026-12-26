"""The attach rule: when the pane is given the selected session, and what it says where it is not.

A selection closes the pane's pty at once and is attached after a rest, from a fresh read of its list, made outside the
lock, that still shows its process while the selection is still that row; an explicit open (↵, a click) does not wait.
A session that does not run is attached only when asked explicitly; an interactive one never. With no page open the row
waits for the first one. A poll that lists the selected row the pane was never given, or with another process, runs
the rule for it. An attach that ended by itself stays ended, but for one that another terminal of HAIDES's own pushed
out (`beside`). While such a one is open on a session that one terminal alone may show, the pane opens none on it.

Split from `usecases/terminal`: `Terminal` holds the pty, the pages and the lock, opens and closes, and says what the
pane says; here is kept which row it was given and which one waits. What it takes of the shared view is
`terminal_types.PaneHub`.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager                                   # while another terminal is open
from typing import AsyncIterator, Awaitable, Callable, Protocol

from ade.adapters.clock import Clock, Timer                                  # the rest before an attach
from ade.model import pane                                                   # the cards where no pty is shown
from ade.model.session import Row                                            # a session
from ade.model.settings import REST_BEFORE_ATTACH_MS                         # the rest before an attach
from ade.model.state import CardState                                        # a card
from ade.usecases import pane_held                                           # a terminal that its source keeps open
from ade.usecases.pages import Pages                                         # the pages that show the pane
from ade.usecases.pane_pty import PanePty                                    # the one pty, and what takes its place
from ade.usecases.pane_size import PaneSize                                  # the size on its way to the pty; its lines
from ade.usecases.sources import Sources                                     # the CLI a row runs on
from ade.usecases.terminal_listed import fresh_or_card, listed_or_card, standing  # a row read again, or its card
from ade.usecases.terminal_types import NOTE_ENDED, PaneHub                  # the end of an attach, said; the view
from ade.usecases.terminal_view import follows                               # a view's rules (`terminal_view`)

LATE_S = 2.0                                                                 # after another terminal closed: the pane's
                                                                             # own may end of it still


class Stops(Protocol):
    """What a pane asks, and tells, of the sessions that are being stopped (`usecases/stop_wins`)."""

    def stopping(self, key: str) -> bool:
        """Whether it is being stopped."""

    def opened(self, key: str) -> None:
        """A pane opened it."""

    def wanted(self, key: str) -> None:
        """A person opens it."""


class AttachRule:
    """Which row the pane was given, which one waits, and when it is attached. `Terminal` alone asks it."""

    def __init__(self, sources: Sources, clock: Clock, hub: PaneHub, pages: Pages, size: PaneSize, run: PanePty,
                 lock: asyncio.Lock, close: Callable[[], Awaitable[None]],
                 open_attach: Callable[[Row], Awaitable[None]], show: Callable[..., None]):
        """No row yet. `lock` is the pane's, one close-and-open at a time; `close`, `open_attach` (both under the lock)
        and `show` are the pane's own acts."""
        self._sources, self._clock, self._hub = sources, clock, hub
        self._pages, self._size, self._run, self._lock = pages, size, run, lock
        self._close, self._open_attach, self._show = close, open_attach, show
        self.cards: Callable[..., CardState] = pane.card                     # the two cards of no row (a verdict's seam)
        self.unread: Callable[[str], bool] = lambda key: False               # whether the list a row is of was not read
        self.apart: Callable[[str], bool] = lambda key: False                # whether a window of its own shows it
        self.moving: Callable[[Row], bool] = lambda row: row.moving          # whether it goes on with another account
        self.stops: Stops | None = None                                      # what is being stopped just now
        self.going: Callable[[str], CardState | None] = lambda key: None     # and what its place says then
        self.barred: Callable[[Row, bool], Awaitable[str | None]] | None = None  # why one is not opened now; None: never
        self._rest: Timer | None = None                                      # the pending attach after a rest
        self._wanted: Row | None = None                                      # to attach once a page is open
        self._pane_row: Row | None = None                                    # the row the pane was last given
        self._seen: tuple[str, int | None] | None = None                     # the selected row's process, last poll
        self._listed: Row | None = None                                      # the selected row as the last poll listed it
        self._beside: list[str] = []                                         # on which HAIDES has another terminal open
        self._alone = False                                                  # one alone may show a session here
        self._late: dict[str, float] = {}                                    # on which it had one: counted until then
        self._pushed: int | None = None                                      # the pane that lost its own so, or waits
                                                                             # for that one's end, by its number

    def loader(self, key: str) -> CardState:
        """What stands over a terminal that opens: «Attaching…», or where the session goes on just now."""
        return self.going(key) or pane.card(pane.ATTACHING)

    def forget(self) -> None:
        """Something else takes the pane (a launch, a view, nothing): no row waits, none was given."""
        self._wanted, self._pane_row = None, None

    def given(self, row: Row) -> None:
        """The pane was given `row`, as it runs now."""
        self._pane_row = row

    def waited(self) -> Row | None:
        """The row that waited for a page, or None; it waits no more."""
        wanted, self._wanted = self._wanted, None                            # an attach that waited for a page
        return wanted

    def withdraw(self) -> None:
        """No attach waits for its rest any more."""
        if self._rest is not None:                                           # an attach waiting for its rest
            self._rest.cancel()                                              # withdrawn
            self._rest = None                                                # nothing pending

    def keep_for_next_page(self) -> None:
        """The last page closed: the row the next page attaches; after a launch, the selection as last listed."""
        listed = self._listed if self._listed and self._listed.key == self._hub.view.selected else None
        self._wanted = self._pane_row or self._wanted or listed              # the row the next page attaches

    async def attach(self, row: Row | None, explicit: bool) -> None:
        """The selection moved to `row` (the same row included): close the pty at once; attach (its source's
        `open_line` in a new pty) at once when `explicit` (↵, a click on the note), else after
        `REST_BEFORE_ATTACH_MS` and a fresh read of the list (outside the lock) that still shows its process while the
        selection is still that row. A row with no process is attached only when `explicit` (attaching restarts it);
        an interactive one never. With no page open, the first page that opens attaches it by the same rule."""
        async with self._lock:                                               # one close-and-open at a time
            gen = await self._take(row, explicit)                            # closed; the rule's first checks
            if gen is None:                                                  # noted, or waiting for a page
                return                                                       # nothing to open now
            if not explicit:                                                 # after a rest
                self._rest = self._clock.call_later(REST_BEFORE_ATTACH_MS / 1000,  # then, if awaited, a page's size
                                                    lambda: self._size.after_told(lambda: self._after_rest(row, gen)))
                return
            if self.barred is None:
                return await self._give(row, gen)                            # ↵ or a click on the note: at once
        await self._opened(row, gen, row, None, asked=True)                  # or as soon as that is known

    async def _opened(self, row: Row, gen: int, fresh: Row | None, card: CardState | None, asked: bool = False,
                      person: bool = False) -> None:
        """`fresh` is attached, unless its conversation runs under another account, or `card` says why there is none;
        `asked`: whoever gave the pane that row knows that it is the one to show. Asked outside the lock: a read of
        another list may move this very pane. `person`: somebody pressed for it."""
        why = None if fresh is None or self.barred is None else await self.barred(fresh, asked or person)
        if why is not None:
            fresh, card = None, pane.not_opened(why)                         # two would write in it: nothing is run
        async with self._lock:                                               # one close-and-open at a time
            if gen != self._run.gen or self._run.pty is not None or not (asked or self._hub.view.selected == row.key):
                return                                                       # moved on: the newer selection decides
            self._rest = None                                                # nothing pending now
            if self._stopped(row):                                           # asked for since: an attach would wake it
                return None
            if fresh is None:                                                # not running now, or unknown
                return self._show(row.key, card=card)                        # never attached on a guess
            await self._give(fresh, gen)                                     # its cwd as listed now

    async def _give(self, row: Row, gen: int) -> None:
        """`row` is opened (under the lock): the one place that asks for it. Where one terminal alone may show it and
        HAIDES has its own open there, the pane's waits until that one is closed (`_again`): it would end that one
        between a line and its Enter, and the line would stand there unsent."""
        if self._alone and row.key in self._beside:
            self._pushed = gen                                               # «Attaching…» stands meanwhile
        else:
            await self._open_attach(row)

    async def attach_now(self, row: Row) -> None:
        """A click on a row (the explicit open of a background row): the pty
        closes at once, the list is read again outside the lock, and `claude attach <id>` opens in the row's
        folder as listed now, a session that is not running included (it is woken), when, the lock taken again, the
        generation is the same, no pty is open and the selection is still that row. A row gone from the list, or a
        list that cannot be read, gives its card; an interactive row is never attached."""
        async with self._lock:                                               # one close-and-open at a time
            gen = await self._take(row, explicit=True)                       # closed; interactive: its card
        if gen is not None:                                                  # a page shows it
            await self._after_rest(row, gen, wake=True)                      # the fresh read, then the attach

    @asynccontextmanager
    async def beside(self, key: str, alone: bool = False) -> AsyncIterator[None]:
        """Meanwhile HAIDES has another terminal open on the session `key`, which nobody sees. A CLI may let one alone
        show a session: the pane's own ends then, and is opened again once that one is closed. `alone`: that is known of
        it, so the pane opens none before (`_give`)."""
        self._beside.append(key)
        self._alone = alone
        try:
            yield
        finally:
            now = self._clock.monotonic()
            self._beside.remove(key)
            self._late = {**{one: until for one, until in self._late.items() if until > now}, key: now + LATE_S}
            self._clock.call_later(0, self._again)                           # nobody waits for it

    def ended(self, session: str | None) -> None:
        """The attach ended by itself: said beside its last screen. Where another terminal of HAIDES's own pushed it out
        the pane says that it opens, as it does; a terminal of the person's own keeps what it took."""
        row = self._pane_row
        if row is None or row.key not in self._beside and self._clock.monotonic() >= self._late.get(row.key, 0.0):
            return self._show(session, NOTE_ENDED)
        self._pushed = self._run.gen
        self._show(row.key, card=self.loader(row.key))                       # over its CLI's last words
        self._clock.call_later(0, self._again)

    async def _again(self) -> None:
        """The pane that was pushed out is cleared, and given its session again once no other terminal is open on it,
        unless it went on since. The list is read first: one that does not run any more is not woken."""
        async with self._lock:                                               # one close-and-open at a time
            row, gen, self._pushed = self._pane_row, self._pushed, None
            if row is None or gen != self._run.gen:                          # nothing was, or it shows something else
                return
            if self._run.pty is not None:                                    # the one that ended
                gen = await self._take(row, explicit=False)
            if row.key in self._beside:
                self._pushed = gen                                           # until that one is closed
                return
        if gen is not None:
            await self._after_rest(row, gen)

    def polled(self, row: Row | None) -> bool:
        """After a poll of the selected row's list: `row` as listed, or None (none selected, not listed, the list unread).
        Whether the attach rule runs again, rest and fresh read included: when `terminal_view.follows` says so, the
        row's process changed, or nothing was seen of it yet; never over a launch, its live attach or a live view over
        it, nor while the pane is being given a selection (a click's would be undone). With no row given to the pane,
        its card says why (`not_read`, `not_listed`)."""
        if self._lock.locked():                                              # an old view closes for a new one
            return False                                                     # that decides; the next poll looks again
        seen, self._seen = self._seen, None if row is None else (row.key, row.pid)  # this poll's
        self._listed = row                                                   # for the next page, after a launch
        if row is None:                                                      # nothing listed for the selection
            self._unlisted()                                                 # said, when the pane has no row
            return False
        if self._pane_row is not None and self._pane_row.key == row.key:     # as it runs now: it may have been given
            self._pane_row = row                                             # asleep, and woken by that
        return follows(self._run.kind, self._run.alive, self._run.row, self._pane_row, seen, row)

    async def close_for_no_page(self) -> None:
        """The last page closed: close the pty, unless a page joined meanwhile (it asked for the attach itself). The
        pane keeps words: the rule's for the row the next page attaches, or why the selection has none."""
        async with self._lock:                                               # one close-and-open at a time
            if self._pages.count:                                            # a page is back (a reload)
                return                                                       # its attach closes the pty
            await self._close()                                              # the session keeps running
            if self._wanted is not None or self._hub.view.selected is None:  # a row for the next page, or none selected
                await self._take(self._wanted, explicit=False)               # the rule's words; kept for the next page
            else:                                                            # selected, and not in the last list read
                self._unlisted()                                             # said

    async def _take(self, row: Row | None, explicit: bool) -> int | None:
        """The pane is given `row` (under the lock): the pty closes, and the rule's first checks run. The generation
        to attach in, or None when the pane only speaks (nothing selected, interactive, not running and not
        explicit) or waits for a page."""
        await self._close()                                                  # at once, whatever comes next
        self._wanted, self._pane_row = None, row                             # this selection replaces any
        self._seen = None if row is None else (row.key, row.pid)             # the process it was given with
        if row is None:                                                      # nothing selected
            return self._show(None, card=self.cards(pane.NONE))              # said: a verdict's words, or `none`
        if self.apart(row.key):                                              # its own window shows it
            return self._show(row.key, card=pane.card(pane.APART))           # never attached twice
        whose = self._sources.of(row.key).source                             # its CLI, named by a card
        if self.moving(row):                                                 # stopped here: an attach would start it again
            return self._show(row.key, card=self.going(row.key) or pane.card(pane.MOVING))  # until it is over
        if self._stopped(row):                                               # an attach would wake it again
            return None
        if explicit and self.stops is not None:
            self.stops.wanted(row.key)                                       # a person opens it: no stop holds any more
        if row.recorded:                                                     # drawn from the record
            return self._show(row.key, card=self._on_its_way(row, explicit) or pane.asleep(whose))  # a wake resumes it
        if row.kind != "background" or not row.id:                           # interactive: read-only
            return self._show(row.key, card=pane.elsewhere(row.session_id, whose))  # never attached; its control
        if row.pid is None and not explicit:                                 # not running: passing over it
            return self._show(row.key, card=self._on_its_way(row, explicit) or
                              standing(self._sources.of(row.key), row))        # never attached (it would restart)
        self._show(row.key, card=self.loader(row.key))                       # said until it is attached
        if not self._pages.count:                                            # no page shows a pty
            self._wanted = row                                               # the first page attaches it
            return None                                                      # nothing opened yet
        return self._run.gen                                                 # this selection's generation

    def _stopped(self, row: Row) -> bool:
        """Whether it is being stopped just now, and then said so: a stop wins over whatever opens the session."""
        if self.stops is None or not self.stops.stopping(row.key):
            return False
        self._show(row.key, card=pane.stopping())
        return True

    async def yields(self, key: str) -> None:
        """Whatever the pane has of the session `key`, which is being stopped, goes (under the lock), and it says so."""
        if self._pane_row is not None and self._pane_row.key == key:
            await self._take(self._pane_row, explicit=False)

    def opens(self, key: str) -> bool:
        """Whether the pane was given the session `key` and has not opened it yet; never one that moves, which a stop of
        the move's own ends."""
        row = self._pane_row
        return row is not None and row.key == key and self._run.pty is None and not self.moving(row)

    def _on_its_way(self, row: Row, explicit: bool) -> CardState | None:
        """What a move says of the row while it opens it: its CLI may not list a session yet that came just now, and it
        is not asleep. The move attaches it itself, which is `explicit`."""
        return None if explicit else self.going(row.key)

    async def _after_rest(self, row: Row, gen: int, wake: bool = False) -> None:
        """The selection rested (or, with `wake`, a click asked): read the list again, outside the lock,
        and attach only if it still shows the row's process (with `wake`, only if it still lists the row) and
        nothing moved meanwhile."""
        if gen != self._run.gen:                                             # moved on already
            return                                                           # nothing
        source = self._sources.of(row.key)                                   # whose list is read
        fresh, card = await (listed_or_card if wake else fresh_or_card)(source, row)  # listed, now
        if fresh is not None:                                                # and its terminal, where one is kept open
            fresh, card = await pane_held.opened_or_card(source, fresh)      # opened now, if it has to be
        await self._opened(row, gen, fresh, card, person=wake)

    async def let_go(self, row: Row) -> None:
        """A window of its own shows `row` from now on (`apart` says so already): once this returns, the pane holds
        nothing of it. The pane says so where the row is selected; over another one it is left as it is."""
        async with self._lock:                                               # after whatever was opening
            if self._hub.view.selected == row.key:                           # the pane is its place
                await self._take(row, explicit=False)                        # closed, and said
            elif self._run.row is not None and self._run.row.key == row.key: # on its way to another
                await self._close()                                          # closed at once

    def _unlisted(self) -> None:
        """The selection is not in the last list read, and the pane was given no row and shows no pty (a start whose
        first read failed or whose row is gone, a launch closed with the last page): the pane says which."""
        key = self._hub.view.selected                                        # the row selected
        if key is None or self._pane_row is not None or self._run.pty is not None:  # none, or the pane shows its own
            return                                                           # nothing to add
        said = pane.NOT_READ if self.unread(key) else pane.NOT_LISTED        # failed, misshaped or not read yet
        self._show(key, card=self.cards(said, key=key))                      # never «not listed» unread
