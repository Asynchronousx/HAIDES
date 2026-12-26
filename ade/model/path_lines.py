"""The lines that the data of an SVG path draws, as points: what a browser makes of it, worked out without one. Pure.

Every command is read, with places of its own or counted from the last one, and numbers in every way that a drawing
program writes them (`a4.1 4.1 0 01 8.2.1`). Where the data stops being a path the drawing ends, as in a browser: a
file can draw an ugly sign, and never more than that.
"""
from __future__ import annotations

import re                                                                    # what follows each letter
from cmath import exp, phase                                                 # a turn; the direction of a place
from math import ceil, hypot, pi, radians, sqrt                              # an arc

Point = tuple[float, float]                                                  # across, down
PARTS = 16                                                                   # the pieces a curve is cut into
TURN = pi / 24                                                               # an arc: a piece for so much of the round
FAR, FLAT = 1e4, 1e-6                                                        # more than any drawing has; as good as 0

_LETTERS = "MmZzLlHhVvCcSsQqTtAa"                                            # every command there is
_COMMAND = re.compile(rf"([{_LETTERS}])([^{_LETTERS}]*)")                    # one, and what follows it
_N, _FLAG = r"[\s,]*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)", r"[\s,]*([01])"  # a number; one digit and no more
_TAKES = {letter: re.compile(form) for letter, form in {                     # the numbers of each, once
    "M": _N * 2, "L": _N * 2, "H": _N, "V": _N, "C": _N * 6, "S": _N * 4, "Q": _N * 4, "T": _N * 2,
    "A": _N * 3 + _FLAG * 2 + _N * 2}.items()}
_GOES_ON = {"S": ("C", "S"), "T": ("Q", "T")}                                # after which of them it bends on


def lines_of(path: str) -> list[list[Point]]:
    """Each line that `path` draws without lifting the pen, by its points: the two ends of a straight piece, more of
    them on a curve. A move that nothing follows draws nothing."""
    lines: list[list[Point]] = []                                            # in the order drawn
    before, bend = "Z", (0.0, 0.0)                                           # the last command; where its curve bent
    for letter, rest in _COMMAND.findall(path):                              # each command, in the order written
        what, sets, whole = letter.upper(), *_sets(letter.upper(), rest)     # its numbers, as often as they are there
        for numbers in sets:                                                 # each of them is the command once more
            at = lines[-1][-1] if lines else (0.0, 0.0)                      # where the pen is
            places = _places(what, numbers, at, letter.islower())            # where it goes, the end last
            if what == "M" or before == "Z":                                 # lifted, or behind a line that was closed
                lines.append([places[-1] if what == "M" else at])            # a line of its own begins there
            if what == "A":                                                  # a part of an ellipse
                lines[-1] += _arc(at, numbers, places[-1])                   # its points
            elif what != "M":                                                # a straight piece, or a curve
                through = [at, *_bent(what, places, at, bend if before in _GOES_ON.get(what, ()) else at)]
                lines[-1] += _curve(through)                                 # its points
                bend = through[-2]                                           # for the next one, if it goes on
            before, what = what, "L" if what == "M" else what                # after a move, more places are lines
        if what == "Z" and lines:                                            # back to where the line began
            lines[-1].append(lines[-1][0])                                   # by a straight piece
            before = "Z"                                                     # what comes next is a line of its own
        if not whole:                                                        # no path from here on
            break                                                            # what is drawn stays, as in a browser
    return [line for line in lines if len(line) > 1]                         # a place alone is no line


def _sets(what: str, rest: str) -> tuple[list[list[float]], bool]:
    """The numbers after a command, a full set at a time, and whether that is all there is."""
    if what == "Z":                                                          # takes none
        return [], not rest.strip(" ,")                                      # whatever stands behind it is no path
    sets, at = [], 0                                                         # none yet; from the letter on
    while (found := _TAKES[what].match(rest, at)) is not None:               # one right after the other
        numbers = [float(one) for one in found.groups()]                     # an arc's two flags as well: 0 or 1
        if max(map(abs, numbers)) > FAR:                                     # `1e999`: no path from here on
            break                                                            # the sets before it are drawn
        sets.append(numbers)                                                 # one that a drawing can have
        at = found.end()                                                     # the next begins behind it
    return sets, bool(sets) and not rest[at:].strip(" ,")                    # at least one, and nothing left over


