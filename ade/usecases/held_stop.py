"""Ending what a session does, for a person who stops, hides or deletes it. A CLI's server goes on with a turn when its
terminal is closed; so before that the turn is ended as a person ends it there, with the keys the CLI's file names
(`lines.interrupt`), and it is over once the program itself says so. What does not end is told in words, and its
terminal stays open.

The app types of its own will here and nowhere else (guard), at a person's or a caller's stop only: control keys, none
of which can say «yes» to a question, and where a CLI leaves the commands of such a turn running its own command that
ends them (`lines.end_commands`). That one goes into a new terminal of the session, whose input is empty: in the old
one a person's words may stand, or come back when their turn is cut short, and would be sent together with it.
"""
from __future__ import annotations

import asyncio                                                               # the time between two keys
from typing import Awaitable, Callable                                       # a session now; a terminal opened again

from ade.adapters.clock import Clock                                         # how long a turn takes to end
from ade.model.cli_description import Description                            # what its file says ends it
from ade.model.held.entry import OPEN, Entry, unbegun                        # a session, and its last word
from ade.model.held.rule import AT_REST, goes_on                             # what has to be ended first
from ade.usecases.held_view import HeldView                                  # its terminal
from ade.usecases.held_views import HeldViews                                # all of them

WITHIN_S = 5.0                                                               # a turn that has not ended by then goes on
PRESS_S = 0.3                                                                # after each key: two in one write are
                                                                             # another one to some
LOOK_S = 0.1                                                                 # between two looks at what it says
STANDS_S = 0.5                                                               # of its rest: words a person had queued
                                                                             # start the next turn at once
AGAIN_S = 1.0                                                                # the keys are pressed again after so long
SPEAKS_S = 5.0                                                               # a new terminal's first word
TAKES_S = 0.5                                                                # after it: some say «at rest» before they
                                                                             # say that they work, or take no key yet
SENT_S = 0.4                                                                 # between words and their Enter: at once
                                                                             # they are taken for a pasted text
DONE_S = 0.7                                                                 # for that command, before the terminal is
                                                                             # closed


class CannotLook(OSError):
    """A session was at work when it was last heard, and can be given no terminal: its program or its folder is gone."""


