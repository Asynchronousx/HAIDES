"""What stands on Claude Code's input line, read from the first whole screen it draws for a new `claude attach`. Pure.
An unsent text of the person's is the session's, not the terminal's: it stands there in every terminal on it. The form
is that of 2.1.357 and 2.1.358, seen on 24 December 2026: `❯`, a blank that does not break, the text, whose first line
may be empty, and a coloured rule under its last one.

On Windows a background session draws in a console of the system's own, which may draw it once more for whoever attaches:
the colour first, then the move to the next line, then the rule
(https://github.com/microsoft/terminal/blob/v1.21.3231.0/src/renderer/vt/paint.cpp, `_PaintUtf8BufferLine`). So the rule
is known by where it stands, from the first column on, in a colour; a text of the person's begins two columns further in.
"""
from __future__ import annotations

import re                                                                    # colours, the cursor, letters

_MARK = re.compile("❯(?:\x1b\\[[0-9;:]*m)*\u00a0")                           # before the line, and before each choice of a menu
_PART = re.compile(r"\x1b\[(?P<sgr>[0-9;:]*)m|\x1b\[(?P<at>[0-9;?]*)[ -/]*(?P<move>[@-~])"
                   r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|(?P<letter>[^\x1b])")
_COLOUR = re.compile(r"[34]8[;:](?:2(?:[;:]\d+){3}|5[;:]\d+);?")             # one by its numbers, of the text or its ground
_RULE, _LONG = "─", 8                                                        # under it, and longer than any text's dash
_PLAIN = ("", "0", "22")                                                     # the end of dim


def unsent(screen: bytes) -> bool | None:
    """Whether words stand on it; None when no such line is there, between its mark and its rule:
    something else is open, the form is another, or it is not drawn yet. What
    is dim, or under the cursor alone, is a suggestion of Claude Code's own."""
    text = screen.decode("utf-8", "replace")
    marks = [found.end() for found in _MARK.finditer(text)]
    if not marks:
        return None
    dim = under = coloured = words = False
    column, rule = 2, 0                                                      # behind the mark; how much of a rule stands
    for part in _PART.finditer(text, marks[-1]):                             # the last one drawn is the lowest
        if part["sgr"] is not None:
            left = _COLOUR.sub("", part["sgr"])
            codes = left.rstrip(";").split(";")
            coloured = _coloured(part["sgr"], codes, coloured)
            if part["sgr"] and not left:                                     # a colour and nothing else
                continue
            dim = "2" in codes or dim and not any(code in _PLAIN for code in codes)
            under = "7" in codes or under and not any(code in ("", "0", "27") for code in codes)
        elif part["move"] is not None:
            column = _moved(column, part["at"], part["move"])
        elif (letter := part["letter"]) in ("\r", "\n", "\b"):
            column = 0 if letter == "\r" else column - (letter == "\b")
        elif letter is not None:
            rule = rule + 1 if letter == _RULE and column == rule and coloured else 0
            if rule == _LONG:                                                # its end: whatever stood before is known
                return words
            words = words or not rule and bool(letter.strip()) and not dim and not under
            column += 1
    return None                                                              # a menu's choice, or half a screen


def _coloured(sgr: str, codes: list[str], before: bool) -> bool:
    """Whether text has a colour of its own after `sgr`."""
    if re.search(r"38[;:]", sgr) or any(re.fullmatch(r"3[0-7]|9[0-7]", code) for code in codes):
        return True
    return before and not any(code in ("", "0", "39") for code in codes)


def _moved(column: int, at: str, move: str) -> int:
    """The cursor's column after a move, counted from 0; what erases, or goes up and down, leaves it."""
    numbers = [int(one) if one.isdigit() else 0 for one in at.split(";")]
    if move in "CD":                                                         # further, back
        return column + (max(numbers[0], 1) if move == "C" else -max(numbers[0], 1))
    if move in "G`":                                                         # to a column
        return max(numbers[0], 1) - 1
    if move in "Hf":                                                         # to a line, and a column
        return max(numbers[1], 1) - 1 if len(numbers) > 1 else 0
    return 0 if move in "EF" else column                                     # to another line's start
