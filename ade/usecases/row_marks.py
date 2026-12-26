"""The two marks that every push of the rows carries, wired for the launcher: the Diff numbers once seen
(`usecases/diff_seen`) and «ready» (`usecases/ready_mark`). Both are loaded at the start and flushed at the end by the
launcher.
"""
from __future__ import annotations

from ade.adapters.clock import Clock                                         # when it was seen
from ade.adapters.diff_seen_store import DiffSeenStore                       # `diff_seen.json`
from ade.adapters.log import Log                                             # what could not be kept
from ade.adapters.ready_store import ReadyStore                              # `ready.json`
from ade.usecases.diff_seen import DiffSeen                                  # the Diff numbers once seen
from ade.usecases.ready_mark import ReadyMarks                               # finished, not looked at yet
from ade.usecases.search import Search                                       # the filter's rows, put again
from ade.usecases.sessions import Sessions                                   # who pushes the rows
from ade.usecases.terminal import Terminal                                   # who tells of a look
from ade.usecases.view import ViewHub                                        # the pushed tree


def row_marks(diff_seen_store: DiffSeenStore | None, ready_store: ReadyStore | None, hub: ViewHub, sessions: Sessions,
              terminal: Terminal, clock: Clock, log: Log) -> tuple[DiffSeen, ReadyMarks]:
    """Both, each kept in its store (None: in memory only), on every push of the rows."""
    diff_seen = DiffSeen(diff_seen_store, hub, clock, log)                   # the Diff numbers once seen
    sessions.use_diff_seen(diff_seen)                                        # on every push of the rows
    return diff_seen, _ready(ready_store, hub, sessions, terminal, clock, log)  # cleared by a look


def _ready(store: ReadyStore | None, hub: ViewHub, sessions: Sessions, terminal: Terminal, clock: Clock,
           log: Log) -> ReadyMarks:
    """The «ready» marks: handed every read of the list and stamped on every push of the rows (`Sessions.use_ready`);
    asked for the look each time `Terminal.on_look` tells, and when a mark went the rows are stamped and pushed again
    (`Sessions.order_again`) and the filter's put again (`Search.refresh`), at once: never waiting for the next poll
    (the pin's own pair, `usecases/pinning`)."""
    ready = ReadyMarks(hub, terminal)                                        # the marks
    ready.use_store(store, log)                                              # kept in `ready.json`
    search = Search(hub, sessions, clock)                                    # the filter's results

    def looked() -> None:
        """What a look reads may have changed: the row looked at loses its mark, pushed at once."""
        if ready.look():                                                     # a mark went
            sessions.order_again()                                           # the rows stamped and pushed again
            search.refresh()                                                 # the filter's list follows

    sessions.use_ready(ready)                                                # read at every poll, stamped at every push
    terminal.on_look(looked)                                                 # told after a report or a push of the pane
    return ready                                                             # for the backend
