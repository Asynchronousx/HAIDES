"""Where a described CLI keeps its own record of a session, and what the record's entries mean: the table `[answer]` of
its file (`model/cli_description`). From it HAIDES knows that a session is at rest, that an order was taken, and what
was answered. Pure: the record is read by `usecases/answers`, never written.

The record is a file with a JSON object on each line, found by the session's id, or what a line of the CLI prints: one
JSON answer, the newest entry first. An entry is known by the values of some of its keys (`began`, `prompt`, `words`,
`ended`, `cut`, `failed`): each is a table of keys, the ones on the way with dots between them, each with the text it
must hold, one of several texts, or `false` when the entry must not have it.
"""
from __future__ import annotations

import re                                                                    # the shape of a path
from dataclasses import dataclass                                            # the table
from typing import Iterator, Mapping                                         # an entry; its events

from ade.model.cli_table import (JSON_LINES, KEYS, DescriptionError, Table, flag, key_path, line_of,  # one table,
                                 matching, table_of, words)                  # its values checked
from ade.model.turns import Event, Told                                      # what an entry tells

_STEP = r"(?!\.+(?:/|$))[A-Za-z0-9._*{}-]+"                                  # one folder: `*` stands for any
_BELOW = re.compile(rf"(?:{_STEP}/){{0,9}}{_STEP}")                          # a file, or a folder's, by its pattern
_FILE = re.compile(rf"(?=[^{{}}]*\{{id\}}[^{{}}]*$)(?:{_STEP}/){{0,9}}{_STEP}(?<=[.]{JSON_LINES})")  # the id stands once
RULES = ("began", "prompt", "words", "ended", "cut", "failed")               # what an entry can tell of a turn
Rule = tuple[tuple[str, tuple[str, ...]], ...]                               # each key with what it may hold; nothing:
#                                                                              the key must not be there


@dataclass(frozen=True)
class Answer:
    """The table `[answer]`. A rule that is None tells nothing; a path that is empty names no key."""
    file: str | None = None                                                  # below the account's folder, or below the
    #                                                                          person's home where none is known
    listed: tuple[str, ...] = ()                                             # prints the entries: `{id}`, `{count}`
    at: str = ""                                                             # the key of the entries in what it prints
    entry: str = ""                                                          # the key of an entry's own id there
    began: Rule | None = None                                                # the session works
    prompt: Rule | None = None                                               # words were given to it
    words: Rule | None = None                                                # it said something
    ended: Rule | None = None                                                # a turn ended by itself
    cut: Rule | None = None                                                  # a turn was stopped, or failed
    failed: Rule | None = None                                               # it failed: for a CLI whose program does
    #                                                                          not say so (`usecases/held_outcome`)
    prompt_text: str = ""                                                    # where the words of each stand
    words_text: str = ""
    ended_text: str = ""
    part: str = ""                                                           # of a list of parts, only those of this
    #                                                                          `type` are read
    mode: str = ""                                                           # the key of the mode it works in
    plain: tuple[str, ...] = ()                                              # the modes whose turns end with nothing
    #                                                                          asked; none: every one
    freedom: str = ""                                                        # the key of what it may do unasked
    unasked: tuple[str, ...] = ()                                            # what that says when it never asks
    approvals: bool = True                                                   # the CLI asks for approvals at all
    untold: tuple[str, ...] = ()                                             # files of the person's own that may ask and
    #                                                                          not tell it: below the account's folder,
    untold_here: tuple[str, ...] = ()                                        # and below the session's own

    def events(self, entry: Mapping[str, object], fresh: bool) -> Iterator[Event]:
        """What one entry of the record tells."""
        for told, path in ((Told.MODE, self.mode), (Told.FREEDOM, self.freedom)):  # facts beside the turns
            if path and (said := _said(entry, path, "")):
                yield Event(told, said)
        for told, rule, path in ((Told.WORK, self.began, ""), (Told.PROMPT, self.prompt, self.prompt_text),
                                 (Told.WORDS, self.words, self.words_text), (Told.ENDED, self.ended, self.ended_text),
                                 (Told.CUT, self.cut, ""),
                                 (Told.FAILED, self.failed, "")):            # in the order one entry can tell them
            if rule is not None and _fits(entry, rule):
                text = _said(entry, path, self.part) if path else ""
                if text.strip() or told not in (Told.PROMPT, Told.WORDS):  # words that are none tell nothing
                    yield Event(told, text, fresh=fresh)

    def rests(self, mode: str | None) -> bool:
        """Whether a turn that ended in this mode ended with nothing asked."""
        return not self.plain or mode in self.plain                          # not told: not known

    def asks_nobody(self, freedom: str | None) -> bool:
        """Whether the CLI tells that a session with this freedom acts without asking."""
        return not self.approvals or freedom in self.unasked                 # told of the CLI, or of the session


