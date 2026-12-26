"""The lines that the data of a path draws (`model/path_lines`), as a browser draws them. Would catch: a command that
goes on from another place than the pen's, numbers written without a space between them read as others, an arc on the
wrong side, a broken text that draws more than a browser would, a number that ends in an error.
"""
from math import hypot, sqrt                                                 # how far a point is

import pytest                                                                # one case a text

from ade.model.cli_sign import PATH                                          # what a file may hold
from ade.model.path_lines import PARTS, lines_of                             # under test


def near(points, wanted) -> bool:
    """Whether these are those points, but for the rounding of numbers."""
    return len(points) == len(wanted) and all(hypot(a - x, b - y) < 1e-9 for (a, b), (x, y) in zip(points, wanted))


@pytest.mark.parametrize("path, lines", [
    ("M2 3 5 7l1-1h2v-3H1V9z", [[(2, 3), (5, 7), (6, 6), (8, 6), (8, 3), (1, 3), (1, 9), (2, 3)]]),
    ("M1.5.5-2-3 1e1,2e-1", [[(1.5, 0.5), (-2, -3), (10, 0.2)]]),            # each number ends where the next begins
    ("m1 1M2 2h1 1m1 1h1", [[(2, 2), (3, 2), (4, 2)], [(5, 3), (6, 3)]]),    # a move alone draws nothing
    ("M1 1h2v2zh-1", [[(1, 1), (3, 1), (3, 3), (1, 1)], [(1, 1), (0, 1)]]),  # from where the closed one began
])
def test_straight_lines_go_where_the_data_says(path, lines):
    """Places of their own and counted from the pen, several after one letter, one across or one down alone."""
    assert PATH.fullmatch(path)                                              # a file may hold it
    got = lines_of(path)
    assert len(got) == len(lines) and all(near(*pair) for pair in zip(got, lines)), got


@pytest.mark.parametrize("path, middle, end", [
    ("M0 0C0 4 4 4 4 0", (2, 3), (4, 0)), ("M0 0Q2 4 4 0", (2, 2), (4, 0)),
    ("M9 9M0 0C0 2 2 2 2 0S4-2 4 0", (3, -1.5), (4, 0)),                     # it bends on as the one before did
    ("M0 0Q1 2 2 0T4 0", (3, -1), (4, 0)), ("M0 0h1S3 2 5 0", (2.25, 0.75), (5, 0)),  # after a line: from the pen
])
def test_a_curve_is_cut_into_parts(path, middle, end):
    """The middle of the last one, worked out by hand, and its end."""
    points = lines_of(path)[-1]
    assert near([points[-1 - PARTS // 2], points[-1]], [middle, end]), points


@pytest.mark.parametrize("flags, centre", [("0 1", (0, 2)), ("0 0", (2, 0)), ("1 1", (2, 0)), ("1 0", (0, 2))])
def test_an_arc_goes_round_the_right_way(flags, centre):
    """The four arcs of one circle through two places: a quarter of it or the rest, one way round or the other."""
    points = lines_of(f"M0 0A2 2 0 {flags} 2 2")[0]
    long = sum(hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))
    assert all(abs(hypot(x - centre[0], y - centre[1]) - 2) < 1e-9 for x, y in points)
    assert points[-1] == (2, 2) and abs(long - (9.42 if flags[0] == "1" else 3.14)) < 0.02


def test_an_arc_too_small_grows_and_a_turned_one_is_turned():
    """Half a circle where its ends are farther apart than its radii reach; an ellipse that leans; none is a line."""
    assert near([lines_of("M0 0A1 1 0 0 1 4 0")[0][12]], [(2, -2)])          # over both ends, twice as large
    side = sqrt(0.5)
    for x, y in lines_of("M0 0A4 1 45 1 1 .1 0")[0]:                         # its own axes, at 45 degrees, through 0
        assert abs(x) < 8.1 and abs(y) < 8.1
    long = lines_of("M0 0A4 1 45 1 1 .1 0")[0]
    assert max(abs(x + y) for x, y in long) * side > 7.5 > 2.5 > max(abs(x - y) for x, y in long) * side
    assert lines_of("M0 0A0 2 0 0 1 4 0") == lines_of("M0 0L4 0")
    assert lines_of("M0 0a2 2 0 012 2") == lines_of("M0 0a2 2 0 0 1 2 2")    # flags with nothing between them


@pytest.mark.parametrize("path, lines", [
    ("M3 4L5", []), ("M3 4h2L5", [[(3, 4), (5, 4)]]), ("M3 4h2 1e999h1", [[(3, 4), (5, 4)]]),
    ("M1 1h2z3h9", [[(1, 1), (3, 1), (1, 1)]]), ("M", []), ("M3 4h2a1 1 0 2 1 3 3", [[(3, 4), (5, 4)]]),
])
def test_a_text_that_stops_being_a_path_draws_what_it_drew_until_there(path, lines):
    """A number too few, one that is none, one where none stands, a flag that is no flag."""
    # Catches: an error in the app for a slip in a file; a number no computer holds, that every place after it became.
    assert PATH.fullmatch(path) and lines_of(path) == lines
