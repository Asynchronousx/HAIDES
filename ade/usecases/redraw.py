"""The sizes a program is told, so that a whole screen reaches the page: one that is busy hears two sizes as one.

A program draws its screen anew when it finds another size than the one it had. Told a size and, a moment later, the
one it had, it finds no change if its loop was full meanwhile, and draws nothing: the page stays as it was cleared or
cut. So there is one rule. **A size that the program may still have is told only once it has drawn a whole screen at
another one** (`model/terminal/whole_screen`), at the latest after `BOUND_S`; any other size goes at once. A page that
was cleared asks for a screen (`repaint`): where the program may have the page's size, it is told one a column off
first. A page whose size comes back (`resize`) waits by the same rule.

**One that has not begun to draw since its start is asked for nothing**: a page that was cleared lacks nothing of it
and gets all that it will draw. It may be about to read its size, and hear no other one until it has set itself up
(Codex 0.180.0, for some milliseconds around the wipe of its first screen): told an odd one then, it would keep that.

One that has begun may still be loading, and miss a size as well. So a screen that was asked for is one only when the
program has drawn at both sizes; where it drew at one of them alone it is asked again, `AGAIN` times, and never when it
drew at none.

The program's bytes are read until it begins to draw, then from a size told to its answer, and never at rest.
"""
from __future__ import annotations

from itertools import count                                                  # one column off, or two
from typing import Protocol                                                  # what is told a size

from ade.adapters.clock import Clock, Timer                                  # the bound
from ade.adapters.pty_bridge import MAX_SIZE, MIN_SIZE                       # the sizes there are
from ade.model.terminal.whole_screen import WholeScreen                      # its answer

BOUND_S = 2.0                                                                # a program that hears nothing for a second
                                                                             # and then loads or draws is waited for;
                                                                             # one that prints lines draws no screen,
                                                                             # and is a column off for so long

AGAIN = 2                                                                    # rounds more, for one that is loading


class Sized(Protocol):
    """A terminal, as far as its size goes."""

    def resize(self, cols: int, rows: int) -> None:
        """The program is told."""


class Redraw:
    """The size of one terminal: what the page has, what the program was told, and what it may still have."""

    def __init__(self, pty: Sized, clock: Clock):
        """Nothing is told before `opened`."""
        self._pty, self._clock = pty, clock                                  # who is told; the bound
        self.size = (0, 0)                                                   # the page's, and the program's in the end
        self._told = self.size                                               # the last one it was told
        self._may_have: set[tuple[int, int]] = set()                         # those it may have: the one it had
                                                                             # drawn at last, each it was told since
        self._start: WholeScreen | None = None                               # reads until it begins to draw; then None
        self._screen: WholeScreen | None = None                              # reads its answer; None: none is due
        self._bound: Timer | None = None                                     # when that is given up
        self._again = 0                                                      # rounds left for a screen asked for
        self._drew: list[bool] = []                                          # at each size of this round, or not
        self._over = False                                                   # the program has ended, or will

    def opened(self, cols: int, rows: int) -> None:
        """The program starts at this size."""
        self.size = self._told = (cols, rows)
        self._may_have = {self.size}
        self._start = WholeScreen(cols, rows)                                # nothing is drawn yet

    def resize(self, cols: int, rows: int) -> None:
        """The page has this size from now on."""
        self.size = (cols, rows)
        if self._over:                                                       # nobody is there to be told
            return
        if self.size not in self._may_have:                                  # it cannot take it for the one it has
            self._tell(self.size)
        elif self.size == self._told:                                        # no news: the system tells nobody of it
            self._pty.resize(cols, rows)
        elif self._screen is None:                                           # a page left before the answer came
            self._listen()                                                   # it is waited for now; else already

    def repaint(self, cols: int, rows: int) -> None:
        """The page has this size and nothing on it, or not all: a whole screen is to reach it from now on."""
        if self._start is not None:                                          # all it draws is still to come, to this
            return self.resize(cols, rows)                                   # page: it is told its size, and no other
        self.size = (cols, rows)
        if not self._over:
            self._again, self._drew = AGAIN, []
            self._tell(self._beside() if self.size in self._may_have else self.size)

    def read(self, data: bytes) -> None:
        """What the program wrote: its first drawing may be in it, or its answer."""
        if self._start is not None:                                          # it had drawn nothing until now
            self._start.read(data)
            self._start = None if self._start.begun else self._start         # from here on a page can lack something
        if self._screen is not None and self._screen.read(data):
            self._answered(True)

    def unread(self) -> None:
        """What the program writes is read no more: nobody will know when it begins to draw, so it may have by now."""
        self._start = None

    def let_go(self) -> None:
        """No page shows it any more: it gets the size it is to have, and nothing is waited for."""
        self._rest()
        self._again, self._drew = 0, []
        if self.size != self._told and not self._over:
            self._told = self.size                                           # what it may have stays as it was: the
            self._pty.resize(*self.size)                                     # next page asks for a screen of its own

    def end(self) -> None:
        """The program has ended, or will: it is told nothing any more."""
        self._rest()
        self._over = True

    def _tell(self, size: tuple[int, int]) -> None:
        """A size it does not have: it will draw, and its answer is waited for."""
        self._told = size
        self._may_have.add(size)
        self._listen()                                                       # before it can write anything
        self._pty.resize(*size)

    def _listen(self) -> None:
        """Its answer from here on, or the bound."""
        self._rest()
        self._screen = WholeScreen(*self._told)
        self._bound = self._clock.call_later(BOUND_S, lambda: self._answered(False))

    def _rest(self) -> None:
        """Nothing is read and nothing waited for."""
        if self._bound is not None:
            self._bound.cancel()
        self._screen = self._bound = None

    def _answered(self, drew: bool) -> None:
        """It has drawn at the size it was told, or the time is over. The page's own comes next, where it is another
        one; then the round is over, or there is one more."""
        self._rest()
        self._drew.append(drew)
        if all(self._drew):                                                  # it has that size, and no other
            self._may_have = {self._told}
        if self.size != self._told:
            return self._tell(self.size)
        more = self._again > 0 and any(self._drew) and not all(self._drew)   # it draws, and missed one of them
        self._again, self._drew = self._again - 1 if more else 0, []
        if more:
            return self._tell(self._beside())
        self._may_have = {self._told}                                        # as far as anybody can tell

    def _beside(self) -> tuple[int, int]:
        """The nearest size that the program cannot have: a column less, else one more, else two."""
        cols, rows = self.size
        return next((one, rows) for step in count(1) for one in (cols - step, cols + step)
                    if MIN_SIZE <= one <= MAX_SIZE and (one, rows) not in self._may_have)
