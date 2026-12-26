"""When the first screen of a program stands: the loader over its terminal may go then, and what was typed meanwhile is
given to it. Asked of a terminal that its source keeps open (`usecases/pane_pty`); the program of a line runs already,
and is heard at its first bytes.

What such a program writes first are questions to its terminal; its first picture may be empty, and the next one a row
of tabs. It has no input yet, and throws away what reaches it. Once there is something to read on a few rows it has one
(`model/pane.first_rows`; ten starts of ten of the CLI that draws its tabs first). A screen with fewer in all, one
prompt say, stands once no other row has come for a moment (`pane.QUIET_S`), however much is written in those it has: a
clock, a sign that turns. The bound on both is the loader's own (`pane.loader_max`), which `usecases/terminal` keeps.
"""
from __future__ import annotations

from typing import Callable                                                  # who is told

from ade.adapters.clock import Clock, Timer                                  # how long no other row has come
from ade.model import pane                                                   # the rule
from ade.model.terminal.whole_screen import WholeScreen                      # what stands on its screen


class FirstScreen:
    """One program's first screen: read until it stands, and dropped then."""

    def __init__(self, size: tuple[int, int], ran_s: float, clock: Clock, stood: Callable[[], None]):
        """Nothing of it is seen yet. `stood` is told when a short one has had no other row for a moment, and only then:
        else `read` says it."""
        self._screen, self._rows = WholeScreen(*size), pane.first_rows(ran_s, size[1])  # what it takes
        self._clock, self._stood = clock, stood
        self._quiet: Timer | None = None                                     # a text stands, and no other row has come

    def read(self, data: bytes) -> bool:
        """The next piece of what the program writes. Whether its screen stands by its end."""
        before = self._screen.texts
        self._screen.read(data)
        if self._screen.texts != before:                                     # a row more, or a page that was cleared
            self.end()
            if 0 < self._screen.texts < self._rows:                          # it may be all that comes
                self._quiet = self._clock.call_later(pane.QUIET_S, self._stood)
        return self._screen.texts >= self._rows

    def end(self) -> None:
        """Nobody waits for it any more, or another row came: nothing is told."""
        if self._quiet is not None:
            self._quiet.cancel()
        self._quiet = None
