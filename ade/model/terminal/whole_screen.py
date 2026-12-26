"""Whether a program has drawn its whole screen since a moment, read from the bytes it writes in any pieces: the screen
was wiped, or every row of it was written over. A spinner, a cursor, a title, one line of status and half a frame are
none, however often they come. The caller makes one reader for one question and drops it with the answer: nothing is
read while nobody asks. Two more are answered on the way: whether the program has begun to draw at all (`begun`): a
screen without a text or a colour is as empty as a page that was cleared; and on how many of its rows there is something
to read (`texts`): a first picture may be a ground and blanks alone, and the second one a row of tabs (OpenCode 2.6.7).

Four choices, each with its test:
- **A wipe is enough.** What stands on the program's screen comes after it, so it reaches the page as well.
- **A row is written over once nearly all its cells are** (`_MISSED`): some programs leave the last column out, and a
  sign can be drawn wider than Unicode says. Text on part of each row, as when a long answer moves up, is not enough.
- **Only what is certain counts.** Until the program says where it writes the place is not known; what moves rows about
  forgets those written before. The other mistake would leave a page with pieces of a screen.
- **Programs that print lines never draw one**: the caller has a bound of its own.
"""
from __future__ import annotations

import re                                                                    # the pieces of what is written
import unicodedata                                                           # how wide a sign is

from ade.model.terminal.stream import LONGEST                                # the most that is held between two pieces

MANY = 3                                                                     # rows with something to read are counted
                                                                             # up to here
_SCREENS = (b"?47", b"?1047", b"?1049")                                      # the other screen, and back
_NOWHERE = -1_000_000                                                        # a row whose number is not known yet
_MISSED = 10                                                                 # of so many cells one may be left out
_PART = re.compile(rb"\x1b\[([0-9:;<-?]*+)[ -/]*+([@-~])"                    # a CSI: its numbers, its final
                   rb"|\x1b[\]P_^X][^\x07\x1b]*+(?:\x07|\x1b\\)"             # a string: a title, a question, a picture
                   rb"|\x1b([ -/]*+[0-~])"                                   # an ESC and a letter
                   rb"|([\x00-\x1a\x1c-\x1f\x7f])"                           # one control
                   rb"|([^\x00-\x1f\x7f]++)")                                # text
_CUT = re.compile(rb"\x1b(?:\[[0-?]*+[ -/]*+|[\]P_^X][^\x07\x1b]*+\x1b?+|[ -/]*+)\Z"  # one whose end is to come
                  rb"|(?:[\xc2-\xdf]|[\xe0-\xef][\x80-\xbf]?|[\xf0-\xf4][\x80-\xbf]{0,2})\Z")  # or a sign's


