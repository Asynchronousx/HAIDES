"""A coding CLI's sign in cells (`model/cli_cells`), counted from the line that its file draws. Would catch: a line that
is thicker at one place than at another, two equal sides that come out different, a corner that is cut, a drawing
smaller than the page's own signs beside it, one that leaves its box, a file whose drawing takes long or ends in an
error.
"""
import time                                                                  # how long the longest takes

import pytest                                                                # one case a size, a drawing

from ade.model.cli_cells import PENS, cells_of                               # under test
from ade.model.cli_sign import PATH_MAX                                      # the longest text a file may hold

SIZES = [cells for cells, *_ in PENS]                                        # every size there is
ALIKE = {                                                                    # drawings with two equal sides
    "asterisk": "M7 2v10M11.65 4.4 2.35 9.6M2.35 4.4 11.65 9.6", "arch": "M2.9 11.7V7a4.1 4.1 0 0 1 8.2 0v4.7",
    "braces": "M5.4 2.2 4.3 2.7V6.1L2.2 7 4.3 7.9V11.3L5.4 11.8M8.6 2.2 9.7 2.7V6.1L11.8 7 9.7 7.9V11.3L8.6 11.8",
    "m": "M3 11V3l4 5 4-5v8", "house": "M3 12V6l4-4 4 4v6Z", "cup": "M3 4h8c0 4-2 7-4 7S3 8 3 4Z",
    "ring": "M7 2.2a4.8 4.8 0 1 0 0 9.6a4.8 4.8 0 1 0 0-9.6", "a": "M2.5 12 7 2l4.5 10M4.3 8h5.4",
    "diamond": "M7 2 12 7 7 12 2 7Z", "roof": "M2 8 7 5l5 3v4H2Z", "wave": "M2 9l5-3 5 3",
    "star": "M7 2 8.4 5.6 12 5.8 9.2 8.2 10.2 12 7 9.8 3.8 12 4.8 8.2 2 5.8 5.6 5.6Z",
    "vee": "M7 10 4.8 2.4M7 10 9.2 2.4"}


def drawn(path: str) -> dict[int, list[str]]:
    """What a page makes of it: a size → its rows, `#` for a cell that is inked."""
    sizes = [size.split(",") for size in cells_of(path).split(" ")]
    bits = {len(rows): [f"{int(row, 16):0{len(rows)}b}" for row in rows] for rows in sizes}
    return {size: [row.replace("0", ".").replace("1", "#") for row in rows] for size, rows in bits.items()}


def ink(rows: list[str]) -> list[str]:
    """The drawing without the empty cells around it."""
    held = [row for row in rows if "#" in row]
    left, right = min(row.index("#") for row in held), max(row.rindex("#") for row in held)
    return [row[left:right + 1] for row in held]


def test_there_is_a_drawing_for_each_size_the_finest_first():
    """As the page takes them; and one of nothing where a text draws nothing."""
    assert list(drawn("M2 7h10")) == SIZES == sorted(SIZES, reverse=True)
    assert all(len(row) == size for size, rows in drawn("M2 2l10 10").items() for row in rows)  # none leaves its box
    assert all(row == "." * size for size, rows in drawn("M3 3").items() for row in rows)


def test_a_line_is_as_thick_as_in_the_signs_beside_it():
    """The page's own are 15 to 16 in 100 of their size thick, whatever the size (half of the 47 signs more, half less).
    A sign of 18 cells stands in the row of signs, beside icons of 16: it has their two."""
    pens = {cells: pen for cells, pen, _ in PENS}                            # Catches: thin lines in a larger window
    assert pens.pop(18) == pens[16] == 2 and all(0.12 <= pen / cells <= 0.17 for cells, pen in pens.items()), PENS


@pytest.mark.parametrize("cells, pen, _", PENS)
def test_a_line_is_one_thickness_and_ends_flat(cells, pen, _):
    """Across, down, and on the slope that a grid has steps for: there each row has as many cells as the one before."""
    across, down, slope = (ink(drawn(path)[cells]) for path in ("M2 7h10", "M7 2v10", "M2 2l10 10"))
    assert across == ["#" * len(across[0])] * pen and down == ["#" * pen] * len(down)
    # Catches: a step twice as thick as the next; a sign smaller than the page's own beside it, which fill their box
    # but for one cell where a line has no middle in it.
    assert {row.count("#") for row in slope[pen:-pen]} == {2 * pen - 1}
    assert cells - 1 <= len(across[0]) == len(down) == len(slope) <= cells


