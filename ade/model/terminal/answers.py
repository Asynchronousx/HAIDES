"""What the app's backend answers to a program that asks its terminal something: a closed table, and silence for all the
rest. The backend answers whether a page shows the terminal or not, so a program hears one terminal and never two.

- **Nothing of a question comes back but its own end**, BEL or `ESC \\`: any text on a terminal can ask, and its words
  would be typed into the program. The colours are the palette's, there before any page is.
- **The status comes first, and at once.** A program that asks for it asks for the device right after, and takes the
  device's reply as the last word: Claude Code believes a terminal whose status is the first thing it hears, and not
  one whose status comes a third of a second later, or unasked.
- **The cursor is always at `1;1`.** Where it is, only a page knows. Codex asks to see how far its area has moved after
  a change of size: the same answer each time says «not at all».
- **Silence is an answer.** Codex and OpenCode ask for the device last, and take its reply as the end of what this
  terminal knows; a mode said to be known would change what they send.
"""
from __future__ import annotations

from typing import Iterable                                                  # what is read

from ade.model.palette import Palette                                        # the terminal's colours
from ade.model.terminal.program_status import KINDS, STATES                  # what the reports may say
from ade.model.terminal.stream import CSI, OSC, Sequence                     # a question is one of these

_ASKS = b"7501;?"                                                            # may this program report? «Feature …»
_STATUS = _ASKS + f":states={','.join(STATES)}:kinds={','.join(KINDS)}".encode()  # yes, and what it may say
_DEVICE = (b"c", b"0c")                                                      # which terminal is this?
_FIXED = {(CSI, b"c"): b"\x1b[?62;22c", (CSI, b"0c"): b"\x1b[?62;22c",       # the device: a VT220 that has colours
          (CSI, b"6n"): b"\x1b[1;1R"}                                        # the cursor
_COLOURS = {b"10;?": "text", b"11;?": "ground", b"12;?": "cursor"}           # the palette's field for each
_TABLE = {f"4;{n};?".encode(): n for n in range(16)}                         # the sixteen: the rest have no palette


def answer(asked: Sequence, palette: Palette) -> bytes | None:
    """What to write back to the program for one sequence; None is silence: a question that is not in the table, or no
    question at all."""
    if asked.kind != OSC:                                                    # the two that are always the same
        return _FIXED.get((asked.kind, asked.body))                          # a CSI has no end of its own
    if asked.body == _ASKS:                                                  # the status protocol
        said = _STATUS                                                       # every state and kind there is
    elif asked.body in _COLOURS:                                             # the text's, the ground's, the cursor's
        said = asked.body[:3] + _spelled(getattr(palette, _COLOURS[asked.body]))
    elif asked.body in _TABLE:                                               # one of the sixteen
        said = asked.body[:-1] + _spelled(palette.ansi[_TABLE[asked.body]])  # its number comes back as well
    else:                                                                    # everything else
        return None
    return b"\x1b]" + said + asked.end                                       # closed as the question was


def answers(sequences: Iterable[Sequence], palette: Palette) -> bytes:
    """All the answers to one read, as one piece to write at once: in the order asked, but the status before all others
    when the device is asked for as well; empty for silence. Codex waits 250 ms, and takes for typed keys what comes
    later."""
    asked = list(sequences)                                                  # gone through twice
    if any(one.kind == CSI and one.body in _DEVICE for one in asked):        # its reply ends the waiting
        asked.sort(key=lambda one: one.body != _ASKS)                        # the others stay as they came
    return b"".join(answer(one, palette) or b"" for one in asked)            # one after the other


def _spelled(colour: str) -> bytes:
    """`#rrggbb` as a terminal spells it: `rgb:rrrr/gggg/bbbb`, each half given twice."""
    return "rgb:{0}{0}/{1}{1}/{2}{2}".format(colour[1:3], colour[3:5], colour[5:7]).encode()
