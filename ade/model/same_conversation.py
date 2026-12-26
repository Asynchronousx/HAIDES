"""One conversation under several accounts of its CLI, as the SAME conversation (`usecases/carry_same`): one id, one
text, one session of it alive. Pure: which of two texts goes on, whether a session arrived or a copy of it, who holds
it now, and what an account would take it up with.

**Which text goes on is told by what the two hold, never by their times:** the one that holds the other whole. When
neither does there are two versions of it, and nothing is moved, replaced or put aside.
"""
from __future__ import annotations

import re                                                                    # the names in a CLI's answer
from dataclasses import dataclass                                            # what an account takes one up with
from enum import Enum                                                        # which text goes on
from typing import Iterable, Mapping, Sequence                               # the rows of the accounts

from ade.model.session import Row                                            # a session

TWO = "there are two versions of this conversation, one with {here} and one with {there}, and neither holds the other: " \
    "go on here, or start a new session there"
RUNS = "it runs with {label} just now: end it there first, so that never two write in one conversation"
SILENT = "{label} does not answer, and this conversation may run there. Open it again right now to start it here all " \
    "the same"
OUT_RUNS = "it runs with {label}, an account that is not in HAIDES any more: end it there first, or add that account again"
BOTH = "It also runs under «{label}», and neither of the two hears what the other is told: stop one of them."
MODE = "With {label} this conversation stands in «{again}» again; it was in «{was}». Shift+Tab changes it."
MODEL = "With {label} this conversation goes on with {again} again; it was with {was}. /model changes it."
FOLDER = "With {label} this conversation works in {again} again; it was in {was}. /cd changes it."
CAREFUL = "This conversation stands in «{mode}»: «{other}» was noted of it too, and the more careful one counts. " \
    "Shift+Tab changes it."
FEWER = "With {label} this conversation goes on without {what}."
OTHERS = "{label} keeps this session with other options ({what}), and it could do more there than here: change its " \
    "account once more to go on there as a copy, with everything it was started with"
AS_COPY = "With {label} it goes on as a copy, with everything it was started with. The one it came from is in the History."
NOT_KNOWN = "what {label} started it with could not be read, and it would go on without it unsaid, so nothing was " \
    "changed: try again in a moment, or start a new session with the other account"
OWN = "its own mode"                                                         # one that nobody named
MODES = {"default": "ask before edits", "plan": "plan", "acceptEdits": "accept edits", "auto": "auto",
         "dontAsk": "don't ask", "bypassPermissions": "bypass permissions"}  # as Claude Code calls each

_WORD = re.compile(r"[\w-]+")                                                # a name in an answer, without the signs around
_ID = re.compile(r"(?=.*[0-9])[0-9a-f-]{8,}")                                # as sessions are named


class Goes(str, Enum):
    """Which of two texts of one conversation goes on."""
    ONE = "one"                                                              # it is one text under both names
    HERE = "here"                                                            # that of the account that is left
    THERE = "there"                                                          # that of the other: it holds this one
    NEITHER = "neither"                                                      # two versions


@dataclass(frozen=True)
class Stood:
    """What an account takes a session up with, as its CLI keeps it; None: it names none."""
    mode: str | None = None                                                  # the permission mode
    model: str | None = None
    effort: str | None = None
    folder: str = ""                                                         # where it works
    keeps: bool = False                                                      # its row is never taken away: it holds
    #                                                                          scratch files, or its CLI's worktree
    more: tuple[tuple[str, ...], ...] | None = ()                            # every other option of its start, each with
    #                                                                          its words; None: not known
    other: str | None = None                                                 # a mode that was noted of it too


def goes_on(one: bool, here_holds: bool, there_holds: bool) -> Goes:
    """Which text goes on: `one` text has both names; else the one that holds the other whole, this one of two alike."""
    if one:
        return Goes.ONE
    return Goes.HERE if here_holds else Goes.THERE if there_holds else Goes.NEITHER


