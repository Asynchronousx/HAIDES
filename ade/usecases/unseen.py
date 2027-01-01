"""A terminal on a session that nobody sees, for one line: opened on the line with which its CLI shows that session,
and closed after it. For a CLI whose sessions its own server keeps, and which shows them by a line of its own. What a
person has open stays as it is: the line goes to the session that was asked for, whatever a pane was led to since. Where
the CLI lets one terminal alone show a session, the pane that was pushed out is given it again (`beside`).

Opening it wakes a session that does not run, as a pane does. So a stop is heard here as the panes hear it
(`usecases/stop_wins`): nothing is opened while one is under way, and what is open, or opens, is closed before it.
"""
from __future__ import annotations

import asyncio                                                               # the first screen; the line on its way
from contextlib import asynccontextmanager, nullcontext                      # closed whatever happens
from typing import AsyncContextManager, AsyncIterator, Awaitable, Callable, Protocol  # a terminal, for a moment

from ade.adapters.clock import Clock                                         # how long each step may take
from ade.adapters.log import Log                                             # events, never bytes
from ade.adapters.pty_bridge import Pty                                      # the terminal
from ade.adapters.source_port import SessionSource                           # who has the line
from ade.model.palette import Palette                                        # the colours of now
from ade.model.row import Row                                                # a session
from ade.model.source import full_key                                        # as the app calls it
from ade.usecases.held_view import HeldView                                  # a terminal that is always read and answered

OPENS_S = 15.0                                                               # until its first screen is there
WHOLE_S = 5.0                                                                # after it: until the line where one types is
SETTLES_S = 0.6                                                              # after it: no key is taken before
TAKES_S = 0.5                                                                # after a line: closed at once, it is lost
SCREEN_MAX = 512 * 1024                                                      # bytes of a first screen that are kept
STOPS = "it is being stopped"
_READY = b"\x1b[?2004h"                                                      # it takes a pasted text from now on


class Stops(Protocol):
    """What is asked, and told, of the sessions that are being stopped (`usecases/stop_wins`)."""

    def stopping(self, key: str) -> bool:
        """Whether it is being stopped."""

    def opened(self, key: str) -> None:
        """A terminal opens on it."""


class NotOpened(OSError):
    """No terminal could be opened on the session, said in words."""


class Unseen:
    """Opens such a terminal, one at a time for each session: its caller sees to that."""

    def __init__(self, new_pty: Callable[[], Pty], clock: Clock, log: Log, palette: Callable[[], Palette]):
        """Nothing is open."""
        self._new_pty, self._clock, self._log, self._palette = new_pty, clock, log, palette
        self.refuse: Callable[[Row, str], Awaitable[None]] | None = None     # raises where it runs elsewhere too
        self.stops: Stops | None = None                                      # what is being stopped just now
        self._on: list[tuple[str, HeldView]] = []                            # each session's key, and what is open on it
        self.beside: Callable[[SessionSource, Row], AsyncContextManager] = lambda _source, _row: nullcontext()
                                                                             # the pane that shows it hears of it

    @asynccontextmanager
    async def on(self, source: SessionSource, row: Row, size: tuple[int, int], line: Callable[[bytes], bool | None]
                 ) -> AsyncIterator[tuple[HeldView, Callable[[], bytes]]]:
        """Such a terminal, as `_open` gives it, while the pane that shows the session knows of it. `line`: what stands
        where one types, by the screen; None while no such line is there."""
        async with self.beside(source, row), self._open(source, row, size, line) as found:
            yield found

    async def lets_go(self, key: str, all: bool) -> bool:
        """The session `key` is about to be stopped: what is open on it, or opens, is closed. Whether there was one."""
        there = [view for one, view in self._on if one == key]
        for view in there:
            view.hung = True                                                 # one that has not started yet hears it then
            if view.alive:
                await view.hang_up()
        return bool(there)

    async def shows_again(self, row: Row) -> None:
        """Nothing is shown here."""

    @asynccontextmanager
    async def _open(self, source: SessionSource, row: Row, size: tuple[int, int], line: Callable[[bytes], bool | None]
                    ) -> AsyncIterator[tuple[HeldView, Callable[[], bytes]]]:
        """The terminal on `row`, under its source's own key, once it takes keys, and what it has drawn so far. It is
        closed after the block, by a hang-up, half a second after a line. `size` is that of the pane that shows it: a
        session is drawn for whoever told its size last. `NotOpened`."""
        view, drawn, more = HeldView(row.key, self._new_pty(), self._clock, self._log, self._palette, lambda: None), \
            bytearray(), asyncio.Event()

        def heard(data: bytes) -> None:
            """The screen, as it is drawn."""
            drawn.extend(data[:SCREEN_MAX - len(drawn)])
            more.set()
        view.on_output(heard)
        view.on_exit(lambda _code: more.set())                               # nobody waits for one that has ended
        mine = (full_key(source.source.id, row.key), view)
        self._on.append(mine)
        try:
            if self.refuse is not None:                                      # two programs would write in it
                await self.refuse(row, source.source.id)
            self._not_stopped(*mine)                                         # nothing is awaited before it starts
            await view.start(source.open_line(row), source.open_environment(row), *size)
            if view.hung:                                                    # a stop came while it started
                raise OSError(STOPS)
            await self._ready(view, drawn, more, line)
            yield view, lambda: bytes(drawn)
            await self._rest(TAKES_S)
        except (OSError, ValueError) as error:                               # no program, no folder, no such session
            raise NotOpened(f"no terminal could be opened on it: {error}") from error
        finally:
            self._on.remove(mine)
            await asyncio.shield(view.hang_up())

    def _not_stopped(self, key: str, view: HeldView) -> None:
        """`OSError` while the session is being stopped; else its stop knows from here on that it may be waking."""
        if view.hung or self.stops is not None and self.stops.stopping(key):
            raise OSError(STOPS)
        if self.stops is not None:
            self.stops.opened(key)

    async def _ready(self, view: HeldView, drawn: bytearray, more: asyncio.Event,
                     line: Callable[[bytes], bool | None]) -> None:
        """Wait for its first screen, for the line where one types in it, and a moment more. Claude Code says first that
        it attaches, and has the session's own screen some milliseconds later on Linux, half a second on Windows. A
        line that does not come is no fault here: a menu may stand in its place, which the caller sees."""
        if not await self._comes(lambda: _READY in drawn, view, more, OPENS_S):
            raise OSError("it did not show the session" if view.alive else "it ended at once")
        if not await self._comes(lambda: line(bytes(drawn)) is not None, view, more, WHOLE_S) and not view.alive:
            raise OSError("it ended at once")
        await self._rest(SETTLES_S)

    async def _comes(self, there: Callable[[], bool], view: HeldView, more: asyncio.Event, seconds: float) -> bool:
        """Whether `there` says so within `seconds`, while it runs: asked again after each piece that it draws."""
        late = asyncio.Event()
        timer = self._clock.call_later(seconds, lambda: (late.set(), more.set()))
        while view.alive and not there() and not late.is_set():
            more.clear()
            await more.wait()
        timer.cancel()
        return view.alive and there()

    async def _rest(self, seconds: float) -> None:
        """Let some time pass, by the app's clock."""
        passed = asyncio.Event()
        self._clock.call_later(seconds, passed.set)
        await passed.wait()
