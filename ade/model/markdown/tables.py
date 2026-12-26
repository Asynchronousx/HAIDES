"""A table's lines: a head, a rule of dashes under it, rows. Pure.

GitHub's form: cells between `|`, a `\\|` inside a cell for the sign itself. A row with more cells than the head keeps
them in its last one, as written: nothing of the file is dropped. More than `COLUMNS_MOST` columns is no table.
"""
from __future__ import annotations

import re                                                                    # the dashes; where the cells part

from ade.model.markdown.shapes import COLUMNS_MOST, Table, plain             # what is made; the bound

_DASHES = re.compile(r":?-+:?")                                              # one cell of the rule
_PARTS = re.compile(r"\\.|\|")                                               # a sign that parts, or one that does not


def starts(line: str, after: str) -> bool:
    """Whether `line` is a table's head: `after`, the line under it, is a rule with as many cells."""
    return bool(_aligns(line, after))                                        # each column's side


def read(lines: list[str]) -> Table:
    """The table of `lines`: its head, its rule (`starts` said yes), its rows; every cell one plain run."""
    aligns = _aligns(lines[0], lines[1])                                     # one a column
    rows = [_row(line, len(aligns)) for line in lines[2:]]                   # as wide as the head
    return Table(aligns=aligns, head=[[plain(cell)] for cell in _cells(lines[0])], rows=rows)


def width(line: str) -> int:
    """How many cells a line has."""
    return len(_cells(line))                                                 # what a row costs


def _aligns(line: str, after: str) -> list[str]:
    """The side each column stands at (`left`, `center`, `right`, `""` when nothing says), or none for no table."""
    if after.strip(" \t|:-") or not {"|", "-"} <= set(after) or "|" not in line:  # nearly always the first
        return []                                                            # words
    marks = _cells(after)                                                    # `:--`, `:-:`, `--:`, `---`
    if len(marks) > COLUMNS_MOST or len(marks) != len(_cells(line)) or not all(map(_DASHES.fullmatch, marks)):
        return []                                                            # no table
    sides = {(True, True): "center", (True, False): "left", (False, True): "right", (False, False): ""}
    return [sides[m.startswith(":"), m.endswith(":")] for m in marks]        # by the colons


def _cells(line: str, most: int = 0) -> list[str]:
    """The line's cells, trimmed: what stands between the signs; the outer two signs hold nothing. With `most`, the
    last of so many cells is all that is left, as written."""
    text, cells, start = line.strip().removeprefix("|"), [], 0               # the cells so far, where the next starts
    for found in _PARTS.finditer(text):                                      # each sign
        if found[0] == "|" and len(cells) + 1 != most:                       # not `\|`, nor past the last cell
            cells.append(text[start:found.start()])                          # up to it
            start = found.end()                                              # after it
    rest = text[start:]                                                      # after the last sign
    if rest or not cells:                                                    # a line may end without a sign
        cells.append(rest if rest.endswith("\\|") else rest.removesuffix("|"))  # or with one that holds nothing
    return [cell.strip().replace("\\|", "|") for cell in cells]              # `\|` is the sign


def _row(line: str, columns: int) -> list:
    """A row's cells as the head has them: short of some, empty ones; with more, they stay in the last one."""
    cells = _cells(line, columns)                                            # nothing is dropped
    return [[plain(cell)] for cell in cells + [""] * (columns - len(cells))]  # one plain run each