def named(row: Row, said: str) -> bool:
    """Whether the CLI's answer `said` names `row`, by its id or by its conversation's, whatever words stand around."""
    return not {row.id, row.session_id}.isdisjoint(said.split() + _WORD.findall(said))


def names_one(said: str, like: Iterable[str | None]) -> bool:
    """Whether `said` holds what looks like the name of a session: as long as one of `like`, and of the same signs."""
    shapes = {len(one) for one in like if one and _ID.fullmatch(one)}
    return any(len(word) in shapes and _ID.fullmatch(word) for word in _WORD.findall(said))


def arrived(conversation: str, said: str, known: Iterable[str], rows: Sequence[Row]) -> Row | None:
    """The row of `conversation` where it went, once it is there: it has a process, or it is a new one (its process may
    have ended since). These are the facts, and they count, whatever words its CLI answers with (`said`): another
    release may word it anew. Only an answer that names another session says that a copy came instead."""
    before = set(known)
    found = [row for row in rows if row.session_id == conversation and row.kind == "background"
             and (row.pid is not None or row.key not in before)]
    live = [row for row in found if row.pid is not None] or found            # the one that runs, of an old and a new
    if not live or named(live[0], said):
        return live[0] if live else None
    return None if names_one(said, (live[0].id, conversation)) else live[0]


def copied(conversation: str, said: str, known: Iterable[str], rows: Sequence[Row]) -> Row | None:
    """The copy that came instead: the new session of another conversation that the CLI's answer names, and no other:
    anybody may start one there at the same moment."""
    before = set(known)
    return next((row for row in rows if row.id is not None and row.key not in before
                 and row.session_id != conversation and named(row, said)), None)


def alive(conversation: str, rows: Iterable[Row], but: str | None = None) -> Row | None:
    """A row of `conversation` with a process, whatever its kind, that of the key `but` left out."""
    runs = (row for row in rows if row.session_id == conversation and row.pid is not None and row.key != but)
    return next(runs, None)


def lives_at(conversation: str, accounts: Mapping[str, Sequence[Row]], placed: str) -> tuple[str, tuple[str, ...]]:
    """The account that the one drawn row of `conversation` belongs to, and every other one where it runs as well.
    `accounts`: each account's rows; `placed`: where it stands now. It stays while it runs there, and while it runs
    nowhere; else it goes where it runs."""
    runs = [id for id, rows in accounts.items() if alive(conversation, rows) is not None]
    at = placed if placed in runs or not runs else runs[0]
    return at, tuple(id for id in runs if id != at)


def agree(now: Stood, there: Stood) -> bool:
    """Whether the other account would take the conversation up exactly as it stands now. A mode that nobody named is
    that account's own, and not known: never taken for the same."""
    if there.mode is None or now.mode is None:
        return False
    if None in (now.more, there.more) or sorted(now.more) != sorted(there.more):  # other options, or not known
        return False
    return (now.mode, now.model, now.effort, now.folder) == (there.mode, there.model, there.effort, there.folder)


def otherwise(now: Stood, there: Stood, label: str, fewer: Sequence[str] = ()) -> str:
    """What is said where it had to be taken up as that account kept it: each thing that is not as it was, the
    permission mode first, then the options (`fewer`) that only allowed more; "" where a person would notice nothing."""
    said = []
    if there.mode != now.mode or now.mode is None:
        said.append(MODE.format(label=label, again=MODES.get(there.mode, OWN), was=MODES.get(now.mode, OWN)))
    if there.model != now.model and there.model and now.model:
        said.append(MODEL.format(label=label, again=there.model, was=now.model))
    if there.folder != now.folder:
        said.append(FOLDER.format(label=label, again=there.folder, was=now.folder))
    if fewer:                                                                # it asks there, or cannot
        said.append(FEWER.format(label=label, what=", ".join(fewer)))
    return " ".join(said)


def doubted(now: Stood) -> str:
    """What is said where two modes were noted of it; "" for one."""
    return "" if now.other is None else CAREFUL.format(mode=MODES.get(now.mode, OWN), other=MODES.get(now.other, OWN))
