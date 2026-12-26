"""A session as the list shows it, whichever CLI it comes from: the row, the few words its facts are written in, and the
error of an entry that no longer has its shape. Pure. What a row means (its group, its words, its place) is
`model/session`'s; how a CLI's own entry becomes one is that CLI's (`model/claude/entry`).
"""
from __future__ import annotations

from dataclasses import dataclass                                            # the row
from typing import Mapping                                                   # the entry as written

from ade.model.changes import Counts                                         # a row's `+n,-n`

KINDS = ("background", "interactive")                                        # the entry's `kind` [agent-view:816-827]
STATES = ("working", "blocked", "done", "failed", "stopped")                 # a background entry's `state`
REPORTED_STATES = ("open", "idle", "error")                                  # and those only a program in its terminal
                                                                             # says; `open`: it has said nothing
STATUSES = ("busy", "waiting", "idle")                                       # `status`, while the process lives


class EntryShapeError(ValueError):
    """An entry that no longer has the documented shape: shown raw, never hidden."""

    def __init__(self, reason: str, raw: object):
        """`reason` says what is missing or of the wrong type; `raw` is the entry as Claude Code wrote it."""
        super().__init__(reason)                                             # the message
        self.reason, self.raw = reason, raw                                  # kept for the state's `rows_problem`


@dataclass(frozen=True)
class Row:
    """One session as the list shows it. The first block is the entry, parsed; `raw` is the entry itself."""
    key: str                                                                 # `row_key(entry)`: stable across polls
    kind: str                                                                # `background` or `interactive`
    cwd: str                                                                 # re-read at every poll (the follow rule)
    started_at: int                                                          # `startedAt`, milliseconds
    id: str | None                                                           # a background session's short id
    session_id: str | None                                                   # `sessionId`: the conversation's id
    name: str | None                                                         # `name`, when set
    pid: int | None                                                          # present while the process lives
    state: str | None                                                        # raw `state`
    status: str | None                                                       # raw `status`
    waiting_for: str | None                                                  # raw `waitingFor`
    raw: Mapping[str, object]                                                # the entry as written
    has_prompt: bool | None = None                                           # None: not looked up or unreadable; read as True
    turn_over: bool | None = None                                            # listed at work, its last turn is over: by
                                                                             # itself, or (False) cut short by its
                                                                             # person; None: under way, or not known
    answered: bool | None = None                                             # something was, since its process began; None:
                                                                             # not known, or not one that only waits
    counts: Counts | None = None                                             # the first diff group's sums
    caller: str | None = None                                                # who started it, when an outside caller did
    layer: Mapping[str, object] | None = None                                # an optional layer's answer, as given
    seen: bool = False                                                       # its question seen, nothing said since
    first_started_at: int | None = None                                      # the start first seen for it; None:
                                                                             # `started_at`
    waiting_since: float | None = None                                       # wall-clock seconds it has needed you since
                                                                             # (`usecases/seen`); None: no wait
    recorded: bool = False                                                   # drawn from the app's record: asleep, not
                                                                             # listed (`model/record`)
    label: str | None = None                                                 # the app's own name for it
    counts_seen: bool = False                                                # `counts` equal the sums last in view on
                                                                             # its Diff tab (`usecases/diff_seen`)
    behind: str = ""                                                         # `model.behind`'s words: its process runs
                                                                             # an older Claude Code than the installed
    ready: bool = False                                                      # its turn ended while nobody looked at it
                                                                             # (`model/ready_mark`): set on the rows
                                                                             # pushed, never on a row as read
    said_at: str = ""                                                        # the hour of its state, as a person reads
                                                                             # it: its terminal is not open, and this is
                                                                             # the last it said; "": its state is of now
    ends_with_window: bool = False                                           # nothing keeps it when the app ends
    said_name: bool = False                                                  # `name` is what its program calls it, in its
                                                                             # own words: shown, and in no file
    also: str = ""                                                           # the account it runs under as well, as its
                                                                             # person calls it (`usecases/carry_follow`)
    asks: str = ""                                                           # what its person is asked by HAIDES before it
                                                                             # goes on (`model/lead_row`); "": nothing
    orders_out: bool = False                                                 # it leads the others, and an order that it
                                                                             # gave has no answer yet (`model/lead_row`)
    unbegun: str = ""                                                        # its CLI asked something before it began,
                                                                             # and its terminal is gone: the words for it
                                                                             # (`model/held/first`); "": it has begun
    nameless: bool = False                                                   # nobody knows what its CLI calls it: that
                                                                             # one's own list opens for it, and a letter
                                                                             # is a key there
    cut: bool = False                                                        # its turn was ended from the list, or
                                                                             # with the app: it did not finish
    moving: bool = False                                                     # it goes on with another account just now
                                                                             # (`usecases/carry`): nothing else is done
                                                                             # with it until that ends
