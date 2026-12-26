"""What the app keeps of a session of a described CLI, which lists none itself, and the row the list shows for it. Pure.

**The names are the app's own.** A session is one id, made at random when it is started, for as long as it is in the
list: the CLI may tell its own late, or another one when the person goes on to something else in the same terminal. The
app's id is the row's `session_id` and its first digits are the row's key, so that a name, a pin or a place given to
the row stays when the session is opened again. The CLI's id is what it is opened by.

**Nothing a CLI said in words is kept**: its states are words of the protocol, and what it calls a session is given to
`row_of` by who hears it, never from here.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # the shape; one after another word
from datetime import datetime                                                # an instant on the person's clock

from ade.model.held.first import NOT_BEGUN, NOT_BEGUN_ENDED, NOT_SAID, First  # what it is started anew with
from ade.model.row import Row                                                # what a list shows
from ade.model.session import (WAITING_INPUT, WAITING_PERMISSION, WAITING_SIGN_IN,  # what it waits for
                               WAITING_UNSAID)
from ade.model.terminal.program_status import BLOCKED, DONE, ERROR, IDLE, WORKING, Record  # what a program says

OPEN, STOPPED = "open", "stopped"                                            # nothing was said; over, with no way back
LEFT = (0, None, 130, -2, 0xC000013A)                                        # how a program ends that its person left:
#                                                                              by its own command, or with Ctrl+C
KEY_DIGITS = 8                                                               # of the app's id, in a row's key
NAME_MAX = 80                                                                # of a person's first prompt
PROCESS = {WORKING: "busy", IDLE: "idle", DONE: "idle", ERROR: "idle"}       # one that asks nothing, told as a process
KINDS = {"permission": WAITING_PERMISSION, "question": WAITING_INPUT, "auth": WAITING_SIGN_IN}  # what it waits for
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


@dataclass(frozen=True)
class Entry:
    """One session."""
    session: str                                                             # the app's id for it: 32 digits at random
    folder: str                                                              # where it works
    started: int                                                             # milliseconds since the epoch
    id: str | None = None                                                    # the CLI's own; None: not known (yet)
    name: str = ""                                                           # from the person's own first prompt
    state: str = OPEN                                                        # what its program said last, `OPEN` before
                                                                             # any word, `STOPPED` when it is over
    kind: str | None = None                                                  # what it waits for, when it said so
    at: float = 0.0                                                          # when it said it: seconds since the epoch
    begun: bool = False                                                      # it has had a turn: its CLI keeps it
    open: bool = False                                                       # its terminal was open, when written
    model: str | None = None                                                 # what it was started with, of a CLI that
    effort: str | None = None                                                # does not keep them; None: nothing chosen
    first: First | None = None                                               # what it is started anew with; None: it has
                                                                             # begun, or its id alone brings it back

    @property
    def key(self) -> str:
        """Its row's, under its source."""
        return self.session[:KEY_DIGITS]                                     # short enough to be typed


@dataclass(frozen=True)
class Terminal:
    """What a row takes from the session's terminal while it is open."""
    pid: int | None                                                          # its program's
    spoken: bool                                                             # it has said something since it was opened
    alone: bool = False                                                      # nothing keeps it: it ends with the window


def named(prompt: str | None) -> str:
    """A session's name from the first prompt a person gave it: its first line that says something."""
    lines = (" ".join(line.split()) for line in (prompt or "").splitlines())  # their own words, blanks made one
    first = next((line for line in lines if line), "")                       # none: it waits for one
    return first if len(first) <= NAME_MAX else first[:NAME_MAX - 1].rstrip() + "…"  # and it says that it was cut


def carried_on(session: str, folder: str, now: float, label: str | None) -> Entry:
    """A session that goes on with a whole conversation of another account: it has had turns, and its CLI has yet to say
    what it is called there. `label`: what the person knows it by."""
    return Entry(session, folder, int(now * 1000), name=label or "", at=now, begun=True)


def heard(entry: Entry, said: Record | None, now: float) -> Entry:
    """The entry after what its running program says. With nothing said yet the last word stands, with its time."""
    if said is None or (said.state, said.kind) == (entry.state, entry.kind):  # as before
        return entry
    now_said = replace(entry, state=said.state, kind=said.kind, at=now)
    return began(now_said) if said.state in (WORKING, DONE) else now_said


def began(entry: Entry) -> Entry:
    """The entry once it has had a turn, or its CLI has said what it is called: nothing of its start is kept."""
    return entry if entry.begun and entry.first is None else replace(entry, begun=True, first=None)


