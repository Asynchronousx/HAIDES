"""The sessions that a coding CLI lists itself, wherever they were started: what its file says of the line that prints
them and of what can be done to one (the table `[sessions]`, read by `model/cli_description`), and how one answer of
that line becomes rows of the list. Pure: the lines are run by `usecases/listed_source`.

The answer is one JSON text with an object for each session; the file names its keys, and says what the CLI's own words
for a state mean in ours. An answer is a program's word and no more: an id that could be read as an option is none, a
name is made safe to show. What cannot be read is told with its reason and hides no other: never left out in silence.
"""
from __future__ import annotations

import json                                                                  # how a list is printed
import re                                                                    # what an id can be
from dataclasses import dataclass                                            # the table
from datetime import datetime                                                # an instant written as a date
from typing import Callable, Mapping                                         # since when one is known; an entry

from ade.model.held.entry import KINDS, PROCESS                              # what one waits for; a state, as a process
from ade.model.path_form import LINUX, inner, is_absolute                    # a path's written forms
from ade.model.row import EntryShapeError, Row                               # a session; one that cannot be read
from ade.model.session import WAITING_UNSAID                                 # it waits, and does not say for what
from ade.model.terminal.program_status import BLOCKED, DONE, ERROR, IDLE, WORKING  # what a session does
from ade.model.terminal.safe_text import one_line                            # a name, made safe

STOPPED = "stopped"                                                          # it does not run
REASONS = tuple(KINDS)                                                       # permission, question, auth
STATES = (WORKING, BLOCKED, *REASONS, DONE, IDLE, ERROR, STOPPED)            # a reason alone: it waits, and for that
PLAIN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")                   # one word, never read as an option
LATEST = 1e11                                                                # seconds, far from now: a larger number
#                                                                              counts milliseconds
PID_MAX = 2 ** 32 - 1                                                        # the largest number a process can have


@dataclass(frozen=True)
class Sessions:
    """The table `[sessions]`. A line that is None is one the CLI does not have. The keys are those of its answer, the
    ones on the way with dots between them; an empty one is not told there."""
    listed: tuple[str, ...]                                                  # prints them all
    attach: tuple[str, ...]                                                  # shows one in the terminal it runs in
    id: str                                                                  # key: what the lines call a session
    state: str                                                               # key: what it does
    folder: str                                                              # key: where it works
    at: str = ""                                                             # key: the list; empty: it is the answer
    reason: str = ""                                                         # key: what it waits for
    name: str = ""                                                           # key: what a person reads
    started: str = ""                                                        # key: when it was started
    updated: str = ""                                                        # key: when it last did something
    process: str = ""                                                        # key: the process that runs it
    states: tuple[tuple[str, str], ...] = ()                                 # the CLI's word → one of `STATES`
    reasons: tuple[tuple[str, str], ...] = ()                                # the CLI's word → one of `REASONS`
    start: tuple[str, ...] | None = None                                     # starts one: it waits for its first prompt
    prompt: tuple[str, ...] | None = None                                    # starts one with it
    stop: tuple[str, ...] | None = None                                      # ends the work of one
    delete: tuple[str, ...] | None = None                                    # takes one out of the list
    output: tuple[str, ...] | None = None                                    # prints what one showed last


def sessions_in(printed: str, by: Sessions, host: str = LINUX,
                first: Callable[[str], int] = lambda id: 0) -> tuple[tuple[Row, ...], tuple[EntryShapeError, ...]]:
    """The sessions in what the line `by.listed` printed, in its order, and the entries that are none, each with the
    reason. An answer that holds no list raises `ValueError`, in words that follow the line. `first` gives the
    milliseconds since 1970 at which a session was first seen, for one whose start is not told."""
    try:
        answer = json.loads(printed)
    except (ValueError, RecursionError) as error:                            # words, a second text, nothing at all
        raise ValueError(f"printed no JSON: {error}") from error
    entries = _under(answer, by.at) if by.at else answer                     # where the file says, or the whole
    if not isinstance(entries, list):
        raise ValueError("printed JSON with no list " + (f"under `{by.at}`" if by.at else "as the whole of it"))
    rows, bad = {}, []                                                       # by their ids; the others
    for entry in entries:
        try:
            row = _session(entry, by, host, first)
            if row.key in rows:                                              # which of the two would a line mean?
                raise EntryShapeError(f"there are two of the id {row.key}", entry)
            rows[row.key] = row
        except EntryShapeError as error:                                     # told, beside those that can be read
            bad.append(error)
    return tuple(rows.values()), tuple(bad)