@pytest.mark.parametrize("name", ALIKE)
def test_two_equal_sides_stay_equal(name):
    """Every size: the left half is the right one, turned."""
    for size, rows in drawn(ALIKE[name]).items():
        assert [row[::-1] for row in ink(rows)] == ink(rows), (name, size)


@pytest.mark.parametrize("cells, pen, _", PENS)
def test_a_slope_is_hardly_thicker_than_the_straight(cells, pen, _):
    """Two cells on for one up, across and down: each column of the first, each row of the other, is a line thick or
    one cell more, and at the smallest size no more."""
    across, down = drawn("M2 4.5l10 5")[cells], drawn("M4.5 2l5 10")[cells]
    columns = [column.count("#") for column in zip(*ink(across))]            # Catches: six arms that meet in a blot
    assert columns == [row.count("#") for row in ink(down)], cells
    assert set(columns) <= {pen, pen + (cells != min(SIZES))}, columns


def test_a_right_angle_keeps_its_corner_and_a_round_one_has_none():
    """A frame is a frame at every size; a ring's corner cells are empty."""
    for size, rows in drawn("M2 2h10v10H2z").items():
        pen = {cells: pen for cells, pen, _ in PENS}[size]
        frame = ink(rows); wide = len(frame)
        assert frame[:pen] == frame[-pen:] == ["#" * wide] * pen, size       # Catches: a corner taken for a step
        assert set(frame[pen:-pen]) == {"#" * pen + "." * (wide - 2 * pen) + "#" * pen}, size
    assert all(ink(rows)[0][0] == ink(rows)[-1][-1] == "." for rows in drawn(ALIKE["ring"]).values())


def test_the_smallest_size_can_be_read():
    """Six arms with ground between them, and two braces with their points, at 12 cells: as they were drawn by hand."""
    assert drawn(ALIKE["asterisk"])[12] == [
        ".....##.....", ".....##.....", "##...##...##", "####.##.####", "..########..", "....####....",
        "....####....", "..########..", "####.##.####", "##...##...##", ".....##.....", ".....##....."]
    assert drawn(ALIKE["braces"])[12] == [
        "...##..##...", "..###..###..", "..##....##..", "..##....##..", "..##....##..", "####....####",
        "####....####", "..##....##..", "..##....##..", "..##....##..", "..###..###..", "...##..##..."]


def test_in_the_list_the_arms_are_as_firm_as_the_upright():
    """At 16 cells the pen is put down in every cell of a slope: with every second one the arms came apart into dots."""
    assert drawn(ALIKE["asterisk"])[16][3:8] == [
        "##.....##.....##", "####...##...####", ".#####.##.#####.", "...##########...", ".....######....."]


def test_a_small_drawing_is_not_blown_up():
    """A dash of two on the grid of 14 stays short; half the grid is as large as a sign."""
    dash, half, whole = (len(ink(drawn(path)[25])[0]) for path in ("M6 7h2", "M3.5 7h7", "M2 7h10"))
    assert dash < 12 and half == whole == 25


@pytest.mark.parametrize("path", [
    "M0 0" + "l9 9-9-9" * 124, "M0 0" + "l99-99-99 99" * 83, "M0 0" + "t1 1" * 249, "M0 0" + "a1 1 0 1011" * 90,
    "M9e307 0L1 1", "M1e-320 1e-320l1e4-1e4", "M0 0A1e-7 9 0 0 1 9 9", "M0 0A1e4 1e-5 0 1 1 1 1",
    "M9.1 0a1.3 12 7.9 1 0 1e-320 1e-320"])
def test_whatever_a_file_draws_is_drawn_soon(path):
    """The longest texts there can be, and numbers at the end of what a number holds."""
    # Catches: a start of the app that waits for one file, or ends with it.
    assert len(path) <= PATH_MAX
    begun = time.process_time()
    assert list(drawn(path)) == SIZES and time.process_time() - begun < 2
