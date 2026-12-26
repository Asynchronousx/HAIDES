"""Every terminal the backend keeps open, over all the CLIs and accounts that ask for one, by their row's key.

One session has one view, opened when it is asked for and closed in three cases: its source says so, there are too many
and nothing is lost with it (`model/held/rule`), or the app ends. Closing is always a hang-up (`HeldView.hang_up`). A
view whose program ends by itself is forgotten here at once, and its source is told.

At a start the views that matter are opened again, two at a time: each of these programs takes a good part of a
processor while it draws its first screen.
"""
from __future__ import annotations

import asyncio                                                               # side by side, and not all at once
from typing import Awaitable, Callable, Iterable, Mapping                    # what is asked, and heard

from ade.adapters.clock import Clock, Timer                                  # the look at what rests; a bound
from ade.adapters.log import Log                                             # events, never bytes
from ade.adapters.pty_bridge import Pty                                      # one for each view
from ade.model.command_line import CommandLine                               # what a view runs
from ade.model.held.rule import Open, to_close                               # what may be closed, and when
from ade.model.palette import Palette                                        # the colours of now
from ade.model.source import source_of                                       # whose session a key names
from ade.usecases.held_view import HeldView                                  # one of them
from ade.usecases.terminal_types import DEFAULT_COLS, DEFAULT_ROWS           # a size before any page told one

TOGETHER = 2                                                                 # views opened again side by side
FIRST_WORD_S = 5.0                                                           # one opened again is waited for until it
                                                                             # says something, and no longer than this
APART_S = 1.0                                                                # between two starts of one CLI in one
                                                                             # folder, unless the first spoke sooner
LAST_END_S = 10.0                                                            # a session's next terminal waits so long
                                                                             # for the program in its last one to end
LOOK_S = 60.0                                                                # between two looks at what has rested


class StillRuns(OSError):
    """The program in a session's last terminal has not ended yet, so no other one is started on it."""


