"""A CSV or a TSV file as a table: its first row the head, 2,000 more, each with the line it starts on. Pure.

What stands between the cells is the tab in a `.tsv`, else the one of `,` `;` tab and `|` that the first line holds most
of. A column is a column of numbers when each of its cells is one or empty. A cell is text and nothing else: a formula
(`=…`) is shown as it is written.
"""
from __future__ import annotations

import csv                                                                   # the quotes, the line's ends in a cell
import re                                                                    # what a number looks like

from ade.model.views.shape import Made, NotFormatted, Source                 # what is given and made

ROWS_MOST = 2_000                                                            # under the head
COLUMNS_MOST = 200                                                           # of a row
CELL_MOST = 500                                                              # characters of a cell
WIDE_MOST, WIDE_LEAST = 40, 3                                                # characters a column is wide
_BETWEEN = ",;\t|"                                                           # what may stand between two cells
_LINE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+")                        # with its end, of any system
_NUMBER = re.compile(r"[-+(]?[$€£]?\s?\d[\d.,'\u00a0\u202f ]*(?:[eE][-+]?\d+)?\s?[%€)]?")  # `-1,234.5`, `12 %`, `(3)`


def _between(source: Source) -> str:
    """What stands between two cells of this file."""
    if source.path.lower().endswith(".tsv"):                                 # said by its name
        return "\t"                                                          # whatever the cells hold
    first = re.sub(r'"[^"]*"', "", next((line for line in source.text[:10_000].splitlines() if line.strip()), ""))
    return max(_BETWEEN, key=first.count)                                    # none at all: the comma, one column


def _cell(text: str) -> str:
    """A cell as it is drawn: one line of it, at most `CELL_MOST` characters."""
    line = " ".join(text[:CELL_MOST + 1].split("\n")).strip()                # a line's end in a cell is a space
    return line if len(text) <= CELL_MOST else f"{line[:CELL_MOST]}…"        # the text view has it whole


def _read(source: Source) -> "tuple[list[tuple[int, list[str]]], int, int]":
    """The rows that are drawn, each with its line; how many more there are; how many cells the longest one has."""
    text = source.text.removeprefix("\ufeff")                                # an editor's mark
    reader = csv.reader(_LINE.findall(text), delimiter=_between(source))  # the quotes read by the library
    rows, more, wide, line = [], 0, 0, 1                                     # so far
    for cells in reader:                                                     # each row, over the lines it takes
        if cells and len(rows) <= ROWS_MOST:                                 # the head and those under it
            rows.append((line, [_cell(cell) for cell in cells[:COLUMNS_MOST]]))  # what is drawn of it
            wide = max(wide, len(cells))                                     # the longest
        elif cells:                                                          # past them
            more += 1                                                        # counted alone
        line = reader.line_num + 1                                           # where the next one starts
    return rows, more, wide                                                  # an empty line is no row


def make(source: Source) -> Made:
    """`data`: `head`, the first row's cells; `rows`, `[line, cells]` each; `right`, whether a column holds numbers;
    `wide`, how many characters each column takes; `rest` and `wider`, how many rows and columns are left out."""
    try:
        rows, more, wide = _read(source)                                     # by the library
    except csv.Error as error:                                               # a cell of 131,072 characters, a stray line's end
        raise NotFormatted(f"it cannot be read as a table ({error})") from None  # its text is shown
    if not rows:                                                             # empty, or empty lines
        raise NotFormatted("it holds no row")                                # nothing to draw
    across = range(max(len(cells) for _line, cells in rows))                 # the columns that are drawn
    column = [[cells[i] for _line, cells in rows if i < len(cells)] for i in across]  # each with its cells, the head first
    first = 1 if len(rows) > 1 else 0                                        # under the head, or the one row there is
    under = [[cell for cell in cells[first:] if cell] for cells in column]   # what decides its side
    data = {"head": rows[0][1], "head_line": rows[0][0], "rows": [[line, cells] for line, cells in rows[1:]],
            "right": [bool(cells) and all(map(_NUMBER.fullmatch, cells)) for cells in under],  # all of them numbers
            "wide": [min(WIDE_MOST, max(WIDE_LEAST, *map(len, cells))) for cells in column],  # by the longest cell
            "rest": more, "wider": max(0, wide - COLUMNS_MOST)}              # said under the table
    return Made(data=data, lines=source.text.count("\n") + 1)                # the place is kept by the rows' lines