def _places(what: str, numbers: list[float], at: Point, beside: bool) -> list[Point]:
    """Where a command goes: the places it names, on the grid. `beside`: they are counted from where the pen is."""
    across, down = at if beside else (0.0, 0.0)                              # what they are added to
    if what in "HV":                                                         # one number: the other stays
        return [(across + numbers[0], at[1]) if what == "H" else (at[0], down + numbers[0])]
    pairs = numbers[5:] if what == "A" else numbers                          # an arc's first five are no place
    return [(across + x, down + y) for x, y in zip(pairs[::2], pairs[1::2])]  # two numbers a place


def _bent(what: str, places: list[Point], at: Point, bend: Point) -> list[Point]:
    """A command's places, with the first bend of one that names none: that of the curve before it, on the other side
    of the pen."""
    return [(2 * at[0] - bend[0], 2 * at[1] - bend[1]), *places] if what in _GOES_ON else places


def _curve(through: list[Point]) -> list[Point]:
    """The points of a curve after its first, by the places it begins at, bends towards and ends at: one when it is
    straight."""
    points = []                                                              # none yet
    for n in range(1, PARTS + 1) if len(through) > 2 else (PARTS,):          # each a part further
        left, far = through, n / PARTS                                       # all its places; how much of the way
        while len(left) > 1:                                                 # between each two, until one is left
            left = [(a[0] + (b[0] - a[0]) * far, a[1] + (b[1] - a[1]) * far) for a, b in zip(left, left[1:])]
        points += left                                                       # which lies on the curve
    return points                                                            # its end is the last


def _arc(at: Point, numbers: list[float], end: Point) -> list[Point]:
    """The points of an arc after its first: a part of an ellipse of two radii, turned, that has both ends on it; one
    too small for that is as large as it takes. A place is a complex number here: a turn is one multiplication."""
    wide, high, turned = abs(numbers[0]), abs(numbers[1]), exp(1j * radians(numbers[2]))
    if min(wide, high, hypot(end[0] - at[0], end[1] - at[1])) < FLAT:        # no arc: as a straight piece
        return [end]                                                         # to its end
    def round_one(place: Point) -> complex:
        """The place as it lies on a circle of 1: turned back, and drawn together."""
        lies = complex(*place) / turned                                      # as if the ellipse stood upright
        return complex(lies.real / wide, lies.imag / high)                   # and were a circle
    first, last = round_one(at), round_one(end)                              # both ends there
    half = (last - first) / 2                                                # from one to the middle between them
    grown = max(1.0, abs(half))                                              # too small: this many times as large
    side = 1 if bool(numbers[3]) != bool(numbers[4]) else -1                 # which of the two circles through both
    middle = (first + last) / 2 + side * 1j * half / abs(half) * sqrt(max(0.0, grown ** 2 - abs(half) ** 2))
    begins, goes = phase(first - middle), phase((last - middle) / (first - middle))  # the way round, the shorter one
    if goes * (1 if numbers[4] else -1) < 0:                                 # it is to go the other way
        goes += 2 * pi if numbers[4] else -2 * pi                            # the rest of the circle
    parts = ceil(abs(goes) / TURN)                                           # more of them on a longer way
    round_ones = [middle + grown * exp(1j * (begins + goes * n / parts)) for n in range(1, parts)]  # the end is known
    lie = [complex(one.real * wide, one.imag * high) * turned for one in round_ones]  # as the ellipse lies
    return [*((one.real, one.imag) for one in lie), end]                     # places again, the end as it was given