def with_words(line: tuple[str, ...], given: tuple[str, ...]) -> tuple[str, ...]:
    """A line that starts a session, with the words that give it a model: behind the command it begins with, before its
    options and what it fills in."""
    at = next((n for n, one in enumerate(line) if one.startswith("-") or "{" in one), len(line))
    return (*line[:at], *given, *line[at:])


# ---- inside -------------------------------------------------------------------------------------------------------
def _session(entry: object, by: Sessions, host: str, first: Callable[[str], int]) -> Row:
    """One entry as a row, under the CLI's own id. `EntryShapeError` when it is not one session that can be shown and
    named in a line."""
    if not isinstance(entry, Mapping):                                       # a text, a number, another list
        raise EntryShapeError("it is no object", entry)
    id, folder = _word(_under(entry, by.id)), _under(entry, by.folder)
    if PLAIN_ID.fullmatch(id) is None:                                       # missing, or nothing for a line
        raise EntryShapeError(f"its `{by.id}` is no id of letters, digits, dots and dashes", entry)
    if not isinstance(folder, str) or not is_absolute(inner(folder, host), host):  # `~/a` is of no program's
        raise EntryShapeError(f"its `{by.folder}` is no whole path", entry)
    state, waits = _state(entry, by)
    started, updated = _instant(entry, by.started), _instant(entry, by.updated)
    pid = _pid(entry, by.process)                                            # None: it does not run, or nobody says so
    return Row(key=id, kind="background", cwd=inner(folder, host), id=id, session_id=id,
               started_at=first(id) if started is None else int(started * 1000),
               name=(one_line(_word(_under(entry, by.name))) or None) if by.name else None,
               pid=pid, state=state, status=None if pid is None else PROCESS.get(state),  # while it runs
               waiting_for=waits, waiting_since=None if waits is None else updated,  # nothing happens in a wait
               raw=dict(entry))


def _state(entry: Mapping[str, object], by: Sessions) -> tuple[str, str | None]:
    """What it does in our words, and what it waits for, in a row's; None: it does not wait."""
    said = _word(_under(entry, by.state))                                    # empty: not there
    state = dict(by.states).get(said, said)                                  # a word of ours needs no entry in the file
    if state in REASONS:                                                     # it waits, and says for what in one word
        return BLOCKED, KINDS[state]
    if state not in STATES:                                                  # never shown as something it may not be
        raise EntryShapeError(f"its `{by.state}` is «{one_line(said)}», and `states` does not say what that means"
                              if said else f"its `{by.state}` is no word", entry)
    if state != BLOCKED:
        return state, None
    why = _word(_under(entry, by.reason)) if by.reason else ""               # another word: it waits all the same
    return BLOCKED, KINDS.get(dict(by.reasons).get(why, why), WAITING_UNSAID)


def _instant(entry: Mapping[str, object], key: str) -> float | None:
    """The seconds since 1970 that stand under `key`; None when nothing does."""
    said = _under(entry, key) if key else None
    if said is None:
        return None
    try:                                                                     # a date, or a number of either unit
        seconds = datetime.fromisoformat(said).timestamp() if isinstance(said, str) else \
            said / 1000 if said >= LATEST else said
        if isinstance(said, bool) or not 0 <= seconds < LATEST:              # not a number: false as well
            raise ValueError(said)
    except (TypeError, ValueError, OverflowError, OSError) as error:
        raise EntryShapeError(f"its `{key}` is no date and no number of seconds or milliseconds since 1970",
                              entry) from error
    return float(seconds)


def _pid(entry: Mapping[str, object], key: str) -> int | None:
    """The process that runs it; None when it does not run, or its file names no key for it."""
    said = _under(entry, key) if key else None
    if said is None or said == 0:                                            # 0 and `false`: none, as some write it
        return None
    if isinstance(said, bool) or not isinstance(said, int) or not 0 < said <= PID_MAX:  # `true`: not which one
        raise EntryShapeError(f"its `{key}` is no number of a process", entry)
    return said


def _under(entry: object, path: str) -> object:
    """What stands there, each name of `path` one step down; None where nothing does."""
    for key in path.split("."):
        entry = entry.get(key) if isinstance(entry, Mapping) else None
    return entry


def _word(said: object) -> str:
    """A word of an answer, as the file writes it: a text, a number, `true` or `false`; empty for anything else."""
    if isinstance(said, bool):                                               # a number too, for Python
        return json.dumps(said)
    return str(said) if isinstance(said, (str, int)) else ""
