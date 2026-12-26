"""What the steps of a move to another account share (`usecases/carry`, `usecases/carry_back`): what a move works with, the
words it ends in, the move as the disk holds it, which rows say that it is under way, and small reads of the lists.
"""
from __future__ import annotations

import asyncio                                                               # a wait on the app's clock
import errno                                                                 # a full disk
from dataclasses import dataclass, replace                                   # what a move works with; one more word
from typing import Callable, Sequence                                        # whether an account is used unsigned

from ade.adapters.carry_file import CarryFile                                # what survives the app
from ade.adapters.clock import Clock                                         # the waits
from ade.adapters.log import Log                                             # each move, by its row's key alone
from ade.adapters.source_port import SessionSource                           # an account
from ade.model.acted import said                                             # what a line printed
from ade.model.carry import Kept, Under, came, conversation                  # the move; the row that came
from ade.model.command_line import CliError, CliResult, CommandLine          # a line, and how it ended
from ade.model.session import Row                                            # a session
from ade.model.source import full_key, own_row, split_key                    # a row across the accounts
from ade.usecases.apart import Apart                                         # the sessions in windows of their own
from ade.usecases.lifecycle import Lifecycle                                 # the acts
from ade.usecases.sessions import Sessions                                   # the rows, their records and groups
from ade.usecases.sources import Sources                                     # the accounts
from ade.usecases.terminal import Terminal                                   # the pane
from ade.usecases.unsent import Unsent                                       # words that were not sent
from ade.usecases.view import ViewHub                                        # what is selected
from ade.usecases.wake import Wake                                           # a session that is being woken

READS, EVERY_S = 12, 1.0                                                     # an end, and an arrival, are waited for
STARTS_S = 120                                                               # a list that cannot be read is waited for


AGAIN = "try again in a moment"                                              # what nearly always helps


class NotMoved(RuntimeError):
    """A move that was refused or taken back, in words; `then`: what its person does next, "" where the words say it."""

    def __init__(self, why: str, then: str = AGAIN):
        """In words, with the next step."""
        super().__init__(why)
        self.then = then


@dataclass(frozen=True)
class Around:
    """What a move works with, all of it the app's own."""
    sessions: Sessions
    lifecycle: Lifecycle
    terminal: Terminal
    sources: Sources
    hub: ViewHub
    clock: Clock
    log: Log
    store: CarryFile
    unsigned: Callable[[str], bool] = lambda id: False                       # a person uses it with nobody signed in
    wake: Wake | None = None                                                 # None: nothing is woken here
    apart: Apart | None = None                                               # None: no session has a window of its own
    shells: Sequence = ()                                                    # the person's own, by session
    leads: Callable[[str, str, str | None], bool] = lambda key, to, own: True  # `Lead.follows`: the control goes along
    unsent: Unsent | None = None                                             # words typed in it; None: nobody knows of any
    lives: Callable[[int], bool] = lambda pid: False                         # whether a process is there still


