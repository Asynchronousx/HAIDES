"""Whether a program has drawn its whole screen (`model/terminal/whole_screen`). Would catch: a size given back while a
busy program has drawn nothing yet, for a sign that turned meanwhile; one kept back after the screen was drawn; a
sequence that arrives in two pieces and is not seen.
"""
import json                                                                  # what real programs wrote
from pathlib import Path                                                     # where that is

import pytest                                                                # the tables

from ade.model.terminal.whole_screen import WholeScreen                      # under test

REAL = json.loads((Path(__file__).parents[2] / "fixtures" / "whole-screens.json").read_text())["screens"]
COLS, ROWS = 20, 5                                                           # a small screen


def whole(text: str, cols: int = COLS, rows: int = ROWS) -> bool:
    """Whether a screen of that size is drawn once this is written, in one piece and byte by byte."""
    screen, data = WholeScreen(cols, rows), text.encode()
    slowly = [screen.read(data[at:at + 1]) for at in range(len(data))]       # every cut there can be
    at_once = WholeScreen(cols, rows).read(data)
    assert not slowly or slowly[-1] == at_once, "the pieces it came in changed the answer"
    return at_once


def rows(line: str, numbers=range(1, ROWS + 1)) -> str:
    """The same text at the start of each of these rows."""
    return "".join(f"\x1b[{row};1H{line}" for row in numbers)


