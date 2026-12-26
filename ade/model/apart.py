"""Which sessions are shown in a window of their own, and what such a window may ask: pure rules.

A session is shown in one place at a time. While it is out, the main window's pane says so in a card, and the session's
own window is the one place that shows it and types into it. It comes back when somebody asks, when its window is
gone, and when there is nothing left to show there: it was hidden, stopped or forgotten, or its account left.

The page of such a window draws one session. It may send the few commands of `COMMANDS`, each of which names that
session; every other command is refused in words (`page_refusal`), so that nothing pressed, dropped or pasted there can
reach another session or move the main window.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # one session that is out
from typing import Mapping, Sequence                                         # a command's arguments; the rows

from ade.model.session import Row                                            # a session
from ade.model.session_name import shown_name                                # what it is called

COMMANDS = ("dropped", "link", "open-link", "reveal-link", "redraw", "out", "back")  # what its window's page may send
SCALE = ("zoom-in", "zoom-out", "zoom-reset")                                # and these, which name no session


@dataclass(frozen=True)
class Place:
    """One session that is out: its row's key, the conversation it holds, whether the last read found it stopped, and
    whether it went out while nothing of it ran and has not run since (`waits`)."""
    key: str
    session_id: str | None = None
    stopped: bool = False
    waits: bool = False


def runs(row: Row) -> bool:
    """Whether `row` runs here, so that its window can show its terminal at once."""
    return bool(row.kind == "background" and row.id and row.pid is not None and not row.recorded and not row.moving)


def reason(row: Row) -> str | None:
    """Why `row` cannot be shown in a window of its own, as the log says it (nobody named), or None: it can. One that
    sleeps, or stands in the record alone, can: it is started there."""
    if row.moving:                                                           # stopped here, on its way
        return "moving to another account"
    if row.recorded:                                                         # drawn from the app's record: asleep
        return None if row.session_id else "no conversation to go on with"
    return None if row.kind == "background" and row.id else "open in another terminal"  # that one shows it


def refusal(row: Row) -> str | None:
    """The same in the words a person reads."""
    said, name = reason(row), shown_name(row)                                # which of them
    if said is None:                                                         # it can
        return None
    return {"moving to another account": f"{name} is moving to another account: wait for its end",
            "open in another terminal": f"{name} is open in another terminal: it has no window here"}.get(
                said, f"{name} has no conversation to go on with here")      # nothing could be started


def after_read(place: Place, rows: Sequence[Row], unread: bool) -> Place | None:
    """Where the session of `place` is after a read of the list: `rows` as the person sees them (none hidden), `unread`
    when the list its key is of could not be read, and then nothing is known. None: it is out no longer. A session whose
    key changed (woken, or brought here again) is followed by its conversation, when exactly one row that runs has it.
    One that does not run stays for one read, since a restart passes through it, and comes back at the next; one that
    went out asleep stays, with the words of its window's card, until it has run once."""
    row = next((r for r in rows if r.key == place.key), None)                # listed, or drawn from the record
    if row is not None and runs(row):                                        # it runs
        return Place(row.key, row.session_id or place.session_id)            # where it was
    if unread:                                                               # nobody knows
        return place                                                         # as it was
    same = [r.key for r in rows if place.session_id and r.session_id == place.session_id and runs(r)]
    if len(same) == 1:                                                       # its conversation, under another key
        return Place(same[0], place.session_id)                              # carried
    if place.waits and row is not None and reason(row) is None:              # asleep still: being started, or not
        return place                                                         # its window says which
    if row is None or row.recorded or row.kind != "background" or place.stopped:  # gone, or stopped for a while
        return None                                                          # nothing left to show there
    return replace(place, stopped=True)                                      # once: a restart may be under way


def page_refusal(name: str, args: Mapping[str, object], key: str) -> str | None:
    """Why the command `name` is refused to the page of the window of the session `key`, or None: it is not one of
    `COMMANDS` or `SCALE`, or one of the first that does not name that session."""
    if name not in COMMANDS and name not in SCALE:                           # the main window's
        return f"{name}: not from a session's own window; the main window has it"
    if name in SCALE:                                                        # every window's
        return None
    if args.get("session") != key:                                           # another session, or none named
        return f"{name}: a session's own window speaks of that session alone"
    return None                                                              # it may run
