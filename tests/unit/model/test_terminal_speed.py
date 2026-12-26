"""How fast a terminal's bytes are read (`model/terminal/stream`): at least 20 MB a second, whole and in the pieces a
terminal gives. Would catch: a search that looks at a byte again and again, an object built for every colour.

Marked `timing`, run alone: `.venv/bin/python -m pytest -q -m timing tests/unit/model/test_terminal_speed.py -s`. The
screen is made up, since no real one may stand in the repository, and a test of the fast suite holds it to be no easier
than the ones measured: 64 recordings of three CLIs hold 85 ESC in 1000 bytes, of which 9 are given to a reader.
"""
import time                                                                  # the clock of the measure

import pytest                                                                # the `timing` marker

from ade.model.terminal.stream import read                                   # under test

FLOOR = 20.0                                                                 # MB a second, at least
WORDS = "made up words that a program could draw in its own colours".split()  # what stands on the screen


def screen() -> bytes:
    """One whole screen, drawn as a full-screen program draws it: 40 rows of two halves, each word in its colour, the
    cursor hidden while a half is drawn, and the whole inside a frame."""
    halves = []                                                              # in the order they are drawn
    for row in range(1, 41):                                                 # every row is drawn again
        for column, words in ((1, WORDS[:5]), (61, WORDS[5:])):              # its left half, then its right one
            drawn = "".join(f"\x1b[38;5;{row + n}m{word}\x1b[39m\x1b[1C" for n, word in enumerate(words))
            halves.append(f"\x1b[?25l\x1b[{row};{column}H\x1b[2m│\x1b[22m{drawn}\x1b[K\x1b[?25h")
    return f"\x1b[?2026h{''.join(halves)}\x1b]0;✳ made up\x07\x1b[?2026l".encode()  # one frame, with its title


def speed(data: bytes, piece: int) -> float:
    """MB a second of the processor's time for `data` cut in pieces of `piece` bytes: the best of five, since another
    program can only slow one."""
    best = 0.0                                                               # nothing measured yet
    for _ in range(5):                                                       # five times over
        held, begun = b"", time.process_time()                               # from the start
        for at in range(0, len(data), piece):                                # as it would arrive
            _, held = read(held, data[at:at + piece])                        # read and let go
        best = max(best, len(data) / 1e6 / (time.process_time() - begun))    # the fastest so far
    return best


def test_the_made_up_screen_is_no_easier_than_a_recorded_one():
    # Catches: a speed that is true only of a screen with little on it.
    data = screen()                                                          # one frame
    assert data.count(b"\x1b") / len(data) * 1000 >= 85                      # as many sequences as the recordings hold
    assert len(read(b"", data)[0]) / len(data) * 1000 >= 9                   # and as many given


@pytest.mark.timing
@pytest.mark.parametrize("piece", [4096, 65536, 1 << 30])
def test_a_full_screen_is_read_at_twenty_megabytes_a_second(piece):
    # Catches: a reader that would hold up the terminals it reads.
    data = screen() * 1000                                                   # some megabytes of it
    measured = speed(data, piece)                                            # the best of five
    print(f"\n{len(data) / 1e6:.1f} MB in pieces of {piece}: {measured:.0f} MB a second")  # for the record
    assert measured >= FLOOR                                                 # with room to spare on this PC
