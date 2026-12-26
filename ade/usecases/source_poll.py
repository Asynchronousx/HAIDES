"""One source's sessions, read: what it lists now, made into the rows the app holds. Split from `usecases/sessions`,
which has one of these for each source, puts their results together and pushes them.

Each source has a lock of its own (one read at a time; a caller's read waits for a running one, then reads afresh), a
series on the clock, a bound for each read, a record of its own sessions and its own memory of where each row stands.
A source that is slow or broken therefore delays and changes nothing of another's. What fails is said as its problem,
with no row of its own: never an empty list that looks true.
"""
from __future__ import annotations

import asyncio                                                               # one read at a time; the bound
from dataclasses import replace                                              # a row, placed
from typing import Awaitable, Callable, Protocol, Sequence                   # the series' call; the rows of a read

from ade.adapters.clock import Clock, Timer                                  # the series; the bound of a read
from ade.adapters.log import Log                                             # a list that failed
from ade.adapters.source_port import SessionSource                           # who lists the sessions
from ade.model.command_line import CliError                                  # a list that failed
from ade.model.merge import LATE, UNREAD, SourceList                         # what a read gave; none ended yet
from ade.model.session import Row, order_rows, without_login                 # a session; the list's order; its words
from ade.model.source import DEFAULT, LOGIN, READ_WITHIN_S, SourceRead, full_row  # the default's id; a row's key here
from ade.model.state import Problem                                          # what the bar shows
from ade.usecases.list_problems import list_problem, shape_problem           # a read that failed or misshaped
from ade.usecases.record import Recorder                                     # the app's own record of this source
from ade.usecases.row_facts import RowFacts                                  # what the list does not say
from ade.usecases.seen import Seen                                           # which question was looked at

RAW_MAX_CHARS = 20_000                                                       # what a problem shows of the raw output


class Judge(Protocol):
    """Whether a source can be used at all, whatever its list says (`usecases/readiness`)."""
    lacks: str | None                                                        # what is missing (`Verdict.lacks`)

    def pushed_problem(self, problem: Problem | None) -> Problem | None:
        """What the bar says in place of `problem`, the list's own."""


