"""What a source's list does not say of a session, added to its row at every read: whether it has had a prompt, its
`+n,-n`, the outside caller that started it, an optional layer's answer, whether its process runs an older program than
a start would. Split from `usecases/sessions`, which reads the lists.
"""
from __future__ import annotations

from dataclasses import replace                                              # a row, with more of it known
from typing import Callable, Mapping, Protocol                               # a layer's answer; the layer

from ade.adapters.fs_reader import FsReader                                  # the program a process runs
from ade.adapters.log import Log                                             # a layer that failed
from ade.model.behind import behind                                          # an older program than the installed
from ade.model.rest import begins                                            # one that has had no prompt yet
from ade.model.row import Row                                                # a session
from ade.model.session import busy_at_work, quiet_at_work                    # listed at work, its process at work or quiet
from ade.usecases.changes import Changes                                     # every row's counts
from ade.usecases.layer_seam import row_answer                               # an optional layer's answer, checked
from ade.usecases.transcripts import Transcripts                             # whether a row has had a prompt


class Layer(Protocol):
    """An optional collaborator, installed by `usecases.layer_seam`: all the core sees of a layer."""

    async def state(self, session_id: str | None, cwd: str) -> Mapping[str, object] | None:
        """One session's answer (`model.layer_answer`: string keys, JSON values), or None."""


class RowFacts:
    """Asked once for each row of each read; of its own it keeps the callers, which of a layer's failures were said, and
    what the end of each row's conversation said at its last read."""

    def __init__(self, transcripts: Transcripts, changes: Changes, fs: FsReader, log: Log, layer: Layer | None = None):
        """No caller known. With no `layer`, no row ever carries a layer's answer."""
        self._transcripts, self._changes, self._fs, self._log = transcripts, changes, fs, log  # what is asked
        self._layer, self._said = layer, set()                               # a layer; its failures said
        self.asked: Callable[[str], tuple[str, bool]] = lambda key: ("", False)  # `Sessions.use_asked`
        self._callers: dict[str, str] = {}                                   # row key → the outside caller of its start
        self._ends: dict[str, bool | None] = {}                              # → how its turn was over then; None: it
                                                                             # rests, or a turn is under way

    def use_layer(self, layer: Layer | None) -> None:
        """Take an optional layer, or None."""
        self._layer = layer                                                  # from the next read on

    def set_caller(self, key: str, caller: str) -> None:
        """Remember that the row `key` was started by an outside caller, so that the window shows it."""
        self._callers[key] = caller                                          # kept for the backend's life

    async def enrich(self, row: Row, installed: str | None, cli: str) -> Row:
        """The row with what the list does not say: whether it has had a prompt (only where it decides the
        words: blocked with nothing named), whether its last turn ended by itself (only for a row listed at
        work: from all it said for a quiet process, `model.ready_mark`; from its end alone for a busy one,
        `model.session.waits_on_own`), its counts, its outside caller, the layer's answer, and whether its process
        runs an older program than `installed` (`model.behind`: one link read, a background row with a pid only; a
        restart is what updates it, and only a background row has one), said with the name `cli`; and of the one that
        leads what HAIDES asks its person, and whether an order of its is out (`usecases/lead_row`)."""
        first_wait = row.state == "blocked" and row.waiting_for is None      # the one case a prompt decides
        listed = False if begins(row) else None                              # a CLI that says so itself; None: «a prompt»
        has_prompt = await self._transcripts.has_prompt(row) if first_wait else listed
        answered = await self._transcripts.answered(row) if first_wait else None  # whether that wait may be a question
        live = row.kind == "background" and row.pid is not None              # a process of its own to read
        running = await self._fs.program_of(row.pid) if live and installed else None  # its program, as linked
        over = await self._transcripts.turn_over(row) if quiet_at_work(row) else await self._closed(row)
        asks, out = self.asked(row.key)                                      # the words, or ""; whether it waits
        return replace(row, has_prompt=has_prompt, answered=answered, turn_over=over, asks=asks, orders_out=out,
                       counts=self._changes.counts(row),                     # its sums
                       caller=self._callers.get(row.key), layer=await self._layer_state(row),
                       behind=behind(running, installed, cli))

    async def _closed(self, row: Row) -> bool | None:
        """How the turn of a row listed at work with a busy process is over (`Transcripts.turn_closed`), once two reads
        in a row say so, or its first one: such a process is listed as busy a moment before the prompt that begins its
        next turn is written down, and until then its conversation ends with the turn before."""
        over = await self._transcripts.turn_closed(row) if busy_at_work(row) else None
        before, self._ends[row.key] = self._ends.get(row.key, over), over    # never read before: as it stands
        return None if before is None else over

    async def _layer_state(self, row: Row) -> Mapping[str, object] | None:
        """The layer's answer for one row (`layer_seam.row_answer`: as given, or `{"failed": True}` alone, the rest of
        the row intact, said once per row and type); with no layer, None on every row."""
        return None if self._layer is None else await row_answer(self._layer, row, self._log, self._said)
