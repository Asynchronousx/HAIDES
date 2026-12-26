"""A folder's past conversations, as the new-session panel lists them to be resumed (the person's request: «The
"resume" (claude --resume) functionality … i guess it can go into the plus icon»). Pure: which transcripts are listed,
in what order, with what words.

A conversation is the folder's when the first `cwd` its transcript's start records (where it started) is the chosen
folder: compared as written, and against both spellings of the home (`model.session.shown_path`; on this machine
`/home` is a link) and of the folder itself (as given, and resolved). One row per conversation: the newest file when
two project folders hold it. Not listed: a conversation a row of the list holds now (listed by Claude Code, or drawn
asleep: its row opens it), a subagent's transcript, a start that holds no prompt. A conversation the app hides is
listed with the word `hidden`. What was not read is said in words, never left out in silence: the files the bound left
unsearched, the files that could not be read.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # what a transcript's start says
from pathlib import PurePosixPath                                            # a folder's name; a last slash
from typing import Collection, Mapping, Sequence, TypedDict                  # read-only inputs; the pushed shapes

from ade.model.history_state import since_words                              # «2h ago», as the history says it
from ade.model.path_form import LINUX, folded                                # a path's written forms
from ade.model.record import HIDDEN, Entry                                   # a hidden entry; the app's own entries
from ade.model.session import shown_path                                     # a folder against the home's spellings
from ade.model.session_name import short_id, shown_name                      # what a session is called

RESUMABLE_SHOWN = 50                                                         # rows listed at most, the newest
RESUMABLE_READ_MAX = 500                                                     # transcript files read at most per opening
SUBAGENT_PREFIX = "agent-"                                                   # a subagent's file name, in older layouts
HIDDEN_WORD = "hidden"                                                       # the dim word of a conversation the app hides


@dataclass(frozen=True)
class Opening:
    """How a past conversation began: where it started, and its first prompt's opening words."""
    session_id: str                                                          # its id
    cwd: str | None                                                          # the first folder it names; None: none
    prompt: str | None                                                       # the first words sent; None: none
    written_at: float | None                                                 # when it was last written, wall-clock


class ResumableState(TypedDict):
    """A past conversation as the panel draws it, in the history's row: `name · folder · since`, the prompt under it."""
    session_id: str                                                          # what `resume` takes
    name: str                                                                # the app's label or name for it, else its id's start
    folder: str                                                              # the folder's name, as the history names it
    since: str                                                               # how long ago its file was last written
    prompt: str                                                              # its first prompt's opening words
    mark: str                                                                # `hidden` for one the app hides, else ""


class ResumeListState(TypedDict):
    """The answer of `resumable`: the rows, newest first, and the dim line that says what was not read."""
    rows: list[ResumableState]                                               # fifty at most
    note: str                                                                # «n older files not searched · n could not be read», or ""


def to_read(session_ids: Sequence[str]) -> list[int]:
    """The places in `session_ids` (the files' conversations, the newest file first) worth reading: each conversation's
    first, newest file, once; never a subagent's file (`agent-…`)."""
    seen: set[str] = set()                                                   # conversations met already
    places = []                                                              # in the files' order
    for place, session_id in enumerate(session_ids):                         # newest first
        if session_id in seen or session_id.startswith(SUBAGENT_PREFIX):     # an older copy, or a subagent's
            continue                                                         # never read
        seen.add(session_id)                                                 # its newest file is this one
        places.append(place)                                                 # read
    return places                                                            # in order


def _key(path: str, homes: Sequence[str], host: str) -> str:
    """A folder as compared: `~/rest` under either spelling of the home, else as written; a last slash dropped, and the
    case where `host` names no two folders by it."""
    return folded(str(PurePosixPath(shown_path(path, homes, host))), host)   # `/a/b/` and `/a/b` are one folder


def same_folder(cwd: str, spellings: Sequence[str], homes: Sequence[str], host: str = LINUX) -> bool:
    """True when `cwd` (as a transcript wrote it) is the chosen folder: one of its `spellings` (as given, and resolved
    on disk), or the same once each is read against both spellings of the home (`homes`)."""
    key = _key(cwd, homes, host)                                             # the transcript's folder
    return any(cwd == s or key == _key(s, homes, host) for s in spellings)   # as written, or through the home


def listed(found: Opening, spellings: Sequence[str], homes: Sequence[str], held: Collection[str],
           host: str = LINUX) -> bool:
    """Whether a conversation's start makes it a row: a prompt, a first `cwd` that is the chosen folder, and no row of
    the list holding it now (`held`: listed, or drawn asleep)."""
    return (found.prompt is not None and found.cwd is not None and found.session_id not in held
            and same_folder(found.cwd, spellings, homes, host))              # every condition


def note_words(unsearched: int, unreadable: int) -> str:
    """The dim line under the rows: how many older files the bound left unsearched, how many could not be read; ""
    when every file was read."""
    parts = []                                                               # in this order
    if unsearched:                                                           # the bound stopped the search
        parts.append(f"{unsearched} older file{'' if unsearched == 1 else 's'} not searched")
    if unreadable:                                                           # some failed
        parts.append(f"{unreadable} could not be read")                      # counted, never hidden
    return " · ".join(parts)                                                 # one line


def resumable_row(found: Opening, entry: Entry | None, now: float) -> ResumableState:
    """One row: what the app calls the conversation when it keeps an entry (`model.session_name.shown_name`), else its
    id's first signs; the folder's name; how long ago its file was last written (nothing when not known); `hidden` for
    one it hides."""
    folder = PurePosixPath(found.cwd or "").name or (found.cwd or "")        # as the history names a folder
    name = short_id(found.session_id) if entry is None else shown_name(entry)  # as every list calls it
    since = since_words(now - found.written_at) if found.written_at is not None else ""  # «2h ago»
    mark = HIDDEN_WORD if entry is not None and entry.state == HIDDEN else ""  # the history holds it
    return ResumableState(session_id=found.session_id, name=name, folder=folder, since=since,  # drawn as it is
                          prompt=found.prompt or "", mark=mark)


def resume_list(rows: Sequence[Opening], entries: Mapping[str, Entry], now: float, unsearched: int,
                unreadable: int) -> ResumeListState:
    """The answer: the listed starts in their order (newest first), at most `RESUMABLE_SHOWN`, each drawn with the
    app's entry for its conversation, and the dim line (`note_words`)."""
    shown = [resumable_row(r, entries.get(r.session_id), now) for r in rows[:RESUMABLE_SHOWN]]  # the newest fifty
    return ResumeListState(rows=shown, note=note_words(unsearched, unreadable))  # with what was not read