def answer_of(table: Table | None) -> Answer | None:
    """The table `[answer]`, checked; None when it is not there. Raises `DescriptionError`."""
    if table is None:                                                        # nothing said
        return None
    file = table.take("file", matching(_FILE, f"a path that ends in `.{JSON_LINES}`, with {{id}} once, below the "
                                             "account's folder"), False)
    listed = table.take("list", line_of("id", "count"), file is None) if file is None else ()  # one of the two
    of_list = {"at": table.take("at", key_path, False) or "", "entry": table.take("entry", key_path)} if listed else {}
    rules = {key: table.take(key, _rule, key in ("prompt", "ended")) for key in RULES}  # without those two, nothing
    said = {"prompt": True, "words": rules["words"] is not None, "ended": False}  # whether each must say where
    texts = {f"{key}_text": table.take(f"{key}_text", key_path, must) or "" for key, must in said.items()}
    if not (texts["words_text"] or texts["ended_text"]):                     # an answer that nobody could read
        raise DescriptionError("answer.ended_text", "is missing, and `words` with `words_text` is not there either")
    facts = {key: table.take(key, key_path, False) or "" for key in ("mode", "freedom")}
    held = {key: table.take(key, words, bool(facts[of])) or () if facts[of] else ()  # refused below without its key
            for key, of in (("plain", "mode"), ("unasked", "freedom"))}
    asks = table.take("approvals", flag, False)                              # left out: it asks
    part = table.take("part", matching(KEYS, "the `type` of a part"), False) or ""
    below = {key: table.take(key, _below, False) or () for key in ("untold", "untold_here")}
    table.done()                                                             # nothing else in it
    return Answer(file, listed, **of_list, **rules, **texts, part=part, **facts, **held, **below,
                  approvals=asks is not False)


def _below(key: str, value: object) -> tuple[str, ...]:
    """Patterns of files below a folder, never one above it."""
    given = words(key, value)
    if any(_BELOW.fullmatch(one) is None for one in given):
        raise DescriptionError(key, "is no list of patterns of files below a folder")
    return given


def _rule(key: str, value: object) -> Rule:
    """A table of keys, each with a text, with several, or with `false`."""
    given = table_of(key, value)
    if not given:                                                            # every entry would fit
        raise DescriptionError(key, "is an empty table")
    return tuple((key_path(key, path), () if one is False else words(f"{key}.{path}", one if isinstance(one, list)
                                                                     else [one])) for path, one in given.items())


def _fits(entry: Mapping[str, object], rule: Rule) -> bool:
    """Whether the entry holds what the rule asks for."""
    for path, wanted in rule:
        there = [one for one in _at(entry, path.split(".")) if one not in (None, [], "")]  # what is empty is not there
        if bool(wanted) != bool(there) or wanted and not any(one in wanted for one in there if isinstance(one, str)):
            return False
    return True


def _said(entry: Mapping[str, object], path: str, part: str) -> str:
    """The text at `path`; of a list on the way, each part's, only those whose `type` is `part`."""
    return "\n".join(one for one in _at(entry, path.split("."), part) if isinstance(one, str))


def _at(value: object, path: list[str], part: str = "") -> list[object]:
    """What stands at the end of `path`, one for each part of a list on the way."""
    if isinstance(value, list):                                              # each part on its own
        return [found for one in value if isinstance(one, (Mapping, list)) or not path
                if not part or not isinstance(one, Mapping) or one.get("type") == part for found in _at(one, path, part)]
    if not path:                                                             # the end of the way
        return [value]
    return _at(value[path[0]], path[1:], part) if isinstance(value, Mapping) and path[0] in value else []
