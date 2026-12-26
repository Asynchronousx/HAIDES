"""A JSON file laid out: one line a value, a branch (`{…}` or `[…]`) between its two brackets, so that the page can fold
it. Pure.

The library reads the file first, so what is laid out is known to be JSON; the lines are then made from the file's own
words, never from what was read: a number of 40 digits and a letter written `\\u00e9` stay as they are. Nothing here
calls itself, so a file that is only brackets costs its length.
"""
from __future__ import annotations

import json                                                                  # whether it is JSON at all
import re                                                                    # its words

from ade.model.views.shape import Made, NotFormatted, Source                 # what is given and made

BYTES_MOST = 2 * 1024 * 1024                                                 # of a file
LINES_MOST = 50_000                                                          # drawn of one
DEPTH_MOST = 200                                                             # branches inside each other
VALUE_MOST = 2_000                                                           # characters of one value
_WORD = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"|[^\s\[\]{}:,"]+|[\[\]{}:,\n]')  # a text, a number or a name, a mark, a line
_CLOSES = {"{": "}", "[": "]"}                                               # a branch's two brackets
_DEEP = f"it is nested more than {DEPTH_MOST} deep"                          # why it stays text


def _no_number(word: str) -> object:
    """`NaN` and `Infinity`, which the library takes and JSON does not."""
    raise NotFormatted(f"it is not valid JSON ({word} is no value)")         # said


def _check(text: str) -> None:
    """Raise `NotFormatted` with why unless `text` is JSON."""
    try:
        json.loads(text, parse_int=str, parse_float=str, parse_constant=_no_number)  # no number is worked out
    except json.JSONDecodeError as error:                                    # where it stops being JSON
        raise NotFormatted(f"it is not valid JSON (line {error.lineno}: {error.msg})") from None  # said
    except RecursionError:                                                   # brackets alone, thousands
        raise NotFormatted(_DEEP) from None                                  # said


def _class(word: str) -> str:
    """A value's class among the highlighter's five."""
    return "string" if word[0] == '"' else "keyword" if word[0] in "tfn" else "number"  # `true`, `false`, `null`


class _Lines:
    """The lines so far: `[depth, key, class, text, line, end, size]` each. `end` is where the line of a branch's closing
    bracket stands, `size` how many values it holds; both 0 for any other line."""

    def __init__(self) -> None:
        """None yet."""
        self.made: "list[list]" = []                                         # in order
        self.open: "list[int]" = []                                          # the branches not closed yet
        self.key, self.after = "", False                                     # a name that waits for its value; a colon

    def value(self, word: str, line: int) -> None:
        """One value, or a branch's opening bracket."""
        if self.open:                                                        # inside a branch
            self.made[self.open[-1]][6] += 1                                 # it holds one more
        cut = word if len(word) <= VALUE_MOST else f"{word[:VALUE_MOST]}…"   # the text view has it whole
        branch = word in _CLOSES                                             # `{` or `[`
        self.made.append([len(self.open), self.key, "" if branch else _class(word), cut, line, 0, 0])  # its line
        self.key = ""                                                        # spent
        if branch:                                                           # what follows is inside it
            self.open.append(len(self.made) - 1)                             # until it is closed

    def close(self, line: int) -> None:
        """The last open branch ends; an empty one stays on its own line."""
        at = self.open.pop()                                                 # its first line
        first = self.made[at]                                                # with its bracket
        mark = _CLOSES[first[3]]                                             # the other one
        if not first[6]:                                                     # nothing in it
            first[3] += mark                                                 # `{}`
            return                                                           # one line, nothing to fold
        first[5] = len(self.made)                                            # where it ends
        self.made.append([len(self.open), "", "", mark, line, 0, 0])         # on a line of its own

    def comma(self) -> None:
        """What was closed or given last is followed by another one."""
        self.made[-1][3] += ","                                              # as it is written


def make(source: Source) -> Made:
    """`data`: `lines`, as `_Lines` says. The first `LINES_MOST` of them; then the open branches are closed."""
    text = source.text.removeprefix("\ufeff")                                # an editor's mark
    _check(text)                                                             # from here on, its words are in order
    lines, line, more = _Lines(), 1, False                                   # the file's line
    for found in _WORD.finditer(text):                                       # its words, one after the other
        word = found.group()                                                 # as it is written
        if word == "\n":                                                     # the next line of the file
            line += 1                                                        # counted
        elif word == ",":                                                    # between two values
            lines.comma()                                                    # after the one before
            if len(lines.made) >= LINES_MOST:                                # enough
                more = True                                                  # said
                break                                                        # the rest is in the text
        elif word in "}]":                                                   # a branch ends
            lines.close(line)                                                # its bracket
        elif word[0] == '"' and _named(lines):                               # a name, not a value
            lines.key = word if len(word) <= VALUE_MOST else f'{word[:VALUE_MOST]}…"'  # waits for its value
        elif word != ":":                                                    # a value, or a branch
            lines.value(word, line)                                          # on a line of its own
            if len(lines.open) > DEPTH_MOST:                                 # no one reads that
                raise NotFormatted(_DEEP)                                    # its text is shown
    while lines.open:                                                        # those the bound cut
        lines.close(line)                                                    # so that each has its end
    return Made(data={"lines": lines.made}, lines=source.text.count("\n") + 1, more=more)  # one object, whole


def _named(lines: _Lines) -> bool:
    """Whether the next text is a name: it stands in a `{` and no name waits there for its value."""
    return bool(lines.open) and lines.made[lines.open[-1]][3][0] == "{" and not lines.key  # JSON holds the two in turn
