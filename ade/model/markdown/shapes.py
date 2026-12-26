"""What a parsed Markdown file is made of, as plain values that travel to the page as JSON, and the bounds of a parse.
Pure.
"""
from __future__ import annotations

from typing import TypedDict                                                 # plain values: they travel as JSON

PIECES_MOST = 4_000                                                          # blocks, items and cells of one file
RUNS_MOST = 20_000                                                           # stretches of text of one file
DEPTH_MOST = 12                                                              # quotes and lists inside each other
INLINE_MOST = 20_000                                                         # characters of one text read for marks
COLUMNS_MOST = 40                                                            # a table's
PICTURES_MOST = 24                                                           # drawn from one file; more are links
ADDRESS_MOST = 2_000                                                         # characters of a link's address

STRONG, EMPHASIS, STRUCK, CODE = "b", "i", "s", "c"                          # a run's looks, one letter each
WEB, FILE, HEADING = "web", "file", "heading"                                # where a link leads


class Link(TypedDict):
    """Where a run leads: `web`, an http or https address; `file`, a path relative to the checkout; `heading`, the
    `anchor` of a heading of this file. `hint` is what the person reads before pressing: the target, never the words."""
    kind: str
    target: str
    hint: str


class Run(TypedDict):
    """A stretch of text of one look: `look` holds the letters of its looks (`b`, `i`, `s`, `c`), `picture` the path of
    a picture of the checkout drawn in its place, the text its words then. A line's end in the text is a break."""
    text: str
    look: str
    link: Link | None
    picture: str | None


class Item(TypedDict):
    """One item of a list; `done` is a task's box, None for an item that is no task."""
    done: bool | None
    blocks: list[Block]


class Table(TypedDict):
    """A table: one alignment a column (`left`, `center`, `right` or `""`), the head's cells, the rows' cells."""
    aligns: list[str]
    head: list[list[Run]]
    rows: list[list[list[Run]]]


class Block(TypedDict, total=False):
    """One block; `kind` says which of the others it has: `heading` (`level`, `runs`, `anchor`), `text` (`runs`), `code`
    (`text`, or once coloured `lines`, and `name`, a file name that says its language), `quote` (`blocks`), `list`
    (`first`, its first number or None without numbers; `loose`, its items stand apart; `items`), `table` (`table`),
    `rule`, `raw` (`text`, as written). One that stands in no other also has `line`, the file's line it starts on,
    from 1."""
    kind: str
    line: int
    level: int
    runs: list[Run]
    anchor: str
    text: str
    lines: list[list[list[str]]]
    name: str
    blocks: list[Block]
    first: int | None
    loose: bool
    items: list[Item]
    table: Table


class Document(TypedDict):
    """A whole file: its blocks; how many lines it has; `cut` when the bound of pieces left some blocks out."""
    blocks: list[Block]
    lines: int
    cut: bool


def plain(text: str) -> Run:
    """`text` as one run with no look: how a block's words stand until they are read, and how they stay past a bound."""
    return Run(text=text, look="", link=None, picture=None)                  # as written