@pytest.mark.parametrize("real", REAL, ids=lambda one: one["program"])
def test_what_real_programs_write(real):
    """Each one's whole drawing is one; a key's echo is none, and neither is its first half where it wipes nothing."""
    size = real["cols"], real["rows"]
    assert whole(real["drawn"], *size) and not whole(real["small"], *size)
    if real["program"].startswith("OpenCode"):                               # it writes every cell, and wipes nothing
        assert "\x1b[2J" not in real["drawn"] and not whole(real["drawn"][:len(real["drawn"]) // 2], *size)
        assert not whole(real["drawn"][:-600], *size)                        # its last rows are still to come


@pytest.mark.parametrize("text", [
    "\x1b[2J",                                                               # a wipe, wherever the cursor is
    "\x1b[H\x1b[J", "\x1b[1;1H\x1b[0J",                                      # the same, from the first cell on
    "\x1bc",                                                                 # a new terminal
    rows("x" * COLS),                                                        # every cell
    rows("x" * (COLS - 1)),                                                  # all but the last column
    rows("\u6f22" * (COLS // 2)),                                            # wide signs, two cells each
    rows("ab\x1b[K"), rows("\x1b[2K"),                                       # a text and the rest of the row emptied
    "\x1b[H" + "\r\n".join(["x" * COLS] * ROWS),                             # row after row, by line ends
    rows("\x1b[38;5;1m" + "x" * 9 + "\x1b[m\x1b[1C" + "x" * 10),             # colours between, one cell passed over
    rows("x" * COLS, (5, 3, 1)) + "\x1b]0;a title\x07" + rows("x" * COLS, (2, 4)),  # in any order, a title between
])
def test_a_whole_screen(text):
    """Wiped, or every row written over."""
    assert whole(text)


@pytest.mark.parametrize("text", [
    "",
    "\x1b[2;3H|" * 500,                                                      # a sign that turns, however often
    "\x1b[?25h\x1b[?25l" * 100, "\x1b]2;a title\x07" * 100,                  # a cursor that blinks; a title
    "\x1b[5;1H\x1b[2K" + "status".ljust(COLS),                               # one line of status
    rows("x" * COLS, range(1, ROWS)),                                        # all rows but one
    rows("x" * COLS, range(1, ROWS // 2 + 2)),                               # half a frame
    rows("x" * (COLS // 2)),                                                 # a piece of every row
    "x" * COLS * ROWS,                                                       # nobody knows where
    "\x1b[H" + "x\r\n" * 50,                                                 # lines that are printed
    "\x1b[3;1H\x1b[J", "\x1b[3J", "\x1b[1;1H\x1b[1J",                        # from here on; the lines above; up to here
    "\x1b[?2J",                                                              # another sequence
    rows("x" * COLS, range(1, ROWS)) + "\x1b[S" + rows("x" * COLS, (5,)),    # the rows moved meanwhile
    rows("x" * COLS, range(1, ROWS)) + "\x1b[?1049h" + rows("x" * COLS, (5,)),  # on another screen
    rows("x" * COLS, range(1, ROWS)) + "\x1b]2;" + "x" * 300 + "\x07",       # a long one is no text
])
def test_no_whole_screen(text):
    """Everything else, however often it comes."""
    assert not whole(text)


def test_an_answer_stays():
    """Once drawn it is drawn: what comes then is not even looked at."""
    screen = WholeScreen(COLS, ROWS)
    assert screen.read(b"\x1b[2J") and screen.read(b"\x1b[") and screen.read(b"x") and screen.whole


@pytest.mark.parametrize("text, begun", [
    ("", False),
    ("\x1b[?2004h\x1b[>4;1m\x1b[>7u\x1b[?u\x1b[c\x1b[6n\x1b]10;?\x1b\\\x1b]2;a\x07", False),  # its questions, its keys
    ("\x1b[?2026h\x1b[?25l\x1b[?1049h\x1b[1;1H\x1b[J\x1b[2J\x1bc", False),   # a screen of its own, wiped: empty
    ("\x1b[m\x1b[0m\x1b[1;55H\x1b[K\r\n", False),                           # no colour; a row emptied; its end
    ("\x1b[2J\x1b[3;1Hx", True), ("x", True),                                # a text, wherever it stands
    ("\x1b[48;2;8;8;8m\x1b[2J", True), ("\x1b[7m", True),                   # a ground of its own: a page lacks it
])
def test_whether_it_has_begun_to_draw(text, begun):
    """Something is on its screen that a page which was cleared does not have; in one piece and byte by byte."""
    # Catches: a program told an odd size while it loads; one that has painted its ground and is not asked again.
    screen, slowly = WholeScreen(COLS, ROWS), WholeScreen(COLS, ROWS)
    screen.read(text.encode())
    for at in range(len(text.encode())):                                     # every cut there can be
        slowly.read(text.encode()[at:at + 1])
    assert screen.begun == slowly.begun == begun


@pytest.mark.parametrize("text, on", [
    ("\x1b[?2004h\x1b[>7u\x1b[c\x1b]10;?\x1b\\\x1b]2;a title\x07", 0),        # its questions, its keys, a title
    ("\x1b[?2026h\x1b[?25l\x1b[48;2;8;8;8m" + rows(" " * COLS) + "\x1b[0m\x1b[?2026l", 0),  # a ground and blanks
    ("\x1b[7m\x1b[2J" + rows("\u00a0" * COLS), 0),                          # blanks of another kind
    (rows(" " * COLS) + "\x1b[3;4H\u2503", 1), ("\x1b[2;2H\x1b[1mask", 1),   # one sign on it; words
    ("\x1b[1;4Hone\x1b[1;33H+\x1b[1;1Htwo", 1), ("\r| wait" * 9, 1),        # a row of tabs; one line, again and again
    ("a\r\nb", 2), ("a\r\nb\r\n\r\nc", 3), ("a\x1b[1B\rb\x1b[1A\ra", 2),    # lines, where nobody knows which rows
    ("one\r\ntwo\r\n" + "\x1b[2A" * 1 + "one\r\ntwo\r\n", 2),              # the same two, drawn once more
    (f"\x1b[{ROWS};1Ha\r\nb\r\nc", 3),                                     # at the bottom, where the screen moves up
    (rows("x"), 3),                                                         # no further than it takes
    ("a\r\nb\x1b[2Jc", 1), ("a\r\nb\x1b[?1049h\x1b[1;1Hc", 1), ("a\r\nb\x1bc", 0),  # wiped; another screen
])
def test_on_how_many_rows_there_is_something_to_read(text, on):
    """Signs that are no blanks, row by row; in one piece and byte by byte."""
    # Catches: words handed to OpenCode while its first picture is empty, or has its row of tabs alone and no input yet:
    # it throws them away (2.6.7, 6 times of 8 and once in ten).
    screen, slowly = WholeScreen(COLS, ROWS), WholeScreen(COLS, ROWS)
    screen.read(text.encode())
    for at in range(len(text.encode())):                                     # every cut there can be
        slowly.read(text.encode()[at:at + 1])
    assert screen.texts == slowly.texts == on


def test_a_string_without_an_end_is_not_kept_for_ever():
    """At most a bound of it waits for its end."""
    screen = WholeScreen(COLS, ROWS)
    screen.read(b"\x1b]0;")
    for _ in range(100):
        screen.read(b"x" * 4096)
    assert len(screen._held) <= 2 * 8192 and screen.read(b"\x07\x1b[2J")
