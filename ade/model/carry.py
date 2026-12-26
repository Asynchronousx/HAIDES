"""A session that goes on with another account of its CLI, with its whole conversation (`usecases/carry`). Pure: what is
known of one such move, what is kept of it on the disk while it lasts, which row is the one that came, and what that row
takes over from the one that is left.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # one move; the entries it changes
from typing import Sequence                                                  # the rows of one read

from ade.model.begun import begun_here                                       # who started it
from ade.model.path_form import LINUX, same                                  # the same folder
from ade.model.record import Entry, Record, hidden_by_person, marked, put_back  # the app's own record of its sessions
from ade.model.same_conversation import arrived                              # one conversation, two accounts
from ade.model.session import Group, Row, group_of                           # what a row does
from ade.model.source import own_row, split_key                              # a row as its source knows it
from ade.model.went import Origin                                            # what a copy came with


@dataclass(frozen=True)
class Look:
    """What a person gave the row that is left, and where it stands: the one that comes takes it over."""
    label: str | None                                                        # its name
    pinned_at: float | None                                                  # since when it is pinned
    place: float | None                                                      # its number, when a hand put it there
    first: int                                                               # the start it is ordered by


@dataclass(frozen=True)
class Under:
    """One move under way."""
    key: str                                                                 # the row that is left, by its full key
    conversation: str                                                        # its conversation, by its full name
    to: str                                                                  # the id of the account it goes to
    folder: str                                                              # where it works
    file: str                                                                # where that is written
    ran: bool                                                                # it is started again when the move fails
    at: int                                                                  # when it began, in milliseconds
    name: str | None                                                         # what the one that comes is started with
    known: tuple[str, ...]                                                   # the rows the other account had before
    first: str = ""                                                          # whose conversation `file` is, by its full
                                                                             # name: this one's, or one it came from
    place: str = ""                                                          # `folder` with every link followed
    sent: bool = False                                                       # the line was given to the other CLI
    said: str = ""                                                           # what it printed: which session it is
    new: str | None = None                                                   # the full key of the one that came
    look: Look | None = None                                                 # what it takes over, known with `new`
    same: bool = False                                                       # it goes on as itself, never as a copy
    note: str = ""                                                           # what is said once it is there


@dataclass(frozen=True)
class Kept:
    """What the disk holds: the move under way, and those of which nobody knows yet whether their session came: the
    other account's list could not be read since."""
    under: Under | None = None
    late: tuple[Under, ...] = ()


def at_work(row: Row) -> bool:
    """Whether a stop may cut something short: a turn, or a question that waits for its answer. Claude Code says `busy`,
    or `working` with its process idle, of one whose turn is over while a command of its own may still run: a stop ends
    that too."""
    runs = row.pid is not None and (row.status == "busy" or row.state == "working")
    return runs or group_of(row) in (Group.WORKING, Group.NEEDS_YOU)


def came(under: Under, rows: Sequence[Row], host: str = LINUX) -> Row | None:
    """The row of the session that came, among those of the account it goes to: a new one with the id its CLI said
    (`Under.said`), wherever it is listed. When it said none (it was asked in the pane, or the app ended meanwhile)
    only its folder and the name it was started with tell it, and that it began after the move did; two such are never guessed
    between. Anybody may start a session there at the same moment: it is never taken for this one."""
    if under.same:                                                           # by its own id, and its process
        return arrived(conversation(under), under.said, under.known, rows)
    if under.new is not None:                                                # known by its key
        return next((row for row in rows if row.key == under.new), None)     # listed still, or not
    new = [row for row in rows if row.kind == "background" and row.key not in under.known]
    ids, folders = under.said.split(), {under.folder, under.place or under.folder}  # as given, and links followed
    found = [row for row in new if row.id is not None and row.id in ids] if ids else \
        [row for row in new if under.name and row.name == under.name and row.started_at >= under.at
         and any(same(row.cwd, folder, host) for folder in folders)]
    return found[0] if len(found) == 1 else None                             # never a guess


def look_of(entry: Entry, row: Row) -> Look:
    """What the row that is left has now. A name that its program gave itself is not the app's to keep."""
    first = row.started_at if row.first_started_at is None else row.first_started_at  # where it stands by nature
    return Look(entry.label or row.label or (None if row.said_name else row.name), entry.pinned_at, entry.place, first)


def moved_in(record: Record, row: Row, look: Look, now: float, own_tree: bool,
             origin: Origin | None = None, itself: bool = False) -> Record:
    """The record of the account it goes to, with `row`, the session that came, as its own under that look; `origin`:
    what it came with, while its CLI has nothing of its own of it; `itself`: it came as itself, and waits for the next
    prompt. It may have been here before: that is over."""
    mine = own_row(row)                                                      # as this record names it
    record = _back(record, mine.session_id)
    record = marked(record, [mine], now)                                     # the app's own, open
    entry = replace(record.entries[mine.session_id], label=look.label, pinned_at=look.pinned_at, place=look.place,
                    first_started_at=look.first, origin=origin, came=itself)   # as the one that is left
    trees = record.own_trees | ({mine.session_id} if own_tree else frozenset())  # it works in a worktree of its own
    entries = {**record.entries, mine.session_id: entry}
    return begun_here(replace(record, entries=entries, own_trees=trees), mine.session_id)  # HAIDES started it there


def _back(record: Record, session_id: str) -> Record:
    """The record without «it went on elsewhere» for that conversation."""
    old = record.entries.get(session_id)
    return record if old is None or old.went is None else \
        put_back(record, replace(old, went=None, hidden_at=None, held=False))


def left_for(record: Record, session_id: str, to: str, now: float, listed: bool) -> Record:
    """The record of the account that is left: the conversation goes on with the account `to`, and is drawn there."""
    record = hidden_by_person(record, session_id, now, listed)
    entry = record.entries.get(session_id)
    return record if entry is None else put_back(record, replace(entry, went=to, came=False))


def sent_in(record: Record, session_id: str) -> Record:
    """The record once the session has a file of its own: it is as any other, whatever it came with."""
    entry = record.entries.get(session_id)
    return record if entry is None else put_back(record, replace(entry, origin=None))


def conversation(under: Under) -> str:
    """The conversation that is left, as its own CLI names it."""
    return split_key(under.conversation)[1]
