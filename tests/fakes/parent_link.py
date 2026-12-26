"""A parent that is a list: the `ADDRESS` and `LOSING` lines are kept, the numbers of the `NEED_YOU` lines beside them, the parent's two moves (`address`, the end
of its input) are played by the test. Nothing is written to standard output and nothing is read from standard input."""
from __future__ import annotations

from typing import Callable                                                  # the two callbacks

from ade.adapters.parent_link import LOSING, PREFIX, ParentLink              # the adapter it stands for; its lines


class FakeParentLink:
    """`lines` holds every line said, in order (`ADDRESS <url>`); `ask()` plays an `address` line, `end()` the end of
    the parent's input; `closes` counts `close`."""
    ADAPTER = ParentLink                                                     # checked against it

    def __init__(self):
        """Not listening yet."""
        self.lines: list[str] = []                                           # what the parent would have read
        self.apart: list[dict[str, str]] = []                                # the windows there are to be, as told last
        self.raised: list[str] = []                                          # those told to come to the front
        self._on_closed: Callable[[str], None] = lambda id: None             # told of a window that is gone
        self._on_hide: Callable[[str], None] = lambda id: None               # told of one its person closed
        self.waits: list[int] = []                                           # how many wait for the person, as told
        self.closes = 0                                                      # `close` calls
        self._on_end: Callable[[], None] | None = None                       # told at the end of the input
        self._on_address: Callable[[], None] | None = None                   # told at an `address` line

    def say_address(self, url: str) -> None:
        """Keep the line, as the real one writes it."""
        self.lines.append(f"{PREFIX}{url}")                                  # kept

    def say_losing(self, count: int) -> None:
        """Keep the line, as the real one writes it."""
        self.lines.append(f"{LOSING}{count}")                                # kept

    def say_apart(self, out: list[dict[str, str | int]]) -> None:
        """Keep the last list."""
        self.apart = out                                                     # each with its id and its title

    def say_raise(self, id: str) -> None:
        """Keep the id."""
        self.raised.append(id)                                               # in order

    def use_closed(self, on_closed: Callable[[str], None]) -> None:
        """Keep the callback for `shut`."""
        self._on_closed = on_closed                                          # played by the test

    def shut(self, id: str) -> None:
        """The parent says that the window `id` is gone."""
        self._on_closed(id)                                                  # as its line does

    def use_hide(self, on_hide: Callable[[str], None]) -> None:
        """Keep the callback for `put_away`."""
        self._on_hide = on_hide                                              # played by the test

    def put_away(self, id: str) -> None:
        """The parent says that its person closed the window `id`."""
        self._on_hide(id)                                                    # as its line does

    def say_need_you(self, count: int) -> None:
        """Keep the number."""
        self.waits.append(count)                                             # kept, apart from the other lines

    async def listen(self, on_end: Callable[[], None], on_address: Callable[[], None]) -> None:
        """Keep the two callbacks for `end` and `ask`."""
        self._on_end, self._on_address = on_end, on_address                  # played by the test

    def close(self) -> None:
        """Counted."""
        self.closes += 1                                                     # one more

    def ask(self) -> None:
        """The parent writes `address`: answered once a first line was said, as the real one does."""
        if self._on_address is not None and self.lines:                      # listening, and a first line said
            self._on_address()                                               # a fresh address

    def end(self) -> None:
        """The parent closes its end of the input."""
        if self._on_end is not None:                                         # listening
            self._on_end()                                                   # the clean stop