class SourcePoll:
    """One source, its record (or None: every session it lists is then shown), and what its last read gave."""

    def __init__(self, source: SessionSource, record: Recorder | None, facts: RowFacts, seen: Seen | None,
                 clock: Clock, log: Log):
        """Nothing read. `seen` judges, at every read, which question the person has looked at; with None, none is."""
        self.source, self.record, self.id = source, record, source.source.id  # who lists; the app's own; the id
        self.last: SourceList = UNREAD                                       # what the last read gave
        self.judge: Judge | None = None                                      # its check, once there is one
        self.lock = asyncio.Lock()                                           # one read at a time
        self.asked = False                                                   # a read waits because the source called
        self._facts, self._seen = facts, seen                                # what is added to each row; its look
        self._clock, self._log = clock, log                                  # the outside world
        self._first: dict[tuple[str, str], int] = {}                         # ("key"|"sid", name) → its first start
        self._timer: Timer | None = None                                     # the series
        self._loaded = False                                                 # its record was read from the disk

    @property
    def lacks(self) -> str | None:
        """What it cannot be used without, as its last check found; None: nothing, or not known."""
        return None if self.judge is None else self.judge.lacks              # `login`, `program`

    @property
    def said(self) -> Problem | None:
        """What the bar says of it: its last read's problem, else what its CLI is waited for; or a verdict in its
        place."""
        own = self.last.problem or self.last.late                            # the list's own words first
        return own if self.judge is None else self.judge.pushed_problem(own)  # as judged

    async def load(self) -> None:
        """The record the last run kept (`Recorder.load`), read before the first read of the list; or nothing."""
        self._loaded = True                                                  # not again by `load_once`
        if self.record is not None:                                          # built with one
            await self.record.load()                                         # its file

    async def load_once(self) -> None:
        """`load`, unless it was done: a source that joined while the app runs reads its record first, and no read of
        its list begins before (a merge into a record not read yet would take what was open for ended)."""
        async with self.lock:                                                # a read of the list waits
            if not self._loaded:                                             # joined after the start
                await self.load()                                            # what an earlier run kept

    def every(self, interval_s: float, read: Callable[[], Awaitable[None]]) -> None:
        """`read` on the clock every `interval_s`, in place of the series before."""
        if self._timer is not None:                                          # a series before
            self._timer.cancel()                                             # never two
        self._timer = self._clock.every(interval_s, read)                    # the first one interval from now

    def stop(self) -> None:
        """No series from now on; a read under way ends by itself."""
        if self._timer is not None:                                          # set
            self._timer.cancel()                                             # withdrawn
        self._timer, self.asked = None, False                                # none pending

    async def read(self) -> SourceList:
        """One read of the list (`SessionSource.read_rows`): each session under the app's key, enriched
        (`RowFacts.enrich`), given the start first seen for it, merged into the app's record (`Recorder.merge`), the own
        rows judged by `Seen.judge`, in the list's order, with the record's lost sessions beside them. A list that
        failed, was not answered within `READ_WITHIN_S` or changed shape is said in `problem`. Nothing is pushed, and
        `last` is not changed here: `Sessions` does both, with no await between."""
        try:
            said = await self._answer()                                      # every session, whoever started it
        except (CliError, TimeoutError) as error:                            # failed, no answer, or not a list
            self._log.event("list.failed", error=str(error), **self.source.source.logged())  # its line, not a prompt
            problem = list_problem(error, RAW_MAX_CHARS) if isinstance(error, CliError) else \
                Problem(kind="list", message=str(error), raw=None)           # nothing was printed
            return SourceList((), self._drawn((), False), self._said(problem), failed=True)  # none shown as true
        bad, total = said.bad, len(said.rows) + len(said.bad)                # misshapen entries, shown; all of them
        whole = not bad and said.missing is None                             # what it does not list is not there
        cli = self.source.source.label                                       # the name a person reads
        enriched = [await self._facts.enrich(full_row(self.id, row), said.installed, cli) for row in said.rows]
        told = map(without_login, enriched) if self.lacks == LOGIN else enriched  # what they wait for is known
        placed = [self._first_start(row) for row in told]                    # where each row stays (rows never move)
        if self.record is not None:                                          # the own sessions recorded
            await self.record.merge(placed, whole=whole)                     # after the placing
        if self._seen is not None:                                           # «needs you» is what was not seen
            placed = await self._judged(placed, whole=whole)                 # own rows only; no mark dropped
        problem = shape_problem(bad, total, RAW_MAX_CHARS) if bad else \
            None if whole else Problem(kind="list", message=said.missing, raw=None)  # or read whole
        late = Problem(kind=LATE, message=said.late, raw=None) if said.late else None  # it names its CLI
        return SourceList(order_rows(placed), self._drawn(placed, whole), problem and self._said(problem), late=late)

    async def _answer(self) -> SourceRead:
        """What the source lists now, within `READ_WITHIN_S` on the app's clock, else `TimeoutError` in words: nobody
        who reads this source waits for ever. A CLI's own bound is shorter, and its words come first."""
        task, late = asyncio.current_task(), []                              # who waits; whether the bound passed

        def give_up() -> None:
            """The bound: the wait ends, whatever the source does."""
            late.append(True)                                                # told from a cancel of somebody else's
            task.cancel()                                                    # at the wait below

        timer = self._clock.call_later(READ_WITHIN_S, give_up)               # withdrawn when the answer comes
        try:
            return await self.source.read_rows()                             # its answer, or its error
        except asyncio.CancelledError:                                       # the bound, or the backend's end
            if not late or task.uncancel() > 0:                              # not the bound alone
                raise                                                        # it ends here
            raise TimeoutError(f"{self.source.source.label} did not list its sessions within "
                               f"{READ_WITHIN_S:g} s") from None             # said as a failed list
        finally:
            timer.cancel()                                                   # no bound left behind

    async def _judged(self, rows: Sequence[Row], whole: bool) -> list[Row]:
        """`Seen.judge` over the own rows only (`seen.json` holds no key of a session not
        own), after this read's merge (a row claimed by it is judged at once); the others as read."""
        own = [row for row in rows if self.record is None or self.record.owns(row)]  # the app's own
        judged = {row.key: row for row in await self._seen.judge(own, whole, self.id)}  # marks and waits
        return [judged.get(row.key, row) for row in rows]                    # in the order given

    def _drawn(self, rows: Sequence[Row], whole: bool) -> tuple[Row, ...]:
        """The record's rows drawn beside `rows` (`Recorder.drawn`: after a read that was not whole, none it did not
        draw at the last whole read); none with no record."""
        return () if self.record is None else self.record.drawn(rows, whole)  # the record's asleep rows

    def _first_start(self, row: Row) -> Row:
        """`row` with the start first seen for it («Rows never move»), looked up by its key and by its
        conversation (`session_id`): either hit keeps the first start, the key's first, and both are then recorded (a
        background row's key is its id; its `session_id` changes on `/clear` and on a branch; a restart may change
        the id). Kept in memory for the backend's life; nothing prunes it. A row this run has not placed yet takes the
        start an earlier run placed it by, from the app's record (rows never move across restarts)."""
        names = [("key", row.key)] + ([("sid", row.session_id)] if row.session_id else [])  # its two names
        first = next((self._first[n] for n in names if n in self._first), None)  # kept by this run
        if self.record is not None:                                          # one that came from another account
            first = self.record.moves.starts.get(row.session_id, first)
        if first is None and self.record is not None:                        # an earlier run's, by the record
            first = self.record.first_start(row.key, row.session_id)         # its key first, then its conversation
        first = row.started_at if first is None else first                   # or as listed now
        for name in names:                                                   # both, from now on
            self._first[name] = first                                        # the first start seen
        return replace(row, first_started_at=first)                          # placed by it

    def _said(self, problem: Problem) -> Problem:
        """The problem as the bar shows it: another source than the default one is named first."""
        if self.id == DEFAULT:                                               # its own words are enough
            return problem                                                   # as it is
        return Problem(kind=problem["kind"], message=f"{self.source.source.label}: {problem['message']}",
                       raw=problem["raw"])                                   # whose list it is
