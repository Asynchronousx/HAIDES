"""«ready», held: the marks of `model/ready_mark` and the last whole read's words, in memory as long as the backend,
and kept across a start in `ready.json` (`adapters/ready_store`): the rows ready and the rows that read «working» at
the last whole read (`model.ready_mark.kept`). On the first host closing the window ends the backend: without the
file, every row that finished in the meantime was grey after a start. It is no field of the app's record.

`load` (by `launcher.start`, before the first read of the list) gives them back (`restored`); at the first whole read
after it, the row the restored view has selected counts as looked at, so a start «as I left it» never lights the row
it puts in sight. A missing file is nothing kept; one that cannot be read is said once in the log and nothing is kept.
The file is written when the kept lists differ from what was last written, at a whole read or a look, never at every
poll and on no timer of its own: in a task of its own, one write at a time, the newest lists taken once the write may
start; `flush`, at the backend's end, awaits those tasks and writes what is still unwritten. A write that fails is
tried again at the next whole read or look, and said in the log once a streak of failures. With no store (none given
to `use_store`) everything lives in memory, as before.

`Sessions` hands it every read of the list (`read`: the own rows as read, never stamped, with whether the read was
whole) and has it stamp the rows it pushes (`stamp`, in `Sessions._ordered`: the push, the filter and `order_again`
read stamped rows; the «finished» event, its body and «n need you» read the rows as read). The launcher asks it for
the look at once (`look`) each time `Terminal.on_look` says that what a look reads may have changed, and pushes the
rows again when a mark went. Its words of the last whole read are its own, never `Notices`' (`usecases/notify`); the
setting `notify` is never read here.
"""
from __future__ import annotations

import asyncio                                                               # writes off the read, one at a time
from typing import Sequence                                                  # the rows of a read

from ade.adapters.log import Log                                             # what could not be kept
from ade.adapters.ready_store import ReadyStore, ReadyStoreError             # `ready.json`
from ade.model.ready_mark import (after_look, after_read, kept, looked_apart, looked_at, restored,  # the rule
                                  stamped, words_of)
from ade.model.session import Row                                            # a session
from ade.model.source import DEFAULT, source_of                              # whose row a key names
from ade.usecases.terminal import Terminal                                   # whether a page shows its terminal
from ade.usecases.view import ViewHub                                        # the selection, the pane as pushed

_Kept = tuple[list[str], list[str]]                                          # `model.ready_mark.kept`: ready, working