class WholeScreen:
    """One question about a screen of `cols` by `rows`: `read` what is written until it answers."""

    def __init__(self, cols: int, rows: int):
        """Nothing of it is written yet, and nobody knows where the program writes next."""
        self._full = (1 << cols) - 1                                         # a row's cells, one bit each
        self._enough = cols - cols // _MISSED                                # how many of them make it written over
        self._rows = [0] * rows                                              # the cells written of each
        self._x = self._y = -1                                               # where it writes; -1: not known
        self._line = _NOWHERE                                                # the row meanwhile, by the steps it takes
        self._texts: set[int] = set()                                        # the rows with a sign that is no blank
        self._held = b""                                                     # a sequence or a sign cut in two
        self.whole = False                                                   # the answer; once yes it stays
        self.begun = False                                                   # a text or a colour was written; stays too

    @property
    def texts(self) -> int:
        """On how many rows there is something to read since it was last wiped, `MANY` at the most: blanks are not."""
        return len(self._texts)

    def read(self, data: bytes) -> bool:
        """The next piece of what the program writes. Whether a whole screen has been drawn by its end."""
        data, self._held = self._held + data, b""                            # a cut sequence is one again
        cut = _CUT.search(data, max(0, len(data) - LONGEST))                 # and the next one waits
        if cut is not None:
            data, self._held = data[:cut.start()], cut[0]
        for part in _PART.finditer(data):
            if self.whole and self.begun and len(self._texts) >= MANY:       # nothing more to know
                break
            numbers, final, letter, control, text = part.groups()
            self.begun = self.begun or text is not None or final == b"m" and _colours(numbers)
            if text is not None:
                if len(self._texts) < MANY and text.decode("utf-8", "ignore").strip():
                    self._texts.add(self._y if self._y >= 0 else self._line)
                self._write(_cells(text))
            elif final is not None:
                self._moved(numbers, final) or self._erased(numbers, final)
            elif control is not None:
                self._control(control)
            elif letter is not None:                                         # a string's own is None as well
                self._letter(letter)
        return self.whole

    def _write(self, cells: int) -> None:
        """So many cells are written from here on; past the last column none is."""
        if self._x < 0 or self._y < 0:                                       # who knows where
            return
        self._fill(self._y, self._x, self._x + cells)
        self._x = min(self._x + cells, self._full.bit_length() - 1)          # it stays at the end of its row

    def _fill(self, row: int, start: int, end: int) -> None:
        """The cells from `start` to before `end` of a row have something new in them."""
        self._rows[row] |= ((1 << end) - (1 << start)) & self._full
        self.whole = self.whole or all(one.bit_count() >= self._enough for one in self._rows)

    def _moved(self, numbers: bytes, final: bytes) -> bool:
        """A CSI that says where to write next; whether it was one. In one that moves by steps, 0 is 1 as well."""
        if numbers.strip(b"0123456789;"):                                    # with a mark it is another sequence
            return False
        first, second = ([int(one or 0) or 1 for one in numbers.split(b";")] + [1])[:2]
        if final in b"Hf":                                                   # a place
            self._y, self._x = first - 1, second - 1
        elif final in b"G`":                                                 # a column
            self._x = first - 1
        elif final == b"d":                                                  # a row
            self._y = first - 1
        elif final in b"CaDABeEF":                                           # by steps, from a place that is known
            self._step(final, first)
        else:
            return False
        self._x = min(self._x, self._full.bit_length() - 1)                  # none is outside the screen
        self._y = min(self._y, len(self._rows) - 1)
        return True

    def _step(self, final: bytes, by: int) -> None:
        """Columns to the side, rows up or down."""
        if final in b"EF":                                                   # and to the first column
            self._x = 0
        if final in b"CaD":
            self._x = -1 if self._x < 0 else max(0, self._x - by if final == b"D" else self._x + by)
        else:
            by = -by if final in b"AF" else by
            self._line, self._y = self._line + by, -1 if self._y < 0 else max(0, self._y + by)

    def _erased(self, numbers: bytes, final: bytes) -> None:
        """A CSI that empties cells, or moves whole rows about."""
        if final == b"J" and numbers in (b"2", b"02"):                       # all of it
            self.whole, self._texts = True, set()
        elif final in b"LMSTr" and not numbers.strip(b"0123456789;") or numbers in _SCREENS and final in b"hl":
            self._rows, self._x = [0] * len(self._rows), -1                  # rows that move, or will; another screen
            self._texts = set() if numbers in _SCREENS else self._texts      # and none of the first one's on it
        elif final == b"u" and not numbers:                                  # a place that was kept somewhere before
            self._x = self._y = -1
        elif final not in b"JKX" or numbers.strip(b"0123456789") or self._y < 0 or self._x < 0:
            return                                                           # nothing that is known to be emptied
        elif final == b"X":                                                  # so many cells
            self._fill(self._y, self._x, self._x + max(1, int(numbers or 1)))
        elif int(numbers or 0) == 0:                                         # to the end of the row, or of the screen
            self._fill(self._y, self._x, self._full.bit_length())
            for row in range(self._y + 1, len(self._rows)) if final == b"J" else ():
                self._fill(row, 0, self._full.bit_length())
        elif final == b"K":                                                  # up to here, or the whole row
            self._fill(self._y, 0, self._x + 1 if int(numbers) == 1 else self._full.bit_length())

    def _control(self, control: bytes) -> None:
        """A line's end, a step back, a tab."""
        if control == b"\r":
            self._x = 0
        elif control == b"\b":
            self._x = max(self._x - 1, min(self._x, 0))                      # -1 stays: it is not known
        elif control == b"\t":
            self._x = -1                                                     # stops can be set anywhere
        elif control in b"\n\x0b\x0c":                                       # the next row
            self._line += 1
            if self._y == len(self._rows) - 1:                               # there is none: the screen moves up by one
                self._rows, self._texts = [*self._rows[1:], 0], {row - 1 for row in self._texts}
            elif self._y >= 0:
                self._y += 1

    def _letter(self, letter: bytes) -> None:
        """An ESC and a letter: a new terminal, or a place that was kept somewhere before."""
        if letter == b"c":                                                   # everything is gone
            self.whole, self._texts = True, set()
        elif letter in (b"8", b"D", b"E", b"M"):                             # rare: the place is not known any more
            self._x = self._y = -1


def _colours(numbers: bytes) -> bool:
    """Whether a CSI that ends in «m» sets a colour or a face: one that takes them back does not, nor one with a mark."""
    return bool(numbers.strip(b"0;")) and numbers[:1] not in b"<=>?"


def _cells(text: bytes) -> int:
    """How many cells a text takes: two for a wide sign, none for an accent on the one before."""
    if text.isascii():                                                       # nearly always
        return len(text)
    return sum(0 if unicodedata.combining(one) else 2 if unicodedata.east_asian_width(one) in "WF" else 1
               for one in text.decode("utf-8", "ignore"))                    # broken ones are left out