class HeldViews:
    """The open views. Their sources open and close them; the pane is given one of them to show."""

    def __init__(self, new_pty: Callable[[], Pty], clock: Clock, log: Log, palette: Callable[[], Palette],
                 size: Callable[[], tuple[int, int]], windows: bool = False):
        """None yet. `palette` and `size` give what the pages have now: its colours, and the size a view starts at.
        `windows`: a program's paths are that system's."""
        self._new_pty, self._clock, self._log = new_pty, clock, log          # the outside world
        self._palette, self._size, self._windows = palette, size, windows    # of now, whenever a view is opened
        self._views: dict[str, HeldView] = {}                                # a row's full key → its view
        self._told: dict[str, Callable[[HeldView], None]] = {}               # → who hears of it
        self._look: Timer | None = None                                      # runs from the first view on
        self._ending: dict[str, HeldView] = {}                               # → its last one, until its program ends

    def get(self, key: str) -> HeldView | None:
        """The view that is open for this row, or None."""
        return self._views.get(key)                                          # never one whose program has ended

    @property
    def count(self) -> int:
        """How many are open."""
        return len(self._views)                                              # of all sources together

    async def hold(self, key: str, line: CommandLine, variables: Mapping[str, str], kept: bool,
                   told: Callable[[HeldView], None], name_in: Callable[[str], str] | None = None) -> HeldView:
        """A view for this row, on this line, once the program of the one before it has ended (`gone`) and no other of
        its CLI is starting in its folder (`_turn`). `kept`: its session goes on without it and can be opened again.
        `told` hears when what a row needs of it is another, its end included; `name_in` is `HeldView`'s. Raises as the
        pty's own open does: then there is none."""
        await self.gone(key)                                                 # never two programs on one session
        if key not in self._views:                                           # else it is refused at once
            await self._turn((line.argv[0], line.cwd))                       # nor two starts on one folder's files
        if key in self._views:                                               # two programs on one session: a slip
            raise ValueError(f"{key} has a view already")                    # its source asks `get` first
        view = HeldView(key, self._new_pty(), self._clock, self._log, self._palette, lambda: self._changed(key, view),
                        self._windows, name_in)
        view.kept = kept                                                     # its source may learn more later
        self._views[key], self._told[key] = view, told                       # before it runs: it may end at once
        try:
            await view.start(line, variables, *self._fit(self._size()))      # at the size the pages have
        except BaseException:                                                # no such program, no such folder
            self._forget(key, view)                                          # there is none
            raise                                                            # its source says why
        self._look = self._look or self._clock.every(LOOK_S, self.trim)      # from the first one on
        return view

    async def gone(self, key: str) -> None:
        """Wait until the program in this row's last terminal has ended: some live on for seconds after their window,
        and two of them on one session are worse than a wait. `StillRuns` once `LAST_END_S` have passed."""
        last = self._ending.get(key)                                         # None: it had none, or that one is over
        if last is not None and not await self._within(last.over, LAST_END_S):
            raise StillRuns(f"the program in its last terminal has not ended yet (process {last.pid}): "
                            "try again in a moment")

    async def close(self, key: str) -> None:
        """Hang up this row's view, if it has one. Its source is told, also when its program takes its time to end."""
        view = self._views.get(key)                                          # None: nothing is open
        if view is None:
            return
        told = self._told[key]                                               # it hears once more
        self._forget(key, view)                                              # nobody is given it any more
        self._ending[key] = view                                             # a click may ask for another one
        await view.hang_up()                                                 # no signal
        told(view)

    async def close_of(self, source: str) -> None:
        """Hang up every view of one source, all at once: its account has left the app."""
        await asyncio.gather(*(self.close(key) for key in tuple(self._views) if source_of(key) == source))

    async def trim(self) -> None:
        """Close what is too much and has rested, one at a time: each time the rule looks anew, for a view may have been
        opened by a person while another one was closing."""
        while keys := to_close([self._open(key, view) for key, view in self._views.items()], self._clock.monotonic()):
            self._log.event("held.trim", session=keys[0], count=self.count)  # which, of how many
            await self.close(keys[0])                                        # it is one less from here

    async def reopen(self, openings: Iterable[Callable[[], Awaitable[HeldView | None]]]) -> None:
        """Open these again, in order, two at a time: the next one starts when one before it has said its first word, or
        after `FIRST_WORD_S`. One that cannot be opened is its source's to tell (None), and the others go on."""
        gate = asyncio.Semaphore(TOGETHER)                                   # served in the order they ask

        async def one(opening: Callable[[], Awaitable[HeldView | None]]) -> None:
            """One of them, from its start to its first word."""
            async with gate:                                                 # its turn
                view = await opening()                                       # as a click on its row would
                if view is not None:                                         # it runs
                    await self.first_word(view)                              # until it has drawn
        await asyncio.gather(*(one(opening) for opening in openings))        # all of them, in the end

    async def first_word(self, view: HeldView, bound_s: float = FIRST_WORD_S) -> None:
        """Wait until a view has said something, has ended, or has had its time: a CLI that says nothing holds nobody
        up."""
        await self._within(view.news, bound_s)                               # at once when it has

    async def end_all(self) -> None:
        """The app ends: every view is hung up, all at once. Their sources are not told: nothing is written any more."""
        if self._look is not None:                                           # nothing is looked at from now on
            self._look.cancel()
        views, self._views, self._told = tuple(self._views.values()), {}, {}  # nobody is given one, nobody is told
        await asyncio.gather(*(view.hang_up() for view in views))            # each in two seconds at most

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _changed(self, key: str, view: HeldView) -> None:
        """What a row needs of this view is another; one that ended is forgotten first."""
        told = self._told.get(key) if self._views.get(key) is view else None  # an older one's end says nothing
        if not view.alive:                                                   # its program has ended
            self._forget(key, view)
            if self._ending.get(key) is view:                                # after its terminal was closed
                del self._ending[key]
        if told is not None:                                                 # its source
            told(view)

    async def _turn(self, place: tuple[str, str]) -> None:
        """Wait until every view of this CLI that is starting in this folder has said its first word, or has had
        `APART_S`: some open one file for all their windows of a folder, and one of two that start together ends."""
        there = lambda: (one for one in self._views.values() if one.place == place and self._starting(one))
        while first := next(there(), None):                                  # another may have come first meanwhile
            await self._within(first.news, first.began + APART_S - self._clock.monotonic())

    def _starting(self, view: HeldView) -> bool:
        """Whether it has just been started and has neither spoken nor ended yet."""
        return not view.news.is_set() and self._clock.monotonic() < view.began + APART_S

    async def _within(self, event: asyncio.Event, bound_s: float) -> bool:
        """Wait for something, by the app's clock and no longer than this: whether it has happened."""
        waiting = asyncio.ensure_future(event.wait())                        # done at once when it has
        bound = self._clock.call_later(bound_s, waiting.cancel)              # or its time is over
        try:
            await asyncio.wait([waiting])                                    # either way, and nothing is raised
        finally:                                                             # also when who waits is ended
            bound.cancel()
            waiting.cancel()
        return event.is_set()

    def _forget(self, key: str, view: HeldView) -> None:
        """This view is the row's no more; another one that has taken its place stays."""
        if self._views.get(key) is view:                                     # still this one
            del self._views[key], self._told[key]                            # gone

    @staticmethod
    def _open(key: str, view: HeldView) -> Open:
        """A view as the rule sees it."""
        return Open(key, view.said and view.said.state, view.shown, view.unsent, view.kept, view.used, view.passing)

    @staticmethod
    def _fit(size: tuple[int, int]) -> tuple[int, int]:
        """The size to start at: one no terminal has, as a hidden window gives, is replaced."""
        return size if HeldView.can_be(*size) else (DEFAULT_COLS, DEFAULT_ROWS)  # the pane's own first size