class Steps:
    """The one move under way, on the disk and in the rows; the small reads that its steps make."""

    def __init__(self, around: Around):
        """Nothing under way."""
        self.a, self.kept = around, Kept()                                   # the parts; what the disk holds
        self._writes, self._stale = asyncio.Lock(), False                    # one write at a time; the last was refused

    # ---- the disk -------------------------------------------------------------------------------------------------

    async def write(self, under: Under) -> None:
        """The move as it is, on the disk; one that refuses is said, and nothing goes on without it."""
        async with self._writes:
            kept = replace(self.kept, under=under)
            try:
                await self.a.store.write(kept)
            except OSError as error:
                raise NotMoved(f"HAIDES could not write down what it is doing: {words_of(error)}") from error
            self.kept, self._stale = kept, False

    async def forget(self, late: Under | None = None) -> None:
        """No move any more, but one more that is looked for (`late`). A disk that refuses is said in the log, and is
        asked again (`written`): a start that found the move there still would end it once more."""
        if late is not None:
            self.looks_for(late)
        await self._put(Kept(None, self.kept.late + (() if late is None else (late,))))

    async def found(self, late: Under) -> None:
        """One that was looked for is so no more."""
        if (there := self.record(full_key(late.to, ""))) is not None:
            there.moves.late.clear()                                         # and what others look for, again:
        for one in self.kept.late:
            if one != late:
                self.looks_for(one)
        await self._put(replace(self.kept, late=tuple(one for one in self.kept.late if one != late)))

    def looks_for(self, late: Under) -> None:
        """No list shows the one that came late before it was judged."""
        if (there := self.record(full_key(late.to, ""))) is not None:
            own = replace(late, known=tuple(split_key(key)[1] for key in late.known))  # as that account has them
            there.moves.late.append(lambda row: came(own, [row], self.a.hub.host) is not None)

    async def _put(self, kept: Kept) -> None:
        """What is kept from now on."""
        self.kept, self._stale = kept, True
        await self.written()

    async def written(self) -> None:
        """What is kept is on the disk, or it refuses once more: asked after every read of a list."""
        async with self._writes:
            if not self._stale:
                return
            try:
                await self.a.store.write(self.kept)
                self._stale = False
            except OSError as error:
                self.a.log.event("carry", outcome="unwritten", error=f"{type(error).__name__}: {error}")

    @property
    def refused(self) -> bool:
        """Whether the disk has not taken the last word yet."""
        return self._stale and not self._writes.locked()

    # ---- the rows -------------------------------------------------------------------------------------------------

    def mark(self, under: Under, drawn: bool = True) -> None:
        """The first row says that it moves; what comes is not shown yet. `drawn`: a list was read, and is drawn so."""
        self.a.sessions.record_of(under.key).moves.leaving.add(conversation(under))
        self.a.lifecycle.stops.wanted(under.key, conversation(under))        # it goes on: an earlier stop is over
        known = [split_key(key)[1] for key in under.known]                   # as the other account has them
        there = self.a.sessions.record_of(full_key(under.to, ""))
        there.moves.expect((under.folder, under.place or under.folder), known, self.a.hub.host)
        if drawn:
            self.a.sessions.order_again()

    def unmark(self, under: Under) -> None:
        """Every row says what it is again."""
        for key, act in ((under.key, lambda moves: moves.leaving.discard(conversation(under))),
                         (full_key(under.to, ""), lambda moves: moves.arrived())):
            if (record := self.record(key)) is not None:                     # an account may be gone
                act(record.moves)

    def record(self, key: str):
        """The record of the account that `key` names; None: it is gone, or keeps none."""
        try:
            return self.a.sessions.record_of(key)
        except LookupError:
            return None

    def row(self, key: str) -> Row | None:
        """The row as the person sees it."""
        return next((row for row in self.a.sessions.shown_rows() if row.key == key), None)

    def listed(self, key: str) -> Row | None:
        """The row as its CLI listed it last."""
        return next((row for row in self.a.sessions.rows_of(key) if row.key == key), None)

    def known(self, key: str) -> tuple[str, ...]:
        """The rows of that account now."""
        return tuple(row.key for row in self.a.sessions.rows_of(key))

    def new(self, under: Under) -> Row | None:
        """The session that came, as far as it is listed."""
        return came(under, self.a.sessions.rows_of(full_key(under.to, "")), self.a.hub.host)

    def opens(self, row: Row) -> bool:
        """Whether its CLI can open it again."""
        return self.a.sources.of(row.key).typed(own_row(row)) is not None

    # ---- the pane, and the clock ----------------------------------------------------------------------------------

    def shows(self, key: str) -> Terminal:
        """The pane that shows the row: that of its own window, or the main one."""
        return (None if self.a.apart is None else self.a.apart.pane(key)) or self.a.terminal

    async def pane(self, key: str, explicit: bool) -> None:
        """The pane shows the session as it is now, when it is the one that is looked at, or in a window of its own."""
        row, shows = self.row(key), self.shows(key)
        if row is not None and shows is not self.a.terminal:
            await shows.attach(row, explicit=explicit)
        elif row is not None and self.a.hub.view.selected == key:
            await self.a.terminal.attach(row, explicit=explicit)

    async def again(self, key: str) -> None:
        """A moment, then the list once more."""
        await self.sleep()
        await self.a.sessions.poll_once(key)

    async def sleep(self, seconds: float = EVERY_S) -> None:
        """A moment on the app's clock."""
        done = asyncio.get_running_loop().create_future()
        self.a.clock.call_later(seconds, lambda: done.done() or done.set_result(None))
        await done


async def run_of(there: SessionSource, line: CommandLine) -> CliResult:
    """The line, run; a program that cannot start is its result."""
    try:
        return await there.run(line)
    except CliError as error:
        return error.result


def words_of(error: Exception) -> str:
    """An error as a person reads it."""
    if isinstance(error, CliError):                                          # what the CLI said
        return said(error.result)
    if isinstance(error, OSError) and error.errno in (errno.ENOSPC, errno.EDQUOT):  # the one that a person can mend
        return "the disk is full: free some space"
    return getattr(error, "strerror", None) or str(error) or type(error).__name__
