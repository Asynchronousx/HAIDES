"""Why a program ended, in its own words: the line that says so, out of the last of what it printed. For one that ended by
itself with an error, a sign-in or a start, whose screen goes with it. For the person's eyes only, as all its words.

The programs that the app runs say it in one of three ways: in a line that names an error, which goes on in the next one
where it ends with a colon or says no more than that; in their last line; or in the one before, where the last says only
that it failed. The frame that some draw around their lines is no word.
"""
from __future__ import annotations

import re                                                                    # what draws nothing; an empty reason
import unicodedata                                                           # the signs of a frame
from typing import Iterable                                                  # the lines

from ade.model.terminal.safe_text import one_line                            # a program's words, made safe

KEPT = 8192                                                                  # bytes: a full screen with its colours
_NOT_DRAWN = re.compile(rb"\x1b(?:\[[0-?]*[ -/]*[@-~]|[\]PX^_][^\x07\x1b]*(?:\x07|\x1b\\)?|[ -/]*[0-~])"
                        rb"|[\x00-\x09\x0b-\x1f\x7f]")                      # sequences, and characters that only move
_GOES = re.compile(rb"\x1b\[[0-9;]*[ABEFHdf]")                               # it goes to another line
_ONLY = re.compile(r"(?:error|failed|failure)\W*$", re.IGNORECASE)           # that it failed, and not why


class LastWords:
    """Of one program: the end of what it printed, in memory alone."""

    def __init__(self) -> None:
        """Nothing yet."""
        self._end = b""

    def read(self, data: bytes) -> None:
        """It printed this."""
        self._end = (self._end + data)[-KEPT:]

    @property
    def why(self) -> str:
        """The line that says why it ended, made safe; empty where it said nothing."""
        return reason(visible(_GOES.sub(b"\n", self._end)).splitlines())


def visible(drawn: bytes) -> str:
    """What a person can read of these bytes, line by line; a blank where the program moved on, and nothing where it
    changed a colour."""
    text = _NOT_DRAWN.sub(lambda one: b"" if one[0][-1:] == b"m" else b" ", drawn)
    return text.decode("utf-8", "ignore")                                    # a letter cut in two is left out


def reason(lines: Iterable[str]) -> str:
    """The one of `lines` that says why, as the module's words have it; empty where none can be read."""
    said = _read(lines)
    return _error(said) or next((line for line in reversed(said) if not _ONLY.match(line)), said[-1] if said else "")


def error(lines: Iterable[str]) -> str:
    """The last of `lines` that names an error, with what it goes on in; empty where none does."""
    return _error(_read(lines))


def _read(lines: Iterable[str]) -> list[str]:
    """Those with a word in them, made safe and without their frame."""
    bare = (line.strip(" |" + "".join(sign for sign in line if unicodedata.category(sign) == "So"))
            for line in map(one_line, lines))
    return [line for line in bare if any(map(str.isalnum, line))]


def _error(said: list[str]) -> str:
    """The last of them that names one."""
    at = next((at for at in reversed(range(len(said))) if "error" in said[at].lower()), len(said))
    line, more = "".join(said[at:at + 1]), "".join(said[at + 1:at + 2])      # the one after it, where there is one
    if _ONLY.match(line):                                                    # it stands over what happened
        return more
    return one_line(f"{line} {more}") if line.endswith(":") else line
