"""What the programs in one terminal say they are doing: OSC 7501 «Program Status», revision 0.4 of 10 Oct 2026
(https://superlogical.com/rex/docs/build/program-status), whose sections are named below. A report replaces its record
whole, so a record is what the last report for its id said and nothing else. A state is never guessed: what no report
said is not here.

Where the specification leaves room, the reading that shows less:
- when the process ends or a new prompt begins, `idle` goes with `working` and `blocked`;
- a malformed `id` makes its report ignored in every form, so that it never writes on the root;
- the first report, ignored or not, ends OSC 9;4 as a stand-in for the root, and removes what that had set;
- OSC 9;4 says «working» at most: «error» and «paused» are how a progress bar looks, not that a program has failed and
  stopped or waits for somebody, so they only end «working».

`clear` takes records away and is no end: a session of Claude Code that is joined says it before anything else.

`title` and `msg` are the program's own words as it wrote them: `safe_text` stands between them and a page. The question
`7501;?` is answered in `answers`. Left to the caller, from «Security»: to say which terminal a record is from, and how
often one may cause a notice.
"""
from __future__ import annotations

import re                                                                    # an id, an app, a percentage
from dataclasses import dataclass, field                                     # a record, a terminal's records
from typing import Iterable                                                  # what is read

from ade.model.terminal.report import well_formed, words                     # a pair, a free text
from ade.model.terminal.stream import ESC, OSC, Sequence                     # what a program wrote

IDLE, WORKING, DONE, BLOCKED, ERROR = "idle", "working", "done", "blocked", "error"  # «States»
STATES = (IDLE, WORKING, DONE, BLOCKED, ERROR)                               # in the order of the answer
KINDS = ("permission", "question", "auth")                                   # what a `blocked` program waits for
RECORDS_MAX = 256                                                            # in one terminal, «Limits»

_CLEAR = "clear"                                                             # not a state: it only removes
_REPORT_MAX = 4096                                                           # bytes of a whole sequence, «Limits»
_KEY_MAX, _ID_MAX = 16, 128                                                  # characters, «Limits»
_VALUE_MAX = {"msg": 2732, "title": 256, "app": 32}                          # as written, «Limits»
_DECODED_MAX = {"msg": 2048, "title": 192}                                   # bytes of a free text, «Limits»
_SEGMENT = r"[A-Za-z0-9_.+-]{1,32}"                                          # of an id, and an app: same characters
_ID = re.compile(rf"{_SEGMENT}(?:/{_SEGMENT}){{0,7}}")                       # eight levels at most, «Limits»
_APP = re.compile(_SEGMENT)                                                  # «Keys»
_PERCENT = re.compile(r"[0-9]|[1-9][0-9]|100")                               # an integer from 0 to 100
_PROGRESS = re.compile(r"4;([0-4])(?:;([0-9]*))?")                           # after `9;`: how it goes, how far


@dataclass(frozen=True)
class Record:
    """What one program, or one part of it, last said: the keys of its last report, «Keys»."""
    id: str                                                                  # its path; empty: the root record
    state: str                                                               # one of `STATES`
    kind: str | None = None                                                  # one of `KINDS`, only when `blocked`
    progress: int | None = None                                              # percent, when `working` or `blocked`
    app: str | None = None                                                   # the program's name; see `app_of`
    title: str | None = field(default=None, repr=False)                      # a label, in the program's words
    msg: str | None = field(default=None, repr=False)                        # one line, in its words: when it waits
    #                                                                          for a yes, perhaps the very command


@dataclass(frozen=True)
class Records:
    """What one terminal holds; a new one holds nothing."""
    kept: tuple[Record, ...] = ()                                            # the least recently updated first
    reported: bool = False                                                   # a report came since the start or the
    #                                                                          last full reset: OSC 9;4 is over


def apply(records: Records, sequences: Iterable[Sequence]) -> Records:
    """The records after `sequences`, taken in their order."""
    kept, reported = {one.id: one for one in records.kept}, records.reported  # changed here, frozen at the end
    for found in sequences:                                                  # one by one
        if found.kind == ESC and found.body == b"c":                         # RIS, «Records and ids»: all of it goes
            kept, reported = {}, False                                       # and OSC 9;4 may stand in again
        if found.kind != OSC:                                                # a soft reset or a change of screen
            continue                                                         # changes nothing
        number, _, text = found.body.partition(b";")                         # which OSC, and what it says
        if number == b"7501" and text[:1] != b"?":                           # a report: no question, nor our answer
            kept, reported = kept if reported else {}, True                  # the first one ends the stand-in
            _carry_out(kept, _report(text, found.size))                      # then what it says
        elif number == b"9" and not reported:                                # perhaps a progress bar
            _stand_in(kept, text.decode("latin-1"))                          # in the root's place
        elif number == b"133" and (text == b"A" or text[:2] == b"A;"):       # a new prompt: what ran is over
            kept = _survivors(kept)                                          # «Lifetime»
    return Records(tuple(kept.values()), reported)                           # frozen, in the order of the updates


def ended(records: Records) -> Records:
    """The records once the terminal's process has ended, «Lifetime»: `done` and `error` stay to be found."""
    return Records(tuple(_survivors({one.id: one for one in records.kept}).values()), records.reported)


