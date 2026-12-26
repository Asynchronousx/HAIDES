"""A shell's last output, kept for a page that shows the shell later (`usecases.shell_slot` sends it): in parts, each
with the grid its terminal had when the program drew it.

A program names places by the grid it has: a row counted from the top, a line so many letters long. The same bytes
drawn on another grid land elsewhere: a shell that had been narrower for a while, left and shown again, had its cursor
rows away from its prompt. So a page writes each part on that part's grid, and takes its own one after the last.

Bounded: the last `SHELL_TAIL_BYTES`, cut at their first line feed, and at most `GRIDS_MAX` grids. The part before those
joins the oldest of them: what it drew has scrolled away long since.
"""
from __future__ import annotations

from ade.model.settings import SHELL_TAIL_BYTES                              # the bytes' bound

Grid = tuple[int, int]                                                       # columns, rows
GRIDS_MAX = 8                                                                # a pane's edge dragged now and then


class Tail:
    """One shell's last output."""

    def __init__(self, cols: int, rows: int):
        """Nothing drawn yet, on the grid its terminal opens with."""
        self._parts: list[tuple[Grid, bytearray]] = [((cols, rows), bytearray())]  # the oldest first

    def sized(self, cols: int, rows: int) -> None:
        """Its terminal has this grid from here on."""
        if not self._parts[-1][1]:                                           # nothing was drawn on the last one
            self._parts.pop()                                                # as if it had never been
        if self._parts and self._parts[-1][0] == (cols, rows):               # the grid it had
            return                                                           # the same part goes on
        self._parts.append(((cols, rows), bytearray()))                      # a new part
        if len(self._parts) > GRIDS_MAX:                                     # one too many
            oldest = self._parts.pop(0)[1]                                   # its bytes
            self._parts[0][1][:0] = oldest                                   # before the next one's, on that one's grid

    def add(self, data: bytes) -> None:
        """What the program drew: kept, the oldest bytes beyond the bound given up, and the line that is cut with them."""
        self._parts[-1][1].extend(data)                                      # the last part's
        over = sum(len(drawn) for _grid, drawn in self._parts) - SHELL_TAIL_BYTES  # too many
        if over <= 0:                                                        # within the bound
            return                                                           # nothing goes
        while len(self._parts) > 1 and over >= len(self._parts[0][1]):       # a part that goes whole
            over -= len(self._parts.pop(0)[1])                               # with its grid
        oldest = self._parts[0][1]                                           # what is cut
        del oldest[:over]                                                    # the bytes beyond
        cut = oldest.find(b"\n")                                             # a whole line first
        if cut >= 0:                                                         # one was found
            del oldest[:cut + 1]                                             # the cut line goes too

    def parts(self) -> list[tuple[Grid, bytes]]:
        """Every grid something was drawn on, with what was, in order."""
        return [(grid, bytes(drawn)) for grid, drawn in self._parts if drawn]  # an empty one says nothing
