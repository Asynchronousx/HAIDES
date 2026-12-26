"""A coding CLI's sign in cells, counted from the one line that its file draws (`sign`, on a grid of 14 by 14). Pure.

Every sign of the page is made of cells, a drawing for each size (`js/cells`, `js/signs`). A file gives a line and
says nothing of cells, so they are counted here: for each size a square pen, as thick as the lines of the page's own
signs, goes along the line from cell to cell. Nothing is ever half a cell, a line is as thick at its end as at its
beginning, and a drawing with two equal sides keeps them equal. It fills its box as the page's own do: its longer side
is the box's.
"""
from __future__ import annotations

from collections.abc import Callable                                         # which cells may go, and in what order
from functools import lru_cache                                              # each sign counted once
from math import ceil, copysign, hypot                                       # to a whole cell; how far one is

from ade.model.path_lines import Point, lines_of                             # what the data of a path draws

# A size's cells; how many of them a line is thick, as in the page's own signs that stand beside one of that size; and
# whether the pen leaves out every second cell of a slope, where several that meet would else be a blot. Finest first.
PENS = ((25, 3, True), (24, 3, True), (21, 3, True), (19, 3, True), (18, 2, False), (16, 2, False), (15, 2, False),
        (12, 2, True))
LEAST = 7.0                                                                  # half the grid: less is not blown up
CLOSE = 0.25                                                                 # of a cell: from one look to the next
EVEN = 1e-6                                                                  # what a number may be off by rounding
CORNER = -1.0                                                                # nearer than any: a cell that stays

Cell = tuple[int, int]                                                       # across, down
Passed = tuple[Cell, float, int]                                             # one that a line goes through (`_through`)


@lru_cache(maxsize=64)
def cells_of(path: str) -> str:
    """The sign of `path` as a page reads one (`js/cli_sign`): a drawing for each size, a space between two; each its
    rows from the top, a comma between two; a row is one number in base 16, a bit a cell, the last cell's the lowest."""
    lines = lines_of(path)                                                   # once for all sizes
    return " ".join(",".join(f"{row:x}" for row in _drawn(lines, *size)) for size in PENS)


def _drawn(lines: list[list[Point]], cells: int, pen: int, leaves: bool) -> list[int]:
    """One size, by its rows: every line of the drawing, its middle in the middle of the box."""
    ways = [[at[of] for line in lines for at in line] or [0.0] for of in (0, 1)]  # all it goes through, each way
    middle = [(min(way) + max(way)) / 2 for way in ways]                     # of the drawing
    room = (cells - pen) // 2 * 2                                            # for the pen; even: its middle is a cell
    by = room / max(LEAST, *(max(way) - min(way) for way in ways))           # cells in one unit of the grid
    rows = [0] * cells                                                       # none of them inked
    for line in lines:                                                       # over each other where they cross
        places = [((x - middle[0]) * by, (y - middle[1]) * by) for x, y in line]  # in cells, from the middle
        for x, y in _put(_through(places, leaves)):                          # each cell the pen comes to
            for down in range(pen):                                          # the pen put down
                rows[y + room // 2 + down] |= (1 << pen) - 1 << cells - pen - room // 2 - x
    return rows                                                              # the top one first


def _through(places: list[Point], leaves: bool) -> list[Passed]:
    """The cells that a line goes through, in its order; where a line is closed, its first one is its last too. Each
    with how near the line comes to its middle: one that it turns in at a right angle, or sharper, counts as the
    nearest, a corner of the drawing stays. And with how far inside its straight piece it is, from the nearer end: 0
    at an end, and for every one where the pen leaves out none."""
    way: list[Passed] = []                                                   # none yet
    closed = hypot(places[0][0] - places[-1][0], places[0][1] - places[-1][1]) < CLOSE  # it has no end
    for (x, y), (to_x, to_y), after in zip(places, places[1:], [*places[2:], places[1] if closed else None]):
        steps = max(1, ceil(max(abs(to_x - x), abs(to_y - y)) / CLOSE - EVEN))  # looks at it, as far from each other
        for n in range(steps + 1):                                           # from its beginning to its end
            at = x + (to_x - x) * n / steps, y + (to_y - y) * n / steps      # so far on
            cell = _whole(at[0]), _whole(at[1])                              # the one it is in
            off = hypot(at[0] - cell[0], at[1] - cell[1])                    # from the middle of it
            inside = min(n, steps - n) if leaves else 0                      # looks from its nearer end
            if way and way[-1][0] == cell:                                   # still in it
                way[-1] = cell, min(off, way[-1][1]), min(inside, way[-1][2])  # the least of both
            else:                                                            # the next one
                way.append((cell, off, inside))                              # as it is entered
        if after and (to_x - x) * (after[0] - to_x) + (to_y - y) * (after[1] - to_y) < EVEN:  # no farther that way
            way[-1] = way[-1][0], CORNER, 0                                  # the cell it turns in
    if closed and len(way) > 1:                                              # the last cell is the first again
        way[0] = way.pop()                                                   # with what is known of both
    return way                                                               # a cell twice where it crosses itself


def _whole(off: float) -> int:
    """The cell of a place, from the middle: the nearest; of two as near the inner one, so that both sides are alike."""
    return int(copysign(ceil(abs(off) - 0.5 - EVEN), off))


def _put(way: list[Passed]) -> list[Cell]:
    """Where the pen is put down, so that a line is as thick on a slope as on the straight: not in the cells at the
    inside of its steps, of two of them the one farther from the line first; then, where some are left out, not in
    every second cell of a slope, from its ends on."""
    steps = _without(way, _step, lambda one: -round(one[1], 3))              # one cell a step
    return [one[0] for one in _without(steps, _slope, lambda one: one[2])]   # and of a slope every second one


def _without(way: list[Passed], goes: Callable[..., bool], order: Callable[[Passed], float]) -> list[Passed]:
    """The way without its cells that may go between the two beside them, in that order, and never two together: of two
    alike the one nearer to the middle of the drawing goes, so that both sides are alike. The last is beside the
    first, as in a closed line; the two ends of another are too far from each other to go."""
    many = len(way)                                                          # behind the last comes the first
    may = [n for n in range(many) if goes(way[n - 1], way[n], way[(n + 1) % many])]  # by their place on the way
    gone: set[int] = set()                                                   # none yet
    for n in sorted(may, key=lambda n: (order(way[n]), hypot(*way[n][0]), abs(way[n][0][0]))):  # one by one
        if not {(n - 1) % many, (n + 1) % many} & gone:                      # else it is what holds the line together
            gone.add(n)                                                      # the pen is not put down there
    return [one for n, one in enumerate(way) if n not in gone]               # in the order of the line


def _step(before: Passed, at: Passed, after: Passed) -> bool:
    """Whether a cell is the inside of a step: without it the two beside it touch at a corner, and it is none itself."""
    beside = (at[0][0] == before[0][0]) + (at[0][1] == before[0][1]) == 1    # one side in common with them
    return at[1] != CORNER and beside and _apart(before, after) == [1, 1]


def _slope(before: Passed, at: Passed, after: Passed) -> bool:
    """Whether a cell of a slope is one more than it takes: without it the pen still touches where it was."""
    return at[2] > 0 and _apart(before, after) == [1, 2]                     # two on for one up


def _apart(one: Passed, other: Passed) -> list[int]:
    """How far two cells are from each other, across and down: the less of both first."""
    return sorted(abs(a - b) for a, b in zip(one[0], other[0]))
