"""One table of a file that describes a coding CLI, its keys taken one by one, and the checks of a value that more than
one table uses. Pure. The tables themselves are read by `model/cli_description` and `model/cli_answer`.

A key that is unknown, missing or wrong refuses the whole file, by the key's name (`DescriptionError`).
"""
from __future__ import annotations

import re                                                                    # the shapes of a value
from typing import Callable, Mapping                                         # a check of a value; a table

JSON_LINES = "jsonl"                                                         # how the name of a file ends that holds
#                                                                              one JSON object on each line
ARGUMENTS_MAX, ARGUMENT_MAX = 64, 4096                                       # in a line; characters in one of them
BESIDE = "has no meaning beside [sessions], which says how a session is started, opened and named"  # so it is refused

VARIABLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}")                       # an environment variable's name
PLACE = re.compile(r"\{([a-z_]+)\}")                                         # `{prompt}`; the braces of JSON are none
PLAIN = re.compile(r"[A-Za-z0-9._-]*")                                       # the rest of a shape: safe in any line
KEYS = re.compile(r"[\w-]+(?:\.[\w-]+)*")                                    # a key of a JSON answer, or the way to it
WORD = re.compile(r"[\w-]+")                                                 # a key of an object
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")                                # what no argument of a file may hold


class DescriptionError(ValueError):
    """A file that cannot be used: `key` is the wrong key (`lines.resume`; empty: the file itself), `why` says what is
    wrong with it."""

    def __init__(self, key: str, why: str):
        """Named by its key first, so that the person finds the line."""
        super().__init__(f"{key}: {why}" if key else why)                    # the message
        self.key, self.why = key, why                                        # for a caller that writes its own


class Table:
    """One table of the file: each key taken once, and what is left refused by name (`done`)."""

    def __init__(self, data: Mapping[str, object], at: str = ""):
        """`at` is what its keys' names start with: `lines.`."""
        self._left, self._at = dict(data), at                                # what is not taken yet; its place

    def take(self, key: str, check: Callable[[str, object], object], needed: bool = True):
        """The value of `key`, checked; None when it is not there and need not be."""
        if key in self._left:                                                # given
            return check(self._at + key, self._left.pop(key))                # taken
        if needed:                                                           # and nothing stands in for it
            raise DescriptionError(self._at + key, "is missing")
        return None                                                          # left out

    def table(self, key: str, needed: bool = True) -> "Table | None":
        """The table `key`; None when it is not there and need not be."""
        found = self.take(key, table_of, needed)                             # a table, not a value
        return None if found is None else Table(found, f"{self._at}{key}.")  # its keys named with it

    def without(self, *keys: str) -> None:
        """None of these stands beside a list of the CLI's own: there it would do nothing, and nobody would be told."""
        for key in keys:                                                     # the first is enough
            if key in self._left:
                raise DescriptionError(self._at + key, BESIDE)

    def done(self) -> None:
        """Everything has been taken: a key left over is a slip, or one that a later version knows."""
        for key in self._left:                                               # the first is enough
            raise DescriptionError(self._at + key, "is not a key of this file")


def table_of(key: str, value: object) -> Mapping[str, object]:
    """A table."""
    if not isinstance(value, dict):                                          # `lines = "…"`
        raise DescriptionError(key, "is not a table")
    return value


def flag(key: str, value: object) -> bool:
    """`true` or `false`."""
    if not isinstance(value, bool):                                          # `"yes"`, 1
        raise DescriptionError(key, "is neither true nor false")
    return value


def words(key: str, value: object) -> tuple[str, ...]:
    """A list of texts, none of them empty or with a control character."""
    if not isinstance(value, list) or not all(isinstance(one, str) for one in value):  # a text: one for a shell
        raise DescriptionError(key, "is not a list of texts")
    if len(value) > ARGUMENTS_MAX or any(not 0 < len(one) <= ARGUMENT_MAX or CONTROL.search(one) for one in value):
        raise DescriptionError(key, "holds an empty text, a control character, or too much")
    return tuple(value)


def one_text(key: str, value: object) -> str:
    """One text, as `words` wants each of them."""
    return words(key, [value])[0] if isinstance(value, str) else matching(PLAIN, "a text")(key, value)


def matching(shape: re.Pattern[str], what: str) -> Callable[[str, object], str]:
    """A check of one text against `shape`, which `what` describes."""
    def check(key: str, value: object) -> str:
        """The text, or refused with what it should be."""
        if not isinstance(value, str) or shape.fullmatch(value) is None:     # another type, or another form
            raise DescriptionError(key, f"is not {what}")
        return value
    return check


key_path = matching(KEYS, "a key, or several with dots between them")        # where something stands in a JSON answer


def line_of(*places: str) -> Callable[[str, object], tuple[str, ...]]:
    """A check of a list of arguments that holds each of `places` once, and no other."""
    def check(key: str, value: object) -> tuple[str, ...]:
        """The arguments, their places counted over the whole line."""
        line = words(key, value)                                             # arguments, never one text
        held = [place for one in line for place in PLACE.findall(one)]       # in the order they stand
        for place in dict.fromkeys((*places, *held)):                        # those it needs, those it has
            if place not in places:                                          # a slip, or one of another line
                raise DescriptionError(key, f"holds {{{place}}}, which has no meaning there")
            if held.count(place) != 1:                                       # none, or twice
                raise DescriptionError(key, f"holds {{{place}}} {held.count(place)} times, not once")
        return line
    return check