class ReadyMarks:
    """The marks (row keys), the words of the last whole read of the list by key, and what was last written."""

    def __init__(self, hub: ViewHub, terminal: Terminal):
        """No mark and no read: the first whole read marks nothing (it has nothing to compare with) unless `load`
        gave back what the last run kept; no store until `use_store`: the marks live as long as the backend."""
        self._hub, self._terminal = hub, terminal                            # the pushed tree; the pages' reports
        self._store: ReadyStore | None = None                                # the file; None: in memory only
        self._log: Log | None = None                                         # events; None: nothing said
        self._marks: frozenset[str] = frozenset()                            # the rows ready now, by key
        self._last: dict[str, str] | None = None                             # the last whole read's words, by key
        self._written: _Kept | None = ([], [])                                # what the file holds as far as is known;
                                                                             # None: a write failed (written again)
        self.worked: frozenset[str] = frozenset()                            # who worked when the last run ended
        self._loaded = False                                                 # `load` ran: the restored view counts once
        self._whole: set[str] = set()                                        # the sources read whole so far
        self._refused = False                                                # the last write failed: a streak is said
        self._writing = asyncio.Lock()                                       # one write at a time
        self._tasks: set[asyncio.Task] = set()                               # writes under way, kept until they end

    def use_store(self, store: ReadyStore | None, log: Log | None) -> None:
        """Take `ready.json`'s store (`adapters.ready_store`) and the log, or None: from `load`, the marks are kept
        across a start; with no store they live as long as the backend, as before. The composition's one call
        (`launcher`), before the start."""
        self._store, self._log = store, log                                  # read by `load` and every write

    async def load(self) -> None:
        """What the last run kept, read once at start before the first read of the list: the marks and the rows that
        worked (`model.ready_mark.restored`), taken as written. A missing file is nothing kept; one that cannot be read
        is said once in the log and nothing is kept (only a change writes over it)."""
        self._loaded = True                                                  # the restored selection, at the first read
        if self._store is None:                                              # nothing kept
            return                                                           # no mark
        try:
            ready, working = await self._store.read()                        # `ready.json`, in a worker thread
        except (OSError, ReadyStoreError) as error:                          # damaged, unreadable
            self._say("ready.unreadable", error)                             # said once
            return                                                           # no mark; the file as is
        self._marks, self._last = restored(ready, working)                   # as the last run left them
        self.worked = frozenset(working)                                     # for the notices of the first reads
        self._written = kept(self._marks, self._last)                        # normalised: an unchanged start writes nothing

    def read(self, rows: Sequence[Row], whole: bool, source: str = DEFAULT) -> None:
        """One read of the list of `source` (`Sessions._publish`), `rows` as read: when `whole`, the marks of its rows
        after it (`model.ready_mark.after_read`, the look of this moment included; at its first whole read after `load`,
        the row the restored view selected) and its words kept, then written if they changed; a read that failed or
        misshaped sets nothing, clears nothing, writes nothing and keeps the last whole read's words. Another source's
        marks and words stay as they are."""
        if not whole:                                                        # failed or misshapen: a row may be missing
            return                                                           # nothing changes
        first = self._loaded and source not in self._whole                   # once for each source
        looked = self._hub.view.selected if first else self._looked()        # the start's row in sight, or the look
        self._whole.add(source)                                              # once
        others = frozenset(key for key in self._marks if source_of(key) != source)  # not listed here: they stay
        seen = self._apart()                                                 # looked at in windows of their own
        marks = after_read(self._marks, self._last, rows, looked)            # set, kept, cleared
        self._marks = others | marks - seen                                  # as the rows are stamped
        words = {key: said for key, said in (self._last or {}).items() if source_of(key) != source}  # and theirs
        self._last = words | words_of(rows, self._last, marks | seen | {looked})  # compared with at the next whole read
        self._write_soon()                                                   # when the kept lists changed

    def look(self) -> bool:
        """The look now (`model.ready_mark.looked_at`): the row looked at loses its mark, written if the kept lists
        changed. True when a mark went."""
        marks = after_look(self._marks, self._looked()) - self._apart()      # each in sight, cleared
        gone, self._marks = marks != self._marks, marks                      # whether one went; kept
        self._write_soon()                                                   # when the kept lists changed
        return gone                                                          # the caller pushes the rows again

    def stamp(self, rows: Sequence[Row]) -> tuple[Row, ...]:
        """`rows` as pushed: `Row.ready` set on each row that has a mark (`model.ready_mark.stamped`)."""
        return stamped(rows, self._marks)                                    # in the order given

    async def flush(self) -> None:
        """The backend's end: the writes under way finished, then the kept lists written if they are not yet."""
        for task in list(self._tasks):                                       # writes under way
            await task                                                       # finished
        now = kept(self._marks, self._last)                                  # the lists to keep
        if self._store is not None and now != self._written:                 # not written yet, or a write failed
            self._written = now                                              # written now
            await self._save()                                               # whole

    def _looked(self) -> str | None:
        """The key of the row the person looks at now, from the pane as pushed, the pages' reports and the
        selection; or None."""
        pane, view = self._hub.state()["terminal"], self._hub.view           # as pushed by `Terminal`; the selection
        return looked_at(pane, self._terminal.on_screen, view.selected)      # the rule, pure

    def _apart(self) -> frozenset[str]:
        """The keys of those looked at now in windows of their own."""
        return looked_apart(self._hub.state().get("apart", ()))

    def _write_soon(self) -> None:
        """With a store, when the kept lists differ from what was last written: write them in a task of their own (a
        read or a look never waits for the disk), kept until it ends."""
        if self._store is None:                                              # nothing kept
            return                                                           # in memory only
        now = kept(self._marks, self._last)                                  # the lists to keep
        if now == self._written:                                             # as written: nothing to do
            return                                                           # never a write at every poll
        self._written = now                                                  # written from now on
        task = asyncio.get_running_loop().create_task(self._save())          # in the background
        self._tasks.add(task)                                                # kept: not collected mid-way
        task.add_done_callback(self._tasks.discard)                          # forgotten once it ended

    async def _save(self) -> None:
        """Write the kept lists whole, the newest taken once no other write runs. A write that fails is forgotten as
        written (the next whole read or look writes again) and said in the log once a streak: at its first failure,
        and again only after a write has succeeded in between."""
        async with self._writing:                                            # one write at a time
            ready, working = kept(self._marks, self._last)                   # the newest lists
            try:
                await self._store.write(ready, working)                      # whole, in a worker thread
            except (OSError, ValueError) as error:                           # the disk refused
                self._written = None                                         # not known as written
                if not self._refused:                                        # the first failure of a streak
                    self._say("ready.unwritten", error)                      # said once
                self._refused = True                                         # silent until a write succeeds
            else:                                                            # written
                self._refused = False                                        # a later refusal is said again

    def _say(self, kind: str, error: Exception) -> None:
        """One event in the log, when there is one: what could not be read or written, and why."""
        if self._log is not None:                                            # a log was given
            self._log.event(kind, error=f"{type(error).__name__}: {error}")  # said