def most_urgent(records: Records) -> Record | None:
    """The record a row of the list shows; of equals, the one that spoke last. None when nothing was said. Both the
    root and its children are true at once, and the terminal chooses («Examples», the second):
    - what waits for the person, wherever it is, then what still runs, wherever it is: a part that failed while the
      program goes on is the program's to deal with, and the row must not say that it stopped;
    - once nothing runs, the program's own last word: a root that is `done` has got past the part that failed;
    - a root that rests has no such word, so a part's result that nobody has seen is shown, a failure first."""
    return min(reversed(records.kept), key=_urgency, default=None)


def app_of(records: Records, record: Record) -> str | None:
    """The program a record is from: its own `app`, else the one of its nearest ancestor that has one, «Keys»."""
    apps = {one.id: one.app for one in records.kept if one.app}              # who has one
    path = record.id                                                         # from the record up
    while path and path not in apps:                                         # to the root, whose id is empty
        path = path.rpartition("/")[0]                                       # a parent need not exist
    return record.app or apps.get(path)                                      # None: nobody said


def _urgency(one: Record) -> tuple[int, bool, int]:
    """Where a record stands among the others of its terminal: the lowest is shown."""
    part, failed = bool(one.id), one.state == ERROR                          # not the root; and how it ended
    if one.state in (DONE, ERROR):                                           # over: the root before its parts, and
        return 2, part, 0 if failed else 1                                   # among parts a failure before a result
    return {BLOCKED: 0, WORKING: 1, IDLE: 3}[one.state], part, 0             # the root before its parts


def _survivors(kept: dict[str, Record]) -> dict[str, Record]:
    """Those that outlive a process and a prompt, «Lifetime»."""
    return {path: one for path, one in kept.items() if one.state in (DONE, ERROR)}


def _carry_out(kept: dict[str, Record], said: Record | None) -> None:
    """One report on the terminal's records; None is one that is ignored."""
    if said is None:                                                         # nothing of it is applied
        return
    if said.state == _CLEAR:                                                 # the record and all beneath it
        for path in [path for path in kept if not said.id or f"{path}/".startswith(f"{said.id}/")]:  # no id: all
            del kept[path]                                                   # removed
        return
    kept.pop(said.id, None)                                                  # replaced whole, and now the latest
    if len(kept) >= RECORDS_MAX:                                             # a new one past the cap
        del kept[next(iter(kept))]                                           # the least recently updated makes room
    kept[said.id] = said                                                     # last in the order


def _stand_in(kept: dict[str, Record], text: str) -> None:
    """OSC 9;4 as the root record, «Relationship to other sequences»: busy and how far, nothing more."""
    said = _PROGRESS.fullmatch(text)                                         # a notice also starts with `9;`
    if said is None:                                                         # not a progress bar
        return
    kept.pop("", None)                                                       # 0 removed, 2 in error, 4 paused: no word
    if said[1] in "13":                                                      # 1 with a percentage, 3 without
        far = said[2] if said[1] == "1" else None                            # only 1 says how far
        kept[""] = Record("", WORKING, progress=_percent(far or ""))         # busy


def _report(text: bytes, size: int) -> Record | None:
    """What a report says, its state `_CLEAR` for one that only removes; None for one that is ignored whole. `size` is
    the whole sequence's."""
    said = _pairs(text.decode("latin-1")) if size <= _REPORT_MAX else None   # one byte, one character
    if said is None or said.get("state") not in (*STATES, _CLEAR):           # over a limit, or no known state
        return None                                                          # «States»: never read as `idle`
    path = said.get("id", "")                                                # absent: the root
    if "id" in said and (len(path) > _ID_MAX or not _ID.fullmatch(path)):    # named, and wrongly
        return None                                                          # «Records and ids»: never the root
    state, kind, app = said["state"], said.get("kind"), said.get("app", "")  # as written
    return Record(path, state, kind if state == BLOCKED and kind in KINDS else None,  # unknown: as if absent
                  _percent(said.get("progress", "")) if state in (WORKING, BLOCKED) else None,  # the same
                  app if _APP.fullmatch(app) else None, said.get("title"), said.get("msg"))


def _percent(text: str) -> int | None:
    """A percentage as «Keys» wants it; None for anything else."""
    return int(text) if _PERCENT.fullmatch(text) else None


def _pairs(text: str) -> dict[str, str] | None:
    """The pairs of a report, the last of each key, texts decoded; None when any of them, also one that a later pair
    replaces, breaks a limit or holds an unfit text."""
    said: dict[str, str] = {}                                                # nothing read yet
    for pair in text.split(":"):                                             # «Syntax»
        key, equals, value = (part.strip(" \t") for part in pair.partition("="))  # blanks around either removed
        if equals and (len(key) > _KEY_MAX or len(value) > _VALUE_MAX.get(key, len(value))):  # «Limits», before
            return None                                                      # anything is decoded: discarded whole
        if not well_formed(key, equals, value):                              # malformed: the pair alone is skipped
            said |= {"id": ""} if key == "id" else {}                        # but an id stays named, and wrong
            continue
        if key in _DECODED_MAX:                                              # a free text
            value = words(value)                                             # as the program wrote it
            if value is None or len(value.encode()) > _DECODED_MAX[key]:     # unfit, or too long
                return None                                                  # discarded whole
        said[key] = value                                                    # the last one wins
    return said