def anew(entry: Entry, now: float) -> Entry:
    """One that had not begun as it is started again: nothing has been said, and what it is started with stays."""
    return replace(entry, state=OPEN, kind=None, at=now)


def unbegun(entry: Entry) -> bool:
    """Whether it is started anew, with what it was started with the first time: it has not begun, for all anybody
    knows. One that has an id and whose program never said a word is opened by the id: it may have worked, and no
    prompt is sent twice."""
    return entry.first is not None and (entry.id is None or entry.state != OPEN)


def unheard(entry: Entry, now: float) -> Entry:
    """The entry once nobody can follow its program any more, which runs on: nothing is known of it."""
    return entry if entry.state == OPEN else replace(entry, state=OPEN, kind=None, at=now)


def ended(entry: Entry, now: float, code: int | None = None) -> Entry:
    """The entry after its program has ended: it works no more and waits for nothing. One that ended by itself in the
    middle of a turn, with a `code` that no person's leaving gives, has failed. With no id of the CLI's there is no way
    back to it; one that had not begun can be started anew."""
    if entry.id is None or unbegun(entry):                                   # there is nothing to go on with
        return replace(entry, state=STOPPED, kind=None, at=now)
    entry = replace(entry, first=None)                                       # its id brings it back from here on
    if entry.state in (WORKING, BLOCKED) and code not in LEFT:               # its turn will never end
        return replace(entry, state=ERROR, kind=None, at=now)
    return replace(entry, state=IDLE, kind=None, at=now) if entry.state in (WORKING, BLOCKED, OPEN) else entry


def lasts(entry: Entry) -> bool:
    """Whether it is still in the list at the app's next start: a session that can be opened by its id, one that has not
    begun and can be started anew, or one that had a turn and is among those of its CLI, where a person can find it."""
    if unbegun(entry):                                                       # one that was opened for nothing, and that
        return bool(entry.first.prompt) or entry.state != STOPPED            # its person ended, is no loss
    return entry.id is not None or (entry.begun and entry.state != STOPPED)  # the others have left nothing anywhere


def row_of(entry: Entry, terminal: Terminal | None, now: float, called: str = "") -> Row:
    """Its row, under its source's own key. What it said in a terminal that is gone, or has not spoken since it was
    opened again, stands with its hour. `called`: what its CLI called it last, made safe."""
    if terminal is None and unbegun(entry):                                  # nothing it asked is asked now
        return _not_begun(entry)
    live = terminal is not None and (terminal.spoken or entry.state == OPEN)  # its word is of now
    state = IDLE if terminal is None and entry.state == OPEN else entry.state  # «open» is said of a terminal
    waits = KINDS.get(entry.kind or "", WAITING_UNSAID) if entry.state == BLOCKED else None  # never None for a block:
    #                                                                          no look calms it, no prompt is missing
    return Row(key=entry.key, kind="background", cwd=entry.folder, started_at=entry.started, id=entry.key,
               session_id=entry.session, name=entry.name or called or None,  # the person's own words first
               said_name=bool(called) and not entry.name,                    # and else words that no file holds
               pid=terminal.pid if terminal else None, state=state,
               status=PROCESS.get(state) if live else None, waiting_for=waits,  # what it said before is not of now
               raw={"id": entry.id, "state": entry.state}, has_prompt=entry.begun,  # what it is called there
               said_at="" if live or entry.state == STOPPED else hour(entry.at, now),
               ends_with_window=terminal is not None and terminal.alone,
               nameless=terminal is None and entry.id is None and entry.state != STOPPED)  # its CLI's own list opens


def _not_begun(entry: Entry) -> Row:
    """The row of one that has not begun and has no terminal: it stands still, and says how it goes on."""
    words = {STOPPED: NOT_BEGUN_ENDED, OPEN: NOT_SAID}.get(entry.state, NOT_BEGUN)  # by itself; silent; it was closed
    return Row(key=entry.key, kind="background", cwd=entry.folder, started_at=entry.started, id=entry.key,
               session_id=entry.session, name=entry.name or None, pid=None, state=STOPPED, status=None, waiting_for=None,
               raw={"id": entry.id, "state": entry.state}, has_prompt=bool(entry.first.prompt), unbegun=words)


def hour(at: float, now: float) -> str:
    """An instant as a person reads it here: `14:20` today, `21 Dec` before."""
    then, today = datetime.fromtimestamp(at), datetime.fromtimestamp(now)    # on their own clock
    if then.date() == today.date():                                          # today
        return f"{then:%H:%M}"
    return f"{then.day} {MONTHS[then.month - 1]}"                            # in the app's words, whatever the PC's
