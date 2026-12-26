"""Whether a start that is under way is still wanted: whoever asked for it may have lost the right to it since. A start
waits for its folder's turn, for a list, for a server; right before its CLI is asked it looks here once more.

The question goes along with the start by the task's own context, so nothing between who asks and the launch names it.
"""
from __future__ import annotations

from contextlib import contextmanager                                        # for as long as the start lasts
from contextvars import ContextVar                                           # goes along with a task, and into those it makes
from typing import Callable, Iterator

_STILL: ContextVar[Callable[[], None]] = ContextVar("still_wanted", default=lambda: None)  # a start of anybody else: always


@contextmanager
def wanted_while(still: Callable[[], None]) -> Iterator[None]:
    """A start made inside is wanted while `still` does not raise; it raises with why not, in words."""
    before = _STILL.set(still)
    try:
        yield
    finally:
        _STILL.reset(before)


def still_wanted() -> None:
    """Asked right before a CLI is given a start, with nothing awaited in between: raises when nobody wants it any more."""
    _STILL.get()()