class HeldStop:
    """Ends the work of the sessions of one CLI on one account."""

    def __init__(self, described: Description, views: HeldViews, clock: Clock,
                 again: Callable[[str], Awaitable[HeldView]]):
        """Nothing is typed. `again` gives a session's terminal by its row's own key, opened when it has none; it raises
        an `OSError`."""
        self._label, self._keys, self._ends = described.label, described.interrupt, described.end_commands
        self._views, self._clock, self._again = views, clock, again          # its terminals, and the time

    async def over(self, full: str, entry: Callable[[], Entry | None], alone: bool, went_on: bool) -> str:
        """End what a session does. `full` is its row's key among those of all sources and `entry` gives what is kept of
        it now; `alone`: nothing but its terminal keeps it; `went_on`: its program ended while it was at work. Empty:
        nothing goes on, and its terminal can be closed. Else why something does, in words. `CannotLook`, in words too,
        when no terminal of it can be opened to see."""
        one, view = entry(), self._views.get(full)
        if one is None:                                                      # it is gone already
            return ""
        if unbegun(one) and (view is None or one.state != OPEN):             # it waits before its first turn: a key would
            return ""                                                        # answer for its person (Pi: Escape goes on)
        if goes_on(one.state, one.kind) or went_on:
            if view is None or not view.spoken:                              # so it was when it was last heard
                view, why = await self._looked(one)
                if view is None:                                             # nobody can say how it is now
                    return why
        elif view is None or one.state != OPEN:                              # it rests, or is over
            return ""
        if view.doing is not None and await self._rests(view, self._clock.monotonic()):  # it has just ended by itself
            return ""
        if not self._keys:                                                   # what only its terminal keeps ends with it
            return "" if alone else self._keyless(view)
        if view.doing is None:                                               # it never says what it does: nobody hears
            await self._press(view)                                          # whether this has helped
            return ""
        if not await self._ended(view):
            return "" if alone else self._goes_on(view)
        return "" if alone or self._ends is None else await self._left(full, entry)  # and what the turn had started

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _keyless(self, view: HeldView) -> str:
        """Why a session of a CLI that names no key is not stopped, and what a person can do."""
        does = "is at work" if self._works(view) else "does not say whether it is at work"
        return f"{self._label} {does}, and its file names no key that ends a turn: end it in its terminal"

    def _goes_on(self, view: HeldView) -> str:
        """Why a turn is not known to have ended."""
        if not view.alive:                                                   # the key was one that ends the program
            return f"{self._label} ended before it said that its turn had: open the session again and look"
        return f"{self._label} has not ended its turn within {WITHIN_S:.0f} s: end it in its terminal"

    async def _looked(self, one: Entry) -> tuple[HeldView | None, str]:
        """The terminal of a session that was at work when it was last heard, once it has said what it does now; None,
        and why, when that cannot be known."""
        was = "it was at work when its terminal was closed"
        if one.id is None:                                                   # its CLI's own view is all there is
            return None, f"{was}, and {self._label} has not said what it is called there: open it and end it there"
        try:
            view = await self._opened(one)
        except OSError as error:                                             # no program, no such folder
            raise CannotLook(f"{was}, and it cannot be opened again: {error}") from error
        if view.spoken and view.alive:                                       # so its word is of now
            return view, ""
        since = "has said nothing since: look at its terminal" if view.alive else "ends at once when it is opened again"
        return None, f"{was}, and {self._label} {since}"

    async def _opened(self, one: Entry) -> HeldView:
        """A terminal on this session that has said what the session does, and takes keys."""
        view = await self._again(one.key)
        await self._views.first_word(view, SPEAKS_S)
        await self._rest(TAKES_S)
        return view

    async def _ended(self, view: HeldView) -> bool:
        """Press the keys, again and again, until its program says that it rests. Whether it did, within `WITHIN_S`."""
        end = self._clock.monotonic() + WITHIN_S
        while view.alive and self._clock.monotonic() < end:
            await self._press(view)
            if await self._rests(view, min(self._clock.monotonic() + AGAIN_S, end)):
                return view.alive                                            # one that has ended has said nothing
        return False

    async def _rests(self, view: HeldView, until: float) -> bool:
        """Whether it rests by then, and goes on doing so for a moment."""
        since = None                                                         # it is at work still
        while True:                                                          # one look at least
            now = self._clock.monotonic()
            since = None if self._works(view) else now if since is None else since
            if since is None and now >= until:                               # it goes on
                return False
            if since is not None and now - since >= STANDS_S:                # long enough
                return True
            await self._rest(LOOK_S)

    async def _left(self, full: str, entry: Callable[[], Entry | None]) -> str:
        """End the commands that a turn has left running when it was cut short, in a new terminal of its session. Empty
        when that is done, else what may go on."""
        why, one = f"its turn has ended, but a command of it may still run: type {self._ends} in its terminal", entry()
        if one is None or one.id is None:                                    # told by now, where it is told at all
            return why
        await self._views.close(full)
        try:
            view = await self._opened(one)
        except OSError as error:                                             # as above
            return f"{why} ({error})"
        if not view.alive or view.doing is None or view.doing.state not in AT_REST:  # it is not there, or takes no
            return why                                                       # command now
        await self._type(view, self._ends, SENT_S)
        await self._type(view, "\r", DONE_S)
        return why if self._works(view) else ""                              # its CLI took the words for a prompt

    def _works(self, view: HeldView) -> bool:
        """Whether its program says that a turn is under way in it."""
        return view.doing is not None and goes_on(view.doing.state, view.doing.kind)

    async def _press(self, view: HeldView) -> None:
        """The keys that end a turn, each by itself."""
        for key in self._keys:
            await self._type(view, key, PRESS_S)

    async def _type(self, view: HeldView, text: str, seconds: float) -> None:
        """Type this, and give the program so long to do it."""
        view.press(text)
        await self._rest(seconds)

    async def _rest(self, seconds: float) -> None:
        """Let some time pass."""
        passed = asyncio.Event()
        self._clock.call_later(seconds, passed.set)                          # by the app's clock
        await passed.wait()
