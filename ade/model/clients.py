"""Other attach clients of a session. Pure: from the text of a process
list, the processes that run `<executable> attach <x>` for one session, other than the pane's own client.

A background session is drawn for whichever attached terminal told its size last (measured on 20 Nov 2026: with a
second `claude attach` at 100×30 the pane showed text in 30 of its 70 rows). The app finds such a client by the
process list only: `<x>` is the session's id, or its whole name whatever the case. A part of a name is not matched
(it could name another session), and a client that is not a `claude attach` process (agent view) is not seen. A command
line does not say which account it runs on: where a session of another account answers to the same `<x>`, whose client
it is cannot be told (`ambiguous`).
"""
from __future__ import annotations

from pathlib import PurePosixPath                                            # an executable named by a path
from typing import Iterable                                                  # the sessions listed

from ade.model.row import Row                                                # a session
from ade.model.source import source_of                                       # whose row a key names


def attach_clients(listing: str, executable: str, own_pid: int | None, session_id: str,
                   name: str | None) -> list[int]:
    """The pids of `listing` (one `pid args…` per line, as `ps -ww -eo pid=,args=` prints it), other than `own_pid`,
    whose command line is `<executable> attach <x>` (the executable by its name or by a path to it), `<x>` being
    `session_id` exactly or the whole `name` whatever the case. A line of another shape is skipped."""
    found = []                                                               # in the listing's order
    for line in listing.splitlines():                                        # one process a line
        pid, _, args = line.strip().partition(" ")                           # `pid args…`
        words = args.strip().split(None, 2)                                  # the executable, the verb, the rest
        if not pid.isdigit() or len(words) != 3 or words[1] != "attach":     # not an attach line
            continue                                                         # the next
        if PurePosixPath(words[0]).name != executable or int(pid) == own_pid:  # another program, or the pane's own
            continue                                                         # the next
        if _means(words[2].strip(), session_id, name):                       # what it attaches to is this session
            found.append(int(pid))                                           # another client
    return found                                                             # empty: none seen


def ambiguous(key: str, session_id: str, name: str | None, rows: Iterable[Row]) -> bool:
    """Whether `claude attach <x>`, for one of the two `<x>` of the session `key`, could be of another account's too:
    `rows` is every session listed, of every account. Two of one account are as they always were."""
    return any(source_of(row.key) != source_of(key) and row.id is not None and  # another's, that can be attached to
               any(_means(target, row.id, row.name) for target in (session_id, name) if target) for row in rows)


def _means(target: str, session_id: str, name: str | None) -> bool:
    """Whether `claude attach <target>` opens this session: by its id exactly, or its whole name whatever the case."""
    return target == session_id or (bool(name) and target.casefold() == str(name).casefold())  # either
