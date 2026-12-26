"""What a view of a file is given and what it gives. Pure.

A maker sees the file's text and its path in the checkout, nothing more: no session, no disk, no network, no setting. It
answers plain values (they travel as JSON) or says why this file cannot be shown that way. What it answers is data, never
the page's own HTML: the page draws it with elements and text, or in a frame where nothing runs and nothing loads.
"""
from __future__ import annotations

from typing import Callable, Mapping, NamedTuple                             # what is given, what is made


class Source(NamedTuple):
    """The file: its text, whole, and its path, relative to the checkout, every link followed."""
    text: str
    path: str


class Made(NamedTuple):
    """The pieces. `blocks`, of `model.markdown.Block`, are those the page's Markdown drawer takes, and their code comes
    back coloured; `data` is anything else a drawer of its own takes. `lines`: how many the file has, when the pieces say
    on which line they start (the place is then kept from one view to the other). `more`: the file holds more than is
    drawn."""
    blocks: list = []                                                        # never changed in place when left out
    data: Mapping[str, object] | None = None
    lines: int = 0
    more: bool = False


class NotFormatted(ValueError):
    """The file cannot be shown formatted, and why, in words that follow «shown as text: »."""


Maker = Callable[[Source], Made]                                             # it raises `NotFormatted`, nothing else
