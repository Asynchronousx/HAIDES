"""When the person last pressed a key in a session's terminal, in whichever window shows it. What was pressed is
not kept, only its kind: whether words may wait there that were not sent (`model/held/typed`).
"""
from __future__ import annotations

from typing import Callable                                                  # who is told of an Enter

from ade.adapters.clock import Clock                                         # the instants
from ade.model.held.typed import Typed, after, enters, pressed                     # a key, or only the mouse
from ade.model.source import source_of                                       # whose session


class Hands:
    """One per backend; every pane tells it (`Terminal.use_keyed`)."""

    def __init__(self, clock: Clock, entered: Callable[[str], None], asks: Callable[[str], bool] = lambda _key: False):
        """No key yet. `entered` is told the key of a session in which a person pressed Enter; `asks`: whether the
        program of one asks its person something now."""
        self._clock, self._entered, self._asks = clock, entered, asks
        self._sent: dict[str, bool] = {}                                     # → whether that key was Enter
        self._line: dict[str, Typed] = {}                                    # → whether words may wait on its line
        self._answer: dict[str, Typed] = {}                                  # → and in the question it asks
        self._at: dict[str, float] = {}                                      # a session's key → its last key's instant

    def typed(self, key: str, data: bytes) -> None:
        """A page wrote `data` into the terminal that shows `key`."""
        there = self._answer if self._asks(key) else self._line              # a `y` that answers is no word of a line
        there[key] = after(there.get(key, Typed()), data)
        if pressed(data):                                                    # not the mouse, nor the page's answers
            self._at[key] = self._clock.monotonic()
            if enters(data):
                self._entered(key)
            self._sent[key] = enters(data)

    def last(self, key: str, any_of_its: bool = False) -> float | None:
        """The instant of the last key in the terminal of `key`, or of any session of the same source; None: none."""
        there = [at for one, at in self._at.items()
                 if one == key or any_of_its and source_of(one) == source_of(key)]
        return max(there, default=None)

    def waiting(self, key: str) -> bool:
        """Whether words that were typed in the terminal of `key` may stand there, not sent: on its line, or in what it
        asks while it asks it; the question's end took those."""
        if not self._asks(key):
            self._answer.pop(key, None)
        return any(key in there and there[key].waiting for there in (self._line, self._answer))

    def stands(self, key: str) -> bool:
        """Whether words stand on the line of `key` for certain: letters, and no other key since the first of them."""
        line = self._line.get(key, Typed())
        return line.waiting and line.letters > 0

    def sent(self, key: str) -> None:
        """None stand there any more."""
        self._line.pop(key, None), self._answer.pop(key, None)

    def entered_last(self, key: str) -> bool:
        """Whether the last key in the terminal of `key` was an Enter; False with none."""
        return self._sent.get(key, False)
